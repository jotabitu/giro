"""T-499 · Seed dos veículos que estavam à venda (`docs/regras/dados-de-teste.md`, caso "Veículos
que estavam à venda em 07 out", T-543 · 6).

Desde a T-543 não há `a_venda`, dias em estoque nem estoque parado (`VEI-18` a `VEI-20`
substituídas): os 12 ficam `disponivel` com o aluguel desativado (`VEI-21`) e o valor de venda. Os
dados de entrada (valores e despesas ligadas) continuam os mesmos.
"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from apps.financeiro.models import Despesa
from apps.veiculos.models import HistoricoStatusVeiculo, Veiculo

from .test_t019_seed_completo import seed  # noqa: F401 - fixture
from .test_t127_seed import _seed_do_modulo, semeado  # noqa: F401 - fixtures


def _centavos(valor: Decimal) -> int:
    return int(valor.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _percentual(parte: int, total: int) -> Decimal:
    return (Decimal(parte) * 100 / Decimal(total)).quantize(Decimal("0.01"), ROUND_HALF_UP)


def _custo(veiculo: Veiculo) -> int:
    """`VEI-13` e `VEI-20`: compra mais as despesas ligadas, sem as `recusada`."""
    despesas = Despesa.objects.filter(veiculo=veiculo).exclude(status="recusada")
    return (veiculo.valor_compra_centavos or 0) + sum(d.valor_centavos for d in despesas)


def _estoque() -> dict[str, Veiculo]:
    """Os 12 só para venda: na frota, com o aluguel desativado e o valor de venda."""
    return {
        v.placa: v
        for v in Veiculo.objects.filter(aluguel_ligado=False, valor_venda_centavos__isnull=False)
    }


def test_ven_01_os_12_que_estavam_a_venda_seed(seed):  # noqa: F811
    estoque = _estoque()
    assert len(estoque) == 12
    assert Veiculo.objects.count() == 86
    assert {v.status for v in estoque.values()} == {"disponivel"}
    assert not HistoricoStatusVeiculo.objects.filter(para="a_venda").exists()


def test_vei_20_dados_de_entrada_do_estoque_seed(seed):  # noqa: F811
    estoque = _estoque()
    biz, cg, factor = estoque["PVE1A07"], estoque["PVF2B18"], estoque["PVG3C29"]
    assert [(v.marca, v.modelo, v.ano_modelo) for v in (biz, cg, factor)] == [
        ("Honda", "Biz 125", 2023),
        ("Honda", "CG 160 Fan", 2023),
        ("Yamaha", "Factor 150", 2023),
    ]
    assert [(v.tipo_veiculo, v.categoria_id) for v in (biz, cg, factor)] == [("moto", None)] * 3
    assert [v.valor_compra_centavos for v in (biz, cg, factor)] == [1120000, 1390000, 1280000]
    assert [v.valor_venda_centavos for v in (biz, cg, factor)] == [1290000, 1550000, 1320000]
    assert all(v.filial.nome == "Filial Centro" for v in (biz, cg, factor))
    # Os outros 9 só para venda não têm valor de compra: "9 veículos sem valor de compra".
    sem_compra = [v for placa, v in estoque.items() if not placa.startswith("PV")]
    assert len(sem_compra) == 9
    assert all(v.valor_compra_centavos is None for v in sem_compra)


def test_vei_20_despesas_ligadas_e_a_recusada_seed(seed):  # noqa: F811
    def valores(placa: str, **filtro: Any) -> list[int]:
        despesas = Despesa.objects.filter(veiculo__placa=placa, **filtro).order_by("data", "id")
        return [d.valor_centavos for d in despesas]

    assert valores("PVE1A07") == [45000]
    assert valores("PVF2B18") == []
    assert sum(valores("PVG3C29", status__in=["a_pagar", "paga", "aguardando_aprovacao"])) == 115000
    recusadas = Despesa.objects.filter(veiculo__placa="PVG3C29", status="recusada")
    assert [d.valor_centavos for d in recusadas] == [60000]
    assert recusadas[0].data == date(2026, 9, 15)
    assert recusadas[0].lancada_por.nome == "João Silva"
    assert recusadas[0].motivo_recusa


def test_vei_20_capital_imobilizado_custo_medio_e_margens_seed(seed):  # noqa: F811
    estoque = _estoque()
    com_compra = [v for v in estoque.values() if v.valor_compra_centavos is not None]
    assert sorted(v.placa for v in com_compra) == ["PVE1A07", "PVF2B18", "PVG3C29"]
    custos = {v.placa: _custo(v) for v in com_compra}
    assert custos == {"PVE1A07": 1165000, "PVF2B18": 1390000, "PVG3C29": 1395000}

    capital = sum(custos.values())
    assert capital == 3950000  # R$ 39.500,00 em 3 veículos
    assert _centavos(Decimal(capital) / len(com_compra)) == 1316667  # R$ 13.166,67

    margens = {v.placa: (v.valor_venda_centavos or 0) - custos[v.placa] for v in com_compra}
    assert margens == {"PVE1A07": 125000, "PVF2B18": 160000, "PVG3C29": -75000}
    assert _percentual(margens["PVE1A07"], 1290000) == Decimal("9.69")
    assert _percentual(margens["PVF2B18"], 1550000) == Decimal("10.32")
    assert _percentual(margens["PVG3C29"], 1320000) == Decimal("-5.68")  # em alerta

    vendas = sum(v.valor_venda_centavos or 0 for v in com_compra)
    assert vendas == 4160000
    assert sum(margens.values()) == 210000  # R$ 2.100,00
    assert _percentual(sum(margens.values()), vendas) == Decimal("5.05")
