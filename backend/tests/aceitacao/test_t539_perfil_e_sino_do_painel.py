"""T-539: Meu perfil e sino no painel da plataforma (`PLT-22`, `PLT-23`; contrato em
`docs/api/plataforma.md`, "Meu perfil e sino do painel"; critérios CA-539-01 a 23).

A equipe Giro do seed dos critérios: o Dono, Diego (Suporte), Paula (Financeiro), Caio (Sucesso
do cliente) e Larissa (Suporte, desativada). Aqui, a do `conftest` (o Dono é "Você").
"""

import io
import re
from datetime import date, timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, transaction
from django_tenants.utils import schema_context, tenant_context
from PIL import Image

from apps.auditoria.models import EventoAuditoria
from apps.contas.models import StatusUsuario, Usuario
from apps.notificacoes.models import Notificacao
from apps.plataforma import avisos, services
from apps.plataforma.models import (
    AvisoEquipe,
    Empresa,
    FormaPagamentoAssinatura,
    GrupoAvisoEquipe,
    PreferenciaAvisoEquipe,
)
from comum.auditoria import Ator, TipoAtor, usar_ator

from .conftest import HOST_PLATAFORMA, SENHA, cliente, entrar
from .test_t186b_faturas_cobranca import (  # noqa: F401 - fixtures
    _ativa_com_cartao,
    _completo_a_venda,
    _gerar,
    _virar,
    moto,
)

EU = "/api/plataforma/auth/eu/"
AVISOS = "/api/plataforma/auth/eu/avisos/"
SINO = "/api/plataforma/notificacoes/"
EMAIL = "/api/plataforma/auth/eu/email/"
CONFIRMAR = "/api/plataforma/auth/eu/email/confirmar/"

DONO, DIEGO, PAULA, CAIO = "Você", "Diego Santos", "Paula Andrade", "Caio Ribeiro"


@pytest.fixture
def time(equipe, relogio, relogio_jwt) -> dict[str, tuple[Any, Any]]:
    relogio.em("2026-10-07 09:00")
    return equipe


def _api(time: dict[str, tuple[Any, Any]], nome: str) -> Any:
    return cliente(HOST_PLATAFORMA, entrar(*time[nome]))


def _pessoa(time: dict[str, tuple[Any, Any]], nome: str) -> Usuario:
    usuario: Usuario = time[nome][0]
    return usuario


def _avisos_de(usuario: Usuario, tipo: str | None = None) -> list[AvisoEquipe]:
    with schema_context("public"):
        qs = AvisoEquipe.objects.filter(destinatario=usuario)
        if tipo:
            qs = qs.filter(tipo=tipo)
        return list(qs.order_by("id"))


def _quem_recebeu(time: dict[str, tuple[Any, Any]], tipo: str) -> set[str]:
    return {nome for nome in time if _avisos_de(_pessoa(time, nome), tipo)}


def _da_equipe(usuario: Usuario) -> Ator:
    """O ator de uma requisição do painel (o `AtorDaRequisicaoMiddleware`)."""
    return Ator(tipo=TipoAtor.USUARIO, nome=usuario.nome, id=usuario.pk, equipe=True)


def _larissa(status: str = StatusUsuario.DESATIVADO, funcao: str = "suporte") -> Usuario:
    larissa: Usuario = Usuario.objects.create_user(
        f"larissa.{funcao}@girolocadoras.com.br",
        SENHA,
        nome="Larissa Melo",
        funcao_plataforma=funcao,
        status=status,
    )
    assert larissa.status == status
    return larissa


# --- Meu perfil (PLT-22) ---


def test_plt_22_eu_do_painel_com_funcao_cartao_e_2_etapas_obrigatorias(time):
    """CA-539-01, 02 e 06: o pé do menu com a função, sem filial; 2 etapas sempre obrigatórias."""
    eu = _api(time, DONO).get(EU).json()
    assert eu["funcao"] == "dono"
    assert eu["rotulo_funcao"] == "Dono"
    assert eu["cartao"] == {"nome": "Você", "iniciais": "V", "foto_url": None, "linha": "Dono"}
    assert eu["dois_fatores"]["obrigatorio"] is True
    assert eu["dois_fatores"]["obrigatorio_por"] == "plataforma"
    for fora in ("apelido", "como_chamar", "rotulo_perfil", "rotulo_filiais", "filiais"):
        assert fora not in eu
    assert _api(time, CAIO).get(EU).json()["cartao"]["linha"] == "Sucesso do cliente"


def test_plt_22_forma_de_tratamento_so_muda_o_dono(time):
    """CA-539-03 (ponto T-539 · 1, A): no feminino, "Dona"; as outras funções não mudam."""
    dono = _api(time, DONO)
    eu = dono.patch(EU, {"forma_de_tratamento": "feminino"}, format="json").json()
    assert eu["rotulo_funcao"] == "Dona"
    assert eu["cartao"]["linha"] == "Dona"
    assert eu["rotulos_da_funcao"] == {"feminino": "Dona", "masculino": "Dono"}
    assert dono.patch(EU, {"forma_de_tratamento": ""}, format="json").json()["rotulo_funcao"] == (
        "Dono"
    )
    paula = _api(time, PAULA).patch(EU, {"forma_de_tratamento": "feminino"}, format="json").json()
    assert paula["rotulo_funcao"] == "Financeiro"
    assert paula["rotulos_da_funcao"] == {"feminino": "Financeiro", "masculino": "Financeiro"}
    assert paula["funcao"] == "financeiro"  # a função do cadastro não muda


def test_plt_22_salvar_dados_grava_na_auditoria_da_plataforma_sem_valores(time):
    """CA-539-04."""
    caio = _api(time, CAIO)
    resposta = caio.patch(
        EU, {"nome": "Caio Ribeiro Lima", "celular": "(85) 98888-1234"}, format="json"
    )
    assert resposta.status_code == 200, resposta.content
    assert resposta.json()["cartao"]["nome"] == "Caio Ribeiro Lima"
    assert resposta.json()["celular"] == "85988881234"
    evento = EventoAuditoria.objects.filter(acao="usuario.editar_meus_dados").last()
    assert evento is not None
    assert evento.depois == {"nome": {"alterado": True}, "celular": {"alterado": True}}
    assert "Caio Ribeiro Lima" not in str(evento.depois)

    erros = caio.patch(EU, {"nome": " ", "celular": "859888812"}, format="json").json()
    assert erros["campos"] == {
        "nome": ["Informe o nome."],
        "celular": ["Informe o celular com DDD."],
    }


def test_plt_22_patch_recusa_apelido_email_e_funcao(time):
    """CA-539-02: sem "Como prefere ser chamada"; função e e-mail não mudam por aqui."""
    resposta = _api(time, DIEGO).patch(
        EU, {"apelido": "Di", "email": "x@giro.example", "funcao": "dono"}, format="json"
    )
    assert resposta.status_code == 400
    assert set(resposta.json()["campos"]) == {"apelido", "email", "funcao"}
    assert _pessoa(time, DIEGO).funcao_plataforma == "suporte"


def test_plt_22_troca_de_email_contra_a_equipe_inteira(time, django_capture_on_commit_callbacks):
    """CA-539-05: o e-mail de outra pessoa da equipe, também desativada, é recusado; o link do
    e-mail novo leva ao painel e a confirmação troca o e-mail."""
    _larissa()
    diego = _api(time, DIEGO)
    for usado in ("paula@girolocadoras.com.br", "larissa.suporte@girolocadoras.com.br"):
        resposta = diego.post(EMAIL, {"email_novo": usado, "senha": SENHA}, format="json")
        assert resposta.status_code == 409
        assert resposta.json()["mensagem"] == (
            "Este e-mail já é usado por outra pessoa da equipe Giro."
        )

    novo = "diego.santos@girolocadoras.com.br"
    with django_capture_on_commit_callbacks(execute=True):
        resposta = diego.post(EMAIL, {"email_novo": novo, "senha": SENHA}, format="json")
    assert resposta.status_code == 202, resposta.content
    enviado = [m for m in mail.outbox if m.to == [novo]][-1]
    assert enviado.subject == "Giro: confirme seu novo e-mail de acesso"
    achado = re.search(r"/plataforma/entrar/confirmar-email#([\w-]+)", str(enviado.body))
    assert achado, enviado.body
    assert [m for m in mail.outbox if m.to == ["diego@girolocadoras.com.br"]]

    with django_capture_on_commit_callbacks(execute=True):
        confirmada = cliente(HOST_PLATAFORMA).post(
            CONFIRMAR, {"token": achado.group(1)}, format="json"
        )
    connection.set_schema_to_public()
    assert confirmada.status_code == 200, confirmada.content
    assert Usuario.objects.get(pk=_pessoa(time, DIEGO).pk).email == novo
    aviso = [m for m in mail.outbox if m.to == ["diego@girolocadoras.com.br"]][-1]
    assert aviso.subject == "Giro: seu e-mail de acesso mudou"
    assert "Dono da plataforma" in str(aviso.body)


def test_plt_22_sem_desligar_2_etapas_e_troca_de_aparelho(time):
    """CA-539-06: não há como desligar, nem pela API; "Gerenciar" troca o aparelho com 2 etapas
    recentes e gera códigos novos."""
    dono = _api(time, DONO)
    assert dono.post("/api/plataforma/auth/2fa/desativar/", {"senha": SENHA}).status_code == 404

    configurar = dono.post("/api/plataforma/auth/2fa/configurar/")
    assert configurar.status_code == 200, configurar.content
    assert configurar.json()["chave"]
    assert "issuer=Giro" in configurar.json()["otpauth_uri"]
    from apps.contas.models import Autenticador

    novo = Autenticador.objects.filter(user=_pessoa(time, DONO), confirmed=False).get()
    codigo = f"{novo.totp().token():0{novo.DIGITOS}d}"
    ativado = dono.post("/api/plataforma/auth/2fa/ativar/", {"codigo": codigo}, format="json")
    assert ativado.status_code == 200, ativado.content
    assert len(ativado.json()["codigos_recuperacao"]) == 8
    assert Autenticador.objects.filter(user=_pessoa(time, DONO)).count() == 1
    assert EventoAuditoria.objects.filter(acao="usuario.trocar_autenticador").exists()

    # Gerar códigos novos, com a senha e as 2 etapas do login (ainda recentes).
    codigos = dono.post("/api/plataforma/auth/2fa/codigos-recuperacao/", {"senha": SENHA})
    assert codigos.status_code == 200, codigos.content
    assert len(codigos.json()["codigos_recuperacao"]) == 8

    # Com o `token_pre_2fa` de quem já tem autenticador: 409, como antes.
    from comum.autenticacao import emitir_pre_2fa

    pre = cliente(HOST_PLATAFORMA, str(emitir_pre_2fa(_pessoa(time, DONO))))
    assert pre.post("/api/plataforma/auth/2fa/configurar/").status_code == 409


def test_plt_22_aparelhos_so_do_painel_com_a_atual_primeiro(time):
    """CA-539-07: as sessões do painel, a atual primeiro; sem cidade, sem atribuição."""
    _api(time, DONO)  # outra sessão
    dono = _api(time, DONO)
    corpo = dono.get("/api/plataforma/auth/sessoes/").json()
    assert len(corpo["resultados"]) == 2
    assert corpo["resultados"][0]["atual"] is True
    assert {s["tipo"] for s in corpo["resultados"]} == {"painel"}
    assert corpo["atribuicao_cidade"] is None

    outra = corpo["resultados"][1]["id"]
    encerrar = dono.post(f"/api/plataforma/auth/sessoes/{outra}/encerrar/")
    assert encerrar.status_code == 204
    assert len(dono.get("/api/plataforma/auth/sessoes/").json()["resultados"]) == 1
    assert EventoAuditoria.objects.filter(acao="sessao.encerrar").exists()


def test_plt_22_foto_e_tema(time):
    """CA-539-08: a foto no `eu` do painel, com evento na auditoria da plataforma; o tema muda
    na hora."""
    paula = _api(time, PAULA)
    saida = io.BytesIO()
    Image.new("RGB", (400, 300), (200, 30, 30)).save(saida, format="PNG")
    arquivo = SimpleUploadedFile("foto.png", saida.getvalue(), content_type="image/png")
    resposta = paula.put("/api/plataforma/auth/eu/foto/", {"arquivo": arquivo}, format="multipart")
    assert resposta.status_code == 200, resposta.content
    assert resposta.json()["foto_url"]
    assert resposta.json()["cartao"]["foto_url"]
    assert EventoAuditoria.objects.filter(acao="usuario.trocar_foto").exists()
    assert paula.delete("/api/plataforma/auth/eu/foto/").status_code == 204
    assert paula.get(EU).json()["foto_url"] is None

    tema = paula.patch("/api/plataforma/auth/eu/tema/", {"tema": "escuro"}, format="json")
    assert tema.json() == {"tema": "escuro"}
    assert paula.get(EU).json()["tema"] == "escuro"


def test_plt_22_atividade_recente_e_ver_tudo_so_do_dono(time):
    """CA-539-10."""
    paula = _api(time, PAULA)
    assert paula.get("/api/plataforma/auth/eu/atividade/").json()["ver_tudo"] is False
    paula.patch(EU, {"nome": "Paula Andrade Lima"}, format="json")
    atividade = paula.get("/api/plataforma/auth/eu/atividade/").json()["resultados"]
    assert atividade[0]["frase"]
    assert "R$" not in atividade[0]["frase"]
    assert _api(time, DONO).get("/api/plataforma/auth/eu/atividade/").json()["ver_tudo"] is True


def test_plt_22_avisos_para_mim_por_funcao(time):
    """CA-539-09 e 23 (pontos T-539 · 2 e 4): só os avisos com chave da função, ligados; sem
    resumo do dia, sem urgentes e sem chamado."""
    esperado = {
        DONO: [
            "empresa_nova",
            "teste_acabando",
            "fatura_atrasada",
            "cartao_recusado",
            "empresa_suspensa",
            "cancelamento_marcado",
            "suporte_bloqueado",
        ],
        PAULA: ["fatura_atrasada", "cartao_recusado", "empresa_suspensa"],
        CAIO: [
            "empresa_nova",
            "teste_acabando",
            "empresa_suspensa",
            "cancelamento_marcado",
            "suporte_bloqueado",
        ],
        DIEGO: ["empresa_suspensa", "suporte_bloqueado"],
    }
    for nome, grupos in esperado.items():
        resultados = _api(time, nome).get(AVISOS).json()["resultados"]
        assert [r["grupo"] for r in resultados] == grupos, nome
        assert all(r["ligado"] for r in resultados)
    assert not [g for g in GrupoAvisoEquipe.values if "chamado" in g or "resumo" in g]

    paula = _api(time, PAULA)
    desligado = paula.patch(AVISOS, {"grupo": "fatura_atrasada", "ligado": False}, format="json")
    assert desligado.status_code == 200
    assert desligado.json()["resultados"][0] == {"grupo": "fatura_atrasada", "ligado": False}
    for fora in ("empresa_nova", "ligar_para_empresa", "resumo_do_dia"):
        recusa = paula.patch(AVISOS, {"grupo": fora, "ligado": False}, format="json")
        assert recusa.status_code == 400, fora


# --- Sino (PLT-23) ---


def test_plt_23_so_quem_esta_ativo_recebe(time):
    """PLT-23 (ajuste do Produto no #887): desativada ou com convite pendente não recebe, nem
    o aviso urgente, que ignora só a chave."""
    desativada = _larissa(StatusUsuario.DESATIVADO, "suporte")
    pendente = _larissa(StatusUsuario.CONVITE_PENDENTE, "dono")
    empresa = SimpleNamespace(pk=7, nome_exibicao="Locadora Brisa", suspensao_motivo="atraso")
    avisos.empresa_suspensa(empresa, exceto=None)
    avisos.compra_espera(SimpleNamespace(pk=31, nome_exibicao="Frota Norte"), falhou=False)
    assert not _avisos_de(desativada)
    assert not _avisos_de(pendente)
    assert _avisos_de(_pessoa(time, DIEGO), "empresa_suspensa")
    assert _avisos_de(_pessoa(time, DONO), "compra_espera")


def test_plt_23_cada_um_ve_so_os_seus_e_desativado_nao_recebe(time):
    """CA-539-11 e 12: só os avisos da própria pessoa; o de outra pessoa dá 404; Larissa
    (desativada) não recebe."""
    larissa = _larissa()
    empresa = SimpleNamespace(pk=7, nome_exibicao="Locadora Brisa", suspensao_motivo="atraso")
    avisos.empresa_suspensa(empresa, exceto=None)
    avisos.fatura_atrasada(
        SimpleNamespace(pk=9, codigo="FAT-2230", vencimento=date(2026, 10, 22), empresa=empresa)
    )
    assert not _avisos_de(larissa)

    diego, paula = _api(time, DIEGO), _api(time, PAULA)
    sino_diego = diego.get(SINO).json()
    assert [a["tipo"] for a in sino_diego["resultados"]] == ["empresa_suspensa"]
    assert sino_diego["nao_lidas"] == 1
    assert sino_diego["resultados"][0]["titulo"] == "Locadora Brisa, por falta de pagamento"
    assert sino_diego["resultados"][0]["link"] == "/plataforma/empresas/7"
    sino_paula = paula.get(SINO).json()
    assert {a["tipo"] for a in sino_paula["resultados"]} == {"empresa_suspensa", "fatura_atrasada"}

    da_paula = sino_paula["resultados"][0]["id"]
    assert diego.post(f"{SINO}{da_paula}/ler/").status_code == 404
    assert paula.post(f"{SINO}{da_paula}/ler/").status_code == 204
    assert paula.get(SINO, {"nao_lidas": "true"}).json()["nao_lidas"] == 1
    assert paula.post(f"{SINO}ler-todas/").status_code == 204
    assert paula.get(SINO).json()["nao_lidas"] == 0


def test_plt_23_painel_e_locadora_nao_se_misturam(time, moto):  # noqa: F811
    """CA-539-12: o aviso do painel fica no `public`; o sino da locadora não o vê, e o aviso da
    locadora não entra no painel. Sem e-mail próprio (CA-539-22)."""
    mail.outbox.clear()
    avisos.suporte_bloqueado(moto.empresa)
    assert not mail.outbox
    with tenant_context(moto.empresa):
        assert not Notificacao.objects.exists()
        from apps.notificacoes.services import avisar

        mariana = Usuario.objects.get(email="mariana@motorapida.com.br")
        avisar([mariana.pk], tipo="parcela_atrasada", titulo="Parcela de Carlos Souza")
    connection.set_schema_to_public()
    assert not AvisoEquipe.objects.filter(tipo="parcela_atrasada").exists()
    assert not AvisoEquipe.objects.filter(titulo__contains="Carlos").exists()


def test_plt_23_empresa_nova_quem_criou_nao_recebe(time, criar_empresa):
    """CA-539-13: pelo painel, o Dono não é avisado do que fez; pela compra, Dono e Caio."""
    with usar_ator(_da_equipe(_pessoa(time, DONO))):
        litoral = criar_empresa(
            subdominio="litoral", cnpj="11222333000181", nome_exibicao="Motos Litoral"
        )
    assert _quem_recebeu(time, "empresa_nova") == {CAIO}
    aviso = _avisos_de(_pessoa(time, CAIO), "empresa_nova")[0]
    assert (aviso.titulo, aviso.link) == (
        "Motos Litoral criou a conta",
        f"/plataforma/empresas/{litoral.pk}",
    )

    criar_empresa()  # sem ator da equipe: a compra pública
    assert len(_avisos_de(_pessoa(time, DONO), "empresa_nova")) == 1
    assert len(_avisos_de(_pessoa(time, CAIO), "empresa_nova")) == 2


def test_plt_23_compra_que_espera_a_equipe_e_urgente(time):
    """CA-539-14: só o Dono, mesmo com a preferência gravada desligada; abre a lista Empresas."""
    dono = _pessoa(time, DONO)
    PreferenciaAvisoEquipe.objects.create(usuario=dono, grupo="compra_espera", ligado=False)
    pedido = SimpleNamespace(pk=31, nome_exibicao="Frota Norte")
    avisos.compra_espera(pedido, falhou=False)
    avisos.compra_espera(pedido, falhou=True)
    assert _quem_recebeu(time, "compra_espera") == {DONO}
    titulos = [a.titulo for a in _avisos_de(dono, "compra_espera")]
    assert titulos == [
        "Frota Norte passou do teto do dia",
        "Frota Norte: a compra falhou ao criar a empresa",
    ]
    assert all(a.urgente and a.link == "/plataforma/empresas" for a in _avisos_de(dono))


def test_plt_23_teste_acabando_uma_vez_por_empresa(time, criar_empresa, relogio):
    """CA-539-15: 3 dias antes do fim do teste, sem forma de pagamento, Caio e o Dono uma vez;
    no dia seguinte não repete; com forma de pagamento, nada."""
    estrada = criar_empresa(
        subdominio="estrada", cnpj="11222333000181", nome_exibicao="Estrada Fácil"
    )
    vento = criar_empresa(subdominio="vento", cnpj="45723174000110", nome_exibicao="Vento Sul")
    FormaPagamentoAssinatura.objects.filter(empresa=vento).update(forma="boleto")
    AvisoEquipe.objects.all().delete()  # os avisos de empresa nova
    fim = Empresa.objects.get(pk=estrada.pk).teste_fim
    assert fim is not None

    assert avisos.avisar_testes_acabando(fim - timedelta(days=4)) == 0
    assert avisos.avisar_testes_acabando(fim - timedelta(days=3)) == 2
    assert avisos.avisar_testes_acabando(fim - timedelta(days=3)) == 0
    assert avisos.avisar_testes_acabando(fim - timedelta(days=2)) == 0
    assert _quem_recebeu(time, "teste_acabando") == {DONO, CAIO}
    aviso = _avisos_de(_pessoa(time, CAIO), "teste_acabando")[0]
    assert aviso.titulo == "Estrada Fácil, em 3 dias"
    assert aviso.link == f"/plataforma/empresas/{estrada.pk}"


def test_plt_23_fatura_atrasada_e_chave_desligada(time, moto, relogio):  # noqa: F811
    """CA-539-16 e 22: a FAT-0001 vencida em 22 out vira atrasada em 23 out, e Paula e o Dono
    recebem; com a chave da Paula desligada, só o Dono."""
    PreferenciaAvisoEquipe.objects.create(
        usuario=_pessoa(time, PAULA), grupo="fatura_atrasada", ligado=False
    )
    services.escolher_forma_pagamento(moto.recarregar(), "boleto")
    _virar(relogio, "2026-10-23")
    connection.set_schema_to_public()
    assert moto.recarregar().status == "inadimplente"
    assert _quem_recebeu(time, "fatura_atrasada") == {DONO}
    aviso = _avisos_de(_pessoa(time, DONO), "fatura_atrasada")[0]
    fatura = moto.fatura("FAT-0001")
    assert aviso.titulo == "FAT-0001 de Moto Rápida venceu em 22 out"
    assert aviso.link == f"/plataforma/cobranca/{fatura.pk}"
    _virar(relogio, "2026-10-24")
    assert len(_avisos_de(_pessoa(time, DONO), "fatura_atrasada")) == 1  # uma vez por fatura


def test_plt_23_fatura_atrasada_do_teste_sem_forma_avisa_a_suspensao(time, moto, relogio):  # noqa: F811
    """O teste que acabou sem forma de pagamento vai para `suspensa`: o aviso é o da suspensão,
    a todas as funções, "pelo fim do teste"."""
    _virar(relogio, "2026-10-23")
    connection.set_schema_to_public()
    assert moto.recarregar().status == "suspensa"
    assert _quem_recebeu(time, "fatura_atrasada") == set()
    assert _quem_recebeu(time, "empresa_suspensa") == {DONO, DIEGO, PAULA, CAIO}
    aviso = _avisos_de(_pessoa(time, DIEGO), "empresa_suspensa")[0]
    assert aviso.titulo == "Moto Rápida, pelo fim do teste"


def test_plt_23_cartao_recusado_so_na_segunda(
    time,
    moto,  # noqa: F811
    relogio,
    django_capture_on_commit_callbacks,
):
    """CA-539-16: a 1ª recusa não avisa; a 2ª, sem nova tentativa, avisa Paula e o Dono."""
    from integracoes.pagamentos import falso as pagamentos

    token = _ativa_com_cartao(moto, relogio)
    pagamentos.recusar_cartao(token)
    _gerar(relogio, "2026-11-17", django_capture_on_commit_callbacks)
    _gerar(relogio, "2026-11-22", django_capture_on_commit_callbacks)
    assert _quem_recebeu(time, "cartao_recusado") == set()
    _virar(relogio, "2026-11-23")
    _gerar(relogio, "2026-11-23", django_capture_on_commit_callbacks)
    assert _quem_recebeu(time, "cartao_recusado") == {DONO, PAULA}
    aviso = _avisos_de(_pessoa(time, PAULA), "cartao_recusado")[0]
    assert aviso.titulo == "Moto Rápida, pela 2ª vez"


def test_plt_23_ligar_para_a_empresa_e_urgente_e_o_email_continua(time, moto):  # noqa: F811
    """CA-539-17: D+7, Paula e o Dono, mesmo com chave gravada desligada; o e-mail de hoje
    continua saindo (o `_pedir_ligacao` ainda devolve o e-mail)."""
    PreferenciaAvisoEquipe.objects.create(
        usuario=_pessoa(time, PAULA), grupo="ligar_para_empresa", ligado=False
    )
    fatura = moto.fatura("FAT-0001")
    with transaction.atomic():
        email = services._pedir_ligacao(fatura)
    assert email.destinatarios
    assert _quem_recebeu(time, "ligar_para_empresa") == {DONO, PAULA}
    aviso = _avisos_de(_pessoa(time, PAULA), "ligar_para_empresa")[0]
    assert aviso.urgente
    assert aviso.titulo == "Moto Rápida · FAT-0001 atrasada há 7 dias"
    assert aviso.link == f"/plataforma/cobranca/{fatura.pk}"


def test_plt_23_empresa_suspensa_pela_equipe_nao_avisa_quem_suspendeu(time, moto):  # noqa: F811
    """CA-539-18: Paula suspende pelo painel; o Dono, Caio e Diego recebem, e Paula não."""
    empresa = moto.recarregar()
    with usar_ator(_da_equipe(_pessoa(time, PAULA))), transaction.atomic():
        services.transicionar_empresa(
            empresa, Empresa.Status.SUSPENSA, regra="PLT-17", suspensao_motivo="uso_indevido"
        )
    connection.set_schema_to_public()
    assert _quem_recebeu(time, "empresa_suspensa") == {DONO, CAIO, DIEGO}
    assert _avisos_de(_pessoa(time, CAIO), "empresa_suspensa")[0].titulo == (
        "Moto Rápida, pela equipe"
    )


def test_plt_23_cancelamento_marcado_e_desfeito_avisam(time, moto):  # noqa: F811
    """CA-539-19: a Mariana marca e desfaz; o Dono e Caio recebem as duas vezes. O ator é o
    usuário da empresa, cujo `id` pode coincidir com o de alguém da equipe: ninguém fica de fora."""
    mariana = Ator(tipo=TipoAtor.USUARIO, nome="Mariana Costa", id=_pessoa(time, DONO).pk)
    with usar_ator(mariana):
        services.cancelar_assinatura(moto.recarregar(), "preco_alto")
        services.desfazer_cancelamento(moto.recarregar())
    connection.set_schema_to_public()
    assert _quem_recebeu(time, "cancelamento_marcado") == {DONO, CAIO}
    titulos = [a.titulo for a in _avisos_de(_pessoa(time, CAIO), "cancelamento_marcado")]
    assert titulos == ["Moto Rápida, para 21 out", "Moto Rápida desfez o cancelamento"]


def test_plt_23_acesso_bloqueado_avisa_o_dono_e_o_email_continua(
    time, django_capture_on_commit_callbacks
):
    """CA-539-20: cinco senhas erradas da Paula bloqueiam; o Dono recebe, urgente, e o e-mail do
    bloqueio sai como hoje."""
    paula = _pessoa(time, PAULA)
    with django_capture_on_commit_callbacks(execute=True):
        for _ in range(5):
            cliente(HOST_PLATAFORMA).post(
                "/api/plataforma/auth/entrar/",
                {"email": paula.email, "senha": "errada-errada", "codigo": "000000"},
                format="json",
            )
    assert _quem_recebeu(time, "acesso_bloqueado") == {DONO}
    aviso = _avisos_de(_pessoa(time, DONO), "acesso_bloqueado")[0]
    assert (aviso.titulo, aviso.link, aviso.urgente) == (
        "Paula Andrade, por tentativas erradas",
        "/plataforma/auditoria",
        True,
    )
    assert [m for m in mail.outbox if "bloqueado" in m.subject]


def test_plt_23_suporte_bloqueado_pela_empresa(time, moto):  # noqa: F811
    """CA-539-21: Diego, Caio e o Dono recebem; Paula não. Liberar não avisa."""
    services.definir_bloqueio_do_suporte(moto.recarregar(), bloquear=True, motivo="")
    services.definir_bloqueio_do_suporte(moto.recarregar(), bloquear=False)
    connection.set_schema_to_public()
    assert _quem_recebeu(time, "suporte_bloqueado") == {DONO, CAIO, DIEGO}
    aviso = _avisos_de(_pessoa(time, DIEGO), "suporte_bloqueado")[0]
    assert aviso.titulo == "Moto Rápida bloqueou o acesso do suporte"
    assert len(_avisos_de(_pessoa(time, DIEGO), "suporte_bloqueado")) == 1


def test_plt_22_frase_curta_da_cobranca_sem_valor():
    """CA-539-10: depois de Paula cobrar a FAT-0003, a atividade diz o código, sem R$."""
    from apps.auditoria.textos import frase_curta

    cobrar: Any = SimpleNamespace(
        acao="fatura_assinatura.cobrar", objeto_codigo="FAT-0003", categoria="financeiro"
    )
    assert frase_curta(cobrar, {}) == "cobrou a fatura FAT-0003"
    sem_codigo: Any = SimpleNamespace(**{**vars(cobrar), "objeto_codigo": ""})
    assert frase_curta(sem_codigo, {}) == "cobrou uma fatura"


# --- Revisão da Segurança no #886 ---


def _access_sem_auth_time(usuario: Usuario) -> str:
    """A rotação da mesma sessão do painel, que não leva `auth_time` (ADR 0032)."""
    from comum.autenticacao import AMR_SENHA_E_CODIGO, emitir_tokens

    with tenant_context(Empresa.objects.get(schema_name="public")):
        refresh = emitir_tokens(usuario, AMR_SENHA_E_CODIGO, tipo="painel")
        rodado = emitir_tokens(usuario, AMR_SENHA_E_CODIGO, sid=int(refresh["sid"]))
    return str(rodado.access_token)


def test_plt_22_atividade_nao_mostra_acao_da_locadora_com_id_igual(time, moto):  # noqa: F811
    """M-1: a Mariana (usuário da empresa, com o `id` de alguém da equipe) cancela a assinatura;
    o `_registrar_nos_dois` grava no `public` com o ator dela, e a atividade da pessoa da equipe
    com o mesmo `id` não mostra o cancelamento. O que a pessoa da equipe fez continua."""
    caio = _pessoa(time, CAIO)
    api = _api(time, CAIO)
    api.patch(EU, {"celular": "85988881234"}, format="json")
    mariana = Ator(tipo=TipoAtor.USUARIO, nome="Mariana Costa", id=caio.pk)
    with usar_ator(mariana):
        services.cancelar_assinatura(moto.recarregar(), "preco_alto")
    connection.set_schema_to_public()
    cancelamento = EventoAuditoria.objects.get(acao="empresa.cancelar")
    assert (cancelamento.ator_id, cancelamento.ator_equipe) == (caio.pk, False)

    atividade = api.get("/api/plataforma/auth/eu/atividade/").json()["resultados"]
    ids = [item["id"] for item in atividade]
    assert cancelamento.pk not in ids
    editar = EventoAuditoria.objects.filter(acao="usuario.editar_meus_dados").last()
    entrar = EventoAuditoria.objects.filter(acao="usuario.entrar", ator_id=caio.pk).last()
    assert editar is not None and editar.ator_equipe is True
    assert entrar is not None and entrar.ator_equipe is True
    assert editar.pk in ids and entrar.pk in ids


def test_plt_22_troca_de_aparelho_recusa_sem_2_etapas_recentes_e_com_pre_2fa(time):
    """B-1: `configurar` com access sem 2 etapas recentes dá 403 `2fa_recente`; `ativar` com o
    `token_pre_2fa` dá 409 para quem já tem autenticador e 401 para quem não tem."""
    from comum.autenticacao import emitir_pre_2fa

    dono = _pessoa(time, DONO)
    antiga = cliente(HOST_PLATAFORMA, _access_sem_auth_time(dono))
    resposta = antiga.post("/api/plataforma/auth/2fa/configurar/")
    assert resposta.status_code == 403
    assert resposta.json()["codigo"] == "2fa_recente"
    assert (
        resposta.json()["mensagem"] == "Confirme o código do autenticador para trocar o aparelho."
    )

    ativar = "/api/plataforma/auth/2fa/ativar/"
    com_autenticador = cliente(HOST_PLATAFORMA, str(emitir_pre_2fa(dono)))
    assert com_autenticador.post(ativar, {"codigo": "123456"}).status_code == 409

    novo = Usuario.objects.create_user(
        "novo@girolocadoras.com.br", SENHA, nome="Nova Pessoa", funcao_plataforma="suporte"
    )
    sem_autenticador = cliente(HOST_PLATAFORMA, str(emitir_pre_2fa(novo)))
    assert sem_autenticador.post(ativar, {"codigo": "123456"}).status_code == 401


def test_plt_22_encerrar_so_a_sessao_que_a_lista_mostra(time):
    """B-2: uma sessão que não é do painel não aparece na lista e não se encerra por `id`."""
    from comum.autenticacao import AMR_SENHA_E_CODIGO, emitir_tokens

    dono = _pessoa(time, DONO)
    api = _api(time, DONO)
    with tenant_context(Empresa.objects.get(schema_name="public")):
        outra = int(emitir_tokens(dono, AMR_SENHA_E_CODIGO, tipo="desktop")["sid"])
    ids = [s["id"] for s in api.get("/api/plataforma/auth/sessoes/").json()["resultados"]]
    assert outra not in ids
    assert api.post(f"/api/plataforma/auth/sessoes/{outra}/encerrar/").status_code == 404
