"""T-525 leva 2 · PR 2 do backend: faturas e cobrança no painel (`docs/api/plataforma.md`,
"Faturas e cobrança · leva 2"; `docs/qa/criterios/T-525.md`, CA-525-22 a 25; `PLT-02`, `PLT-09`,
`PLT-14`, `PLT-19`).

Caso dos dados de teste ("Cobrança da plataforma em 07 out"): Pedalada (Essencial, R$ 130,00)
com FAT-0001 (17 ago) e FAT-0002 (17 set) pagas pelo boleto; Roda Vida (Profissional,
R$ 160,00) com FAT-0001 (01 ago) e FAT-0002 (01 set) pagas e FAT-0003 (01 out) `atrasada`; Vento
Sul FAT-0001 (17 out, R$ 130,00), Estrada Fácil FAT-0001 (15 out) e Moto Rápida FAT-0001
(22 out), `aberta`. O Cobrar usa a Moto Rápida criada pelo serviço (com o schema e a
administradora Mariana, que também é o e-mail de cobrança).
"""

from collections.abc import Iterator
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from django.core import mail
from django.db import connection
from django.test import override_settings
from django.utils import timezone

from apps.auditoria.models import EventoAuditoria
from apps.plataforma import cobranca, services
from apps.plataforma.models import Empresa, FaturaAssinatura, Plano
from integracoes.pagamentos import falso as pagamentos
from integracoes.whatsapp import falso as whatsapp

from .conftest import HOST_PLATAFORMA, cliente, entrar
from .test_t185_assinatura import MotoRapida
from .test_t525_l1_painel import _login, _renovar

FATURAS = "/api/plataforma/faturas/"
LOTE = "/api/plataforma/faturas/cobrar-atrasadas/"
MARIANA = "mariana@motorapida.com.br"
CELULAR = "85999990000"
BOLETO = "https://pagamentos.falso/boleto/pay_viva.pdf"
TELAS = ["visao_geral", "empresas", "auditoria", "cobranca"]


@pytest.fixture(autouse=True)
def _so_as_empresas_do_teste(db: Any) -> None:
    """As empresas A e B do isolamento saem das contas; o rollback do teste as devolve."""
    Empresa.objects.filter(schema_name__in=("empresa_a", "empresa_b")).update(schema_pronto_em=None)


@pytest.fixture
def moto(criar_empresa, relogio, relogio_jwt) -> Iterator[MotoRapida]:
    relogio.em("2026-10-07 09:00")
    pagamentos.limpar()
    whatsapp.caixa_de_saida.clear()
    yield MotoRapida(criar_empresa())
    pagamentos.limpar()
    whatsapp.caixa_de_saida.clear()


def _api(equipe: Any, nome: str) -> Any:
    return cliente(HOST_PLATAFORMA, entrar(*equipe[nome]))


# --- O caso de 07 out, em linhas do `public` (sem schema) ---

_cnpj = iter(range(20_000_000, 99_999_999))


def _empresa(nome: str, status: str, plano: Plano, **campos: Any) -> Empresa:
    numero = next(_cnpj)
    sub = f"c{numero}"
    (empresa,) = Empresa.objects.bulk_create(
        [
            Empresa(
                schema_name=sub,
                subdominio=sub,
                cnpj=f"{numero:08d}000100",
                nome_exibicao=nome,
                razao_social=nome,
                plano=plano,
                status=status,
                ciclo="mensal",
                preco_contratado_centavos=plano.preco_mensal_centavos,
                schema_pronto_em=timezone.now(),
                **campos,
            )
        ]
    )
    return empresa


def _sp(dia: date, hora: int = 12) -> datetime:
    return timezone.make_aware(datetime(dia.year, dia.month, dia.day, hora))


def _fatura(
    empresa: Empresa, numero: int, vencimento: date, status: str, **campos: Any
) -> FaturaAssinatura:
    assert empresa.plano is not None
    fim = (vencimento.replace(day=1) + timedelta(days=32)).replace(day=vencimento.day)
    if status == "paga":
        campos = {"pago_em": _sp(vencimento), "forma": "boleto", **campos}
    (fatura,) = FaturaAssinatura.objects.bulk_create(
        [
            FaturaAssinatura(
                empresa=empresa,
                numero=numero,
                codigo=f"FAT-{numero:04d}",
                tipo="mensalidade",
                competencia=vencimento.replace(day=1),
                periodo_inicio=vencimento,
                periodo_fim=fim - timedelta(days=1),
                plano=empresa.plano,
                ciclo="mensal",
                valor_centavos=empresa.preco_contratado_centavos,
                vencimento=vencimento,
                status=status,
                **campos,
            )
        ]
    )
    return fatura


def _evento(fatura: FaturaAssinatura, acao: str, em: datetime, **depois: Any) -> None:
    EventoAuditoria.objects.create(
        ocorrido_em=em,
        ator_tipo="sistema",
        ator_nome="Sistema",
        acao=acao,
        categoria="financeiro",
        objeto_tipo="faturaassinatura",
        objeto_id=fatura.pk,
        objeto_codigo=fatura.codigo,
        depois=depois,
    )


def _caso_de_07_out(planos: dict[str, Plano]) -> dict[str, Any]:
    essencial, profissional = planos["Essencial"], planos["Profissional"]
    pedalada = _empresa("Pedalada Motos", "ativa", essencial)
    roda = _empresa("Roda Vida Locações", "inadimplente", profissional)
    vento = _empresa("Vento Sul", "em_teste", essencial)
    estrada = _empresa("Estrada Fácil", "em_teste", profissional)
    moto = _empresa("Moto Rápida", "em_teste", profissional)
    _fatura(pedalada, 1, date(2026, 8, 17), "paga")
    fat_0002 = _fatura(pedalada, 2, date(2026, 9, 17), "paga", recibo_url="https://recibo/2")
    _evento(fat_0002, "fatura_assinatura.criar", _sp(date(2026, 9, 12), 9))
    _evento(fat_0002, "fatura_assinatura.pagar", _sp(date(2026, 9, 17)))
    _fatura(roda, 1, date(2026, 8, 1), "paga")
    _fatura(roda, 2, date(2026, 9, 1), "paga")
    fat_0003 = _fatura(roda, 3, date(2026, 10, 1), "atrasada")
    _fatura(vento, 1, date(2026, 10, 17), "aberta")
    _fatura(estrada, 1, date(2026, 10, 15), "aberta")
    _fatura(moto, 1, date(2026, 10, 22), "aberta")
    return {"fat_0002": fat_0002, "fat_0003": fat_0003, "roda": roda}


def _linhas(corpo: dict[str, Any]) -> list[tuple[str, str, int, str, str | None]]:
    return [
        (
            r["codigo"],
            r["empresa"]["nome_exibicao"],
            r["valor_centavos"],
            r["situacao"]["rotulo"],
            r["situacao"]["detalhe"],
        )
        for r in corpo["resultados"]
    ]


@override_settings(GIRO_TELAS_PLATAFORMA=TELAS)
def test_plt_14_cobranca_em_07_out(equipe, planos, relogio, relogio_jwt):
    """CA-525-22: outubro e setembro do caso; o menu "Cobrança das assinaturas" com 1."""
    relogio.em("2026-10-07 09:00")
    caso = _caso_de_07_out(planos)
    paula = _api(equipe, "Paula Andrade")
    outubro = paula.get(FATURAS).json()
    assert outubro["mes"] == "2026-10-01"
    assert outubro["resumo"] == {
        "recebido_centavos": 0,
        "faturas_pagas": 0,
        "faturas_do_mes": 4,
        "em_aberto": 3,
        "atrasadas": 1,
        "suspendem_em_3_dias": 0,  # o D+15 da Roda Vida é 16 out
        "cartao_recusado": 0,
        "nova_tentativa_amanha": 0,
    }
    assert outubro["contagens"] == {"todas": 4, "atrasadas": 1, "abertas": 3, "pagas": 0}
    assert _linhas(outubro) == [
        ("FAT-0003", "Roda Vida Locações", 16000, "6 dias atrasada", None),
        ("FAT-0001", "Estrada Fácil", 16000, "Vence em 8 dias", None),
        ("FAT-0001", "Vento Sul", 13000, "Vence em 10 dias", None),
        ("FAT-0001", "Moto Rápida", 16000, "Vence em 15 dias", None),
    ]
    acoes = [r["acoes"] for r in outubro["resultados"]]
    assert acoes[0] == {"cobrar": True, "recibo": False}
    assert outubro["resultados"][0]["id"] == caso["fat_0003"].pk

    setembro = paula.get(FATURAS, {"mes": "2026-09"}).json()
    assert setembro["resumo"]["recebido_centavos"] == 29000
    assert (setembro["resumo"]["faturas_pagas"], setembro["resumo"]["faturas_do_mes"]) == (2, 2)
    assert setembro["contagens"]["todas"] == 3
    assert [(c, d) for c, _, _, _, d in _linhas(setembro)] == [
        ("FAT-0002", "Paga em 01 set"),
        ("FAT-0002", "Paga em 17 set"),
        ("FAT-0003", None),
    ]
    pedalada = setembro["resultados"][1]
    assert pedalada["acoes"] == {"cobrar": False, "recibo": True}

    abas = {
        aba: len(paula.get(FATURAS, {"aba": aba}).json()["resultados"]) for aba in cobranca.ABAS
    }
    assert abas == {"todas": 4, "atrasadas": 1, "abertas": 3, "pagas": 0}
    # A atrasada aparece também com o mês de setembro; a aba de atrasadas ignora o mês.
    assert len(paula.get(FATURAS, {"aba": "atrasadas", "mes": "2026-08"}).json()["resultados"]) == 1

    # A cancelada só aparece pelo filtro de situação.
    FaturaAssinatura._base_manager.filter(pk=caso["fat_0003"].pk).update(status="cancelada")
    assert "FAT-0003" not in [c for c, *_ in _linhas(paula.get(FATURAS).json())]
    canceladas = paula.get(FATURAS, {"status": "cancelada"}).json()
    assert _linhas(canceladas) == [("FAT-0003", "Roda Vida Locações", 16000, "Cancelada", None)]
    FaturaAssinatura._base_manager.filter(pk=caso["fat_0003"].pk).update(status="atrasada")

    dono = entrar(*equipe["Você"])
    menu = cliente(HOST_PLATAFORMA, dono).get("/api/plataforma/auth/eu/").json()["navegacao"]
    itens = {i["chave"]: i for g in menu["menu"] for i in g["itens"]}
    assert itens["cobranca"]["contador"] == "cobranca"
    contadores = cliente(HOST_PLATAFORMA, dono).get("/api/plataforma/contadores/").json()
    assert contadores["contadores"]["cobranca"] == 1


def test_plt_14_busca_e_filtros(equipe, planos, relogio, relogio_jwt):
    relogio.em("2026-10-07 09:00")
    caso = _caso_de_07_out(planos)
    paula = _api(equipe, "Paula Andrade")
    assert _linhas(paula.get(FATURAS, {"busca": "roda"}).json())[0][0] == "FAT-0003"
    por_empresa = paula.get(FATURAS, {"empresa": caso["roda"].pk, "mes": "2026-09"}).json()
    assert [c for c, *_ in _linhas(por_empresa)] == ["FAT-0002", "FAT-0003"]
    assert paula.get(FATURAS, {"mes": "2026-13"}).status_code == 400
    assert paula.get(FATURAS, {"aba": "outra"}).status_code == 400
    assert paula.get(FATURAS, {"forma": "dinheiro"}).status_code == 400


def test_plt_14_suspende_em_3_dias(equipe, planos, relogio, relogio_jwt):
    """Em 13 out, o D+15 da Roda Vida (16 out) cai em 3 dias: "Suspende em 3 dias"."""
    relogio.em("2026-10-13 09:00")
    _caso_de_07_out(planos)
    corpo = _api(equipe, "Paula Andrade").get(FATURAS).json()
    assert corpo["resumo"]["suspendem_em_3_dias"] == 1
    assert _linhas(corpo)[0][3:] == ("12 dias atrasada", "Suspende em 3 dias")


def test_plt_14_fatura_paga_da_pedalada(equipe, planos, relogio, relogio_jwt):
    """CA-525-23: a FAT-0002 da Pedalada, com o histórico e o recibo, sem "Cobrar"."""
    relogio.em("2026-10-07 09:00")
    caso = _caso_de_07_out(planos)
    corpo = _api(equipe, "Você").get(f"{FATURAS}{caso['fat_0002'].pk}/").json()
    assert corpo["codigo"] == "FAT-0002"
    assert corpo["descricao"] == "Plano Essencial · 17 set a 16 out"
    assert (corpo["valor_centavos"], corpo["status"]) == (13000, "paga")
    assert corpo["situacao"]["rotulo"] == "Paga"
    assert corpo["pagamento"]["forma"] == "boleto"
    assert corpo["pagamento"]["recibo_url"] == "https://recibo/2"
    assert [h["rotulo"] for h in corpo["historico"]] == ["Fatura criada", "Paga pelo boleto"]
    assert corpo["historico"][0]["em"].startswith("2026-09-12")
    assert corpo["acoes"] == {"cobrar": False, "recibo": True}
    assert "desconto" not in corpo


def test_plt_14_fatura_de_empresa_apagada(equipe, planos, relogio, relogio_jwt):
    relogio.em("2026-10-07 09:00")
    caso = _caso_de_07_out(planos)
    roda: Empresa = caso["roda"]
    Empresa._base_manager.filter(pk=roda.pk).update(
        apagada_em=timezone.now(), nome_exibicao="", razao_social=""
    )
    paula = _api(equipe, "Paula Andrade")
    corpo = paula.get(f"{FATURAS}{caso['fat_0003'].pk}/").json()
    assert corpo["empresa"] == {
        "id": roda.pk,
        "nome_exibicao": "Dados apagados",
        "cnpj": roda.cnpj,
        "apagada": True,
    }
    FaturaAssinatura._base_manager.filter(pk=caso["fat_0003"].pk).update(
        tomador_razao_social="Roda Vida Locações Ltda", tomador_cnpj="11222333000181"
    )
    corpo = paula.get(f"{FATURAS}{caso['fat_0003'].pk}/").json()
    assert corpo["empresa"]["nome_exibicao"] == "Roda Vida Locações Ltda"
    assert corpo["empresa"]["cnpj"] == "11222333000181"
    assert paula.get(f"{FATURAS}999999/").status_code == 404


@override_settings(GIRO_TELAS_PLATAFORMA=TELAS)
def test_plt_09_faturas_so_dono_e_financeiro(equipe, planos, relogio, relogio_jwt):
    """O Suporte e o Sucesso não têm o item e recebem 403 `PLT-09` em todas as rotas."""
    relogio.em("2026-10-07 09:00")
    caso = _caso_de_07_out(planos)
    fatura = caso["fat_0003"].pk
    for nome in ("Diego Santos", "Caio Ribeiro"):
        token = entrar(*equipe[nome])
        api = cliente(HOST_PLATAFORMA, token)
        for metodo, rota in (
            ("get", FATURAS),
            ("get", f"{FATURAS}{fatura}/"),
            ("get", f"{FATURAS}{fatura}/cobrar/"),
            ("post", f"{FATURAS}{fatura}/cobrar/"),
            ("get", LOTE),
            ("post", LOTE),
        ):
            resposta = getattr(api, metodo)(rota, format="json")
            assert (resposta.status_code, resposta.json()["codigo"]) == (403, "PLT-09"), rota
        menu = api.get("/api/plataforma/auth/eu/").json()["navegacao"]["menu"]
        assert "cobranca" not in [i["chave"] for g in menu for i in g["itens"]]
    assert _api(equipe, "Paula Andrade").get(FATURAS).status_code == 200


# --- Cobrar (PLT-19) ---


def _atrasar(moto: MotoRapida) -> FaturaAssinatura:
    FaturaAssinatura._base_manager.filter(empresa=moto.empresa, codigo="FAT-0001").update(
        status="atrasada"
    )
    moto.estado(status="inadimplente")
    return moto.fatura("FAT-0001")


def _cobrar(api: Any, fatura: FaturaAssinatura, capturar: Any) -> Any:
    with capturar(execute=True):
        resposta = api.post(f"{FATURAS}{fatura.pk}/cobrar/", format="json")
    connection.set_schema_to_public()
    return resposta


def test_plt_19_cobrar_uma_fatura(moto, equipe, relogio, django_capture_on_commit_callbacks):
    """CA-525-24 e CA-525-09, com a Moto Rápida no lugar da Roda Vida: atrasada há 6 dias, o
    e-mail uma vez só (o de cobrança é o da administradora), sem WhatsApp por falta do aceite;
    a mensagem fixa da `PLT-19`; o envio entra no "Já enviado" sem mudar o vencimento nem os
    marcos; o clique repetido manda uma vez só."""
    aberta = moto.fatura("FAT-0001")
    paula = _api(equipe, "Paula Andrade")
    tela = paula.get(f"{FATURAS}{aberta.pk}/cobrar/").json()
    assert tela["mensagem"].startswith(
        "A fatura FAT-0001 da empresa Moto Rápida, de R$ 160,00, vence em 22 out. Para pagar: "
    )
    assert tela["dias_atraso"] == 0 and tela["suspensao_automatica_em"] is None

    relogio.em("2026-10-28 10:00")
    fatura = _atrasar(moto)
    paula = _api(equipe, "Paula Andrade")
    tela = paula.get(f"{FATURAS}{fatura.pk}/cobrar/").json()
    assert (tela["codigo"], tela["vencimento"], tela["dias_atraso"]) == (
        "FAT-0001",
        "2026-10-22",
        6,
    )
    assert tela["suspensao_automatica_em"] == "2026-11-06"
    assert tela["canais"] == [
        {"canal": "email", "destinatarios": [MARIANA]},
        {
            "canal": "whatsapp",
            "destino": None,
            "vai": False,
            "motivo": "Sem o aceite de mensagens pelo WhatsApp.",
        },
    ]
    link = services.endereco_da_assinatura(moto.empresa)
    texto = (
        "A fatura FAT-0001 da empresa Moto Rápida, de R$ 160,00, venceu em 22 out e ainda não "
        f"foi paga. Para pagar: {link}."
    )
    assert tela["mensagem"] == texto
    assert tela["ja_enviado"] == []

    mail.outbox.clear()
    enviada = _cobrar(paula, fatura, django_capture_on_commit_callbacks)
    assert enviada.status_code == 200, enviada.content
    assert enviada.json()["canais"] == ["email"]
    assert [j["rotulo"] for j in enviada.json()["ja_enviado"]] == [
        "Cobrança enviada por Paula Andrade · e-mail"
    ]
    (email,) = mail.outbox
    assert (email.to, email.subject, email.body) == (
        [MARIANA],
        "Fatura FAT-0001 da assinatura do Giro",
        texto,
    )
    assert whatsapp.caixa_de_saida == []
    (evento,) = EventoAuditoria.objects.filter(acao="fatura_assinatura.cobrar")
    assert (evento.regra, evento.categoria, evento.ator_nome) == (
        "PLT-19",
        "financeiro",
        "Paula Andrade",
    )
    assert evento.depois == {"canais": ["email"], "canal": "painel"}
    fatura = moto.fatura("FAT-0001")
    assert (fatura.vencimento, fatura.status) == (date(2026, 10, 22), "atrasada")
    assert not EventoAuditoria.objects.filter(acao="fatura_assinatura.regua").exists()

    # Tocar duas vezes em seguida manda uma vez só.
    de_novo = _cobrar(paula, fatura, django_capture_on_commit_callbacks)
    assert de_novo.json()["enviado_em"] == enviada.json()["enviado_em"]
    assert len(mail.outbox) == 1
    relogio.em("2026-10-28 10:01:01")
    _cobrar(_api(equipe, "Você"), fatura, django_capture_on_commit_callbacks)
    assert len(mail.outbox) == 2
    historico = _api(equipe, "Você").get(f"{FATURAS}{fatura.pk}/").json()["historico"]
    assert [h["rotulo"] for h in historico][-2:] == [
        "Cobrança enviada por Paula Andrade · e-mail",
        "Cobrança enviada por Você · e-mail",
    ]


def test_plt_19_cobrar_emite_a_cobranca_no_parceiro(
    moto, equipe, relogio, django_capture_on_commit_callbacks
):
    """Com a forma boleto e a fatura ainda sem cobrança, o link é o boleto que o "Pagar" cria."""
    services.escolher_forma_pagamento(moto.recarregar(), "boleto")
    connection.set_schema_to_public()
    fatura = moto.fatura("FAT-0001")
    assert fatura.cobranca_externa_id is None
    mail.outbox.clear()
    enviada = _cobrar(_api(equipe, "Paula Andrade"), fatura, django_capture_on_commit_callbacks)
    assert enviada.status_code == 200, enviada.content
    fatura = moto.fatura("FAT-0001")
    assert fatura.cobranca_boleto_url.startswith("https://pagamentos.falso/boleto/")
    assert mail.outbox[-1].body.endswith(f"Para pagar: {fatura.cobranca_boleto_url}.")


def test_plt_19_paga_ou_cancelada_409(moto, equipe, relogio):
    moto.pagar_fat_0001(em="2026-10-07")
    paula = _api(equipe, "Paula Andrade")
    fatura = moto.fatura("FAT-0001")
    for metodo in ("get", "post"):
        recusa = getattr(paula, metodo)(f"{FATURAS}{fatura.pk}/cobrar/", format="json")
        assert recusa.status_code == 409
        assert recusa.json()["codigo"] == "PLT-19"
        assert recusa.json()["mensagem"] == "Só a fatura aberta ou atrasada pode ser cobrada."
    assert paula.post(f"{FATURAS}999999/cobrar/").status_code == 404


def test_plt_19_cobrar_da_empresa_apagada(
    moto, equipe, relogio, django_capture_on_commit_callbacks
):
    """AUD-08: só o e-mail de cobrança guardado na fatura, sem administradores nem WhatsApp, com
    o link da cobrança viva."""
    fatura = _atrasar(moto)
    FaturaAssinatura._base_manager.filter(pk=fatura.pk).update(
        email_cobranca="financeiro@antiga.example",
        tomador_razao_social="Moto Rápida Ltda",
        cobranca_externa_id="pay_viva",
        cobranca_tipo="boleto",
        cobranca_boleto_url=BOLETO,
    )
    moto.estado(apagada_em=timezone.now(), aceita_whatsapp=True, responsavel_telefone=CELULAR)
    paula = _api(equipe, "Paula Andrade")
    tela = paula.get(f"{FATURAS}{fatura.pk}/cobrar/").json()
    assert tela["canais"][0] == {"canal": "email", "destinatarios": ["financeiro@antiga.example"]}
    assert tela["canais"][1]["vai"] is False and tela["canais"][1]["destino"] is None
    assert "da empresa Moto Rápida Ltda," in tela["mensagem"]
    assert tela["mensagem"].endswith(f"Para pagar: {BOLETO}.")
    mail.outbox.clear()
    assert _cobrar(paula, fatura, django_capture_on_commit_callbacks).status_code == 200
    assert [m.to for m in mail.outbox] == [["financeiro@antiga.example"]]
    assert whatsapp.caixa_de_saida == []


def test_plt_19_apagada_sem_link_409_e_ignorada(
    moto, equipe, relogio, django_capture_on_commit_callbacks
):
    """Padrão (a) do ponto L2-4 (#826): da empresa apagada sem cobrança viva não há link para
    mandar. `acoes.cobrar` `false`, 409 `PLT-19` no GET e no POST, sem evento, e
    `apagada_sem_link` no lote."""
    relogio.em("2026-10-28 10:00")
    fatura = _atrasar(moto)
    FaturaAssinatura._base_manager.filter(pk=fatura.pk).update(
        email_cobranca="financeiro@antiga.example"
    )
    moto.estado(apagada_em=timezone.now())
    paula = _api(equipe, "Paula Andrade")
    assert paula.get(f"{FATURAS}{fatura.pk}/").json()["acoes"]["cobrar"] is False
    (linha,) = paula.get(FATURAS, {"aba": "atrasadas"}).json()["resultados"]
    assert linha["acoes"]["cobrar"] is False
    mail.outbox.clear()
    for metodo in ("get", "post"):
        recusa = getattr(paula, metodo)(f"{FATURAS}{fatura.pk}/cobrar/", format="json")
        assert recusa.status_code == 409
        assert recusa.json()["codigo"] == "PLT-19"
        assert recusa.json()["mensagem"] == (
            "Esta fatura não tem link de pagamento: a empresa foi apagada sem cobrança emitida."
        )
    assert paula.get(LOTE).json()["faturas"][0]["id"] == fatura.pk  # continua atrasada
    lote = _lote(paula, [fatura.pk], django_capture_on_commit_callbacks)
    assert lote.json() == {
        "enviadas": 0,
        "ignoradas": [{"id": fatura.pk, "codigo": "FAT-0001", "motivo": "apagada_sem_link"}],
    }
    assert mail.outbox == []
    assert not EventoAuditoria.objects.filter(acao="fatura_assinatura.cobrar").exists()


def test_plt_02_whatsapp_so_com_aceite(
    moto, equipe, relogio, monkeypatch, django_capture_on_commit_callbacks
):
    """PLT-02: a régua (D0) e o Cobrar só mandam WhatsApp com o aceite e com celular; sem o
    provedor real ligado, o Cobrar não promete o envio."""
    moto.estado(responsavel_telefone=CELULAR, responsavel_nome="Mariana Costa")
    relogio.em("2026-10-22 09:00")
    assert services.regua_da_assinatura() == {"D0": 1}
    assert whatsapp.caixa_de_saida == []  # sem o aceite

    moto.estado(aceita_whatsapp=True)
    fatura = moto.fatura("FAT-0001")
    paula = _api(equipe, "Paula Andrade")
    canal = paula.get(f"{FATURAS}{fatura.pk}/cobrar/").json()["canais"][1]
    assert canal == {
        "canal": "whatsapp",
        "destino": None,
        "vai": False,
        "motivo": "O envio pelo WhatsApp ainda não está ligado.",
    }
    monkeypatch.setattr(cobranca, "provedor_real", lambda: True)
    canal = paula.get(f"{FATURAS}{fatura.pk}/cobrar/").json()["canais"][1]
    assert canal == {
        "canal": "whatsapp",
        "destino": "(85) 99999-0000 · Mariana",
        "vai": True,
        "motivo": None,
    }
    enviada = _cobrar(paula, fatura, django_capture_on_commit_callbacks)
    assert enviada.json()["canais"] == ["email", "whatsapp"]
    (mensagem,) = whatsapp.caixa_de_saida
    assert mensagem.celular == CELULAR
    assert mensagem.texto.startswith("A fatura FAT-0001 da empresa Moto Rápida, de R$ 160,00")

    moto.estado(responsavel_telefone="")
    canal = paula.get(f"{FATURAS}{fatura.pk}/cobrar/").json()["canais"][1]
    assert (canal["vai"], canal["motivo"]) == (False, "Sem celular do responsável.")

    # A régua com o aceite manda o D+3.
    moto.estado(responsavel_telefone=CELULAR, status="inadimplente")
    FaturaAssinatura._base_manager.filter(pk=fatura.pk).update(status="atrasada")
    relogio.em("2026-10-25 09:00")
    assert services.regua_da_assinatura() == {"D+3": 1}
    assert [m.celular for m in whatsapp.caixa_de_saida] == [CELULAR, CELULAR]


def test_plt_02_apagar_tira_o_aceite(moto):
    moto.estado(aceita_whatsapp=True)
    empresa = moto.recarregar()
    services._limpar_publico(empresa)
    assert moto.recarregar().aceita_whatsapp is False


# --- Cobrar todas atrasadas ---


def _lote(api: Any, ids: list[Any], capturar: Any) -> Any:
    with capturar(execute=True):
        resposta = api.post(LOTE, {"faturas": ids}, format="json")
    connection.set_schema_to_public()
    return resposta


def test_plt_19_cobrar_todas_atrasadas(moto, equipe, relogio, django_capture_on_commit_callbacks):
    """CA-525-25 e CA-525-10: 1 fatura atrasada, total R$ 160,00; a aberta nunca entra; repetido
    conta uma vez; o que não existe, o enviado agora e o pago ficam de fora; pede 2 etapas
    recentes."""
    paula = _api(equipe, "Paula Andrade")
    assert paula.get(LOTE).json() == {"faturas": [], "total_centavos": 0}
    aberta = moto.fatura("FAT-0001")
    relogio.em("2026-10-28 10:00")
    paula = _api(equipe, "Paula Andrade")
    recusada = _lote(paula, [aberta.pk], django_capture_on_commit_callbacks)
    assert recusada.json()["ignoradas"] == [
        {"id": aberta.pk, "codigo": None, "motivo": "nao_encontrada"}
    ]

    fatura = _atrasar(moto)
    tela = paula.get(LOTE).json()
    assert tela == {
        "faturas": [
            {
                "id": fatura.pk,
                "codigo": "FAT-0001",
                "empresa": {"id": moto.empresa.pk, "nome_exibicao": "Moto Rápida"},
                "dias_atraso": 6,
                "valor_centavos": 16000,
            }
        ],
        "total_centavos": 16000,
    }
    mail.outbox.clear()
    enviada = _lote(paula, [fatura.pk, fatura.pk, 999999], django_capture_on_commit_callbacks)
    assert enviada.status_code == 202, enviada.content
    assert enviada.json() == {
        "enviadas": 1,
        "ignoradas": [{"id": 999999, "codigo": None, "motivo": "nao_encontrada"}],
    }
    assert [m.subject for m in mail.outbox] == ["Fatura FAT-0001 da assinatura do Giro"]
    (evento,) = EventoAuditoria.objects.filter(acao="fatura_assinatura.cobrar")
    assert (evento.ator_nome, evento.regra) == ("Paula Andrade", "PLT-19")

    de_novo = _lote(paula, [fatura.pk], django_capture_on_commit_callbacks)
    assert de_novo.json()["ignoradas"] == [
        {"id": fatura.pk, "codigo": "FAT-0001", "motivo": "enviada_agora"}
    ]
    moto.pagar_fat_0001(em="2026-10-28")
    relogio.em("2026-10-28 10:05")
    paula = _api(equipe, "Paula Andrade")  # um login novo derruba a sessão anterior
    paga = _lote(paula, [fatura.pk], django_capture_on_commit_callbacks)
    assert paga.json() == {
        "enviadas": 0,
        "ignoradas": [{"id": fatura.pk, "codigo": "FAT-0001", "motivo": "paga"}],
    }

    assert _lote(paula, ["FAT-0001"], django_capture_on_commit_callbacks).status_code == 400
    assert _lote(paula, list(range(1, 202)), django_capture_on_commit_callbacks).status_code == 400

    pessoa, dispositivo = equipe["Paula Andrade"]
    navegador, _ = _login(pessoa, dispositivo)
    relogio.em("2026-10-28 10:21")  # as 2 etapas do login ficaram para trás
    renovada = cliente(HOST_PLATAFORMA, _renovar(navegador).json()["access"])
    recusa = _lote(renovada, [fatura.pk], django_capture_on_commit_callbacks)
    assert (recusa.status_code, recusa.json()["codigo"]) == (403, "2fa_recente")
    assert renovada.post(f"{FATURAS}{fatura.pk}/cobrar/").status_code != 403  # uma só não pede


def test_plt_19_atrasada_paga_entre_a_tela_e_a_tarefa(moto, relogio):
    """A tarefa do lote confere de novo: paga entre o pedido e a tarefa, nada sai."""
    from apps.plataforma.tasks import plataforma_cobrar_fatura

    relogio.em("2026-10-28 10:00")
    fatura = _atrasar(moto)
    moto.pagar_fat_0001(em="2026-10-28")
    mail.outbox.clear()
    ator = {"tipo": "usuario", "nome": "Paula Andrade", "id": 1}
    assert plataforma_cobrar_fatura(fatura.pk, ator) == "ignorada"
    assert mail.outbox == []
