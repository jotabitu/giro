"""T-525 L1 · O seed das 5 empresas da plataforma sobrevive às tarefas diárias (`PLT-01`,
`PLT-02`, `PLT-10`, `PLT-14`).

Caso dos dados de teste ("Indicadores da plataforma em 07 out" e "Visão geral da plataforma em 07
out"): com o worker e o beat ligados, as tarefas diárias rodam todo dia, e o seed tem de chegar a
07 out no estado que a regra manda, não no que ficou gravado. Pedalada `ativa` (faturas de 17 ago
e 17 set pagas), Roda Vida `inadimplente` (fatura de 01 out sem pagamento), Vento Sul e Estrada
Fácil ainda no teste, Moto Rápida em teste. Receita R$ 290,00, 2 pagantes, 3 em teste, 1
inadimplente, funil 3 → 1 → 1 → 1 → 1.
"""

from datetime import date
from typing import Any

import pytest
from django.db import connection
from django.utils import timezone

from apps.auditoria.models import EventoAuditoria
from apps.contas.models import Usuario
from apps.plataforma import selectors
from apps.plataforma.models import Empresa, FaturaAssinatura
from apps.plataforma.tasks import (
    aut_13_regua_assinatura,
    plataforma_gerar_faturas,
    plataforma_virar_estados,
)
from comum.models import WebhookRecebido

from .test_t127_seed import _seed_do_modulo, semeado  # noqa: F401 - fixtures

ESTADOS_DE_07_OUT = {
    "motorapida": "em_teste",
    "pedalada": "ativa",
    "rodavida": "inadimplente",
    "ventosul": "em_teste",
    "estradafacil": "em_teste",
}


@pytest.fixture
def plataforma(semeado: Any, relogio: Any) -> Any:  # noqa: F811
    relogio.em("2026-10-07 12:00")
    connection.set_schema_to_public()
    # As empresas A e B do conftest não são empresas do caso: a Visão geral só conta as prontas.
    Empresa.objects.filter(schema_name__in=("empresa_a", "empresa_b")).update(schema_pronto_em=None)
    return relogio


def _estados() -> dict[str, str]:
    return dict(Empresa.objects.exclude(subdominio=None).values_list("subdominio", "status"))


def _faturas(subdominio: str) -> list[tuple[str, str, str, int]]:
    faturas = FaturaAssinatura.objects.filter(empresa__subdominio=subdominio).order_by("vencimento")
    return [(f.codigo, f.vencimento.isoformat(), f.status, f.valor_centavos) for f in faturas]


def test_plt_10_seed_estados_de_07_out(plataforma: Any) -> None:
    """Os estados saem da história pelos serviços; ninguém foi gravado direto (T-138)."""
    assert _estados() == ESTADOS_DE_07_OUT
    teste = {
        e.subdominio: (e.teste_inicio, e.teste_fim)
        for e in Empresa.objects.exclude(subdominio=None)
    }
    assert teste["pedalada"] == (date(2026, 8, 2), date(2026, 8, 16))
    assert teste["rodavida"] == (date(2026, 7, 17), date(2026, 7, 31))
    assert teste["ventosul"] == (date(2026, 10, 2), date(2026, 10, 16))
    assert teste["estradafacil"] == (date(2026, 9, 30), date(2026, 10, 14))


def test_plt_01_seed_faturas_das_empresas_da_plataforma(plataforma: Any) -> None:
    """PLT-01: a 1ª fatura vence no dia seguinte ao fim do teste, e as seguintes no mesmo dia
    (PLT-02: a de 17 out ainda não nasceu, nasce 5 dias antes, em 12 out)."""
    assert _faturas("pedalada") == [
        ("FAT-0001", "2026-08-17", "paga", 13000),
        ("FAT-0002", "2026-09-17", "paga", 13000),
    ]
    assert _faturas("rodavida") == [
        ("FAT-0001", "2026-08-01", "paga", 16000),
        ("FAT-0002", "2026-09-01", "paga", 16000),
        ("FAT-0003", "2026-10-01", "atrasada", 16000),
    ]
    assert _faturas("ventosul") == [("FAT-0001", "2026-10-17", "aberta", 13000)]
    assert _faturas("estradafacil") == [("FAT-0001", "2026-10-15", "aberta", 16000)]


def test_plt_14_seed_baixas_pelo_webhook_do_parceiro(plataforma: Any) -> None:
    """As 4 faturas pagas entraram pela baixa do aviso da conta principal, com o ator do
    sistema, e nenhuma por gravação direta."""
    pagas = FaturaAssinatura.objects.filter(status="paga")
    assert pagas.count() == 4
    assert all(f.pago_em is not None and f.forma == "boleto" for f in pagas)
    assert all(f.tomador_gravado_em is not None for f in pagas)
    avisos = WebhookRecebido.objects.all()
    assert sorted(avisos.values_list("resultado", flat=True)) == ["baixada"] * 4
    eventos = EventoAuditoria.objects.filter(acao="fatura_assinatura.pagar")
    assert eventos.count() == 4
    assert {(e.regra, e.ator_tipo) for e in eventos} == {("PLT-14", "sistema")}
    # A empresa vira `ativa` pela baixa da 1ª fatura (PLT-02), com o ator do sistema.
    ativas = EventoAuditoria.objects.filter(acao="empresa.ativa")
    assert {e.regra for e in ativas} == {"PLT-02"}
    assert ativas.count() == 2  # Pedalada e Roda Vida
    # A Roda Vida passa a `inadimplente` na virada de 02 out (D+1 do vencimento de 01 out).
    (inadimplente,) = EventoAuditoria.objects.filter(acao="empresa.inadimplente")
    assert timezone.localtime(inadimplente.ocorrido_em).date() == date(2026, 10, 2)


def test_plt_02_tarefas_diarias_ate_07_out_mantem_o_caso(plataforma: Any) -> None:
    """Dia a dia de 03 a 07 out, as 3 tarefas do beat (00:05, 06:00 e 09:00) não mudam o estado
    de nenhuma empresa nem criam ou baixam fatura: o caso sobrevive ao worker ligado."""
    antes = {s: _faturas(s) for s in ESTADOS_DE_07_OUT}
    for dia in range(3, 8):
        plataforma.em(f"2026-10-{dia:02d} 00:05")
        virada = plataforma_virar_estados()
        assert virada["estados"] == {}, (dia, virada)
        plataforma.em(f"2026-10-{dia:02d} 06:00")
        geracao = plataforma_gerar_faturas()
        assert geracao["faturas"] == 0, (dia, geracao)
        plataforma.em(f"2026-10-{dia:02d} 09:00")
        aut_13_regua_assinatura()
    assert _estados() == ESTADOS_DE_07_OUT
    assert {s: _faturas(s) for s in ESTADOS_DE_07_OUT} == antes


def test_plt_10_visao_geral_de_07_out_depois_das_tarefas(plataforma: Any) -> None:
    """Receita R$ 290,00, 2 pagantes, 3 em teste (1 com a 1ª locação), 1 inadimplente sem
    suspensão em 3 dias (o D+15 da Roda Vida é 16 out), 0 cancelamentos, funil 3-1-1-1-1."""
    plataforma.em("2026-10-07 00:05")
    plataforma_virar_estados()
    plataforma.em("2026-10-07 06:00")
    plataforma_gerar_faturas()
    plataforma.em("2026-10-07 12:00")
    dono = Usuario.objects.get(email="dono@giro.example")
    corpo = selectors.visao_geral(dono)
    assert corpo["receita_recorrente"] == {"valor_centavos": 29000, "empresas_pagantes": 2}
    assert corpo["em_teste"] == {"empresas": 3, "com_primeira_locacao": 1}
    assert corpo["inadimplentes"] == {"empresas": 1, "suspendem_em_3_dias": 0}
    assert corpo["cancelamentos"] == {"no_mes": 0, "taxa_percentual": "0.00"}
    assert [e["empresas"] for e in corpo["funil"]["etapas"]] == [3, 1, 1, 1, 1]
    cartoes = {c["codigo"]: (c["empresas"], c["detalhe"]) for c in corpo["precisam_de_voce"]}
    assert cartoes["implantacao_parada"][0] == 2
    assert cartoes["fatura_atrasada"] == (1, None)  # sem a linha "serão suspensas"
    assert cartoes["perto_do_limite"][0] == 1


def test_plt_23_seed_avisos_da_equipe_no_sino(plataforma: Any) -> None:
    """T-539: o sino do painel com avisos de exemplo, hoje e ontem, lidos e não lidos, um
    urgente; rodar o seed de novo não duplica."""
    from apps.plataforma.models import AvisoEquipe
    from seed import avisos_da_equipe

    def do_sino(email: str) -> list[tuple[str, bool, bool]]:
        avisos = AvisoEquipe.objects.filter(destinatario__email=email).order_by("-criado_em")
        return [(a.tipo, a.urgente, a.lida_em is None) for a in avisos]

    dono = do_sino("dono@giro.example")
    assert ("compra_espera", True, True) in dono
    assert ("empresa_nova", False, True) in dono
    assert ("empresa_nova", False, False) in dono
    assert ("fatura_atrasada", False, False) in dono
    assert ("fatura_atrasada", False, True) in do_sino("paula@giro.example")
    assert "empresa_nova" in {a[0] for a in do_sino("caio@giro.example")}
    assert not do_sino("larissa@giro.example")  # convite pendente
    dias = {a.criado_em.date().isoformat() for a in AvisoEquipe.objects.all()}
    assert {"2026-10-06", "2026-10-07"} <= dias

    antes = AvisoEquipe.objects.count()
    avisos_da_equipe.carregar([])
    assert AvisoEquipe.objects.count() == antes
