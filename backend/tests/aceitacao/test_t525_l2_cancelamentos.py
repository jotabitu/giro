"""T-525 leva 2 · PR 3 do backend: Cancelamentos no painel (`docs/api/plataforma.md`,
"Cancelamentos · leva 2"; `docs/qa/criterios/T-525.md`, CA-525-26 e 27; `PLT-06`, `PLT-09`,
`PLT-10`).

Caso dos dados de teste ("Cancelamentos da plataforma em 07 out"): nenhuma empresa `cancelada`
nem com cancelamento marcado; pagantes em 01 out: 2 (Pedalada e Roda Vida). (a) a Pedalada
(`ativa`, teste desde 02 ago, período pago até 16 out) marca o cancelamento com "Faltou alguma
função"; (b) a Roda Vida (`inadimplente`, teste desde 17 jul, pagou agosto e setembro) cancela
com "Preço alto para o meu tamanho"; (c) a Moto Rápida, em teste, marca com "Outro motivo".
"""

from datetime import date, datetime, timedelta
from typing import Any

import pytest
from django.test import override_settings
from django.utils import timezone

from apps.plataforma.cancelamentos import meses_completos
from apps.plataforma.models import Empresa, FaturaAssinatura, FotoMensalPlataforma, Plano

from .conftest import HOST_PLATAFORMA, cliente, entrar

CANCELAMENTOS = "/api/plataforma/cancelamentos/"
TELAS = ["visao_geral", "empresas", "auditoria", "cancelamentos", "cobranca"]


@pytest.fixture(autouse=True)
def _so_as_empresas_do_teste(db: Any) -> None:
    Empresa.objects.filter(schema_name__in=("empresa_a", "empresa_b")).update(schema_pronto_em=None)


_cnpj = iter(range(30_000_000, 99_999_999))


def _empresa(nome: str, status: str, plano: Plano, teste_inicio: date, **campos: Any) -> Empresa:
    numero = next(_cnpj)
    sub = f"x{numero}"
    dados = {
        "schema_name": sub,
        "subdominio": sub,
        "cnpj": f"{numero:08d}000100",
        "nome_exibicao": nome,
        "razao_social": nome,
        "plano": plano,
        "status": status,
        "ciclo": "mensal",
        "preco_contratado_centavos": plano.preco_mensal_centavos,
        "schema_pronto_em": timezone.now(),
        "teste_inicio": teste_inicio,
        "teste_fim": teste_inicio + timedelta(days=14),
        **campos,
    }
    (empresa,) = Empresa.objects.bulk_create([Empresa(**dados)])
    return empresa


def _paga(empresa: Empresa, vencimento: date) -> None:
    assert empresa.plano is not None
    numero = FaturaAssinatura.objects.filter(empresa=empresa).count() + 1
    FaturaAssinatura.objects.bulk_create(
        [
            FaturaAssinatura(
                empresa=empresa,
                numero=numero,
                codigo=f"FAT-{numero:04d}",
                tipo="mensalidade",
                competencia=vencimento.replace(day=1),
                periodo_inicio=vencimento,
                periodo_fim=vencimento + timedelta(days=29),
                plano=empresa.plano,
                ciclo="mensal",
                valor_centavos=empresa.preco_contratado_centavos,
                vencimento=vencimento,
                status="paga",
                pago_em=timezone.make_aware(datetime.combine(vencimento, datetime.min.time())),
            )
        ]
    )


def _seed(planos: dict[str, Plano]) -> dict[str, Empresa]:
    essencial, profissional = planos["Essencial"], planos["Profissional"]
    pedalada = _empresa("Pedalada Motos", "ativa", essencial, date(2026, 8, 2))
    roda = _empresa("Roda Vida Locações", "inadimplente", profissional, date(2026, 7, 17))
    moto = _empresa("Moto Rápida", "em_teste", profissional, date(2026, 10, 7))
    _empresa("Vento Sul", "em_teste", essencial, date(2026, 10, 2))
    _empresa("Estrada Fácil", "em_teste", profissional, date(2026, 9, 30))
    _paga(pedalada, date(2026, 8, 17))
    _paga(pedalada, date(2026, 9, 17))
    _paga(roda, date(2026, 8, 1))
    _paga(roda, date(2026, 9, 1))
    FotoMensalPlataforma.objects.create(
        mes=date(2026, 10, 1),
        empresas_pagantes=2,
        receita_recorrente_centavos=29000,
        tirada_em=timezone.now(),
    )
    return {"pedalada": pedalada, "roda": roda, "moto": moto}


def _marcar(empresa: Empresa, acesso_ate: date, motivo: str) -> None:
    Empresa._base_manager.filter(pk=empresa.pk).update(
        acesso_ate=acesso_ate, motivo_cancelamento=motivo
    )


def _cancelar(empresa: Empresa, em: date, motivo: str) -> None:
    Empresa._base_manager.filter(pk=empresa.pk).update(
        status="cancelada",
        motivo_cancelamento=motivo,
        cancelada_em=timezone.make_aware(datetime.combine(em, datetime.min.time())),
    )


def _tela(equipe: Any, **query: str) -> dict[str, Any]:
    resposta = cliente(HOST_PLATAFORMA, entrar(*equipe["Paula Andrade"])).get(CANCELAMENTOS, query)
    assert resposta.status_code == 200, resposta.content
    corpo: dict[str, Any] = resposta.json()
    return corpo


def _motivos(corpo: dict[str, Any]) -> dict[str, tuple[int, str | None]]:
    return {
        m["codigo"]: (m["empresas"], m["percentual"]) for m in corpo["por_que_cancelam"]["motivos"]
    }


def _faixas(corpo: dict[str, Any]) -> dict[str, tuple[int, str | None]]:
    return {f["faixa"]: (f["empresas"], f["percentual"]) for f in corpo["quando_saem"]["faixas"]}


def test_plt_10_meses_completos():
    assert meses_completos(date(2026, 8, 2), date(2026, 10, 17)) == 2
    assert meses_completos(date(2026, 7, 17), date(2026, 10, 7)) == 2
    assert meses_completos(date(2026, 7, 17), date(2026, 10, 17)) == 3
    assert meses_completos(date(2025, 10, 7), date(2026, 10, 7)) == 12


def test_plt_10_cancelamentos_em_07_out_sem_casos(equipe, planos, relogio, relogio_jwt):
    """CA-525-26: o seed puro: 0,00% (0 de 2), nada saindo, blocos vazios."""
    relogio.em("2026-10-07 09:00")
    _seed(planos)
    corpo = _tela(equipe)
    assert corpo["mes"] == "2026-10-01"
    assert corpo["taxa"] == {"taxa_percentual": "0.00", "cancelamentos": 0, "empresas_pagantes": 2}
    assert corpo["receita_que_sai"] == {"valor_centavos": 0, "empresas": 0}
    assert corpo["saindo"] == []
    assert corpo["por_que_cancelam"]["cancelamentos"] == 0
    assert [m["codigo"] for m in corpo["por_que_cancelam"]["motivos"]] == [
        "preco_alto",
        "faltou_funcao",
        "outro_sistema",
        "fechar_ou_pausar",
        "outro",
    ]
    assert set(_motivos(corpo).values()) == {(0, None)}
    assert set(_faixas(corpo).values()) == {(0, None)}


def test_plt_06_saindo_e_receita_que_sai(equipe, planos, relogio, relogio_jwt):
    """(a) e (c) em 07 out; depois o anual (÷ 12) e a apagada, que não sai na lista."""
    relogio.em("2026-10-07 09:00")
    caso = _seed(planos)
    _marcar(caso["pedalada"], date(2026, 10, 16), "faltou_funcao")
    corpo = _tela(equipe)
    (pedalada,) = corpo["saindo"]
    assert pedalada == {
        "empresa": {"id": caso["pedalada"].pk, "nome_exibicao": "Pedalada Motos"},
        "plano": {"id": planos["Essencial"].pk, "nome": "Essencial"},
        "meses_de_casa": 2,
        "cancela_em": "2026-10-17",
        "rotulo": "Cancela em 17 out",
        "valor_mensal_centavos": 13000,
        "motivo": {"codigo": "faltou_funcao", "rotulo": "Faltou alguma função"},
    }
    assert corpo["receita_que_sai"] == {"valor_centavos": 13000, "empresas": 1}
    assert corpo["taxa"]["taxa_percentual"] == "0.00"

    # (c) a Moto Rápida em teste entra no Saindo com "Em teste", sem mudar a receita.
    _marcar(caso["moto"], date(2026, 10, 21), "outro")
    corpo = _tela(equipe)
    assert [(s["empresa"]["nome_exibicao"], s["rotulo"]) for s in corpo["saindo"]] == [
        ("Pedalada Motos", "Cancela em 17 out"),
        ("Moto Rápida", "Cancela em 22 out"),
    ]
    assert corpo["saindo"][1]["valor_mensal_centavos"] is None
    assert corpo["saindo"][1]["motivo"]["rotulo"] == "Outro motivo"
    assert corpo["receita_que_sai"] == {"valor_centavos": 13000, "empresas": 1}

    anual = _empresa(
        "Anual",
        "ativa",
        planos["Profissional"],
        date(2026, 1, 5),
        ciclo="anual",
        preco_contratado_centavos=160000,
    )
    _marcar(anual, date(2026, 12, 31), "outro_sistema")
    apagada = _empresa(
        "Apagada", "ativa", planos["Essencial"], date(2026, 1, 5), apagada_em=timezone.now()
    )
    _marcar(apagada, date(2026, 12, 31), "outro")
    corpo = _tela(equipe)
    assert len(corpo["saindo"]) == 3
    assert corpo["saindo"][2]["valor_mensal_centavos"] == 13333
    # 130,00 + 1.600,00 ÷ 12 = 263,33
    assert corpo["receita_que_sai"] == {"valor_centavos": 26333, "empresas": 2}


def test_plt_10_cancelamentos_do_mes_e_12_meses(equipe, planos, relogio, relogio_jwt):
    """(a) em 17 out; (b) em 07 out; (a) e (b) juntos; (c) em 22 out não conta (nunca pagou);
    a apagada conta nos 12 meses; faixas por meses completos."""
    relogio.em("2026-10-07 09:00")
    caso = _seed(planos)
    _marcar(caso["pedalada"], date(2026, 10, 16), "faltou_funcao")
    _cancelar(caso["roda"], date(2026, 10, 7), "preco_alto")  # (b), na hora
    corpo = _tela(equipe)
    assert corpo["taxa"] == {"taxa_percentual": "50.00", "cancelamentos": 1, "empresas_pagantes": 2}
    assert [s["empresa"]["nome_exibicao"] for s in corpo["saindo"]] == ["Pedalada Motos"]
    assert corpo["receita_que_sai"]["valor_centavos"] == 13000
    assert _motivos(corpo)["preco_alto"] == (1, "100.00")
    assert _faixas(corpo)["ate_3_meses"] == (1, "100.00")  # 17 jul a 07 out: 2 meses

    # (a) em 17 out, sem a (b): a Pedalada vira `cancelada`.
    Empresa._base_manager.filter(pk=caso["roda"].pk).update(
        status="inadimplente", cancelada_em=None, motivo_cancelamento=""
    )
    relogio.em("2026-10-17 09:00")
    _cancelar(caso["pedalada"], date(2026, 10, 17), "faltou_funcao")
    corpo = _tela(equipe)
    assert corpo["taxa"]["taxa_percentual"] == "50.00"
    assert corpo["saindo"] == []
    assert _motivos(corpo)["faltou_funcao"] == (1, "100.00")
    assert _faixas(corpo) == {
        "ate_3_meses": (1, "100.00"),
        "3_a_12_meses": (0, "0.00"),
        "mais_de_12_meses": (0, "0.00"),
    }

    # (c) em 22 out: nunca pagou, não conta na taxa nem nos blocos.
    relogio.em("2026-10-22 09:00")
    _cancelar(caso["moto"], date(2026, 10, 22), "outro")
    corpo = _tela(equipe)
    assert corpo["taxa"]["cancelamentos"] == 1
    assert corpo["por_que_cancelam"]["cancelamentos"] == 1

    # Apagada conta nos 12 meses; 3 a 11 meses e 12 ou mais; fora dos 12 meses não conta.
    antiga = _empresa("Antiga", "ativa", planos["Essencial"], date(2025, 6, 1))
    _paga(antiga, date(2025, 6, 16))
    _cancelar(antiga, date(2026, 6, 1), "outro_sistema")  # 12 meses completos
    Empresa._base_manager.filter(pk=antiga.pk).update(apagada_em=timezone.now())
    media = _empresa("Média", "ativa", planos["Essencial"], date(2026, 1, 10))
    _paga(media, date(2026, 1, 25))
    _cancelar(media, date(2026, 4, 10), "fechar_ou_pausar")  # 3 meses completos
    fora = _empresa("Fora", "ativa", planos["Essencial"], date(2025, 1, 10))
    _paga(fora, date(2025, 1, 25))
    _cancelar(fora, date(2025, 10, 31), "outro")  # antes de nov 2025
    corpo = _tela(equipe)
    assert corpo["por_que_cancelam"]["cancelamentos"] == 3
    assert _faixas(corpo) == {
        "ate_3_meses": (1, "33.33"),
        "3_a_12_meses": (1, "33.33"),
        "mais_de_12_meses": (1, "33.33"),
    }
    # Pedindo maio: os 12 meses vão de jun 2025 a mai 2026 (a Média, de abril; a Fora, de out
    # 2025); sem foto de maio, a taxa vem `null`.
    maio = _tela(equipe, mes="2026-05")
    assert maio["por_que_cancelam"]["cancelamentos"] == 2
    assert maio["taxa"] == {"taxa_percentual": None, "cancelamentos": 0, "empresas_pagantes": None}


def test_plt_10_mes_fora_do_seletor(equipe, planos, relogio, relogio_jwt):
    relogio.em("2026-10-07 09:00")
    paula = cliente(HOST_PLATAFORMA, entrar(*equipe["Paula Andrade"]))
    for mes in ("2025-10", "2026-11", "2026-13", "outubro"):
        assert paula.get(CANCELAMENTOS, {"mes": mes}).status_code == 400, mes
    assert paula.get(CANCELAMENTOS, {"mes": "2025-11"}).status_code == 200


@override_settings(GIRO_TELAS_PLATAFORMA=TELAS)
def test_plt_09_cancelamentos_so_dono_e_financeiro(equipe, planos, relogio, relogio_jwt):
    """CA-525-27: o Suporte e o Sucesso sem o item e com 403 `PLT-09`."""
    relogio.em("2026-10-07 09:00")
    for nome in ("Diego Santos", "Caio Ribeiro"):
        api = cliente(HOST_PLATAFORMA, entrar(*equipe[nome]))
        recusa = api.get(CANCELAMENTOS)
        assert (recusa.status_code, recusa.json()["codigo"]) == (403, "PLT-09")
        menu = api.get("/api/plataforma/auth/eu/").json()["navegacao"]["menu"]
        chaves = [i["chave"] for g in menu for i in g["itens"]]
        assert "cancelamentos" not in chaves and "cobranca" not in chaves
    dono = cliente(HOST_PLATAFORMA, entrar(*equipe["Você"]))
    assert dono.get(CANCELAMENTOS).status_code == 200


@override_settings(GIRO_TELAS_PLATAFORMA=TELAS)
def test_plt_09_menu_da_leva_2(equipe, planos, relogio, relogio_jwt):
    """O Dono recebe `cancelamentos` (entre `empresas` e o grupo "Finanças") e `cobranca`, com
    os contadores; o de cancelamentos é o `contagens.saindo` de Empresas. Uma pessoa do Sucesso
    não recebe nenhum dos dois."""
    relogio.em("2026-10-07 09:00")
    caso = _seed(planos)
    _marcar(caso["pedalada"], date(2026, 10, 16), "faltou_funcao")
    dono = cliente(HOST_PLATAFORMA, entrar(*equipe["Você"]))
    menu = dono.get("/api/plataforma/auth/eu/").json()["navegacao"]["menu"]
    assert [i["chave"] for i in menu[0]["itens"]] == ["visao_geral", "empresas", "cancelamentos"]
    assert menu[0]["itens"][2] == {
        "chave": "cancelamentos",
        "rotulo": "Cancelamentos",
        "contador": "cancelamentos",
    }
    assert (menu[1]["grupo"], menu[1]["itens"][0]["chave"]) == ("Finanças", "cobranca")
    contadores = dono.get("/api/plataforma/contadores/").json()["contadores"]
    assert (contadores["cancelamentos"], contadores["cobranca"]) == (1, 0)
    sucesso = cliente(HOST_PLATAFORMA, entrar(*equipe["Caio Ribeiro"]))
    menu = sucesso.get("/api/plataforma/auth/eu/").json()["navegacao"]["menu"]
    chaves = [i["chave"] for g in menu for i in g["itens"]]
    assert "cancelamentos" not in chaves and "cobranca" not in chaves
