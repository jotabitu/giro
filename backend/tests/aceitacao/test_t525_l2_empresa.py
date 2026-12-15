"""T-525 leva 2 · PR 1 do backend: ações sobre a empresa e criar empresa pelo painel
(`docs/api/plataforma.md`, "Painel da plataforma · leva 2", "Ações sobre a empresa" e "POST
empresas/"; `docs/qa/criterios/T-525.md`, CA-525-04 a 08 e 12 a 21).

Seed Moto Rápida (`dados-de-teste.md`): Profissional mensal, teste de 07 a 21 out 2026, FAT-0001
de R$ 160,00 vencendo em 22 out, 86 veículos e 5 usuários. Equipe: Você (Dono), Diego Santos
(Suporte), Paula Andrade (Financeiro) e Caio Ribeiro (Sucesso).
"""

from collections.abc import Iterator
from datetime import date, timedelta
from typing import Any

import pytest
from django.core import mail
from django.db import connection, transaction
from django.utils import timezone

from apps.auditoria.models import EventoAuditoria
from apps.plataforma import compra, services, tasks
from apps.plataforma.models import (
    Empresa,
    FaturaAssinatura,
    Origem,
    PedidoCompra,
    StatusPedidoCompra,
)
from comum.estados import transicionar
from integracoes.pagamentos import falso as pagamentos

from .conftest import HOST_PLATAFORMA, cliente, entrar
from .test_t185_assinatura import MotoRapida
from .test_t525_l1_painel import _login, _renovar

EMPRESAS = "/api/plataforma/empresas/"
CNPJ_NOVO = "11222333000181"


@pytest.fixture
def moto(criar_empresa, relogio, relogio_jwt) -> Iterator[MotoRapida]:
    relogio.em("2026-10-07 09:00")
    pagamentos.limpar()
    yield MotoRapida(criar_empresa())
    pagamentos.limpar()


def _api(equipe: Any, nome: str) -> Any:
    return cliente(HOST_PLATAFORMA, entrar(*equipe[nome]))


def _rota(moto: MotoRapida, acao: str = "") -> str:
    return f"{EMPRESAS}{moto.empresa.pk}/{acao + '/' if acao else ''}"


def _post(api: Any, rota: str, corpo: dict[str, Any], capturar: Any) -> Any:
    with capturar(execute=True):
        resposta = api.post(rota, corpo, format="json")
    connection.set_schema_to_public()
    return resposta


def _eventos(acao: str) -> list[EventoAuditoria]:
    return list(EventoAuditoria.objects.filter(acao=acao).order_by("id"))


def _atrasar_fat_0001(moto: MotoRapida) -> None:
    FaturaAssinatura._base_manager.filter(empresa=moto.empresa, codigo="FAT-0001").update(
        status="atrasada"
    )


def _voltar_ao_pagar(moto: MotoRapida, hoje: date) -> bool:
    with transaction.atomic():
        empresa = services._empresa_travada(moto.empresa)
        return services.voltar_a_ativa_ao_pagar(empresa, hoje)


# --- Estender o teste (PLT-18) ---


def test_plt_18_estender_teste(moto, equipe, relogio, django_capture_on_commit_callbacks, settings):
    """CA-525-07 e 18: em 18 out, +7 dias leva o teste a 28 out e a FAT-0001 a 29 out; a
    cobrança já emitida (17 out) é cancelada no parceiro e sai de novo pela emissão de 24 out.
    Uma segunda extensão, de 3 dias, leva a 31 out e a FAT-0001 a 01 nov."""
    FaturaAssinatura._base_manager.filter(empresa=moto.empresa, codigo="FAT-0001").update(
        cobranca_externa_id="cob-antiga", cobranca_tipo="boleto"
    )
    relogio.em("2026-10-18 10:00")
    caio = _api(equipe, "Caio Ribeiro")
    opcoes = caio.get(_rota(moto, "estender-teste")).json()
    assert [
        (o["dias"], o["novo_fim"], o["primeira_fatura"]["vencimento"]) for o in opcoes["opcoes"]
    ] == [
        (3, "2026-10-24", "2026-10-25"),
        (7, "2026-10-28", "2026-10-29"),
        (14, "2026-11-04", "2026-11-05"),
    ]
    sem_detalhe = caio.post(
        _rota(moto, "estender-teste"), {"dias": 7, "motivo": "esperando_dados"}, format="json"
    )
    assert sem_detalhe.status_code == 400
    mail.outbox.clear()
    corpo = {"dias": 7, "motivo": "esperando_dados", "detalhe": "Planilha de clientes atrasada."}
    feito = _post(caio, _rota(moto, "estender-teste"), corpo, django_capture_on_commit_callbacks)
    assert feito.status_code == 200, feito.content
    assert feito.json()["teste"]["fim"] == "2026-10-28"
    fatura = moto.fatura("FAT-0001")
    assert (fatura.vencimento, fatura.valor_centavos) == (date(2026, 10, 29), 16000)
    assert (fatura.periodo_inicio, fatura.periodo_fim) == (date(2026, 10, 29), date(2026, 11, 28))
    assert fatura.cobranca_externa_id is None and fatura.cobranca_anterior_id is None
    assert moto.recarregar().dia_vencimento == 29
    (email,) = [m for m in mail.outbox if m.subject == "O teste do Giro foi estendido"]
    assert email.body == (
        "O teste grátis da empresa Moto Rápida vai até 28 out. "
        "A 1ª fatura, de R$ 160,00, vence em 29 out."
    )
    assert "Planilha" not in email.body
    assert {e.regra for e in _eventos("empresa.estender_teste")} == {"PLT-18"}
    assert len(_eventos("empresa.estender_teste")) == 1
    with services.no_schema_da_empresa(moto.empresa):
        assert len(_eventos("empresa.estender_teste")) == 1  # o mesmo fato na empresa

    corpo = {"dias": 3, "motivo": "pedido_comercial", "detalhe": "Mais uns dias."}
    assert _post(caio, _rota(moto, "estender-teste"), corpo, django_capture_on_commit_callbacks)
    fatura = moto.fatura("FAT-0001")
    assert (moto.recarregar().teste_fim, fatura.vencimento) == (
        date(2026, 10, 31),
        date(2026, 11, 1),
    )


def test_plt_18_quem_nao_estende(moto, equipe, relogio):
    """CA-525-08: Financeiro e Suporte recebem 403 `PLT-09`; com a FAT-0001 paga, 409."""
    for nome in ("Paula Andrade", "Diego Santos"):
        recusa = _api(equipe, nome).get(_rota(moto, "estender-teste"))
        assert (recusa.status_code, recusa.json()["codigo"]) == (403, "PLT-09")
    moto.pagar_fat_0001(em="2026-10-10")
    dono = _api(equipe, "Você")
    corpo = {"dias": 3, "motivo": "pedido_comercial", "detalhe": "x"}
    recusa = dono.post(_rota(moto, "estender-teste"), corpo, format="json")
    assert recusa.status_code == 409
    assert recusa.json()["mensagem"] == (
        "Só a empresa em teste, com a 1ª fatura ainda não paga, tem o teste estendido."
    )
    assert dono.get(_rota(moto)).json()["acoes"]["estender_teste"] is False


# --- Suspender e reativar (PLT-17, PLT-06) ---


def test_plt_17_suspender_por_inadimplencia(
    moto, equipe, relogio, django_capture_on_commit_callbacks
):
    """CA-525-04 e 19: a Moto Rápida inadimplente é suspensa em 28 out pelo Financeiro e volta
    a `ativa` na hora ao pagar a FAT-0001."""
    moto.estado(status="inadimplente")
    _atrasar_fat_0001(moto)
    relogio.em("2026-10-28 10:00")
    paula = _api(equipe, "Paula Andrade")
    tela = paula.get(_rota(moto, "suspender")).json()
    assert [m["codigo"] for m in tela["motivos"]] == ["inadimplencia", "uso_indevido"]
    assert tela["confirmacao"] == {"nome": "Moto Rápida"}
    mail.outbox.clear()
    corpo = {
        "motivo": "inadimplencia",
        "detalhe": "Sem resposta.",
        "nome_confirmacao": "moto rápida",
    }
    feito = _post(paula, _rota(moto, "suspender"), corpo, django_capture_on_commit_callbacks)
    assert feito.status_code == 200, feito.content
    detalhe = feito.json()
    assert detalhe["status"] == "suspensa"
    assert detalhe["suspensao"]["motivo"] == "inadimplencia"
    assert detalhe["suspensao"]["rotulo"] == "Inadimplência"
    assert detalhe["reativar_recusa"] == "Receba a fatura em atraso antes de reativar."
    (email,) = [m for m in mail.outbox if "foi suspenso" in m.subject]
    assert email.subject == "O acesso da empresa Moto Rápida ao Giro foi suspenso"
    assert email.body.startswith(
        "O acesso da empresa Moto Rápida ao Giro foi suspenso por falta de pagamento da "
        "FAT-0001. Você continua vendo e exportando os dados. Ao pagar, o acesso volta na hora: "
    )
    assert "Sem resposta" not in email.body
    assert len(_eventos("empresa.suspender")) == 1
    with services.no_schema_da_empresa(moto.empresa):
        assert len(_eventos("empresa.suspender")) == 1
    moto.pagar_fat_0001(em="2026-10-29")
    assert _voltar_ao_pagar(moto, date(2026, 10, 29))
    empresa = moto.recarregar()
    assert (empresa.status, empresa.suspensao_motivo, empresa.suspensa_em) == ("ativa", "", None)


def test_plt_17_uso_indevido_so_volta_por_reativar(
    moto, equipe, relogio, django_capture_on_commit_callbacks
):
    """CA-525-05 e CA-525-21 (b): a ativa suspensa por uso indevido não volta ao pagar; volta a
    `ativa` pelo "Reativar". Suporte e Sucesso recebem 403."""
    moto.pagar_fat_0001()
    moto.estado(status="ativa")
    relogio.em("2026-11-05 10:00")
    for nome in ("Diego Santos", "Caio Ribeiro"):
        assert _api(equipe, nome).get(_rota(moto, "suspender")).status_code == 403
    dono = _api(equipe, "Você")
    corpo = {
        "motivo": "uso_indevido",
        "detalhe": "Revenda do acesso.",
        "nome_confirmacao": "Moto Rápida",
    }
    assert _post(dono, _rota(moto, "suspender"), corpo, django_capture_on_commit_callbacks)
    assert not _voltar_ao_pagar(moto, date(2026, 11, 6))
    assert moto.recarregar().status == "suspensa"
    assert dono.get(_rota(moto)).json()["acoes"]["reativar"] is True
    relogio.em("2026-11-10 10:00")
    dono = _api(equipe, "Você")
    feito = _post(
        dono, _rota(moto, "reativar"), {"motivo": "Resolvido."}, django_capture_on_commit_callbacks
    )
    assert feito.status_code == 200, feito.content
    assert (feito.json()["status"], feito.json()["suspensao"]) == ("ativa", None)
    (evento,) = _eventos("empresa.reativar")
    assert evento.depois["de"] == "suspensa"
    assert FaturaAssinatura.objects.filter(empresa=moto.empresa).count() == 1  # nenhuma nova


def test_plt_17_motivos_e_estados(moto, equipe, relogio):
    """CA-525-06: inadimplência fora da `inadimplente`, 409; a suspensa não se suspende de novo;
    nome errado, 422."""
    dono = _api(equipe, "Você")
    rota = _rota(moto, "suspender")
    assert [m["codigo"] for m in dono.get(rota).json()["motivos"]] == ["uso_indevido"]
    corpo = {"motivo": "inadimplencia", "detalhe": "x", "nome_confirmacao": "Moto Rápida"}
    assert dono.post(rota, corpo, format="json").status_code == 409
    corpo = {"motivo": "uso_indevido", "detalhe": "x", "nome_confirmacao": "Moto Rapida"}
    errado = dono.post(rota, corpo, format="json")
    assert (errado.status_code, errado.json()["codigo"]) == (422, "nome_nao_confere")
    corpo = {"motivo": "pedido_do_cliente", "detalhe": "x", "nome_confirmacao": "Moto Rápida"}
    assert dono.post(rota, corpo, format="json").status_code == 400
    moto.estado(status="suspensa")
    assert dono.get(rota).status_code == 409


def test_plt_17_reativar_a_suspensa(moto, equipe, relogio, django_capture_on_commit_callbacks):
    """CA-525-21 (a) e (c): suspensa por uso indevido em 10 out e reativada em 12 out, volta a
    `em_teste` com o teste e a FAT-0001 como estavam; com fatura atrasada, 409."""
    relogio.em("2026-10-10 10:00")
    dono = _api(equipe, "Você")
    corpo = {"motivo": "uso_indevido", "detalhe": "x", "nome_confirmacao": "Moto Rápida"}
    assert _post(dono, _rota(moto, "suspender"), corpo, django_capture_on_commit_callbacks)
    relogio.em("2026-10-12 10:00")
    dono = _api(equipe, "Você")
    feito = _post(
        dono, _rota(moto, "reativar"), {"motivo": "Ok."}, django_capture_on_commit_callbacks
    )
    assert feito.json()["status"] == "em_teste"
    assert moto.fatura("FAT-0001").vencimento == date(2026, 10, 22)
    moto.estado(status="suspensa", suspensao_motivo="atraso")
    _atrasar_fat_0001(moto)
    recusa = dono.post(_rota(moto, "reativar"), {"motivo": "x"}, format="json")
    assert (recusa.status_code, recusa.json()["codigo"]) == (409, "fatura_em_atraso")
    assert recusa.json()["mensagem"] == "Receba a fatura em atraso antes de reativar."
    for nome in ("Diego Santos", "Caio Ribeiro"):
        resposta = _api(equipe, nome).post(_rota(moto, "reativar"), {"motivo": "x"}, format="json")
        assert resposta.json()["codigo"] == "PLT-09"


def test_plt_17_suspensao_automatica_grava_o_motivo(moto, relogio):
    """O fim do teste sem forma de pagamento suspende com `teste_vencido` (PLT-02, PLT-17)."""
    services.virar_estado_da_empresa(moto.empresa.pk, date(2026, 10, 22))
    empresa = moto.recarregar()
    assert (empresa.status, empresa.suspensao_motivo) == ("suspensa", "teste_vencido")
    assert empresa.suspensa_em is not None


# --- `acoes` do detalhe e 2 etapas recentes ---


def test_plt_09_acoes_do_detalhe_na_leva_2(moto, equipe, relogio):
    def acoes(nome: str) -> dict[str, bool]:
        resultado: dict[str, bool] = _api(equipe, nome).get(_rota(moto)).json()["acoes"]
        return resultado

    assert acoes("Você") == {
        "entrar_como_suporte": True,
        "estender_teste": True,
        "mudar_plano": True,
        "suspender": True,
        "reativar": False,
    }
    assert acoes("Paula Andrade") == {
        "entrar_como_suporte": False,
        "estender_teste": False,
        "mudar_plano": False,
        "suspender": True,
        "reativar": False,
    }
    assert acoes("Caio Ribeiro")["estender_teste"] and not acoes("Caio Ribeiro")["suspender"]
    assert not any(v for k, v in acoes("Diego Santos").items() if k != "entrar_como_suporte")
    moto.estado(status="inadimplente")
    assert acoes("Você")["mudar_plano"] is False and acoes("Você")["suspender"] is True
    moto.estado(status="cancelada", apagar_em=date(2027, 1, 20))
    assert acoes("Você") == {
        "entrar_como_suporte": False,
        "estender_teste": False,
        "mudar_plano": False,
        "suspender": False,
        "reativar": True,
    }


@pytest.mark.parametrize(
    "rota",
    ["estender-teste", "mudar-plano", "suspender", "reativar", "criar"],
)
def test_plt_08_acoes_da_leva_2_pedem_2fa_recente(rota, moto, equipe, relogio):
    """ADR 0046, item 5: os POST que gravam pedem 2 etapas de no máximo 15 minutos.
    `faturas/cobrar-atrasadas/` entra no PR 2."""
    pessoa, dispositivo = equipe["Você"]
    navegador, _ = _login(pessoa, dispositivo)
    relogio.em("2026-10-07 09:16")
    access = _renovar(navegador).json()["access"]
    caminho = EMPRESAS if rota == "criar" else _rota(moto, rota)
    recusa = cliente(HOST_PLATAFORMA, access).post(caminho, {}, format="json")
    assert (recusa.status_code, recusa.json()["codigo"]) == (403, "2fa_recente")


# --- Mudar plano ou ciclo (PLT-04, PLT-11) ---


def test_plt_04_equipe_muda_plano_pelo_painel(
    criar_empresa, equipe, relogio, relogio_jwt, django_capture_on_commit_callbacks
):
    """CA-525-14 e 17: em teste, Essencial para Profissional na hora, sem cobrança: a FAT-0001
    passa de R$ 130,00 a R$ 160,00, e o e-mail sai sem o motivo. A Moto Rápida (86 veículos)
    não cabe no Essencial."""
    relogio.em("2026-10-07 09:00")
    empresa = criar_empresa(plano="Essencial")
    rota = f"{EMPRESAS}{empresa.pk}/mudar-plano/"
    caio = _api(equipe, "Caio Ribeiro")
    tela = caio.get(rota).json()
    assert tela["aviso"] == services.AVISO_NO_TESTE
    assert [p["nome"] for p in tela["planos"]] == ["Essencial", "Profissional"]
    profissional = next(p for p in tela["planos"] if p["nome"] == "Profissional")
    # O cartão Anual: "10 mensalidades pagam 12 meses · R$ 1.600,00 por ano".
    assert (profissional["meses_cobrados_no_anual"], profissional["preco_centavos"]) == (
        10,
        {"mensal": 16000, "anual": 160000},
    )
    simulado = caio.post(
        rota + "simular/", {"plano_id": profissional["id"], "ciclo": "mensal"}, format="json"
    ).json()
    assert simulado["diferenca_centavos"] == 0
    mail.outbox.clear()
    corpo = {
        "plano_id": profissional["id"],
        "ciclo": "mensal",
        "motivo": "Pediu para testar vendas",
        "confirmar_valor_centavos": 0,
    }
    feito = _post(caio, rota, corpo, django_capture_on_commit_callbacks)
    assert feito.status_code == 200, feito.content
    assert feito.json()["empresa"]["plano"]["nome"] == "Profissional"
    fatura = FaturaAssinatura.objects.get(empresa=empresa, codigo="FAT-0001")
    assert (fatura.valor_centavos, fatura.vencimento) == (16000, date(2026, 10, 22))
    (email,) = [m for m in mail.outbox if "no Giro mudou" in m.subject]
    assert email.subject == "A assinatura da empresa Moto Rápida no Giro mudou"
    assert email.body == (
        "A equipe Giro mudou o plano da empresa Moto Rápida para o Profissional. O teste grátis "
        "continua até 21 out, e a 1ª fatura, de R$ 160,00, vence em 22 out."
    )
    assert "testar vendas" not in email.body
    (evento,) = _eventos("empresa.mudar_plano")
    assert evento.motivo == "Pediu para testar vendas"


def test_plt_04_downgrade_que_nao_cabe(moto, equipe, relogio):
    dono = _api(equipe, "Você")
    tela = dono.get(_rota(moto, "mudar-plano")).json()
    essencial = next(p for p in tela["planos"] if p["nome"] == "Essencial")
    assert essencial["cabe"] is False
    assert essencial["nao_cabe"].startswith("Não cabe: 86 veículos para um limite de 30")
    corpo = {
        "plano_id": essencial["id"],
        "ciclo": "mensal",
        "motivo": "x",
        "confirmar_valor_centavos": 0,
    }
    recusa = dono.post(_rota(moto, "mudar-plano"), corpo, format="json")
    assert (recusa.status_code, recusa.json()["codigo"]) == (422, "PLT-04")


def test_plt_04_equipe_muda_e_desfaz_ciclo_pelo_painel(
    moto, equipe, relogio, django_capture_on_commit_callbacks
):
    """CA-525-16: mensal para anual a partir de 22 nov; escolhendo o mensal de novo, desfaz."""
    dono = _api(equipe, "Você")
    rota = _rota(moto, "mudar-plano")
    plano_id = moto.empresa.plano_id
    corpo = {
        "plano_id": plano_id,
        "ciclo": "anual",
        "motivo": "Pedido",
        "confirmar_valor_centavos": 0,
    }
    feito = _post(dono, rota, corpo, django_capture_on_commit_callbacks)
    assert feito.status_code == 200, feito.content
    assert feito.json()["mensagem"] == "O plano Profissional anual vale a partir de 22 nov."
    tela = dono.get(rota).json()
    assert tela["ciclo_agendado"]["texto"] == "Ciclo anual agendado a partir de 22 nov."
    simulado = dono.post(
        rota + "simular/", {"plano_id": plano_id, "ciclo": "mensal"}, format="json"
    )
    assert simulado.json()["tipo"] == "desfazer_ciclo"
    mail.outbox.clear()
    corpo = {
        "plano_id": plano_id,
        "ciclo": "mensal",
        "motivo": "Desistiu",
        "confirmar_valor_centavos": 0,
    }
    desfeito = _post(dono, rota, corpo, django_capture_on_commit_callbacks)
    assert (
        desfeito.json()["mensagem"]
        == "A mudança para o anual foi desfeita. A empresa continua no mensal."
    )
    assert any(
        m.body.startswith("A mudança da empresa Moto Rápida para o ciclo anual foi desfeita.")
        for m in mail.outbox
    )
    assert _eventos("empresa.mudar_ciclo") and _eventos("empresa.desfazer_ciclo")


def test_plt_11_painel_sem_plano_fora_da_venda(moto, equipe, relogio, planos):
    dono = _api(equipe, "Você")
    corpo = {"plano_id": planos["Completo"].pk, "ciclo": "mensal"}
    recusa = dono.post(_rota(moto, "mudar-plano") + "simular/", corpo, format="json")
    assert recusa.status_code == 400
    assert recusa.json()["campos"]["plano_id"] == ["O plano Completo ainda não está à venda."]


def test_plt_11_planos_trazem_a_venda(equipe, planos, relogio):
    """PLT-11 (leva 2): `GET planos/` diz o que a compra vende; a tela Criar empresa filtra
    por ele. Catálogo da fase 1: Essencial e Profissional; o Completo não."""
    relogio.em("2026-10-07 09:00")
    resposta = _api(equipe, "Você").get("/api/plataforma/planos/")
    assert resposta.status_code == 200
    a_venda = {p["nome"]: p["a_venda"] for p in resposta.json()["resultados"]}
    assert a_venda == {"Essencial": True, "Profissional": True, "Completo": False}


def test_plt_09_quem_nao_muda_plano(moto, equipe, relogio):
    for nome in ("Paula Andrade", "Diego Santos"):
        recusa = _api(equipe, nome).get(_rota(moto, "mudar-plano"))
        assert (recusa.status_code, recusa.json()["codigo"]) == (403, "PLT-09")


# --- Criar empresa pelo painel (PLT-01, PLT-16; ADR 0040, L2-4) ---


def _corpo_da_criacao(planos: Any, **mais: Any) -> dict[str, Any]:
    return {
        "razao_social": "Motos Litoral Ltda",
        "nome_exibicao": "Motos Litoral",
        "cnpj": CNPJ_NOVO,
        "subdominio": "motoslitoral",
        "cidade": "Natal",
        "uf": "RN",
        "plano_id": planos["Profissional"].pk,
        "ciclo": "mensal",
        "administrador": {
            "nome": "Fernanda Lima",
            "email": "fernanda@motoslitoral.com.br",
            "celular": "84998124410",
            "aceita_whatsapp": True,
        },
        **mais,
    }


def test_plt_01_criar_empresa_pelo_painel(
    equipe, planos, relogio, relogio_jwt, monkeypatch, django_capture_on_commit_callbacks
):
    """202 com o pedido `painel`, quem pediu e o momento das 2 etapas; `origem: "compra"` e
    `forma_pagamento` no corpo não mudam nada. A criação fica para a fila `banco`."""
    relogio.em("2026-10-07 09:00")
    enfileirados: list[int] = []
    monkeypatch.setattr(tasks.plataforma_criar_empresa, "delay", enfileirados.append)
    dono = _api(equipe, "Você")
    corpo = _corpo_da_criacao(planos, origem="compra", forma_pagamento="cartao")
    resposta = _post(dono, EMPRESAS, corpo, django_capture_on_commit_callbacks)
    assert resposta.status_code == 202, resposta.content
    pedido = PedidoCompra.objects.get(chave=resposta.json()["pedido"]["chave"])
    assert (pedido.origem, pedido.status, pedido.forma_pagamento) == (Origem.PAINEL, "criando", "")
    assert pedido.solicitado_por_id == equipe["Você"][0].pk and pedido.aceita_whatsapp
    assert pedido.solicitado_verificado_em is not None and enfileirados == [pedido.pk]
    assert not Empresa.objects.filter(subdominio="motoslitoral").exists()
    (evento,) = _eventos("empresa.solicitar_criacao")
    # No public, o aceite vai como `{"alterado": true}` (AUD-08), como na compra pública.
    assert evento.depois["origem"] == "painel" and "aceita_whatsapp" in evento.depois


def test_plt_01_o_que_a_criacao_recusa(moto, equipe, planos, relogio):
    """CA-525-13: Completo fora da venda, endereço em uso, reservado ou fora do formato, CNPJ
    em uso."""
    dono = _api(equipe, "Você")

    def criar(**mais: Any) -> Any:
        return dono.post(EMPRESAS, _corpo_da_criacao(planos, **mais), format="json")

    campos = criar(plano_id=planos["Completo"].pk).json()["campos"]
    assert campos["plano_id"] == ["O plano Completo ainda não está à venda."]
    assert criar(subdominio="admin").json()["campos"]["subdominio"] == [
        "Este endereço não pode ser usado. Escolha outro."
    ]
    assert criar(subdominio="Moto_Rapida").json()["campos"]["subdominio"] == [
        "Use de 3 a 30 letras sem acento, números ou hífen."
    ]
    em_uso = criar(subdominio="motorapida")
    assert (em_uso.status_code, em_uso.json()["codigo"]) == (409, "subdominio_em_uso")
    cnpj = criar(cnpj=moto.empresa.cnpj)
    assert (cnpj.status_code, cnpj.json()["codigo"]) == (409, "cnpj_em_uso")


def test_plt_09_so_o_dono_cria_empresa(equipe, planos, relogio, relogio_jwt):
    relogio.em("2026-10-07 09:00")
    for nome in ("Paula Andrade", "Diego Santos", "Caio Ribeiro"):
        api = _api(equipe, nome)
        assert (
            api.post(EMPRESAS, _corpo_da_criacao(planos), format="json").json()["codigo"]
            == "PLT-09"
        )
        assert (
            api.post(EMPRESAS + "checar-cnpj/", {"cnpj": CNPJ_NOVO}, format="json").status_code
            == 403
        )
    eu = _api(equipe, "Você").get("/api/plataforma/auth/eu/").json()
    pode = eu["pode"] if "pode" in eu else eu["usuario"]["pode"]
    assert pode["criar_empresa"] is True


def test_plt_08_criar_empresa_pede_2fa_recente(equipe, planos, relogio, relogio_jwt):
    relogio.em("2026-10-07 09:00")
    pessoa, dispositivo = equipe["Você"]
    navegador, _ = _login(pessoa, dispositivo)
    relogio.em("2026-10-07 09:20")
    access = _renovar(navegador).json()["access"]
    recusa = cliente(HOST_PLATAFORMA, access).post(
        EMPRESAS, _corpo_da_criacao(planos), format="json"
    )
    assert recusa.json()["codigo"] == "2fa_recente"
    assert not PedidoCompra.objects.filter(origem=Origem.PAINEL).exists()


def _pedido_do_painel(planos: Any, relogio: Any, usuario: Any, **campos: Any) -> PedidoCompra:
    agora = relogio.agora
    dados: dict[str, Any] = {
        "status": StatusPedidoCompra.CONFIRMADO,
        "origem": Origem.PAINEL,
        "solicitado_por_id": usuario.pk,
        "solicitado_verificado_em": agora,
        "solicitado_em": agora,
        "plano": planos["Profissional"],
        "ciclo": "mensal",
        "administrador_nome": "Fernanda Lima",
        "administrador_email": "fernanda@motoslitoral.com.br",
        "cnpj": CNPJ_NOVO,
        "razao_social": "Motos Litoral Ltda",
        "nome_exibicao": "Motos Litoral",
        "subdominio": "motoslitoral",
        "expira_em": agora,
        **campos,
    }
    pedido = PedidoCompra.objects.create(**dados)
    transicionar(pedido, StatusPedidoCompra.CRIANDO, acao="compra.criar_empresa")
    return pedido


@pytest.mark.parametrize("data_simulada", [None, date(2026, 10, 7)])
def test_plt_08_login_com_codigo_ja_vale_como_2fa_recente(equipe, settings, data_simulada):
    """Relógio real (sem o `relogio` dos testes), com e sem `GIRO_DATA_REFERENCIA` (ADR 0021):
    o access do login com código passa nas ações com 2 etapas recentes; o 400 do corpo vazio
    prova que passou da conferência. O access do `renovar` não leva o `auth_time` (ADR 0032) e
    dá 403 `2fa_recente`, que a tela resolve pelo reconfirmar."""
    settings.GIRO_DATA_REFERENCIA = data_simulada
    pessoa, dispositivo = equipe["Você"]
    navegador, access = _login(pessoa, dispositivo)
    logo = cliente(HOST_PLATAFORMA, access).post(EMPRESAS, {}, format="json")
    assert logo.status_code == 400, logo.content
    renovado = _renovar(navegador).json()["access"]
    depois = cliente(HOST_PLATAFORMA, renovado).post(EMPRESAS, {}, format="json")
    assert (depois.status_code, depois.json()["codigo"]) == (403, "2fa_recente")


def test_plt_01_criar_pelo_painel_com_data_simulada(
    equipe, planos, settings, monkeypatch, django_capture_on_commit_callbacks
):
    """ADR 0021: com `GIRO_DATA_REFERENCIA` (QA, homologação), o pedido do painel passa na
    conferência da tarefa. O `auth_time` e o `solicitado_em` são do mesmo `comum.relogio`; o
    `criado_em` é o relógio real e não entra na conta."""
    settings.GIRO_DATA_REFERENCIA = date(2026, 10, 7)
    monkeypatch.setattr(tasks.plataforma_criar_empresa, "delay", lambda pk: None)
    pessoa, dispositivo = equipe["Você"]
    _, access = _login(pessoa, dispositivo)
    resposta = _post(
        cliente(HOST_PLATAFORMA, access),
        EMPRESAS,
        _corpo_da_criacao(planos),
        django_capture_on_commit_callbacks,
    )
    assert resposta.status_code == 202, resposta.content
    pedido = PedidoCompra.objects.get(chave=resposta.json()["pedido"]["chave"])
    assert pedido.solicitado_em is not None and pedido.solicitado_verificado_em is not None
    # A data local: o relógio de referência leva a hora real, e depois das 21h em São Paulo o
    # `.date()` em UTC já seria 08 out (o CI do #901 rodou às 21:09).
    assert timezone.localtime(pedido.solicitado_em).date() == date(2026, 10, 7)
    assert compra._recusa_do_painel(pedido) is None
    assert compra._solicitante_valido(pedido)


def test_plt_01_tarefa_recusa_verificacao_vencida(equipe, planos, relogio):
    """S3: as 2 etapas de mais de 15 minutos antes do pedido: `falhou`, nada criado, evento
    `seguranca` com o motivo e sem dado pessoal."""
    relogio.em("2026-10-07 09:00")
    dono, _ = equipe["Você"]
    vencida = relogio.agora - timedelta(minutes=16)
    pedido = _pedido_do_painel(planos, relogio, dono, solicitado_verificado_em=vencida)
    assert compra.executar_pedido_compra(pedido.pk) == StatusPedidoCompra.FALHOU
    connection.set_schema_to_public()
    assert not Empresa.objects.filter(subdominio="motoslitoral").exists()  # inclui-reserva
    (evento,) = _eventos("compra.solicitante_recusado")
    assert evento.depois == {"pedido_id": pedido.pk, "motivo": "verificacao_vencida"}
    assert evento.categoria == "seguranca"


def test_plt_01_tarefa_recusa_pedido_do_painel_sem_dono_ativo(equipe, planos, relogio):
    relogio.em("2026-10-07 09:00")
    paula, _ = equipe["Paula Andrade"]
    pedido = _pedido_do_painel(planos, relogio, paula)
    assert compra.executar_pedido_compra(pedido.pk) == StatusPedidoCompra.FALHOU
    connection.set_schema_to_public()
    assert _eventos("compra.solicitante_recusado")[-1].depois["motivo"] == "sem_funcao"


def test_plt_01_andamento_do_painel_nao_gera_convite(monkeypatch, moto, equipe, planos, relogio):
    """S1: o pedido `pronto` lido duas vezes pelo painel não cria convite a mais nem grava
    `acesso_entregue_em`; vem o `id` da empresa e não vem `acessar`. Pedido da compra: 404."""
    dono, _ = equipe["Você"]
    pedido = _pedido_do_painel(planos, relogio, dono)
    PedidoCompra._base_manager.filter(pk=pedido.pk).update(
        status="pronto", empresa=moto.empresa, pronto_em=relogio.agora
    )
    chamadas: list[str] = []

    def convite(email: str) -> str:
        chamadas.append(email)
        return "x"

    monkeypatch.setattr(compra, "_LINK_DO_CONVITE", [convite])
    api = _api(equipe, "Você")
    rota = f"{EMPRESAS}pedidos/{pedido.chave}/"
    for _ in range(2):
        andamento = api.get(rota).json()
        assert andamento["status"] == "pronto" and "acessar" not in andamento
        assert andamento["empresa"]["id"] == moto.empresa.pk
    pedido.refresh_from_db()
    assert pedido.acesso_entregue_em is None and chamadas == []
    PedidoCompra.objects.filter(pk=pedido.pk).update(origem=Origem.COMPRA)
    assert api.get(rota).status_code == 404


@pytest.mark.parametrize("origem", [Origem.PAINEL, Origem.ADMIN])
def test_plt_01_rotas_publicas_da_compra_so_leem_pedido_da_compra(
    moto, equipe, planos, relogio, origem, monkeypatch
):
    """Segurança (#818, ALTO): sem login, a chave de um pedido do painel ou do Admin não abre o
    andamento, o confirmar nem o reenviar da compra pública: o mesmo 404, sem convite e sem
    `acesso_entregue_em`. O pedido da compra continua lido normalmente."""
    dono, _ = equipe["Você"]
    pedido = _pedido_do_painel(planos, relogio, dono)
    PedidoCompra._base_manager.filter(pk=pedido.pk).update(
        status="pronto", empresa=moto.empresa, pronto_em=relogio.agora, origem=origem
    )
    chamadas: list[str] = []

    def convite(email: str) -> str:
        chamadas.append(email)
        return "x"

    monkeypatch.setattr(compra, "_LINK_DO_CONVITE", [convite])
    publico = cliente(HOST_PLATAFORMA)
    base = f"/api/publico/compra/pedidos/{pedido.chave}/"
    assert publico.get(base).status_code == 404
    confirmar = publico.post(f"{base}confirmar/", {"codigo": "123456"}, format="json")
    assert confirmar.status_code == 404
    assert publico.post(f"{base}reenviar-codigo/").status_code == 404
    pedido.refresh_from_db()
    assert pedido.acesso_entregue_em is None and chamadas == []

    PedidoCompra._base_manager.filter(pk=pedido.pk).update(origem=Origem.COMPRA)
    assert publico.get(base).json()["status"] == "pronto"


def test_plt_01_checar_empresa_limite_por_usuario(equipe, relogio, relogio_jwt, settings):
    """S2: 30 por minuto por usuário, somando `checar-cnpj/` e `checar-subdominio/`."""
    from django.core.cache import cache

    relogio.em("2026-10-07 09:00")
    cache.clear()
    api = _api(equipe, "Você")
    for _ in range(15):
        assert (
            api.post(
                EMPRESAS + "checar-subdominio/", {"subdominio": "abc"}, format="json"
            ).status_code
            == 200
        )
        assert (
            api.post(EMPRESAS + "checar-cnpj/", {"cnpj": CNPJ_NOVO}, format="json").status_code
            == 200
        )
    excesso = api.post(EMPRESAS + "checar-subdominio/", {"subdominio": "abc"}, format="json")
    assert excesso.status_code == 429 and excesso.has_header("Retry-After")
    cache.clear()
