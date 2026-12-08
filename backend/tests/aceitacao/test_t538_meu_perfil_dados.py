"""T-538 · Meu perfil, Backend 1: dados e segurança da conta (`docs/api/perfil.md`; regras USR-10
a USR-17; critérios CA-538-01 a 07, 11, 12, 13, 15 a 17, 22, 24, 25; A-1, A-3 e A-4 da Segurança
no #859). A troca de e-mail (USR-12) fica no Backend 2."""

import importlib
import io
from datetime import timedelta
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from django.apps import apps as django_apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django_tenants.utils import tenant_context
from PIL import Image

from apps.auditoria import textos as textos_da_auditoria
from apps.auditoria.models import EventoAuditoria
from apps.contas import dois_fatores, selectors, services
from apps.contas.models import (
    Autenticador,
    CodigoRecuperacao,
    Convite,
    RedefinicaoSenha,
    Sessao,
    Usuario,
)
from apps.empresas.models import ConfiguracaoEmpresa
from apps.filiais import services as filiais_services
from comum import arquivos
from comum import relogio as relogio_do_giro
from comum.auditoria import Categoria, frases_curtas
from comum.autenticacao import AMR_SENHA_E_CODIGO, emitir_pre_2fa, emitir_tokens

from .conftest import autenticador_confirmado, codigo_atual, liberar_codigo
from .conftest import cliente as cliente_http
from .test_t012_filiais import CENTRO
from .test_t195_cancelar_pausar import HOST, _em, moto  # noqa: F401 - fixture

SENHA = "senha-forte-123"
EU = "/api/auth/eu/"
TEMA = "/api/auth/eu/tema/"
FOTO = "/api/auth/eu/foto/"
ATIVIDADE = "/api/auth/eu/atividade/"
SESSOES = "/api/auth/sessoes/"
CONFIGURAR = "/api/auth/2fa/configurar/"
ATIVAR = "/api/auth/2fa/ativar/"
DESATIVAR = "/api/auth/2fa/desativar/"
CODIGOS = "/api/auth/2fa/codigos-recuperacao/"
MENSAGEM_DA_FOTO = "Envie uma foto JPG, PNG ou WebP de até 5 MB."
CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Safari/537.36"
)


class Equipe:
    """A Moto Rápida da T-185 (Mariana, Rodrigo e Lúcia) mais a Bruna e o João, a Filial Centro
    e a Caucaia de exemplo (`T-246.md`)."""

    def __init__(self, moto: Any) -> None:  # noqa: F811
        self.moto = moto
        self.empresa = moto.empresa
        with tenant_context(self.empresa):
            self.pessoas: dict[str, Usuario] = dict(moto.pessoas)
            for nome, email, perfil in (
                ("Bruna", "bruna@motorapida.com.br", "vendedor"),
                ("João", "joao@motorapida.com.br", "vistoriador"),
            ):
                self.pessoas[nome] = Usuario.objects.create_user(
                    email, SENHA, nome=nome, perfil=perfil
                )
            Usuario.objects.filter(pk=self.pessoas["Mariana"].pk).update(nome="Mariana Costa")
            mariana = self.recarregar("Mariana")
            self.centro = filiais_services.criar_filial(CENTRO, mariana)
            for nome in ("Rodrigo", "Bruna", "João", "Lúcia"):
                filiais_services.definir_filiais_do_usuario(self.pessoas[nome].pk, [self.centro.pk])
        connection.set_schema_to_public()

    def recarregar(self, nome: str) -> Usuario:
        usuario = Usuario.objects.get(pk=self.pessoas[nome].pk)
        self.pessoas[nome] = usuario
        return usuario

    def ler(self, nome: str) -> Usuario:
        with tenant_context(self.empresa):
            usuario = self.recarregar(nome)
        connection.set_schema_to_public()
        return usuario

    def tokens(self, nome: str, *, recente: bool = True) -> tuple[str, int]:
        """Access de quem passou pelas 2 etapas. Sem `recente`, a rotação da mesma sessão, que
        não leva `auth_time` (ADR 0032)."""
        with tenant_context(self.empresa):
            refresh = emitir_tokens(self.pessoas[nome], AMR_SENHA_E_CODIGO)
            sid = int(refresh["sid"])
            if not recente:
                refresh = emitir_tokens(self.pessoas[nome], AMR_SENHA_E_CODIGO, sid=sid)
        connection.set_schema_to_public()
        return str(refresh.access_token), sid

    def api(self, nome: str = "Mariana", *, recente: bool = True) -> Any:
        return cliente_http(HOST, self.tokens(nome, recente=recente)[0])

    def eventos(self, *acoes: str) -> list[EventoAuditoria]:
        with tenant_context(self.empresa):
            eventos = list(EventoAuditoria.objects.filter(acao__in=acoes).order_by("pk"))
        connection.set_schema_to_public()
        return eventos


@pytest.fixture
def equipe(moto, relogio) -> Equipe:  # noqa: F811
    _em(relogio, "2026-10-07", "09:12")
    return Equipe(moto)


def _pedir(api: Any, metodo: str, rota: str, dados: Any = None, **extras: Any) -> Any:
    formato = extras.pop("format", "json")
    resposta = getattr(api, metodo)(rota, dados, format=formato, **extras)
    connection.set_schema_to_public()
    return resposta


def _eu(equipe: Equipe, nome: str) -> dict[str, Any]:
    resposta = _pedir(equipe.api(nome), "get", EU)
    assert resposta.status_code == 200, resposta.json()
    return dict(resposta.json())


# --- Pé do menu, rótulos e dados pessoais (USR-10, USR-11) ---


def test_usr_10_iniciais():
    assert selectors.iniciais("Mariana Costa") == "MC"
    assert selectors.iniciais("Lúcia Fernanda de Freitas") == "LF"
    assert selectors.iniciais("lúcia") == "L"
    assert selectors.iniciais("  ") == ""


def test_usr_10_cartao_linha_por_perfil_e_filiais(equipe):
    for nome, forma in (("Mariana", "feminino"), ("Bruna", "feminino"), ("Lúcia", "feminino")):
        _pedir(equipe.api(nome), "patch", EU, {"forma_de_tratamento": forma})
    _pedir(equipe.api("Rodrigo"), "patch", EU, {"forma_de_tratamento": "masculino"})
    mariana = _eu(equipe, "Mariana")
    assert mariana["cartao"] == {
        "nome": "Mariana Costa",
        "iniciais": "MC",
        "foto_url": None,
        "linha": "Administradora",
    }
    assert _eu(equipe, "Rodrigo")["cartao"]["linha"] == "Gerente · Filial Centro"
    assert _eu(equipe, "Lúcia")["cartao"]["linha"] == "Financeiro · todas as filiais"
    assert _eu(equipe, "João")["cartao"]["linha"] == "Vistoriador · Filial Centro"
    with tenant_context(equipe.empresa):
        caucaia = filiais_services.criar_filial(
            {**CENTRO, "nome": "Filial Caucaia", "cnpj": "12.345.678/0002-76"},
            equipe.recarregar("Mariana"),
        )
        filiais_services.definir_filiais_do_usuario(
            equipe.pessoas["Bruna"].pk, [equipe.centro.pk, caucaia.pk]
        )
    connection.set_schema_to_public()
    assert _eu(equipe, "Bruna")["cartao"]["linha"] == "Vendedora · 2 filiais"


def test_usr_10_rotulo_perfil_na_forma_escolhida_e_neutro_sem_escolha(equipe):
    assert _eu(equipe, "Mariana")["rotulo_perfil"] == "Administrador"  # sem escolha
    _pedir(equipe.api(), "patch", EU, {"forma_de_tratamento": "feminino"})
    eu = _eu(equipe, "Mariana")
    assert eu["rotulo_perfil"] == "Administradora"
    assert eu["perfil"] == "administrador"  # o cadastro não muda
    _pedir(equipe.api(), "patch", EU, {"forma_de_tratamento": "masculino"})
    assert _eu(equipe, "Mariana")["rotulo_perfil"] == "Administrador"
    _pedir(equipe.api("João"), "patch", EU, {"forma_de_tratamento": "feminino"})
    assert _eu(equipe, "João")["rotulo_perfil"] == "Vistoriadora"
    # Em Usuários, o perfil continua o do cadastro.
    lista = _pedir(equipe.api(), "get", "/api/usuarios/").json()["resultados"]
    joao = next(item for item in lista if item["nome"] == "João")
    assert joao["perfil"] == "vistoriador"
    assert "forma_de_tratamento" not in joao


def test_usr_11_rotulo_filiais(equipe):
    assert _eu(equipe, "Mariana")["rotulo_filiais"] == "Todas (1)"
    assert _eu(equipe, "Lúcia")["rotulo_filiais"] == "Todas (1)"
    assert _eu(equipe, "Rodrigo")["rotulo_filiais"] == "Filial Centro"


def test_usr_11_como_chamar_sem_apelido_e_a_primeira_palavra(equipe):
    assert _eu(equipe, "Mariana")["como_chamar"] == "Mariana"
    resposta = _pedir(equipe.api(), "patch", EU, {"apelido": "Mari"})
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json()["como_chamar"] == "Mari"
    _pedir(equipe.api(), "patch", EU, {"apelido": ""})
    assert _eu(equipe, "Mariana")["como_chamar"] == "Mariana"


def test_usr_11_patch_eu_apelido_nome_120_e_evento_sem_valor(equipe):
    api = equipe.api()
    resposta = _pedir(api, "patch", EU, {"apelido": "Mari", "celular": "(85) 98888-0000"})
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json()["celular"] == "85988880000"
    [evento] = equipe.eventos("usuario.editar_meus_dados")
    assert evento.depois == {"apelido": {"alterado": True}, "celular": {"alterado": True}}
    assert "Mari" not in str(evento.antes) + str(evento.depois)
    assert evento.categoria == Categoria.SEGURANCA
    texto = textos_da_auditoria.texto(evento, {})
    assert texto.resumo == "Editou os próprios dados"
    assert texto.detalhe == "primeiro nome ou apelido, celular"
    # Nada mudado: 200 sem evento.
    assert _pedir(api, "patch", EU, {"apelido": "Mari"}).status_code == 200
    assert len(equipe.eventos("usuario.editar_meus_dados")) == 1
    # Validação (CA-538-07): nada é gravado.
    for corpo, campo, mensagem in (
        ({"nome": "  "}, "nome", "Informe o nome."),
        ({"nome": "a" * 121}, "nome", "Use até 120 caracteres."),
        ({"celular": "859881234"}, "celular", "Informe o celular com DDD."),
        ({"apelido": "a" * 31}, "apelido", "Use até 30 caracteres."),
    ):
        resposta = _pedir(api, "patch", EU, corpo)
        assert resposta.status_code == 400, corpo
        assert resposta.json()["campos"][campo] == [mensagem]
    assert _pedir(api, "patch", EU, {"nome": "a" * 120}).status_code == 200
    assert equipe.ler("Mariana").apelido == "Mari"


def test_usr_11_patch_eu_recusa_email_perfil_e_filiais(equipe):
    for corpo in (
        {"email": "outra@motorapida.com.br"},
        {"perfil": "administrador"},
        {"filiais": [equipe.centro.pk]},
    ):
        resposta = _pedir(equipe.api("Rodrigo"), "patch", EU, corpo)
        assert resposta.status_code == 400, corpo
        assert resposta.json()["codigo"] == "validacao"
    rodrigo = equipe.ler("Rodrigo")
    assert rodrigo.perfil == "gerente"
    assert rodrigo.email == "rodrigo@motorapida.com.br"


def test_usr_11_patch_eu_forma_de_tratamento(equipe):
    resposta = _pedir(equipe.api(), "patch", EU, {"forma_de_tratamento": "feminino"})
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json()["forma_de_tratamento"] == "feminino"
    [evento] = equipe.eventos("usuario.editar_meus_dados")
    assert evento.depois == {"forma_de_tratamento": {"alterado": True}}
    assert textos_da_auditoria.texto(evento, {}).detalhe == "forma de tratamento"
    resposta = _pedir(equipe.api(), "patch", EU, {"forma_de_tratamento": ""})
    assert resposta.json()["forma_de_tratamento"] == ""
    assert _pedir(equipe.api(), "patch", EU, {"forma_de_tratamento": "outra"}).status_code == 400


def test_usr_11_admin_nao_muda_forma_de_tratamento_de_outro(equipe):
    rota = f"/api/usuarios/{equipe.pessoas['Rodrigo'].pk}/"
    resposta = _pedir(equipe.api(), "patch", rota, {"forma_de_tratamento": "feminino"})
    assert resposta.status_code == 400
    assert "forma_de_tratamento" in resposta.json()["campos"]
    assert equipe.ler("Rodrigo").forma_de_tratamento == ""


# --- Senha e 2 etapas (USR-13, USR-02) ---


def test_usr_13_senha_trocada_em_na_troca_redefinicao_e_convite(equipe, relogio):
    agora = relogio_do_giro.agora()
    resposta = _pedir(
        equipe.api("Rodrigo"),
        "post",
        "/api/auth/senha/trocar/",
        {"senha_atual": SENHA, "senha_nova": "outra-senha-forte-456"},
    )
    assert resposta.status_code == 204, resposta.json()
    assert equipe.ler("Rodrigo").senha_trocada_em == agora
    assert _eu(equipe, "Rodrigo")["senha_trocada_em"] is not None

    _em(relogio, "2026-10-08", "10:00")
    with tenant_context(equipe.empresa):
        lucia = equipe.recarregar("Lúcia")
        pedido = RedefinicaoSenha.objects.create(
            usuario=lucia,
            token_hash="x" * 64,
            pedido_em=relogio_do_giro.agora(),
            expira_em=relogio_do_giro.agora() + timedelta(hours=1),
        )
        token = services.renovar_token_de_senha(pedido)
        services.redefinir_senha(token, "senha-nova-da-lucia-789")
        assert equipe.recarregar("Lúcia").senha_trocada_em == relogio_do_giro.agora()

        _em(relogio, "2026-10-09", "11:00")
        nova = Usuario.objects.create(
            email="nova@motorapida.com.br",
            nome="Nova Pessoa",
            perfil="vendedor",
            status="convite_pendente",
        )
        _, token = services.criar_convite(nova)
        services.aceitar_convite(token, "senha-da-nova-321")
        nova.refresh_from_db()
        assert nova.senha_trocada_em == relogio_do_giro.agora()
    connection.set_schema_to_public()


def test_usr_13_migracao_preenche_pelo_convite_aceito(equipe, relogio):
    migracao = importlib.import_module("apps.contas.migrations.0009_meu_perfil")
    with tenant_context(equipe.empresa):
        bruna = equipe.recarregar("Bruna")
        convite, _ = services.criar_convite(bruna)
        aceito = relogio_do_giro.agora() - timedelta(days=1)
        Convite.objects.filter(pk=convite.pk).update(aceito_em=aceito)
        Usuario.objects.filter(pk=bruna.pk).update(senha_trocada_em=None)
        joao = equipe.recarregar("João")
        Usuario.objects.filter(pk=joao.pk).update(senha_trocada_em=None)
        migracao.preencher_senha_trocada_em(django_apps, None)
        migracao.preencher_senha_trocada_em(django_apps, None)  # idempotente
        assert equipe.recarregar("Bruna").senha_trocada_em == aceito
        assert equipe.recarregar("João").senha_trocada_em is None  # sem convite: sem data
    connection.set_schema_to_public()


def test_usr_13_obrigatorio_por(equipe):
    assert _eu(equipe, "Mariana")["dois_fatores"]["obrigatorio_por"] == "perfil"
    assert _eu(equipe, "Lúcia")["dois_fatores"]["obrigatorio_por"] == "perfil"
    assert _eu(equipe, "Rodrigo")["dois_fatores"]["obrigatorio_por"] is None
    with tenant_context(equipe.empresa):
        from apps.empresas.services import criar_configuracao_padrao

        criar_configuracao_padrao()
        ConfiguracaoEmpresa.objects.update(exige_2fa_todos=True)
        autenticador_confirmado(equipe.pessoas["Rodrigo"])
    connection.set_schema_to_public()
    eu = _eu(equipe, "Rodrigo")
    assert eu["dois_fatores"]["obrigatorio_por"] == "empresa"
    assert eu["dois_fatores"]["obrigatorio"] is True
    assert _eu(equipe, "Mariana")["dois_fatores"]["obrigatorio_por"] == "perfil"


def test_usr_13_desligar_e_codigos_pedem_2fa_recente(equipe):
    with tenant_context(equipe.empresa):
        autenticador_confirmado(equipe.pessoas["Rodrigo"])
        dois_fatores.gerar_codigos_recuperacao(equipe.pessoas["Rodrigo"])
    connection.set_schema_to_public()
    antiga = equipe.api("Rodrigo", recente=False)
    resposta = _pedir(antiga, "post", CODIGOS, {"senha": SENHA})
    assert resposta.status_code == 403
    assert resposta.json()["codigo"] == "2fa_recente"
    assert resposta.json()["mensagem"] == (
        "Confirme o código do autenticador para gerar códigos novos."
    )
    # A senha vem antes: o 403 não diz se a senha estava certa.
    resposta = _pedir(antiga, "post", DESATIVAR, {"senha": "errada-123456"})
    assert resposta.status_code == 400
    resposta = _pedir(antiga, "post", DESATIVAR, {"senha": SENHA})
    assert resposta.status_code == 403
    assert resposta.json()["mensagem"] == (
        "Confirme o código do autenticador para desligar a verificação em 2 etapas."
    )
    assert _eu(equipe, "Rodrigo")["dois_fatores"]["ativo"] is True

    recente = equipe.api("Rodrigo")
    resposta = _pedir(recente, "post", CODIGOS, {"senha": SENHA})
    assert resposta.status_code == 200, resposta.json()
    assert len(resposta.json()["codigos_recuperacao"]) == 8
    assert _pedir(recente, "post", DESATIVAR, {"senha": SENHA}).status_code == 204
    assert equipe.eventos("usuario.desativar_2fa")


# --- Trocar o aparelho das 2 etapas (USR-13, USR-02; A-1 da Segurança no #859) ---


@pytest.fixture
def mariana_com_2fa(equipe) -> tuple[Equipe, Autenticador, list[str]]:
    with tenant_context(equipe.empresa):
        antigo = autenticador_confirmado(equipe.pessoas["Mariana"])
        codigos = dois_fatores.gerar_codigos_recuperacao(equipe.pessoas["Mariana"])
    connection.set_schema_to_public()
    return equipe, antigo, codigos


def _codigo_do_novo(equipe: Equipe) -> str:
    with tenant_context(equipe.empresa):
        novo = Autenticador.objects.get(user=equipe.pessoas["Mariana"], confirmed=False)
        liberar_codigo(novo)
        codigo = codigo_atual(novo)
    connection.set_schema_to_public()
    return codigo


def test_usr_02_trocar_autenticador_recusa_token_pre_2fa(mariana_com_2fa):
    equipe, _antigo, _ = mariana_com_2fa
    with tenant_context(equipe.empresa):
        pre = str(emitir_pre_2fa(equipe.pessoas["Mariana"]))
    connection.set_schema_to_public()
    for rota, corpo in ((CONFIGURAR, None), (ATIVAR, {"codigo": "123456"})):
        resposta = _pedir(cliente_http(HOST, pre), "post", rota, corpo)
        assert resposta.status_code == 409, rota
        assert resposta.json()["codigo"] == "2fa_ja_configurado"
    resposta = _pedir(equipe.api(recente=False), "post", CONFIGURAR)
    assert resposta.status_code == 403
    assert resposta.json()["codigo"] == "2fa_recente"
    assert resposta.json()["mensagem"] == (
        "Confirme o código do autenticador para trocar o aparelho."
    )
    with tenant_context(equipe.empresa):
        assert not Autenticador.objects.filter(confirmed=False).exists()
    connection.set_schema_to_public()


def test_usr_02_trocar_autenticador_antigo_vale_ate_confirmar_o_novo(mariana_com_2fa):
    equipe, antigo, _ = mariana_com_2fa
    resposta = _pedir(equipe.api(), "post", CONFIGURAR)
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json()["otpauth_uri"].startswith("otpauth://totp/")
    with tenant_context(equipe.empresa):
        liberar_codigo(antigo)
        mariana = equipe.recarregar("Mariana")
        assert dois_fatores.conferir_codigo(mariana, codigo=codigo_atual(antigo)) is not None
        assert dois_fatores.tem_2fa(mariana)
    connection.set_schema_to_public()
    # Código errado do novo: nada muda.
    errado = f"{(int(_codigo_do_novo(equipe)) + 1) % 1_000_000:06d}"
    assert _pedir(equipe.api(), "post", ATIVAR, {"codigo": errado}).status_code == 401
    with tenant_context(equipe.empresa):
        assert Autenticador.objects.filter(pk=antigo.pk, confirmed=True).exists()
    connection.set_schema_to_public()


def test_usr_02_trocar_autenticador_invalida_codigos_antigos(mariana_com_2fa):
    equipe, antigo, codigos_antigos = mariana_com_2fa
    api = equipe.api()
    assert _pedir(api, "post", CONFIGURAR).status_code == 200
    resposta = _pedir(api, "post", ATIVAR, {"codigo": _codigo_do_novo(equipe)})
    assert resposta.status_code == 200, resposta.json()
    novos = resposta.json()["codigos_recuperacao"]
    assert len(novos) == 8
    assert resposta.json()["access"]
    with tenant_context(equipe.empresa):
        mariana = equipe.recarregar("Mariana")
        assert not Autenticador.objects.filter(pk=antigo.pk).exists()
        assert Autenticador.objects.filter(user=mariana, confirmed=True).count() == 1
        assert not dois_fatores._usar_codigo_de_recuperacao(mariana, codigos_antigos[0])
        assert dois_fatores._usar_codigo_de_recuperacao(mariana, novos[0])
        assert CodigoRecuperacao.objects.filter(usuario=mariana).count() == 8
    connection.set_schema_to_public()
    [evento] = equipe.eventos("usuario.trocar_autenticador")
    assert evento.categoria == Categoria.SEGURANCA
    assert textos_da_auditoria.texto(evento, {}).resumo == "Trocou o aparelho das 2 etapas"
    assert not equipe.eventos("usuario.ativar_2fa")


def test_usr_02_trocar_autenticador_confere_2fa_recente_no_ativar_e_encerra_as_outras_sessoes(
    mariana_com_2fa, relogio
):
    equipe, _antigo, _ = mariana_com_2fa
    _outro, outra_sessao = equipe.tokens("Mariana")  # o celular
    access, sid = equipe.tokens("Mariana")
    api = cliente_http(HOST, access)
    assert _pedir(api, "post", CONFIGURAR).status_code == 200
    # A janela venceu entre os dois passos (a rotação não leva `auth_time`).
    antiga = equipe.api(recente=False)
    resposta = _pedir(antiga, "post", ATIVAR, {"codigo": _codigo_do_novo(equipe)})
    assert resposta.status_code == 403
    assert resposta.json()["codigo"] == "2fa_recente"
    resposta = _pedir(api, "post", ATIVAR, {"codigo": _codigo_do_novo(equipe)})
    assert resposta.status_code == 200, resposta.json()
    with tenant_context(equipe.empresa):
        celular = Sessao.objects.get(pk=outra_sessao)
        assert celular.revogada_em is not None
        assert celular.motivo_revogacao == "autenticador_trocado"
        assert Sessao.objects.get(pk=sid).revogada_em is None
    connection.set_schema_to_public()


# --- Aparelhos conectados (USR-14) ---


def test_usr_14_sessao_atual_primeiro_com_sistema(equipe, relogio):
    access, sid = equipe.tokens("Mariana")
    agora = relogio_do_giro.agora()
    with tenant_context(equipe.empresa):
        Sessao.objects.filter(pk=sid).update(
            aparelho="Chrome no Windows", ultimo_uso=agora - timedelta(hours=1)
        )
        iphone = Sessao.objects.create(
            usuario=equipe.pessoas["Mariana"],
            tipo="celular",
            aparelho="Safari no iPhone",
            ultimo_uso=agora,
            expira_em=agora + timedelta(days=30),
        )
    connection.set_schema_to_public()
    resposta = _pedir(cliente_http(HOST, access), "get", SESSOES)
    assert resposta.status_code == 200, resposta.json()
    lista = resposta.json()["resultados"]
    assert [(s["id"], s["atual"], s["sistema"]) for s in lista] == [
        (sid, True, "windows"),
        (iphone.pk, False, "ios"),
    ]
    from apps.contas.sessoes import sistema_do_aparelho

    assert sistema_do_aparelho("Chrome no Android") == "android"
    assert sistema_do_aparelho("Firefox no Linux") == "linux"
    assert sistema_do_aparelho("Safari no Mac") == "macos"
    assert sistema_do_aparelho("") == "outro"


# --- Foto (USR-15; A-4 da Segurança) ---


def _imagem(formato: str, tamanho: tuple[int, int] = (1200, 800), **salvar: Any) -> bytes:
    saida = io.BytesIO()
    Image.new("RGB", tamanho, (200, 30, 30)).save(saida, format=formato, **salvar)
    return saida.getvalue()


def _jpg_com_dados() -> bytes:
    exif = Image.Exif()
    exif[0x010F] = "Canon"  # fabricante
    exif[0x0132] = "2026:10:06 18:00:00"  # data
    exif[0x8825] = {1: "S", 2: (3.0, 43.0, 0.0)}  # GPS
    return _imagem("JPEG", exif=exif.tobytes())


def _enviar(api: Any, conteudo: bytes, nome: str = "foto.jpg") -> Any:
    arquivo = SimpleUploadedFile(nome, conteudo, content_type="image/jpeg")
    return _pedir(api, "put", FOTO, {"arquivo": arquivo}, format="multipart")


def _caminho(equipe: Equipe) -> str:
    return equipe.ler("Mariana").foto.name


def test_usr_15_foto_recorta_256_sem_exif(equipe, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        resposta = _enviar(equipe.api(), _jpg_com_dados())
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json()["foto_url"]
    assert resposta.json()["cartao"]["foto_url"]
    caminho = _caminho(equipe)
    assert caminho.startswith(f"{equipe.empresa.schema_name}/contas/usuario/")
    assert caminho.endswith(".jpg")
    conteudo, tipo = arquivos.ler_falso(caminho)  # type: ignore[misc]
    assert tipo == "image/jpeg"
    with Image.open(io.BytesIO(conteudo)) as gravada:
        assert gravada.format == "JPEG"
        assert gravada.size == (256, 256)
        assert not gravada.getexif()
        assert "icc_profile" not in gravada.info
    [evento] = equipe.eventos("usuario.trocar_foto")
    assert caminho not in str(evento.antes) + str(evento.depois)
    assert evento.categoria == Categoria.SEGURANCA


def test_usr_15_aceita_png_e_webp(equipe):
    assert _enviar(equipe.api(), _imagem("PNG", (300, 600)), "foto.png").status_code == 200
    resposta = _enviar(equipe.api(), _imagem("WEBP", (800, 800)), "foto.webp")
    assert resposta.status_code == 200, resposta.json()


def test_usr_15_recusa_gif_e_acima_de_5mb(equipe):
    grande = b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024)
    pdf_disfarcado = b"%PDF-1.4\n" + b"0" * 100
    for conteudo, nome in (
        (_imagem("GIF"), "foto.gif"),
        (grande, "foto.jpg"),
        (pdf_disfarcado, "foto.jpg"),
        (b"\xff\xd8\xff quebrado", "foto.jpg"),
    ):
        resposta = _enviar(equipe.api(), conteudo, nome)
        assert resposta.status_code == 400, nome
        assert resposta.json()["campos"]["arquivo"] == [MENSAGEM_DA_FOTO]
    assert not equipe.ler("Mariana").foto
    assert not equipe.eventos("usuario.trocar_foto")


def test_usr_15_foto_recusa_acima_de_50_mp(equipe):
    saida = io.BytesIO()
    Image.new("1", (8000, 7000)).save(saida, format="PNG")  # 56 MP, poucos KB
    resposta = _enviar(equipe.api(), saida.getvalue(), "foto.png")
    assert resposta.status_code == 400
    assert resposta.json()["campos"]["arquivo"] == [MENSAGEM_DA_FOTO]


def test_usr_15_jpg_grande_reduzido_ao_decodificar_e_png_ate_16_mp(equipe):
    """M1 da Segurança no #866: o JPG chega a 50 MP porque é decodificado reduzido; PNG e WebP,
    sem essa redução, só até 16 MP."""
    saida = io.BytesIO()
    Image.new("L", (8000, 5000), 128).save(saida, format="JPEG", quality=50)  # 40 MP
    resposta = _enviar(equipe.api(), saida.getvalue())
    assert resposta.status_code == 200, resposta.json()
    saida = io.BytesIO()
    Image.new("1", (5000, 4000)).save(saida, format="PNG")  # 20 MP
    resposta = _enviar(equipe.api(), saida.getvalue(), "foto.png")
    assert resposta.status_code == 400
    assert resposta.json()["campos"]["arquivo"] == [MENSAGEM_DA_FOTO]


def test_usr_15_erro_ao_ler_o_exif_e_foto_recusada(equipe, monkeypatch):
    """B1 do #866: exceção fora da lista no `exif_transpose` vira 400, não 500."""

    def quebrar(_imagem: Any) -> Any:
        raise KeyError("tag")

    monkeypatch.setattr("PIL.ImageOps.exif_transpose", quebrar)
    resposta = _enviar(equipe.api(), _jpg_com_dados())
    assert resposta.status_code == 400
    assert resposta.json()["campos"]["arquivo"] == [MENSAGEM_DA_FOTO]


def test_usr_15_link_assinado_de_15_min(equipe):
    assert _enviar(equipe.api(), _imagem("JPEG")).status_code == 200
    primeiro = _eu(equipe, "Mariana")["foto_url"]
    segundo = _eu(equipe, "Mariana")["foto_url"]
    assert primeiro != segundo  # um link novo a cada leitura
    expira = int(parse_qs(urlparse(primeiro).query)["expira"][0])
    assert expira == int((relogio_do_giro.agora() + timedelta(minutes=15)).timestamp())
    # Em Usuários e na equipe da filial do gerente, o mesmo tipo de link.
    lista = _pedir(equipe.api(), "get", "/api/usuarios/").json()["resultados"]
    mariana = next(item for item in lista if item["eu"])
    assert mariana["foto_url"]
    assert next(item for item in lista if not item["eu"])["foto_url"] is None


def test_usr_15_trocar_apaga_a_antiga(equipe, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        assert _enviar(equipe.api(), _imagem("JPEG")).status_code == 200
    primeira = _caminho(equipe)
    with django_capture_on_commit_callbacks(execute=True):
        assert _enviar(equipe.api(), _imagem("PNG"), "foto.png").status_code == 200
    segunda = _caminho(equipe)
    assert segunda != primeira
    assert arquivos.ler_falso(primeira) is None
    assert arquivos.ler_falso(segunda) is not None
    with django_capture_on_commit_callbacks(execute=True):
        assert _pedir(equipe.api(), "delete", FOTO).status_code == 204
    assert arquivos.ler_falso(segunda) is None
    eu = _eu(equipe, "Mariana")
    assert eu["foto_url"] is None
    assert eu["cartao"]["iniciais"] == "MC"
    assert len(equipe.eventos("usuario.remover_foto")) == 1
    # Sem foto: 204 e sem evento.
    assert _pedir(equipe.api(), "delete", FOTO).status_code == 204
    assert len(equipe.eventos("usuario.remover_foto")) == 1


# --- Tema (USR-16) ---


def test_usr_16_tema_muda_sem_evento(equipe):
    assert _eu(equipe, "Mariana")["tema"] == "claro"
    resposta = _pedir(equipe.api(), "patch", TEMA, {"tema": "escuro"})
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json() == {"tema": "escuro"}
    assert _eu(equipe, "Mariana")["tema"] == "escuro"
    assert _eu(equipe, "Rodrigo")["tema"] == "claro"
    assert _pedir(equipe.api(), "patch", TEMA, {"tema": "rosa"}).status_code == 400
    with tenant_context(equipe.empresa):
        assert (
            not EventoAuditoria.objects.filter(objeto_tipo="usuario")
            .exclude(acao__startswith="usuario.aceitar")
            .filter(acao__icontains="tema")
            .exists()
        )
    connection.set_schema_to_public()


# --- Atividade recente (USR-17; A-3) ---


def _evento(equipe: Equipe, nome: str | None, acao: str, categoria: str, **campos: Any) -> None:
    with tenant_context(equipe.empresa):
        pessoa = equipe.pessoas[nome] if nome else None
        EventoAuditoria.objects.create(
            ator_tipo=campos.pop("ator_tipo", "usuario" if pessoa else "sistema"),
            ator_id=pessoa.pk if pessoa else None,
            ator_nome=pessoa.nome if pessoa else "Sistema",
            acao=acao,
            categoria=categoria,
            **campos,
        )
    connection.set_schema_to_public()


def test_usr_17_atividade_so_da_propria_pessoa_sem_sistema_e_suporte(equipe, relogio):
    vazia = _pedir(equipe.api("Bruna"), "get", ATIVIDADE)
    assert vazia.status_code == 200, vazia.json()
    assert vazia.json() == {"resultados": [], "ver_tudo": False}

    _em(relogio, "2026-10-06", "18:00")
    _evento(equipe, "Mariana", "usuario.convidar", "seguranca", depois={"nome": "João Silva"})
    _evento(equipe, "Rodrigo", "locacao.criar", "operacao", objeto_codigo="LOC-2856")
    _evento(equipe, None, "locacao.marcar_atraso", "operacao")
    _evento(equipe, "Mariana", "caixa.abrir", "financeiro", acesso_suporte_id=7)
    _em(relogio, "2026-10-07", "09:12")
    _evento(equipe, "Mariana", "usuario.entrar", "seguranca", aparelho=CHROME)
    resposta = _pedir(equipe.api(), "get", ATIVIDADE)
    assert [item["frase"] for item in resposta.json()["resultados"]] == [
        "entrou pelo Chrome",
        "convidou João Silva",
    ]
    rodrigo = _pedir(equipe.api("Rodrigo"), "get", ATIVIDADE).json()
    assert rodrigo == {
        "resultados": [
            {
                "id": rodrigo["resultados"][0]["id"],
                "ocorrido_em": rodrigo["resultados"][0]["ocorrido_em"],
                "frase": "criou a locação LOC-2856",
            }
        ],
        "ver_tudo": False,
    }
    for item in (1, 2, 3):
        _evento(equipe, "Mariana", "usuario.trocar_senha", "seguranca", motivo=str(item))
    assert len(_pedir(equipe.api(), "get", ATIVIDADE).json()["resultados"]) == 3


def test_usr_17_atividade_sem_valores_para_qualquer_acao(equipe):
    """Percorre todas as frases curtas e as da categoria: nenhuma com R$ nem dígitos de CPF,
    mesmo com o evento cheio de valores."""

    class Evento:
        objeto_id = None
        objeto_codigo = "LOC-2856"
        aparelho = CHROME
        motivo = "Fez sangria de R$ 500,00, CPF 123.218.330-45"
        depois = {
            "nome": "João Silva",
            "valor_centavos": 50000,
            "cpf": "123.218.330-45",
            "cnh_numero": "04512345678",
        }
        antes = depois

        def __init__(self, acao: str, categoria: str) -> None:
            self.acao = acao
            self.categoria = categoria

    acoes = set(frases_curtas()) | set(textos_da_auditoria.FRASES_CURTAS)
    assert {"usuario.entrar", "usuario.trocar_autenticador", "locacao.criar"} <= acoes
    casos = [Evento(acao, "financeiro") for acao in sorted(acoes)]
    casos += [Evento("movimento_caixa.sangria", c) for c in ("financeiro", "operacao")]
    casos += [Evento("acao.inexistente", c) for c in ("configuracoes", "seguranca", "x")]
    with tenant_context(equipe.empresa):
        for evento in casos:
            frase = textos_da_auditoria.frase_curta(evento, {})  # type: ignore[arg-type]
            assert frase and frase == frase[0].lower() + frase[1:], evento.acao
            assert "R$" not in frase, evento.acao
            assert "123" not in frase and "330" not in frase, evento.acao
            assert "0451" not in frase, evento.acao
    connection.set_schema_to_public()
    sangria = Evento("movimento_caixa.sangria", "financeiro")
    assert textos_da_auditoria.frase_curta(sangria, {}) == "fez uma alteração no financeiro"  # type: ignore[arg-type]
    for categoria, frase in (
        ("operacao", "fez uma alteração na operação"),
        ("configuracoes", "mudou as configurações"),
        ("seguranca", "fez uma ação de segurança"),
    ):
        evento = Evento("acao.inexistente", categoria)
        assert textos_da_auditoria.frase_curta(evento, {}) == frase  # type: ignore[arg-type]
    sem_codigo = Evento("locacao.criar", "operacao")
    sem_codigo.objeto_codigo = "ABC1D23"  # placa não é código legível
    assert textos_da_auditoria.frase_curta(sem_codigo, {}) == "criou uma locação"  # type: ignore[arg-type]


def test_usr_17_ver_tudo_so_administrador(equipe):
    assert _pedir(equipe.api(), "get", ATIVIDADE).json()["ver_tudo"] is True
    for nome in ("Rodrigo", "Lúcia", "Bruna", "João"):
        assert _pedir(equipe.api(nome), "get", ATIVIDADE).json()["ver_tudo"] is False


# --- Modo suporte (PLT-07) ---


ROTAS_DE_MEU_PERFIL = [
    ("patch", EU),
    ("patch", TEMA),
    ("put", FOTO),
    ("delete", FOTO),
    ("get", ATIVIDADE),
]


@pytest.mark.parametrize("permissao", ["ver", "ver_editar"])
def test_plt_07_suporte_recebe_403_nas_rotas_de_meu_perfil(equipe, permissao):
    api = equipe.moto.suporte(permissao)
    for metodo, rota in ROTAS_DE_MEU_PERFIL:
        resposta = _pedir(api, metodo, rota, {})
        assert resposta.status_code == 403, (metodo, rota)
        assert resposta.json()["codigo"] == "PLT-07", (metodo, rota)
    # O `eu` do suporte continua o de hoje, sem os campos de Meu perfil.
    eu = _pedir(api, "get", EU).json()
    assert "cartao" not in eu and "foto_url" not in eu
