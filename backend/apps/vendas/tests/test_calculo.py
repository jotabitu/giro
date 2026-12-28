"""Contas da venda, sem banco (`vendas.calculo`, ADR 0042, item 4).

Os números são os da VEN-0177 (`docs/regras/dados-de-teste.md`): CB 300F, tabela R$ 22.900,00,
desconto de 8%, entrada R$ 5.000,00 e 12 parcelas. Desde a T-544, a entrada + parcelas tem a
periodicidade, o modo da parcela e os juros da proposta (`VEN-04`).
"""

from dataclasses import replace
from datetime import date
from decimal import Decimal

from apps.vendas import calculo

VEN_0177 = calculo.Entrada(
    preco_tabela_centavos=2290000,
    desconto_pct=Decimal("8.00"),
    forma="entrada_parcelas",
    entrada_centavos=500000,
    num_parcelas=12,
    periodicidade="mensal",
    modo="calcular",
)


def _parcelada(**kwargs):
    base = {
        "preco_tabela_centavos": 1000000,
        "forma": "entrada_parcelas",
        "entrada_centavos": 0,
        "num_parcelas": 3,
        "periodicidade": "mensal",
        "modo": "calcular",
    }
    return calculo.Entrada(**{**base, **kwargs})


def test_ven_02_ven_0177_8_pct_21068():
    conta = calculo.calcular(VEN_0177)
    assert conta.desconto_centavos == 183200
    assert conta.preco_final_centavos == 2106800
    assert conta.precisa_aprovacao is True
    assert conta.erros == {}


def test_ven_04_ven_0177_12_x_1339():
    conta = calculo.calcular(VEN_0177)
    assert conta.saldo_centavos == 1606800
    assert (conta.parcela_centavos, conta.ultima_parcela_centavos) == (133900, 133900)
    assert conta.total_parcelas_centavos == 1606800


def test_fin_09_ven_0177_comissao_63204():
    assert calculo.calcular(VEN_0177).comissao_centavos == 63204


def test_ven_02_ate_5_pct_sem_aprovacao_e_desconto_aprovado_vira_o_limite():
    assert not calculo.calcular(calculo.Entrada(2290000, Decimal("5.00"))).precisa_aprovacao
    assert calculo.calcular(calculo.Entrada(2290000, Decimal("5.01"))).precisa_aprovacao
    aprovado = calculo.Entrada(2290000, Decimal("8.00"), desconto_aprovado_pct=Decimal("8.00"))
    assert not calculo.calcular(aprovado).precisa_aprovacao
    assert calculo.limite_efetivo(Decimal("3.00")) == Decimal("5.00")


def test_ven_02_desconto_arredonda_meio_centavo_para_cima():
    # 12.345 × 2,5% = 308,625 → 309
    assert calculo.calcular(calculo.Entrada(12345, Decimal("2.50"))).desconto_centavos == 309


def test_ven_04_diferenca_dos_centavos_na_ultima_parcela():
    conta = calculo.calcular(_parcelada())
    assert (conta.parcela_centavos, conta.ultima_parcela_centavos) == (333333, 333334)
    assert conta.total_parcelas_centavos == 1000000


def test_ven_04_com_juros_a_parcela_da_tabela_price():
    conta = calculo.calcular(
        calculo.Entrada(
            2290000,
            Decimal("8.00"),
            forma="entrada_parcelas",
            entrada_centavos=500000,
            num_parcelas=12,
            juros_pct=Decimal("1.00"),
            periodicidade="mensal",
            modo="calcular",
        )
    )
    # 16.068,00 × 0,01 ÷ (1 − 1,01^−12) = 1.427,622... → 1.427,62, igual nas 12
    assert (conta.parcela_centavos, conta.ultima_parcela_centavos) == (142762, 142762)
    assert conta.total_parcelas_centavos == 142762 * 12


def test_ven_03_a_vista_entrada_e_o_preco_final():
    conta = calculo.calcular(calculo.Entrada(2290000, Decimal("2.00"), forma="a_vista"))
    assert conta.entrada_centavos == conta.preco_final_centavos == 2244200
    assert (conta.saldo_centavos, conta.num_parcelas, conta.parcela_centavos) == (0, None, None)
    assert conta.completo


def test_ven_04_parcelas_de_2_a_1000_e_entrada_menor_que_o_preco():
    erros = calculo.calcular(_parcelada(num_parcelas=1001)).erros
    assert erros == {"parcelamento.parcelas": ["Use de 2 a 1000 parcelas."]}
    assert calculo.calcular(_parcelada(num_parcelas=1000)).erros == {}
    erros = calculo.calcular(_parcelada(entrada_centavos=1000000)).erros
    assert erros == {
        "parcelamento.entrada_centavos": ["A entrada tem que ser menor que o preço final."]
    }


def test_ven_18_financiamento_recusado():
    conta = calculo.calcular(calculo.Entrada(2290000, forma="financiamento"))
    assert conta.erros == {"forma": ["O financiamento ainda não está disponível."]}
    assert not conta.completo


def test_ven_04_vencimentos_no_mesmo_dia_e_no_fim_do_mes():
    assert calculo.vencimentos(date(2026, 10, 7), 2) == [date(2026, 11, 7), date(2026, 12, 7)]
    assert calculo.vencimentos(date(2026, 1, 31), 3) == [
        date(2026, 2, 28),
        date(2026, 3, 31),
        date(2026, 4, 30),
    ]
    assert calculo.vencimentos(date(2026, 11, 30), 2)[-1] == date(2027, 1, 30)


# --- T-544: a entrada + parcelas com as condições da VEN-30 (`dados-de-teste.md`) ---


def _ven_0177(**kwargs):
    """VEN-0177: preço final R$ 21.068,00, entrada R$ 5.000,00 (financia R$ 16.068,00)."""
    return calculo.calcular(replace(VEN_0177, **kwargs))


def test_ven_04_sem_juros_52_semanais_de_309_e_o_total_e_o_preco_final():
    conta = _ven_0177(num_parcelas=52, periodicidade="semanal")
    p = conta.parcelamento
    assert p is not None
    assert (p.financiado_centavos, p.parcela_centavos, p.ultima_parcela_centavos) == (
        1606800,
        30900,
        30900,
    )
    assert (p.total_a_prazo_centavos, p.juros_no_prazo_centavos) == (2106800, 0)
    assert p.juros_ano_pct == Decimal("0.00")
    assert conta.parcela_centavos == 30900 and conta.total_parcelas_centavos == 1606800


def test_ven_04_um_pct_12_mensais_de_1427_62():
    p = _ven_0177(juros_pct=Decimal("1.00")).parcelamento
    assert p is not None
    assert p.parcela_centavos == p.ultima_parcela_centavos == 142762
    assert (p.total_a_prazo_centavos, p.juros_no_prazo_centavos) == (2213144, 106344)
    assert p.pede_confirmacao_juros is False


def test_ven_04_um_pct_52_semanais_de_328_19():
    p = _ven_0177(num_parcelas=52, periodicidade="semanal", juros_pct=Decimal("1.00")).parcelamento
    assert p is not None
    assert p.parcela_centavos == 32819
    assert (p.total_a_prazo_centavos, p.juros_no_prazo_centavos) == (2206588, 99788)


def test_ven_15_juros_ao_ano_um_pct_e_12_68():
    assert calculo.juros_ao_ano(Decimal("1.00")) == Decimal("12.68")
    p = _ven_0177(juros_pct=Decimal("1.00")).parcelamento
    assert p is not None and p.juros_ano_pct == Decimal("12.68")


def test_ven_04_sem_entrada_parcela_digitada_400_nao_cobre_e_450_pede_confirmacao():
    recusada = _ven_0177(
        entrada_centavos=0,
        num_parcelas=52,
        periodicidade="semanal",
        modo="digitar",
        parcela_digitada_centavos=40000,
    )
    assert recusada.erros == {
        "parcelamento.parcela_centavos": ["A parcela não cobre o preço final."]
    }
    assert recusada.parcelamento is None
    conta = _ven_0177(
        entrada_centavos=0,
        num_parcelas=52,
        periodicidade="semanal",
        modo="digitar",
        parcela_digitada_centavos=45000,
    )
    p = conta.parcelamento
    assert p is not None
    assert (p.financiado_centavos, p.juros_mes_pct) == (2106800, Decimal("1.76"))
    assert (p.total_a_prazo_centavos, p.juros_no_prazo_centavos) == (2340000, 233200)
    assert p.pede_confirmacao_juros is True
    assert conta.juros_pct == Decimal("1.76") and conta.parcela_centavos == 45000
    assert conta.completo


def test_ven_04_entrada_zero_aceita_e_falta_a_periodicidade_no_parcial():
    conta = _ven_0177(entrada_centavos=0)
    assert conta.erros == {} and conta.parcelamento is not None
    assert conta.saldo_centavos == 2106800
    parcial = _ven_0177(periodicidade=None, modo=None)
    assert parcial.erros == {}
    assert set(parcial.faltam) == {"parcelamento.periodicidade", "parcelamento.modo"}
    assert not parcial.completo


def test_ven_04_nas_4_periodicidades_com_juros_0_para_baixo_no_centavo():
    p = _ven_0177().parcelamento
    assert p is not None
    assert {item["periodicidade"]: item["parcela_centavos"] for item in p.nas_periodicidades} == {
        "diaria": 1606800 // 365,
        "semanal": 30900,
        "quinzenal": 61800,
        "mensal": 133900,
    }


def test_usr_09_ven_04_custo_e_alerta_so_para_quem_ve_o_custo():
    conta = _ven_0177(pago_na_moto_centavos=2200000)
    dados = calculo.parcelamento(conta, ve_custo=True)
    assert dados is not None
    assert dados["lucro_centavos"] == 2106800 - 2200000
    assert dados["alerta"] == "Preço final abaixo do que foi pago: o lucro vem só dos juros."
    assert dados["primeiro_vencimento_texto"] == "um mês depois da conclusão da venda"
    sem_custo = calculo.parcelamento(conta, ve_custo=False)
    assert sem_custo is not None
    assert not set(calculo.CAMPOS_DE_CUSTO) & set(sem_custo)


def test_ven_04_vencimentos_em_cada_periodicidade():
    dia = date(2026, 10, 7)
    assert calculo.vencimentos(dia, 2, "diaria") == [date(2026, 10, 8), date(2026, 10, 9)]
    assert calculo.vencimentos(dia, 2, "semanal") == [date(2026, 10, 14), date(2026, 10, 21)]
    assert calculo.vencimentos(dia, 2, "quinzenal") == [date(2026, 10, 21), date(2026, 11, 4)]
    assert calculo.vencimentos(dia, 2, "mensal") == [date(2026, 11, 7), date(2026, 12, 7)]


# --- Preço final digitado (VEN-02, T-545, pontos 1A, 2A e 4B) ---

A_VISTA_0177 = calculo.Entrada(preco_tabela_centavos=2290000, forma="a_vista")


def _pelo_preco(preco: int, **kwargs) -> calculo.Calculo:
    return calculo.calcular(
        replace(
            A_VISTA_0177,
            desconto_por=calculo.PRECO_FINAL,
            preco_final_digitado_centavos=preco,
            **kwargs,
        )
    )


def test_ven_02_pct_para_cima_com_2_casas():
    assert calculo.pct_para_cima(190000, 2290000) == Decimal("8.30")  # 8,2969%
    assert calculo.pct_para_cima(110000, 2290000) == Decimal("4.81")  # 4,8035%
    assert calculo.pct_para_cima(114500, 2290000) == Decimal("5.00")
    assert calculo.pct_para_cima(114501, 2290000) == Decimal("5.01")  # 5,00004%
    assert calculo.pct_para_cima(40000, 1590000) == Decimal("2.52")  # 2,5157%


def test_ven_02_alcada_pela_conta_exata():
    assert not calculo.acima_do_limite(114500, 2290000)
    assert calculo.acima_do_limite(114501, 2290000)


def test_ven_02_preco_final_digitado_e_a_fonte():
    conta = _pelo_preco(2100000)
    assert (conta.preco_final_centavos, conta.desconto_centavos) == (2100000, 190000)
    assert (conta.desconto_pct, conta.desconto_por) == (Decimal("8.30"), "preco_final")
    assert conta.precisa_aprovacao and conta.comissao_centavos == 63000
    # APR-01: o aprovado em reais; R$ 1,00 a mais de desconto pede de novo.
    assert not _pelo_preco(2100000, desconto_aprovado_centavos=190000).precisa_aprovacao
    assert _pelo_preco(2099900, desconto_aprovado_centavos=190000).precisa_aprovacao


def test_ven_02_preco_final_acima_da_tabela_sobe_a_tabela():
    conta = _pelo_preco(2300000)
    assert conta.preco_tabela_sobe and conta.preco_tabela_antes_centavos == 2290000
    assert (conta.preco_tabela_centavos, conta.desconto_centavos) == (2300000, 0)
    assert conta.desconto_pct == Decimal("0.00") and not conta.precisa_aprovacao
    assert conta.comissao_centavos == 69000
    sem_tabela = calculo.calcular(
        calculo.Entrada(
            preco_tabela_centavos=0,
            forma="a_vista",
            desconto_por=calculo.PRECO_FINAL,
            preco_final_digitado_centavos=1248000,
        )
    )
    assert sem_tabela.preco_tabela_sobe and sem_tabela.preco_tabela_antes_centavos is None
    assert sem_tabela.preco_tabela_centavos == 1248000


def test_ven_02_preco_final_zero_e_troca_maior():
    assert _pelo_preco(0).erros == {"preco_final_centavos": ["Informe o preço final."]}
    troca = _pelo_preco(500000, troca_centavos=600000)
    assert troca.erros["preco_final_centavos"] == ["A troca não pode passar do preço da venda."]
