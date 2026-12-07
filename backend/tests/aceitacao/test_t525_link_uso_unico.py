"""T-525 · Link de entrada do suporte de uso único (PLT-07, "Link de entrada de uso único";
ADR 0013, adendo de 06 dez 2026; `docs/api/contas.md`, `POST /api/auth/suporte/entrar/`).

O link leva um código, não o token. A página de entrada troca o código pelo token uma vez só,
num `UPDATE` condicional: aberto de novo, em qualquer navegador, dá 410 `link_usado`. O token
só vale com o `jti` gravado na troca.
"""

import hashlib
import threading
import time
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from django.db import connection, connections
from django_tenants.utils import schema_context
from rest_framework.test import APIClient

from apps.auditoria.models import EventoAuditoria
from apps.auditoria.textos import texto, tom
from apps.contas.models import Usuario
from apps.plataforma import services
from apps.plataforma.models import AcessoSuporte, Empresa
from comum import relogio as relogio_do_giro
from comum.autenticacao import TokenSuporte, emitir_token_suporte
from comum.erros import Expirado

HOST_A = "empresa-a.localhost"
HOST_B = "empresa-b.localhost"
ENTRAR = "/api/auth/suporte/entrar/"
EU = "/api/auth/eu/"
LINK_USADO = {
    "codigo": "link_usado",
    "mensagem": "Este link já foi usado. Abra um novo acesso de suporte.",
}
TERMINOU = ("PLT-07", "O acesso de suporte terminou")


def _diego() -> Usuario:
    with schema_context("public"):
        return Usuario.objects.create_user(
            "diego@girolocadoras.com.br",
            "senha-forte-123",
            nome="Diego Santos",
            funcao_plataforma="suporte",
        )


def _abrir(empresa: Empresa, diego: Usuario | None = None) -> tuple[AcessoSuporte, str]:
    """Abre o acesso como a plataforma; devolve o acesso e o código do link."""
    with schema_context("public"):
        acesso, codigo = services.abrir_acesso_suporte(
            Empresa.objects.get(pk=empresa.pk),
            diego or _diego(),
            motivo="Chamado #1042",
            duracao_minutos=30,
            permissao="ver",
        )
        url = services.url_de_entrada_do_suporte(acesso, codigo)
    assert url.endswith(f"/suporte/entrar#{codigo}")
    connection.set_tenant(empresa)
    return acesso, codigo


def _api(host: str, token: str | None = None, ip: str = "10.0.0.5") -> APIClient:
    api = APIClient(HTTP_HOST=host, REMOTE_ADDR=ip, HTTP_USER_AGENT="Mozilla/5.0 Chrome/130.0")
    if token:
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return api


def _trocar(empresa: Empresa, codigo: Any, host: str = HOST_A, **extra: Any) -> Any:
    corpo = {} if codigo is None else {"codigo": codigo}
    resposta = _api(host, **extra).post(ENTRAR, corpo, format="json")
    connection.set_tenant(empresa)
    return resposta


def _eu(empresa: Empresa, token: str) -> Any:
    resposta = _api(HOST_A, token).get(EU)
    connection.set_tenant(empresa)
    return resposta


def _acesso(pk: int) -> AcessoSuporte:
    with schema_context("public"):
        return AcessoSuporte.objects.get(pk=pk)


def _eventos_do_link(schema: str) -> list[EventoAuditoria]:
    with schema_context(schema):
        return list(EventoAuditoria.objects.filter(acao__startswith="suporte.link_").order_by("id"))


def _recusa(resposta: Any) -> tuple[int, str, str]:
    corpo = resposta.json()
    return resposta.status_code, corpo["codigo"], corpo["mensagem"]


def test_plt_07_link_de_uso_unico(empresa_a):
    acesso, codigo = _abrir(empresa_a)
    assert _acesso(acesso.pk).codigo_entrada_hash == hashlib.sha256(codigo.encode()).hexdigest()

    primeira = _trocar(empresa_a, codigo)
    assert primeira.status_code == 200, primeira.json()
    assert "no-store" in primeira["Cache-Control"]
    token = primeira.json()["access"]
    eu = _eu(empresa_a, token)
    assert eu.status_code == 200, eu.json()
    assert eu.json()["suporte"]["acesso_suporte_id"] == acesso.pk
    gravado = _acesso(acesso.pk)
    assert gravado.entrada_usada_em is not None and gravado.token_jti
    assert gravado.status == "ativo"

    # Aberto de novo, em outro navegador (outro IP): 410, e não entra.
    de_novo = _trocar(empresa_a, codigo, ip="10.0.0.9")
    assert (de_novo.status_code, de_novo.json()["codigo"], de_novo.json()["mensagem"]) == (
        410,
        LINK_USADO["codigo"],
        LINK_USADO["mensagem"],
    )
    assert "access" not in de_novo.json()
    assert "no-store" in de_novo["Cache-Control"]
    # A sessão já aberta pelo link segue até o fim do acesso.
    assert _eu(empresa_a, token).status_code == 200
    assert _acesso(acesso.pk).token_jti == gravado.token_jti

    # Com o token de suporte no cabeçalho, a troca é recusada (recusar_token_de_suporte).
    com_token = _trocar(empresa_a, codigo, token=token)
    assert (com_token.status_code, com_token.json()["codigo"]) == (403, "PLT-07")


def test_plt_07_link_limite_por_ip_do_login(empresa_a):
    """Como o login: 10 por minuto por IP; a 11ª tentativa recebe 429."""
    for _ in range(10):
        assert _trocar(empresa_a, "codigo-que-nao-existe").status_code == 401
    assert _trocar(empresa_a, "codigo-que-nao-existe").status_code == 429


def _em_outra_conexao(funcao: Callable[[], None]) -> tuple[threading.Thread, list[BaseException]]:
    """Roda numa thread, com conexão própria em autocommit (fora da transação do teste)."""
    erros: list[BaseException] = []

    def rodar() -> None:
        try:
            funcao()
        except BaseException as erro:  # devolvido ao teste
            erros.append(erro)
        finally:
            connections.close_all()

    thread = threading.Thread(target=rodar)
    thread.start()
    return thread, erros


def test_plt_07_link_corrida(db, monkeypatch):
    """Duas conexões de verdade trocando o mesmo código ao mesmo tempo: o `UPDATE` condicional
    deixa uma só pegar a linha. A vencedora segura a linha (a auditoria demora); a outra espera,
    o Postgres confere as condições de novo na linha já gravada e ela recebe 410."""
    codigo = "codigo-da-corrida-plt-07"
    dados: dict[str, Any] = {}
    resultados: list[str] = []
    auditados: list[str] = []

    def auditar_devagar(acesso: AcessoSuporte, acao: str, depois: dict[str, Any]) -> None:
        auditados.append(acao)
        time.sleep(0.5)

    monkeypatch.setattr(services, "_auditar_o_link", auditar_devagar)

    def preparar() -> None:
        with schema_context("public"):
            empresa = Empresa.objects.get(schema_name="empresa_a")
            diego = Usuario.objects.create_user(
                "diego.corrida@girolocadoras.com.br",
                "senha-forte-123",
                nome="Diego Santos",
                funcao_plataforma="suporte",
            )
            agora = relogio_do_giro.agora()
            acesso = AcessoSuporte.objects.create(
                usuario=diego,
                empresa=empresa,
                motivo="Chamado #1042",
                permissao="ver",
                inicio=agora,
                fim=agora + timedelta(minutes=30),
                codigo_entrada_hash=hashlib.sha256(codigo.encode()).hexdigest(),
            )
            dados.update(empresa=empresa.pk, acesso=acesso.pk, diego=diego.pk)

    def trocar() -> None:
        try:
            resultados.append(services.trocar_codigo_do_suporte(codigo, dados["empresa"]))
        except Expirado as erro:
            resultados.append(erro.codigo)

    def conferir_e_apagar() -> None:
        with schema_context("public"):
            dados["jti"] = AcessoSuporte.objects.get(pk=dados["acesso"]).token_jti
            AcessoSuporte.objects.filter(pk=dados["acesso"]).delete()
            # Sem cascata: no `public` não há as tabelas da empresa que o `delete()` visitaria.
            diego = Usuario.objects.filter(pk=dados["diego"])
            diego._raw_delete(diego.db)

    thread, erros = _em_outra_conexao(preparar)
    thread.join(timeout=20)
    assert not erros, erros
    try:
        corridas = [_em_outra_conexao(trocar) for _ in range(2)]
        for corrida, _ in corridas:
            corrida.join(timeout=20)
        assert not [e for _, lista in corridas for e in lista]
    finally:
        thread, erros = _em_outra_conexao(conferir_e_apagar)
        thread.join(timeout=20)
        assert not erros, erros
    tokens = [r for r in resultados if r != "link_usado"]
    assert len(tokens) == 1 and resultados.count("link_usado") == 1, resultados
    assert sorted(auditados) == ["suporte.link_reusado", "suporte.link_usado"]
    vencedor = TokenSuporte(tokens[0])  # type: ignore[arg-type]
    assert dados["jti"] and vencedor["jti"] == dados["jti"]  # um `jti` só gravado


def test_plt_07_link_de_outra_empresa_nao_queima(empresa_a, empresa_b):
    acesso, codigo = _abrir(empresa_a)
    no_host_b = _trocar(empresa_b, codigo, host=HOST_B)
    assert _recusa(no_host_b) == (401, *TERMINOU)
    nao_queimou = _acesso(acesso.pk)
    assert (nao_queimou.entrada_usada_em, nao_queimou.token_jti) == (None, None)
    assert _eventos_do_link("public") == []
    assert _eventos_do_link("empresa_b") == []

    no_host_a = _trocar(empresa_a, codigo)
    assert no_host_a.status_code == 200, no_host_a.json()
    assert _eu(empresa_a, no_host_a.json()["access"]).status_code == 200


def _revogar(acesso: AcessoSuporte, empresa: Empresa, relogio: Any) -> None:
    services.revogar_acesso_suporte(_acesso(acesso.pk), "Já resolvido")


def _bloquear(acesso: AcessoSuporte, empresa: Empresa, relogio: Any) -> None:
    with schema_context("public"):
        services.definir_bloqueio_do_suporte(Empresa.objects.get(pk=empresa.pk), bloquear=True)


def _vencer(acesso: AcessoSuporte, empresa: Empresa, relogio: Any) -> None:
    relogio.em("2026-10-07 10:31")  # aberto às 10:00 por 30 min


def _sair(acesso: AcessoSuporte, empresa: Empresa, relogio: Any) -> None:
    services.sair_do_suporte(acesso.pk)


@pytest.mark.parametrize(
    "terminar",
    [_revogar, _bloquear, _vencer, _sair],
    ids=["revogado", "bloqueado", "vencido", "saiu"],
)
def test_plt_07_link_revogado_antes_de_usar(empresa_a, relogio, terminar):
    acesso, codigo = _abrir(empresa_a)
    terminar(acesso, empresa_a, relogio)
    connection.set_tenant(empresa_a)
    assert _recusa(_trocar(empresa_a, codigo)) == (401, *TERMINOU)
    assert _acesso(acesso.pk).entrada_usada_em is None
    assert _eventos_do_link("public") == [] and _eventos_do_link("empresa_a") == []


@pytest.mark.parametrize("codigo", [None, "", "codigo-que-nao-existe", 123])
def test_plt_07_link_codigo_invalido(empresa_a, codigo):
    _abrir(empresa_a)
    assert _recusa(_trocar(empresa_a, codigo)) == (401, *TERMINOU)
    assert _eventos_do_link("public") == []


def test_plt_07_token_sem_jti_recusado(empresa_a):
    acesso, codigo = _abrir(empresa_a)
    assert _trocar(empresa_a, codigo).status_code == 200
    gravado = _acesso(acesso.pk)

    def token(jti: str | None) -> str:
        emitido = emitir_token_suporte(
            acesso_suporte_id=acesso.pk,
            permissao="ver",
            fim=gravado.fim,
            schema=empresa_a.schema_name,
            empresa_id=empresa_a.pk,
            jti=jti or "x",
        )
        if jti is None:
            del emitido["jti"]
        return str(emitido)

    assert _eu(empresa_a, token(gravado.token_jti)).status_code == 200
    for outro in (None, "outro-jti"):
        assert _recusa(_eu(empresa_a, token(outro))) == (401, *TERMINOU)

    # Acesso de antes do deploy (sem `token_jti`): o token dele, com qualquer `jti`, morre.
    with schema_context("public"):
        AcessoSuporte.objects.filter(pk=acesso.pk).update(token_jti=None)
    connection.set_tenant(empresa_a)
    assert _recusa(_eu(empresa_a, token(gravado.token_jti))) == (401, *TERMINOU)


def test_plt_07_link_usado_e_reusado_na_auditoria(empresa_a):
    acesso, codigo = _abrir(empresa_a)
    entrou = _trocar(empresa_a, codigo, ip="10.0.0.5")
    token = entrou.json()["access"]
    assert _trocar(empresa_a, codigo, ip="10.0.0.9").status_code == 410
    entrada = _acesso(acesso.pk).entrada_usada_em
    segredos = (
        codigo,
        hashlib.sha256(codigo.encode()).hexdigest(),
        token,
        _acesso(acesso.pk).token_jti,
    )

    for schema in ("public", "empresa_a"):
        usado, reusado = _eventos_do_link(schema)
        assert (usado.acao, reusado.acao) == ("suporte.link_usado", "suporte.link_reusado")
        for evento in (usado, reusado):
            assert (evento.categoria, evento.regra, evento.ator_tipo) == (
                "suporte",
                "PLT-07",
                "suporte",
            )
            assert evento.acesso_suporte_id == acesso.pk
            assert evento.objeto_id == acesso.pk
            campos = str(
                {f.attname: getattr(evento, f.attname) for f in evento._meta.concrete_fields}
            )
            assert not [s for s in segredos if s and s in campos], schema
        assert usado.ip != reusado.ip  # o IP de quem tentou de novo
        assert usado.depois["entrada_usada_em"] and entrada is not None
        assert "entrada_usada_em" not in reusado.depois
        with schema_context(schema):
            assert texto(usado, {}).resumo == "Entrou pelo link do suporte"
            assert texto(reusado, {}).resumo == "Tentou abrir de novo um link de suporte já usado"


def test_aud_02_tom_dos_acessos_de_suporte_na_plataforma(empresa_a):
    """T-525, leva 1 (`auditoria.md`, T-201): todo evento ligado a um acesso de suporte sai em
    `alerta` também no `public`, inclusive o `suporte.entrar`, gravado com o atendente como
    usuário (antes saía sem tom, porque só o ator `suporte` contava)."""
    _acesso_aberto, codigo = _abrir(empresa_a)
    assert _trocar(empresa_a, codigo).status_code == 200
    assert _trocar(empresa_a, codigo).status_code == 410
    with schema_context("public"):
        eventos = EventoAuditoria.objects.filter(acao__startswith="suporte.")
        tons = {evento.acao: tom(evento) for evento in eventos}
    assert tons == {
        "suporte.entrar": "alerta",
        "suporte.link_usado": "alerta",
        "suporte.link_reusado": "alerta",
    }


def test_plt_07_hash_do_codigo_omitido_na_auditoria():
    """Opcional da segurança (#791): o hash do código, como o `jti`, vem "alterado" no detalhe."""
    assert set(AcessoSuporte.CAMPOS_AUDITORIA["omitir"]) == {"codigo_entrada_hash", "token_jti"}
