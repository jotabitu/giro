"""T-538 · Meu perfil, Backend 2: troca do e-mail de acesso (`docs/api/perfil.md`, "Troca de
e-mail"; USR-12; CA-538-08 a 10 e 23; A-2, M-1, M-2, M-3 e M-6 da Segurança no #859) e a
atribuição da base de cidades nas listas de sessões (ADR 0048, item 6; USR-14)."""

import re
from datetime import timedelta
from typing import Any

import pytest
from django.core import mail
from django.db import connection
from django_tenants.utils import tenant_context

from apps.contas import services, sessoes, troca_email
from apps.contas.models import MotivoRevogacao, Sessao, TrocaEmail, Usuario
from comum import relogio as relogio_do_giro
from comum.geoip import ATRIBUICAO

from .conftest import autenticador_confirmado
from .conftest import cliente as cliente_http
from .test_t195_cancelar_pausar import HOST, _em, moto  # noqa: F401 - fixture
from .test_t538_meu_perfil_dados import SENHA, Equipe, _eu, _pedir

EMAIL = "/api/auth/eu/email/"
CONFIRMAR = "/api/auth/eu/email/confirmar/"
NOVO = "mariana.costa@motorapida.com.br"
ANTIGO = "mariana@motorapida.com.br"
VENCEU = {
    "codigo": "link_expirado",
    "mensagem": "Este link venceu. Peça a troca de novo em Meu perfil.",
}
EM_USO = {
    "codigo": "email_em_uso",
    "mensagem": "Este e-mail já é usado por outra pessoa desta empresa.",
}


@pytest.fixture
def equipe(moto, relogio) -> Equipe:  # noqa: F811
    _em(relogio, "2026-10-07", "09:12")
    equipe = Equipe(moto)
    with tenant_context(equipe.empresa):
        mariana = equipe.recarregar("Mariana")
        mariana.set_password(SENHA)
        mariana.save()
        autenticador_confirmado(mariana)
    connection.set_schema_to_public()
    return equipe


def _erro(resposta: Any) -> dict[str, Any]:
    corpo = resposta.json()
    return {"codigo": corpo["codigo"], "mensagem": corpo["mensagem"]}


def _pedir_troca(equipe: Equipe, capturar: Any, email: str = NOVO, nome: str = "Mariana") -> Any:
    """Pede pela sessão do computador; devolve (resposta, sid do pedido)."""
    access, sid = equipe.tokens(nome)
    with capturar(execute=True):
        resposta = _pedir(
            cliente_http(HOST, access), "post", EMAIL, {"email_novo": email, "senha": SENHA}
        )
    return resposta, sid


def _token(para: str) -> str:
    """O token do link do e-mail mais recente ao endereço (o fragmento, `#<token>`)."""
    enviado = [m for m in mail.outbox if m.to == [para]][-1]
    achado = re.search(r"/entrar/confirmar-email#([\w-]+)", str(enviado.body))
    assert achado, enviado.body
    return achado.group(1)


def _confirmar(token: str, capturar: Any, **cabecalhos: Any) -> Any:
    with capturar(execute=True):
        resposta = cliente_http(HOST).post(CONFIRMAR, {"token": token}, format="json", **cabecalhos)
    connection.set_schema_to_public()
    return resposta


def _troca(equipe: Equipe) -> TrocaEmail:
    with tenant_context(equipe.empresa):
        pedido = TrocaEmail.objects.select_related("sessao").latest("pedido_em")
    connection.set_schema_to_public()
    return pedido


# --- Pedir (USR-12, itens 1 a 3) ---


def test_usr_12_pedido_pede_senha_e_2fa_recente(equipe, django_capture_on_commit_callbacks):
    corpo = {"email_novo": NOVO, "senha": "errada-123456"}
    resposta = _pedir(equipe.api(), "post", EMAIL, corpo)
    assert resposta.status_code == 400
    assert "senha" in resposta.json()["campos"]
    # Senha certa, sem 2 etapas recentes: 403 (a senha vem antes, sem oráculo).
    resposta = _pedir(equipe.api(recente=False), "post", EMAIL, {**corpo, "senha": SENHA})
    assert resposta.status_code == 403
    assert _erro(resposta) == {
        "codigo": "2fa_recente",
        "mensagem": "Confirme o código do autenticador para trocar o e-mail de acesso.",
    }
    resposta, _ = _pedir_troca(equipe, django_capture_on_commit_callbacks)
    assert resposta.status_code == 202, resposta.json()
    assert resposta.json()["mensagem"] == (
        f"Enviamos um link para {NOVO}. O e-mail só muda quando você confirmar."
    )
    assert resposta.json()["troca_email_pendente"]["email_novo"] == NOVO
    # Quem não usa 2 etapas passa só com a senha.
    resposta = _pedir(
        equipe.api("Rodrigo", recente=False),
        "post",
        EMAIL,
        {"email_novo": "rodrigo.p@motorapida.com.br", "senha": SENHA},
    )
    assert resposta.status_code == 202, resposta.json()


def test_usr_12_email_so_muda_ao_confirmar(equipe, django_capture_on_commit_callbacks):
    resposta, _ = _pedir_troca(equipe, django_capture_on_commit_callbacks)
    assert resposta.status_code == 202
    assert equipe.ler("Mariana").email == ANTIGO
    pendente = _eu(equipe, "Mariana")["troca_email_pendente"]
    assert pendente["email_novo"] == NOVO
    resposta = _confirmar(_token(NOVO), django_capture_on_commit_callbacks)
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json() == {"mensagem": "Pronto. Seu e-mail de acesso mudou."}
    assert resposta["Cache-Control"] == "no-store"
    assert equipe.ler("Mariana").email == NOVO
    assert _eu(equipe, "Mariana")["troca_email_pendente"] is None
    # O responsável pela assinatura (public, PLT-02) não muda junto.
    equipe.empresa.refresh_from_db()
    assert equipe.empresa.responsavel_email != NOVO


def test_usr_12_confirmar_encerra_as_outras_sessoes_menos_a_do_pedido(
    equipe, django_capture_on_commit_callbacks
):
    _, celular = equipe.tokens("Mariana")
    _, sid = _pedir_troca(equipe, django_capture_on_commit_callbacks)
    # O link aberto no celular, sem estar logada, com um Authorization qualquer (ignorado).
    resposta = _confirmar(
        _token(NOVO), django_capture_on_commit_callbacks, HTTP_AUTHORIZATION="Bearer lixo"
    )
    assert resposta.status_code == 200, resposta.json()
    with tenant_context(equipe.empresa):
        assert Sessao.objects.get(pk=sid).revogada_em is None
        outra = Sessao.objects.get(pk=celular)
        assert outra.revogada_em is not None
        assert outra.motivo_revogacao == MotivoRevogacao.EMAIL_ALTERADO
    connection.set_schema_to_public()


def test_usr_12_avisa_o_email_antigo_no_pedido_e_na_confirmacao(
    equipe, django_capture_on_commit_callbacks
):
    _pedir_troca(equipe, django_capture_on_commit_callbacks)
    [aviso] = [m for m in mail.outbox if m.to == [ANTIGO]]
    assert "Se não foi você, troque sua senha: isso cancela a troca." in aviso.body
    assert NOVO not in aviso.body
    assert "m***@m***.com.br" in aviso.body
    assert "confirmar-email" not in aviso.body  # sem link
    assert "Moto Rápida" in aviso.from_email
    [link] = [m for m in mail.outbox if m.to == [NOVO]]
    assert "1 hora" in link.body
    _confirmar(_token(NOVO), django_capture_on_commit_callbacks)
    ultimo = [m for m in mail.outbox if m.to == [ANTIGO]][-1]
    assert "Seu e-mail de acesso mudou" in ultimo.body
    assert "Se não foi você, fale com o administrador." in ultimo.body
    assert NOVO not in ultimo.body


def test_usr_12_link_vencido_usado_ou_substituido_410(
    equipe, relogio, django_capture_on_commit_callbacks
):
    # Substituído por um pedido novo.
    _pedir_troca(equipe, django_capture_on_commit_callbacks)
    primeiro = _token(NOVO)
    _pedir_troca(equipe, django_capture_on_commit_callbacks, email="m2@motorapida.com.br")
    assert _erro(_confirmar(primeiro, django_capture_on_commit_callbacks)) == VENCEU
    # Vencido (61 minutos).
    relogio.em("2026-10-07 10:14")
    assert (
        _erro(_confirmar(_token("m2@motorapida.com.br"), django_capture_on_commit_callbacks))
        == VENCEU
    )
    # Usado.
    _pedir_troca(equipe, django_capture_on_commit_callbacks, email="m3@motorapida.com.br")
    token = _token("m3@motorapida.com.br")
    assert _confirmar(token, django_capture_on_commit_callbacks).status_code == 200
    resposta = _confirmar(token, django_capture_on_commit_callbacks)
    assert resposta.status_code == 410
    assert _erro(resposta) == VENCEU
    # Inexistente.
    assert _erro(_confirmar("nao-existe", django_capture_on_commit_callbacks)) == VENCEU


def test_usr_12_email_em_uso_no_pedido_e_na_confirmacao(equipe, django_capture_on_commit_callbacks):
    resposta, _ = _pedir_troca(
        equipe, django_capture_on_commit_callbacks, email="Rodrigo@MotoRapida.com.br"
    )
    assert resposta.status_code == 409
    assert _erro(resposta) == EM_USO
    resposta, _ = _pedir_troca(equipe, django_capture_on_commit_callbacks, email=ANTIGO)
    assert resposta.status_code == 400
    assert resposta.json()["campos"]["email_novo"] == ["Este já é o seu e-mail de acesso."]
    # Entre o pedido e a confirmação, outra pessoa da empresa passa a usar o e-mail.
    _pedir_troca(equipe, django_capture_on_commit_callbacks)
    with tenant_context(equipe.empresa):
        Usuario.objects.filter(pk=equipe.pessoas["Bruna"].pk).update(email=NOVO)
    connection.set_schema_to_public()
    resposta = _confirmar(_token(NOVO), django_capture_on_commit_callbacks)
    assert resposta.status_code == 409
    assert _erro(resposta) == EM_USO
    assert _troca(equipe).cancelada_em is not None
    assert equipe.ler("Mariana").email == ANTIGO


def test_usr_12_integrity_error_vira_409(equipe, monkeypatch, django_capture_on_commit_callbacks):
    """M-3: a corrida no `Lower(email)` único vira 409, nunca 500."""
    _pedir_troca(equipe, django_capture_on_commit_callbacks)
    with tenant_context(equipe.empresa):
        Usuario.objects.filter(pk=equipe.pessoas["Bruna"].pk).update(email=NOVO.upper())
    connection.set_schema_to_public()
    monkeypatch.setattr(troca_email, "_de_outra_pessoa", lambda *_: False)
    resposta = _confirmar(_token(NOVO), django_capture_on_commit_callbacks)
    assert resposta.status_code == 409
    assert _erro(resposta) == EM_USO
    assert equipe.ler("Mariana").email == ANTIGO


def test_usr_12_mesmo_email_em_outra_empresa(
    equipe, criar_empresa, django_capture_on_commit_callbacks
):
    from apps.plataforma.services import Administrador

    criar_empresa(
        subdominio="outra",
        cnpj="11.222.333/0001-81",
        administrador=Administrador(nome="Mariana Costa", email=NOVO),
    )
    resposta, _ = _pedir_troca(equipe, django_capture_on_commit_callbacks)
    assert resposta.status_code == 202, resposta.json()


def test_usr_12_evento_sem_os_enderecos(equipe, django_capture_on_commit_callbacks):
    _pedir_troca(equipe, django_capture_on_commit_callbacks)
    _confirmar(_token(NOVO), django_capture_on_commit_callbacks)
    _pedir_troca(equipe, django_capture_on_commit_callbacks, email="m4@motorapida.com.br")
    assert _pedir(equipe.api(), "delete", EMAIL).status_code == 204
    eventos = equipe.eventos(
        "usuario.pedir_troca_email", "usuario.trocar_email", "usuario.cancelar_troca_email"
    )
    assert [e.acao for e in eventos] == [
        "usuario.pedir_troca_email",
        "usuario.trocar_email",
        "usuario.pedir_troca_email",
        "usuario.cancelar_troca_email",
    ]
    for evento in eventos:
        texto = str(evento.antes) + str(evento.depois) + evento.motivo
        assert "@" not in texto, evento.acao
        assert evento.categoria == "seguranca"
    trocar = eventos[1]
    assert trocar.ator_tipo == "usuario"
    assert trocar.ator_id == equipe.pessoas["Mariana"].pk
    # Sem pedido: 204 e sem evento.
    assert _pedir(equipe.api(), "delete", EMAIL).status_code == 204
    assert len(equipe.eventos("usuario.cancelar_troca_email")) == 1


def test_usr_12_tres_pedidos_por_hora(equipe, relogio, django_capture_on_commit_callbacks):
    for numero in range(3):
        resposta, _ = _pedir_troca(
            equipe, django_capture_on_commit_callbacks, email=f"m{numero}@motorapida.com.br"
        )
        assert resposta.status_code == 202, resposta.json()
    resposta, _ = _pedir_troca(equipe, django_capture_on_commit_callbacks)
    assert resposta.status_code == 429
    assert resposta.json()["codigo"] == "muitas_requisicoes"
    relogio.em("2026-10-07 10:13")
    resposta, _ = _pedir_troca(equipe, django_capture_on_commit_callbacks)
    assert resposta.status_code == 202


# --- O que cancela o pedido (A-2; CA-538-23) ---


def test_usr_12_troca_email_cancelada_pela_troca_de_senha(
    equipe, django_capture_on_commit_callbacks
):
    _pedir_troca(equipe, django_capture_on_commit_callbacks)
    token = _token(NOVO)
    resposta = _pedir(
        equipe.api(),
        "post",
        "/api/auth/senha/trocar/",
        {"senha_atual": SENHA, "senha_nova": "outra-senha-forte-456"},
    )
    assert resposta.status_code == 204, resposta.json()
    assert _troca(equipe).cancelada_em is not None
    assert _erro(_confirmar(token, django_capture_on_commit_callbacks)) == VENCEU
    assert equipe.ler("Mariana").email == ANTIGO


@pytest.mark.parametrize("acao", ["redefinir_senha", "desativar", "desligar_2fa", "redefinir_2fa"])
def test_usr_12_pedido_cancelado_pelas_reacoes_da_vitima(
    equipe, acao, django_capture_on_commit_callbacks
):
    nome = "Rodrigo" if acao in ("desativar", "desligar_2fa", "redefinir_2fa") else "Mariana"
    if nome == "Rodrigo":
        with tenant_context(equipe.empresa):
            autenticador_confirmado(equipe.pessoas["Rodrigo"])
        connection.set_schema_to_public()
    _pedir_troca(
        equipe, django_capture_on_commit_callbacks, email="novo@motorapida.com.br", nome=nome
    )
    with tenant_context(equipe.empresa):
        pessoa = equipe.recarregar(nome)
        mariana = equipe.recarregar("Mariana")
        if acao == "redefinir_senha":
            from apps.contas.models import RedefinicaoSenha

            agora = relogio_do_giro.agora()
            pedido = RedefinicaoSenha.objects.create(
                usuario=pessoa,
                token_hash="y" * 64,
                pedido_em=agora,
                expira_em=agora + timedelta(hours=1),
            )
            services.redefinir_senha(
                services.renovar_token_de_senha(pedido), "senha-nova-forte-789"
            )
        elif acao == "desativar":
            services.desativar_usuario(pessoa, por=mariana)
        elif acao == "redefinir_2fa":
            services.redefinir_2fa(pessoa, por=mariana, motivo="perdeu o celular")
    connection.set_schema_to_public()
    if acao == "desligar_2fa":
        resposta = _pedir(
            equipe.api("Rodrigo"), "post", "/api/auth/2fa/desativar/", {"senha": SENHA}
        )
        assert resposta.status_code == 204, resposta.json()
    assert _troca(equipe).cancelada_em is not None
    assert (
        _confirmar(_token("novo@motorapida.com.br"), django_capture_on_commit_callbacks).status_code
        == 410
    )


def test_usr_12_troca_email_cancelada_pela_troca_do_aparelho(
    equipe, django_capture_on_commit_callbacks
):
    from apps.contas.models import Autenticador

    _pedir_troca(equipe, django_capture_on_commit_callbacks)
    with tenant_context(equipe.empresa):
        mariana = equipe.recarregar("Mariana")
        novo = Autenticador(user=mariana, name="autenticador", confirmed=False)
        novo.gerar_chave()
        novo.save()
        services.trocar_autenticador(mariana, novo, sessao_atual=None)
    connection.set_schema_to_public()
    assert _troca(equipe).cancelada_em is not None


@pytest.mark.parametrize("como", ["desconectar", "sair_de_todos", "administrador", "sair"])
def test_usr_12_troca_email_cancelada_ao_encerrar_a_sessao_do_pedido(
    equipe, como, django_capture_on_commit_callbacks
):
    _, sid = _pedir_troca(equipe, django_capture_on_commit_callbacks)
    with tenant_context(equipe.empresa):
        sessao = Sessao.objects.get(pk=sid)
        mariana = equipe.recarregar("Mariana")
        motivo = {
            "desconectar": MotivoRevogacao.REVOGADA_PELO_USUARIO,
            "sair_de_todos": MotivoRevogacao.REVOGADA_PELO_USUARIO,
            "administrador": MotivoRevogacao.REVOGADA_PELO_ADMINISTRADOR,
            "sair": MotivoRevogacao.SAIU,
        }[como]
        if como == "sair_de_todos":
            outra = emitir_outra_sessao(mariana)
            sessoes.revogar_todas(mariana, motivo, por=mariana, exceto=outra)
        else:
            sessoes.revogar(sessao, motivo, por=mariana)
    connection.set_schema_to_public()
    assert _troca(equipe).cancelada_em is not None
    assert _erro(_confirmar(_token(NOVO), django_capture_on_commit_callbacks)) == VENCEU


def emitir_outra_sessao(usuario: Usuario) -> int:
    from comum.autenticacao import AMR_SENHA_E_CODIGO, emitir_tokens

    return int(emitir_tokens(usuario, AMR_SENHA_E_CODIGO)["sid"])


def test_usr_12_troca_email_sessao_do_pedido_revogada_410(
    equipe, django_capture_on_commit_callbacks
):
    """A sessão do pedido vencida (sem passar pelo `revogar`) também derruba o link."""
    _, sid = _pedir_troca(equipe, django_capture_on_commit_callbacks)
    with tenant_context(equipe.empresa):
        Sessao.objects.filter(pk=sid).update(
            expira_em=relogio_do_giro.agora() - timedelta(minutes=1)
        )
    connection.set_schema_to_public()
    resposta = _confirmar(_token(NOVO), django_capture_on_commit_callbacks)
    assert resposta.status_code == 410
    assert _erro(resposta) == VENCEU
    assert _troca(equipe).cancelada_em is not None
    assert equipe.ler("Mariana").email == ANTIGO


def test_usr_12_limpeza_apaga_pedidos_encerrados_ha_30_dias(
    equipe, relogio, django_capture_on_commit_callbacks
):
    _pedir_troca(equipe, django_capture_on_commit_callbacks)
    _pedir(equipe.api(), "delete", EMAIL)
    relogio.em("2026-11-07 10:00")
    _pedir_troca(equipe, django_capture_on_commit_callbacks, email="recente@motorapida.com.br")
    with tenant_context(equipe.empresa):
        assert troca_email.limpar_antigas() == 1
        assert list(TrocaEmail.objects.values_list("email_novo", flat=True)) == [
            "recente@motorapida.com.br"
        ]
    connection.set_schema_to_public()
    assert equipe.eventos("usuario.pedir_troca_email")  # a auditoria fica


def test_plt_07_suporte_recebe_403_na_troca_de_email(equipe):
    api = equipe.moto.suporte("ver_editar")
    for metodo in ("post", "delete"):
        resposta = _pedir(api, metodo, EMAIL, {"email_novo": NOVO, "senha": SENHA})
        assert resposta.status_code == 403, metodo
        assert resposta.json()["codigo"] == "PLT-07"


# --- Atribuição da base de cidades (ADR 0048, item 6; USR-14) ---


def test_usr_14_atribuicao_cidade_so_com_cidade(equipe):
    access, sid = equipe.tokens("Rodrigo")
    rotas = [
        (cliente_http(HOST, access), "/api/auth/sessoes/"),
        (equipe.api(), f"/api/usuarios/{equipe.pessoas['Rodrigo'].pk}/sessoes/"),
    ]
    for api, rota in rotas:
        resposta = _pedir(api, "get", rota)
        assert resposta.status_code == 200, (rota, resposta.json())
        assert resposta.json()["atribuicao_cidade"] is None, rota
    with tenant_context(equipe.empresa):
        Sessao.objects.filter(pk=sid).update(cidade="Fortaleza, CE")
    connection.set_schema_to_public()
    for api, rota in rotas:
        corpo = _pedir(api, "get", rota).json()
        assert corpo["atribuicao_cidade"] == {
            "texto": "IP Geolocation by DB-IP",
            "url": "https://db-ip.com",
        }, rota
        assert corpo["atribuicao_cidade"] == ATRIBUICAO
        assert corpo["resultados"][0]["cidade"] == "Fortaleza, CE"


def test_usr_12_confirmar_trava_a_pessoa_antes_do_pedido(
    equipe, django_capture_on_commit_callbacks
):
    """B1 da Segurança no #871: a mesma ordem de `trocar_senha` e da desativação (pessoa, depois
    pedido), para uma corrida não dar deadlock."""
    from django.test.utils import CaptureQueriesContext

    _pedir_troca(equipe, django_capture_on_commit_callbacks)
    token = _token(NOVO)
    with (
        tenant_context(equipe.empresa),
        CaptureQueriesContext(connection) as consultas,
        django_capture_on_commit_callbacks(execute=True),
    ):
        troca_email.confirmar(token)
    connection.set_schema_to_public()
    travas = [c["sql"] for c in consultas.captured_queries if "FOR UPDATE" in c["sql"]]
    tabelas = [
        "usuario" if '"contas_usuario"' in sql.split("FROM", 1)[1].split()[0] else "pedido"
        for sql in travas
        if '"contas_usuario"' in sql.split("FROM", 1)[1].split()[0]
        or '"contas_trocaemail"' in sql.split("FROM", 1)[1].split()[0]
    ]
    assert tabelas[:2] == ["usuario", "pedido"], travas
    assert equipe.ler("Mariana").email == NOVO
