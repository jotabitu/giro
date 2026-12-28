"""Contas da venda, sem banco (ADR 0042, item 4; `VEN-02`, `VEN-04`, `FIN-09`).

Módulo puro, como `locacoes.calculo`: recebe números e devolve números. `Decimal` nas contas
intermediárias e `ROUND_HALF_UP` no centavo só no que se grava ou se mostra como linha própria
(`docs/regras-de-negocio.md`, "Dinheiro"). A simulação, a criação, a edição e o pedido de
desconto chamam `calcular` com o preço de tabela copiado do veículo.

Desde a T-544, a entrada + parcelas tem as condições da `VEN-30` (periodicidade, 2 a 1000
parcelas, entrada desde zero, juros da proposta, calcular ou digitar a parcela), sem adicional e
sem caução: a conta é `veiculos.precos.simular_compra`, com a exceção da `VEN-04` dos juros 0
(a parcela para baixo no centavo e a diferença na última).
"""

import calendar
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, ROUND_UP, Decimal, localcontext
from typing import Any

from apps.veiculos import precos

# VEN-02 (decisão do dono de 18 nov 2026): limite fixo da venda; o do veículo vale só na locação.
LIMITE_DESCONTO_PCT = Decimal("5.00")
PARCELAS_MIN, PARCELAS_MAX = 2, 1000  # VEN-04 (T-544, ponto 1B)
CEM = Decimal(100)
UM = Decimal(1)

PERCENTUAL, PRECO_FINAL = "percentual", "preco_final"  # VEN-02 (T-545): `desconto_por`
INFORME_O_PRECO_FINAL = "Informe o preço final."
TROCA_MAIOR = "A troca não pode passar do preço da venda."  # VEN-05

A_VISTA = "a_vista"
ENTRADA_PARCELAS = "entrada_parcelas"
FINANCIAMENTO = "financiamento"
CALCULAR, DIGITAR = "calcular", "digitar"
MODOS = (CALCULAR, DIGITAR)

ACIMA_DO_LIMITE = "Acima de 5% precisa do gerente. Use Pedir aprovação."
FINANCIAMENTO_FORA = "O financiamento ainda não está disponível."
USE_DE_2_A_1000 = "Use de 2 a 1000 parcelas."
ENTRADA_MAIOR = "A entrada tem que ser menor que o preço final."
ENTRADA_MENOR_QUE_A_TROCA = "A entrada não pode ser menor que a troca."
PARCELA_NAO_COBRE = "A parcela não cobre o preço final."
ALERTA_ABAIXO = "Preço final abaixo do que foi pago: o lucro vem só dos juros."
AVISO_JUROS = precos.ALERTA_JUROS  # VEN-30: o mesmo texto nas duas modalidades (ponto 9A)
PRIMEIRO_VENCIMENTO = {  # VEN-04 (ponto 2A): a 1ª um período depois da conclusão
    "diaria": "no dia seguinte à conclusão da venda",
    "semanal": "7 dias depois da conclusão da venda",
    "quinzenal": "14 dias depois da conclusão da venda",
    "mensal": "um mês depois da conclusão da venda",
}
DIAS_DO_PERIODO = {"diaria": 1, "semanal": 7, "quinzenal": 14}  # quinzenal = 14 dias (VEN-30)
# USR-09 (ponto 7A): o custo, o lucro e a margem só para quem vê o valor de compra.
CAMPOS_DE_CUSTO = (
    "pago_na_moto_centavos",
    "lucro_centavos",
    "margem_sobre_pago_pct",
    "pago_sobre_recebe_pct",
    "lucro_sobre_recebe_pct",
    "sem_custo_compra",
    "venda_abaixo_do_pago",
    "alerta",
)


def arredondar(valor: Decimal) -> int:
    """Para o centavo, com meio centavo para cima."""
    return int(valor.quantize(UM, rounding=ROUND_HALF_UP))


def pmt(saldo: Decimal, taxa: Decimal, parcelas: int) -> Decimal:
    """A mesma conta da `VEI-16` (`veiculos.precos.pmt`, módulo puro): sem arredondar."""
    return precos.pmt(taxa, parcelas, saldo)


def juros_ao_ano(juros_mes_pct: Decimal) -> Decimal:
    """`VEN-15` (CDC art. 52): (1 + juros ao mês) ^ 12 − 1, 2 casas (1,00% → 12,68%)."""
    with localcontext() as contexto:
        contexto.prec = 40
        return precos.pct(((UM + Decimal(juros_mes_pct) / CEM) ** 12 - UM) * CEM)


def pct_texto(valor: Decimal) -> str:
    return f"{Decimal(valor):.2f}".replace(".", ",")


def texto_de_confirmar(juros: Decimal) -> str:
    """O texto do botão da confirmação dos juros acima de 1% (`VEN-30`, ponto 9A)."""
    return f"Entendo e confirmo os juros de {pct_texto(juros)}% ao mês"


def limite_efetivo(desconto_aprovado_pct: Decimal | None) -> Decimal:
    """Até o maior desconto já aprovado não se pede de novo (ADR 0042, item 3). Desde a T-545,
    só para o texto: a decisão compara o desconto em reais com o aprovado."""
    return max(LIMITE_DESCONTO_PCT, desconto_aprovado_pct or Decimal(0))


def pct_para_cima(desconto_centavos: int, tabela_centavos: int) -> Decimal:
    """`VEN-02` (T-545, ponto 2A): o percentual do preço final digitado, com 2 casas para cima,
    para a tela nunca mostrar 5,00% num desconto que pede o gerente (R$ 1.145,01 sobre
    R$ 22.900,00 = 5,00004% → 5,01%)."""
    if tabela_centavos <= 0:
        return Decimal("0.00")
    valor = Decimal(desconto_centavos) * CEM / Decimal(tabela_centavos)
    return valor.quantize(Decimal("0.01"), rounding=ROUND_UP)


def acima_do_limite(desconto_centavos: int, tabela_centavos: int) -> bool:
    """`VEN-02` (T-545, ponto 2A): a alçada pela conta exata, em inteiros: o desconto em reais
    acima de 5% do preço de tabela pede o gerente."""
    return desconto_centavos * 100 > tabela_centavos * int(LIMITE_DESCONTO_PCT)


def precisa_aprovacao(
    desconto_pct: Decimal,
    desconto_aprovado_pct: Decimal | None,
    *,
    desconto_centavos: int | None = None,
    tabela_centavos: int | None = None,
    desconto_aprovado_centavos: int | None = None,
    por_preco_final: bool = False,
) -> bool:
    """`VEN-02`, `APR-01`. No percentual, acima de 5%; no preço final, pela conta exata. O que já
    foi aprovado (em reais, T-545) não se pede de novo."""
    if desconto_centavos is None or tabela_centavos is None:
        return desconto_pct > limite_efetivo(desconto_aprovado_pct)
    acima = (
        acima_do_limite(desconto_centavos, tabela_centavos)
        if por_preco_final
        else desconto_pct > LIMITE_DESCONTO_PCT
    )
    if not acima:
        return False
    aprovado = desconto_aprovado_centavos
    if aprovado is None and desconto_aprovado_pct is not None:
        aprovado = arredondar(Decimal(tabela_centavos) * Decimal(desconto_aprovado_pct) / CEM)
    return desconto_centavos > (aprovado or 0)


@dataclass(frozen=True)
class Entrada:
    preco_tabela_centavos: int
    desconto_pct: Decimal = Decimal(0)
    forma: str = ""
    entrada_centavos: int | None = None
    num_parcelas: int | None = None
    juros_pct: Decimal | None = Decimal(0)  # no `calcular`; no `digitar`, saem da bisseção
    comissao_pct: Decimal = Decimal("3.00")
    desconto_aprovado_pct: Decimal | None = None
    troca_centavos: int = 0  # fase 2 (VEN-05): dentro da entrada
    periodicidade: str | None = None  # VEN-04 (T-544)
    modo: str | None = None
    parcela_digitada_centavos: int | None = None
    pago_na_moto_centavos: int | None = None  # VEI-13: o custo (USR-09)
    # VEN-02 (T-545): no `preco_final`, o preço digitado é a fonte, e o `desconto_pct`, ignorado.
    desconto_por: str = PERCENTUAL
    preco_final_digitado_centavos: int | None = None
    desconto_aprovado_centavos: int | None = None  # APR-01 (T-545): o aprovado em reais


@dataclass(frozen=True)
class Parcelamento:
    """A conta da entrada + parcelas (`calculo.parcelamento` de `vendas.md`, T-544)."""

    periodicidade: str
    parcelas: int
    modo: str
    entrada_centavos: int
    financiado_centavos: int
    juros_mes_pct: Decimal
    juros_ano_pct: Decimal
    meses_do_prazo: Decimal
    taxa_periodo_pct: Decimal
    parcela_centavos: int
    ultima_parcela_centavos: int
    total_a_prazo_centavos: int
    juros_no_prazo_centavos: int
    nas_periodicidades: list[dict[str, Any]]
    pede_confirmacao_juros: bool
    pago_na_moto_centavos: int | None
    lucro_centavos: int | None
    margem_sobre_pago_pct: Decimal | None
    pago_sobre_recebe_pct: Decimal | None
    lucro_sobre_recebe_pct: Decimal | None
    sem_custo_compra: bool
    venda_abaixo_do_pago: bool


@dataclass(frozen=True)
class Calculo:
    preco_tabela_centavos: int
    desconto_pct: Decimal
    desconto_centavos: int
    preco_final_centavos: int
    troca_centavos: int
    forma: str
    entrada_centavos: int | None
    saldo_centavos: int
    num_parcelas: int | None
    juros_pct: Decimal
    parcela_centavos: int | None
    ultima_parcela_centavos: int | None
    total_parcelas_centavos: int
    comissao_centavos: int
    precisa_aprovacao: bool
    comissao_pct: Decimal = Decimal("3.00")  # "Comissão Bruna (3%)" (FIN-09, T-503)
    erros: dict[str, list[str]] = field(default_factory=dict)
    # VEN-04 (T-544): o que falta no parcelamento (no `interessado`, ele pode ficar parcial).
    faltam: dict[str, list[str]] = field(default_factory=dict)
    periodicidade: str | None = None
    modo: str | None = None
    parcelamento: Parcelamento | None = None
    parcela_digitada_centavos: int | None = None
    # VEN-02 (T-545): qual dos dois foi digitado e, no ponto 4B, a tabela que sobe (o preço final
    # acima dela, ou a venda sem preço de tabela) e a de antes (nula sem preço).
    desconto_por: str = PERCENTUAL
    preco_tabela_sobe: bool = False
    preco_tabela_antes_centavos: int | None = None

    @property
    def completo(self) -> bool:
        """Forma escolhida e sem erro: dá para enviar a proposta ou pedir o desconto."""
        return self.forma in (A_VISTA, ENTRADA_PARCELAS) and not self.erros and not self.faltam


def _faltam(entrada: Entrada) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """(o que falta, o que está errado) no parcelamento, com as chaves `parcelamento.<campo>`."""
    faltam: dict[str, list[str]] = {}
    erros: dict[str, list[str]] = {}
    if entrada.periodicidade not in precos.PERIODICIDADES:
        faltam["parcelamento.periodicidade"] = ["Escolha a periodicidade."]
    n = entrada.num_parcelas
    if n is None:
        faltam["parcelamento.parcelas"] = [USE_DE_2_A_1000]
    elif not PARCELAS_MIN <= n <= PARCELAS_MAX:
        erros["parcelamento.parcelas"] = [USE_DE_2_A_1000]
    if entrada.modo not in MODOS:
        faltam["parcelamento.modo"] = ["Escolha calcular ou digitar a parcela."]
    elif entrada.modo == CALCULAR:
        if entrada.juros_pct is None:
            faltam["parcelamento.juros_mes_pct"] = ["Informe os juros ao mês, 0 ou mais."]
        elif entrada.juros_pct < 0:
            erros["parcelamento.juros_mes_pct"] = ["Informe os juros ao mês, 0 ou mais."]
    elif not entrada.parcela_digitada_centavos:
        faltam["parcelamento.parcela_centavos"] = ["Informe a parcela."]
    return faltam, erros


def _custo(total: int, final: int, pago: int | None) -> dict[str, Any]:
    """Lucro e margem sobre o pago (`VEN-04`): total a prazo − pago na moto (`VEI-13`)."""
    lucro = None if pago is None else total - pago
    pago_recebe = (
        precos.pct(Decimal(pago) / Decimal(total) * CEM) if pago is not None and total > 0 else None
    )
    return {
        "pago_na_moto_centavos": pago,
        "lucro_centavos": lucro,
        "margem_sobre_pago_pct": (
            precos.pct(Decimal(lucro) / Decimal(pago) * CEM) if lucro is not None and pago else None
        ),
        "pago_sobre_recebe_pct": pago_recebe,
        "lucro_sobre_recebe_pct": CEM - pago_recebe if pago_recebe is not None else None,
        "sem_custo_compra": pago is None,
        "venda_abaixo_do_pago": pago is not None and final < pago,
    }


def _parcelamento(entrada: Entrada, final: int, valor_entrada: int) -> Parcelamento:
    """`VEN-04`: a conta da `VEN-30` sem adicional; com juros 0, `financiado // n` e a diferença
    na última (e na comparação das 4 periodicidades, a parcela para baixo no centavo)."""
    n = int(entrada.num_parcelas or 0)
    periodicidade = str(entrada.periodicidade)
    modo = str(entrada.modo)
    resultado = precos.simular_compra(
        valor_venda=final,
        entrada=valor_entrada,
        parcelas=n,
        periodicidade=periodicidade,
        modo=modo,
        juros_mes_pct=Decimal(entrada.juros_pct or 0),
        parcela_digitada=int(entrada.parcela_digitada_centavos or 0),
        adicional=0,
        pago_na_moto=None,
    )
    financiado = resultado.financiado_centavos
    juros = resultado.juros_mes_pct
    parcela = ultima = resultado.parcela_moto_centavos
    nas = list(resultado.nas_periodicidades)
    if juros == 0:
        nas = [replace(p, parcela_cliente_centavos=financiado // p.parcelas) for p in nas]
        if modo == CALCULAR:
            parcela = financiado // n
            ultima = financiado - parcela * (n - 1)
    total = valor_entrada + parcela * (n - 1) + ultima
    return Parcelamento(
        periodicidade=periodicidade,
        parcelas=n,
        modo=modo,
        entrada_centavos=valor_entrada,
        financiado_centavos=financiado,
        juros_mes_pct=juros,
        juros_ano_pct=juros_ao_ano(juros),
        meses_do_prazo=resultado.meses_do_prazo,
        taxa_periodo_pct=resultado.taxa_periodo_pct,
        parcela_centavos=parcela,
        ultima_parcela_centavos=ultima,
        total_a_prazo_centavos=total,
        juros_no_prazo_centavos=total - final,
        nas_periodicidades=[
            {
                "periodicidade": p.periodicidade,
                "parcelas": p.parcelas,
                "parcela_centavos": p.parcela_cliente_centavos,
            }
            for p in nas
        ],
        pede_confirmacao_juros=juros > precos.JUROS_SEM_CONFIRMACAO_PCT,
        **_custo(total, final, entrada.pago_na_moto_centavos),
    )


def calcular(entrada: Entrada) -> Calculo:
    erros: dict[str, list[str]] = {}
    faltam: dict[str, list[str]] = {}
    tabela = entrada.preco_tabela_centavos
    por_preco_final = entrada.desconto_por == PRECO_FINAL
    sobe = False
    tabela_antes: int | None = None
    troca = entrada.troca_centavos
    if por_preco_final:
        # VEN-02 (T-545, pontos 1A, 2A e 4B): o preço digitado é o gravado, exato.
        final = int(entrada.preco_final_digitado_centavos or 0)
        if final <= 0:
            erros["preco_final_centavos"] = [INFORME_O_PRECO_FINAL]
            final = max(tabela, 0)
        elif troca and final < troca:
            erros["preco_final_centavos"] = [TROCA_MAIOR]
        if final > 0 and (final > tabela or tabela <= 0):
            sobe, tabela_antes, tabela = True, (tabela if tabela > 0 else None), final
        desconto = tabela - final
        pct = pct_para_cima(desconto, tabela)
    else:
        pct = Decimal(entrada.desconto_pct)
        if pct < 0 or pct > CEM:
            erros["desconto_pct"] = ["O desconto vai de 0% a 100%."]
            pct = min(max(pct, Decimal(0)), CEM)
        desconto = arredondar(Decimal(tabela) * pct / CEM)
        final = tabela - desconto
    forma = entrada.forma
    valor_entrada: int | None = entrada.entrada_centavos
    saldo = 0
    n: int | None = None
    parcela: int | None = None
    ultima: int | None = None
    juros = Decimal(0)
    conta: Parcelamento | None = None
    if forma == FINANCIAMENTO:
        erros["forma"] = [FINANCIAMENTO_FORA]  # VEN-18
    elif forma == A_VISTA:
        valor_entrada = final - troca
    elif forma == ENTRADA_PARCELAS:
        # VEN-04 (T-544): a entrada ausente vale 0; a troca está dentro dela (VEN-05).
        valor_entrada = int(entrada.entrada_centavos or 0)
        n = entrada.num_parcelas
        juros = Decimal(entrada.juros_pct or 0)
        faltam, erros_do_parcelamento = _faltam(entrada)
        erros.update(erros_do_parcelamento)
        if valor_entrada < 0:
            erros["parcelamento.entrada_centavos"] = ["O valor não pode ser negativo."]
        elif troca and valor_entrada < troca:
            erros["parcelamento.entrada_centavos"] = [ENTRADA_MENOR_QUE_A_TROCA]
        elif valor_entrada >= final:
            erros["parcelamento.entrada_centavos"] = [ENTRADA_MAIOR]
        else:
            saldo = final - valor_entrada
        if not faltam and not erros:
            try:
                conta = _parcelamento(entrada, final, valor_entrada)
            except precos.ParcelaNaoCobre:
                erros["parcelamento.parcela_centavos"] = [PARCELA_NAO_COBRE]
        if conta is not None:
            parcela, ultima, juros = (
                conta.parcela_centavos,
                conta.ultima_parcela_centavos,
                conta.juros_mes_pct,
            )
    total = 0 if parcela is None or ultima is None or n is None else parcela * (n - 1) + ultima
    return Calculo(
        preco_tabela_centavos=tabela,
        desconto_pct=pct,
        desconto_centavos=desconto,
        preco_final_centavos=final,
        troca_centavos=troca,
        forma=forma,
        entrada_centavos=valor_entrada,
        saldo_centavos=saldo,
        num_parcelas=n,
        juros_pct=juros if forma == ENTRADA_PARCELAS else Decimal(0),
        parcela_centavos=parcela,
        ultima_parcela_centavos=ultima,
        total_parcelas_centavos=total,
        comissao_centavos=arredondar(Decimal(final) * Decimal(entrada.comissao_pct) / CEM),
        precisa_aprovacao=precisa_aprovacao(
            pct,
            entrada.desconto_aprovado_pct,
            desconto_centavos=desconto,
            tabela_centavos=tabela,
            desconto_aprovado_centavos=entrada.desconto_aprovado_centavos,
            por_preco_final=por_preco_final,
        ),
        comissao_pct=Decimal(entrada.comissao_pct),
        erros=erros,
        faltam=faltam,
        periodicidade=entrada.periodicidade if forma == ENTRADA_PARCELAS else None,
        modo=entrada.modo if forma == ENTRADA_PARCELAS else None,
        parcelamento=conta,
        parcela_digitada_centavos=(
            entrada.parcela_digitada_centavos if forma == ENTRADA_PARCELAS else None
        ),
        desconto_por=PRECO_FINAL if por_preco_final else PERCENTUAL,
        preco_tabela_sobe=sobe,
        preco_tabela_antes_centavos=tabela_antes,
    )


def parcelamento(conta: Calculo, ve_custo: bool) -> dict[str, Any] | None:
    """`calculo.parcelamento` (`vendas.md`, T-544): nulo fora da entrada + parcelas ou com o
    parcelamento incompleto. O custo, o lucro, a margem e o alerta só para quem vê o custo."""
    p = conta.parcelamento
    if p is None:
        return None
    dados: dict[str, Any] = {
        "periodicidade": p.periodicidade,
        "parcelas": p.parcelas,
        "modo": p.modo,
        "entrada_centavos": p.entrada_centavos,
        "financiado_centavos": p.financiado_centavos,
        "juros_mes_pct": f"{p.juros_mes_pct:.2f}",
        "juros_ano_pct": f"{p.juros_ano_pct:.2f}",
        "meses_do_prazo": f"{p.meses_do_prazo:.2f}",
        "taxa_periodo_pct": f"{p.taxa_periodo_pct:.2f}",
        "parcela_centavos": p.parcela_centavos,
        "ultima_parcela_centavos": p.ultima_parcela_centavos,
        "total_a_prazo_centavos": p.total_a_prazo_centavos,
        "juros_no_prazo_centavos": p.juros_no_prazo_centavos,
        "primeiro_vencimento_texto": PRIMEIRO_VENCIMENTO[p.periodicidade],
        "nas_periodicidades": p.nas_periodicidades,
        "pede_confirmacao_juros": p.pede_confirmacao_juros,
        "confirmacao_juros_texto": (
            texto_de_confirmar(p.juros_mes_pct) if p.pede_confirmacao_juros else None
        ),
        "aviso_juros": AVISO_JUROS if p.pede_confirmacao_juros else None,
    }
    if ve_custo:
        dados.update(
            pago_na_moto_centavos=p.pago_na_moto_centavos,
            lucro_centavos=p.lucro_centavos,
            margem_sobre_pago_pct=_texto_pct(p.margem_sobre_pago_pct),
            pago_sobre_recebe_pct=_texto_pct(p.pago_sobre_recebe_pct),
            lucro_sobre_recebe_pct=_texto_pct(p.lucro_sobre_recebe_pct),
            sem_custo_compra=p.sem_custo_compra,
            venda_abaixo_do_pago=p.venda_abaixo_do_pago,
            alerta=ALERTA_ABAIXO if p.venda_abaixo_do_pago else None,
        )
    return dados


def _texto_pct(valor: Decimal | None) -> str | None:
    return None if valor is None else f"{valor:.2f}"


def _somar_meses(dia: date, meses: int) -> date:
    """O mesmo dia `meses` depois; no mês sem esse dia, o último dia do mês (`VEN-04`)."""
    total = dia.month - 1 + meses
    ano, mes = dia.year + total // 12, total % 12 + 1
    return date(ano, mes, min(dia.day, calendar.monthrange(ano, mes)[1]))


def vencimentos(vendida_em_local: date, parcelas: int, periodicidade: str = "mensal") -> list[date]:
    """`VEN-04` (ponto 2A): a 1ª um período depois do dia em que a venda vira `vendida` (diária,
    no dia seguinte; semanal, 7 dias; quinzenal, 14; mensal, no mesmo dia do mês seguinte, ou no
    último dia do mês sem esse dia), e as outras a cada período."""
    dias = DIAS_DO_PERIODO.get(periodicidade)
    if dias is not None:
        return [vendida_em_local + timedelta(days=dias * i) for i in range(1, parcelas + 1)]
    return [_somar_meses(vendida_em_local, i) for i in range(1, parcelas + 1)]
