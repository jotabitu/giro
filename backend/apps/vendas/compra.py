"""A locação com intenção de compra na negociação da venda (`VEN-29`, `VEN-30`, T-543).

As condições ficam nos `compra_*` da `Venda` (contrato de `vendas.md`, "Locação com compra na
negociação da venda"). A conta é a da `VEI-16` (`veiculos.precos.simular_compra`), com o preço final
da venda no lugar do valor de venda; aqui só se trocam os textos e se monta o bloco.
"""

from dataclasses import asdict
from decimal import Decimal, InvalidOperation
from typing import Any

from apps.veiculos import precos
from apps.veiculos.models import Veiculo
from comum import relogio
from comum.auditoria import Categoria, auditar
from comum.erros import Conflito, ErroDeValidacao

from .models import Modalidade, Venda

CAMPOS = (
    "periodicidade",
    "parcelas",
    "entrada_centavos",
    "modo",
    "juros_mes_pct",
    "parcela_moto_centavos",
    "adicional_centavos",
    "caucao_centavos",
)
MODOS = ("calcular", "digitar")
USE_AS_CONDICOES = "Na locação com intenção de compra, use as condições da locação."
USE_O_PAGAMENTO = "Na venda normal, use o pagamento."
PARCELA_NAO_COBRE = "A parcela não cobre o preço final."
ENTRADA_MAIOR = "A entrada tem que ser menor que o preço final."
ALERTA_ABAIXO = "Preço final abaixo do que foi pago: o lucro vem só dos juros."
AVISO_JUROS = (
    "Locadora não é financeira: juros acima de 1% ao mês (12% ao ano) pedem confirmação. "
    "Valide o contrato com seu advogado."
)
# USR-09: o custo, o lucro e a margem só para quem vê o valor de compra.
VEEM_CUSTO = frozenset({"administrador", "gerente", "financeiro"})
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
PERIODICIDADE_NO_PLURAL = {
    "diaria": "diárias",
    "semanal": "semanais",
    "quinzenal": "quinzenais",
    "mensal": "mensais",
}


def e_compra(venda: Venda) -> bool:
    return venda.modalidade == Modalidade.LOCACAO_COMPRA


def gravadas(venda: Venda) -> dict[str, Any]:
    """As condições gravadas, com os nomes do contrato (`condicoes_compra`)."""
    return {campo: getattr(venda, f"compra_{campo}") for campo in CAMPOS}


def com_as_novas(venda: Venda, novas: dict[str, Any] | None) -> dict[str, Any]:
    """As gravadas com as mudanças por cima; entrada, adicional e caução ausentes valem 0."""
    juntas = {**gravadas(venda), **{k: v for k, v in (novas or {}).items() if k in CAMPOS}}
    for campo in ("entrada_centavos", "adicional_centavos", "caucao_centavos"):
        if juntas.get(campo) is None:
            juntas[campo] = 0
    return juntas


def _decimal(valor: Any) -> Decimal | None:
    try:
        return None if valor is None or valor == "" else Decimal(str(valor))
    except InvalidOperation:
        return None


def faltam(condicoes: dict[str, Any]) -> dict[str, list[str]]:
    """O que falta para as condições ficarem completas (400 em `condicoes_compra.<campo>`)."""
    erros: dict[str, list[str]] = {}
    if condicoes.get("periodicidade") not in precos.PERIODICIDADES:
        erros["condicoes_compra.periodicidade"] = ["Escolha a periodicidade."]
    parcelas = condicoes.get("parcelas")
    if not isinstance(parcelas, int) or not 2 <= parcelas <= 1000:
        erros["condicoes_compra.parcelas"] = ["Informe de 2 a 1000 parcelas."]
    if condicoes.get("modo") not in MODOS:
        erros["condicoes_compra.modo"] = ["Escolha calcular ou digitar a parcela."]
    elif condicoes["modo"] == "calcular":
        juros = _decimal(condicoes.get("juros_mes_pct"))
        if juros is None or juros < 0:
            erros["condicoes_compra.juros_mes_pct"] = ["Informe os juros ao mês, 0 ou mais."]
    elif not condicoes.get("parcela_moto_centavos"):
        erros["condicoes_compra.parcela_moto_centavos"] = ["Informe a parcela."]
    for campo in ("entrada_centavos", "adicional_centavos", "caucao_centavos"):
        if int(condicoes.get(campo) or 0) < 0:
            erros[f"condicoes_compra.{campo}"] = ["O valor não pode ser negativo."]
    return erros


def simular(
    condicoes: dict[str, Any], preco_final: int, veiculo: Veiculo | None
) -> tuple[precos.ResultadoCompra | None, dict[str, list[str]]]:
    """A conta da `VEN-30` sobre o preço final. Condições incompletas: `None` e o que falta."""
    erros = faltam(condicoes)
    if erros:
        return None, erros
    entrada = int(condicoes["entrada_centavos"] or 0)
    if entrada >= preco_final:
        return None, {"condicoes_compra.entrada_centavos": [ENTRADA_MAIOR]}
    pago = precos_pago(veiculo)
    try:
        resultado = precos.simular_compra(
            valor_venda=preco_final,
            entrada=entrada,
            parcelas=int(condicoes["parcelas"]),
            periodicidade=condicoes["periodicidade"],
            modo=condicoes["modo"],
            juros_mes_pct=_decimal(condicoes.get("juros_mes_pct")) or Decimal(0),
            parcela_digitada=int(condicoes.get("parcela_moto_centavos") or 0),
            adicional=int(condicoes["adicional_centavos"] or 0),
            pago_na_moto=pago,
        )
    except precos.ParcelaNaoCobre:
        return None, {"condicoes_compra.parcela_moto_centavos": [PARCELA_NAO_COBRE]}
    return resultado, {}


def precos_pago(veiculo: Veiculo | None) -> int | None:
    """O "pago na moto" da `VEI-13` (sem valor de compra, `None`)."""
    if veiculo is None:
        return None
    from apps.veiculos import services as veiculos_services

    return veiculos_services.pago_na_moto(veiculo)


def bloco(
    resultado: precos.ResultadoCompra, condicoes: dict[str, Any], perfil: str
) -> dict[str, Any]:
    """`calculo.compra` (`vendas.md`): o custo só para quem vê (`USR-09`)."""
    dados = asdict(resultado)
    dados["nas_periodicidades"] = [asdict(p) for p in resultado.nas_periodicidades]
    dados.update(
        modo=condicoes["modo"],
        entrada_centavos=int(condicoes["entrada_centavos"] or 0),
        caucao_centavos=int(condicoes["caucao_centavos"] or 0),
        pago_na_moto_centavos=(
            resultado.recebe_pela_moto_centavos - resultado.lucro_centavos
            if resultado.lucro_centavos is not None
            else None
        ),
        alerta=ALERTA_ABAIXO if resultado.venda_abaixo_do_pago else None,
        confirmacao_juros_texto=(
            texto_de_confirmar(resultado.juros_mes_pct)
            if resultado.pede_confirmacao_juros
            else None
        ),
        aviso_juros=AVISO_JUROS if resultado.pede_confirmacao_juros else None,
    )
    # Percentuais e prazo em texto com 2 casas ("1.00", "24.00"), como no contrato: o `asdict`
    # deixa o Decimal, que o JSON da resposta manda como número (achado da QA na T-543).
    for campo, valor in dados.items():
        if isinstance(valor, Decimal):
            dados[campo] = f"{valor:.2f}"
    if perfil not in VEEM_CUSTO:
        for campo in CAMPOS_DE_CUSTO:
            dados.pop(campo, None)
    return dados


def _pct_texto(valor: Decimal) -> str:
    return f"{valor:.2f}".replace(".", ",")


def texto_de_confirmar(juros: Decimal) -> str:
    return f"Entendo e confirmo os juros de {_pct_texto(juros)}% ao mês"


def aplicar(venda: Venda, condicoes: dict[str, Any] | None, resultado: Any = None) -> None:
    """Grava as condições (nulas na venda normal). No `calcular`, a parcela do PMT; no `digitar`,
    os juros da bisseção. A edição que muda os juros limpa a confirmação."""
    juros_antes = venda.compra_juros_mes_pct
    for campo in CAMPOS:
        valor = None if condicoes is None else condicoes.get(campo)
        setattr(venda, f"compra_{campo}", valor)
    if resultado is not None:
        venda.compra_juros_mes_pct = resultado.juros_mes_pct
        venda.compra_parcela_moto_centavos = resultado.parcela_moto_centavos
    elif condicoes is not None:
        venda.compra_juros_mes_pct = _decimal(condicoes.get("juros_mes_pct"))
    if condicoes is None or venda.compra_juros_mes_pct != juros_antes:
        venda.juros_confirmados_pct = None
        venda.juros_confirmados_por = None
        venda.juros_confirmados_em = None


CAMPOS_GRAVADOS = (
    *(f"compra_{campo}" for campo in CAMPOS),
    "juros_confirmados_pct",
    "juros_confirmados_por",
    "juros_confirmados_em",
)
CAMPOS_DA_CONFIRMACAO = ("juros_confirmados_pct", "juros_confirmados_por", "juros_confirmados_em")


def parcelada(venda: Venda) -> bool:
    """VEN-04 (T-544): a venda normal com entrada + parcelas."""
    return venda.modalidade == Modalidade.VENDA and venda.forma == "entrada_parcelas"


def juros_da_venda(venda: Venda) -> Decimal | None:
    """Os juros que a confirmação acima de 1% olha: os das condições na locação com compra
    (`VEN-30`) e os do parcelamento na venda normal (`VEN-04`); nulo nas outras formas."""
    if e_compra(venda):
        juros = venda.compra_juros_mes_pct
        return None if juros is None else Decimal(juros)
    if parcelada(venda):
        return Decimal(venda.juros_pct)
    return None


def limpar_confirmacao(venda: Venda) -> None:
    venda.juros_confirmados_pct = None
    venda.juros_confirmados_por = None
    venda.juros_confirmados_em = None


def pede_confirmacao(venda: Venda) -> bool:
    juros = juros_da_venda(venda)
    return (
        juros is not None
        and juros > precos.JUROS_SEM_CONFIRMACAO_PCT
        and venda.juros_confirmados_pct != juros
    )


def exigir_juros_confirmados(venda: Venda, confirmar: bool, por: Any) -> None:
    """`VEN-30` e `VEN-04` (T-544): juros acima de 1% pedem a confirmação de quem envia, pede a
    aprovação, prepara a assinatura ou gera a locação (409 `VEN-30`, o mesmo texto nas duas
    modalidades); com ela, grava quem, quando e os juros, com o evento `venda.confirmar_juros`."""
    if not pede_confirmacao(venda):
        return
    juros = juros_da_venda(venda)
    if juros is None:
        return
    if not confirmar:
        raise Conflito(
            "VEN-30",
            AVISO_JUROS,
            {"juros_mes_pct": f"{juros:.2f}", "confirmar": texto_de_confirmar(juros)},
        )
    regra = "VEN-30" if e_compra(venda) else "VEN-04"
    with auditar(venda, "venda.confirmar_juros", Categoria.OPERACAO, regra=regra):
        venda.juros_confirmados_pct = juros
        venda.juros_confirmados_por = por if getattr(por, "pk", None) else None
        venda.juros_confirmados_em = relogio.agora()
        venda.save(update_fields=[*CAMPOS_DA_CONFIRMACAO, "atualizado_em"])


USE_O_PARCELAMENTO = "Use o parcelamento."
PARCELAMENTO_SO_NA_ENTRADA_PARCELAS = "Use o parcelamento só na entrada + parcelas."


def recusar_pagamento_na_compra(dados: dict[str, Any], modalidade: str, forma: str = "") -> None:
    """400 no campo: na compra não há `forma`, entrada nem parcelas da venda; na venda normal,
    não há `condicoes_compra`. Desde a T-544, a entrada e as parcelas da venda normal vêm só no
    `parcelamento`, e ele só com a forma (a mandada, ou a gravada) `entrada_parcelas`."""
    erros: dict[str, list[str]] = {}
    if modalidade == Modalidade.LOCACAO_COMPRA:
        erros = {
            campo: [USE_AS_CONDICOES]
            for campo in ("forma", "entrada_centavos", "num_parcelas")
            if dados.get(campo) not in (None, "")
        }
    else:
        if dados.get("condicoes_compra"):
            erros["condicoes_compra"] = [USE_O_PAGAMENTO]
        for campo in ("entrada_centavos", "num_parcelas"):
            if dados.get(campo) is not None:
                erros[campo] = [USE_O_PARCELAMENTO]
    forma_efetiva = dados.get("forma", forma)
    if dados.get("parcelamento") and (
        modalidade == Modalidade.LOCACAO_COMPRA or forma_efetiva != "entrada_parcelas"
    ):
        erros["parcelamento"] = [PARCELAMENTO_SO_NA_ENTRADA_PARCELAS]
    if erros:
        raise ErroDeValidacao(erros)


def texto_das_condicoes(venda: Venda, com_valor: bool) -> str | None:
    """ "entrada + 104× semanais" (lista) e "... de R$ 191,01" (detalhe, `condicoes_texto`)."""
    if not e_compra(venda) or not venda.compra_parcelas or not venda.compra_periodicidade:
        return None
    parcela = None
    if com_valor and venda.compra_parcela_moto_centavos is not None:
        parcela = venda.compra_parcela_moto_centavos + (venda.compra_adicional_centavos or 0)
    return _texto_das_parcelas(
        venda.compra_parcelas,
        venda.compra_periodicidade,
        bool(venda.compra_entrada_centavos),
        parcela,
    )


def texto_do_parcelamento(venda: Venda) -> str | None:
    """`VEN-03` (T-544): "entrada + 52× semanais de R$ 328,19" (sem entrada, "52× semanais de
    R$ 328,19"); nulo fora da entrada + parcelas ou com o parcelamento incompleto."""
    if not parcelada(venda) or not venda.num_parcelas or not venda.periodicidade:
        return None
    return _texto_das_parcelas(
        venda.num_parcelas,
        venda.periodicidade,
        bool(venda.entrada_centavos),
        venda.parcela_centavos,
    )


def _texto_das_parcelas(n: int, periodicidade: str, com_entrada: bool, parcela: int | None) -> str:
    from comum.dinheiro import formatar_reais

    plural = PERIODICIDADE_NO_PLURAL.get(periodicidade, periodicidade)
    texto = f"{n}× {plural}"
    if com_entrada:
        texto = f"entrada + {texto}"
    if parcela is not None:
        texto = f"{texto} de {formatar_reais(parcela)}"
    return texto


def _confirmados(venda: Venda, juros: Decimal | None) -> dict[str, Any] | None:
    """`juros_confirmados`: vale enquanto os juros gravados forem os confirmados."""
    if venda.juros_confirmados_pct is None or venda.juros_confirmados_pct != juros:
        return None
    por = venda.juros_confirmados_por
    return {
        "juros_mes_pct": f"{venda.juros_confirmados_pct:.2f}",
        "por": {"id": por.pk, "nome": por.nome} if por is not None else None,
        "em": venda.juros_confirmados_em,
    }


def na_resposta(venda: Venda) -> dict[str, Any] | None:
    """`condicoes_compra` da lista e do detalhe; nulo na venda normal."""
    if not e_compra(venda):
        return None
    condicoes = gravadas(venda)
    if condicoes["juros_mes_pct"] is not None:  # "1.00", como no contrato
        condicoes["juros_mes_pct"] = f"{condicoes['juros_mes_pct']:.2f}"
    return {**condicoes, "juros_confirmados": _confirmados(venda, venda.compra_juros_mes_pct)}


def parcelamento_na_resposta(venda: Venda) -> dict[str, Any] | None:
    """`parcelamento` da lista e do detalhe (`VEN-04`, T-544): o gravado, como `condicoes_compra`,
    mais `juros_confirmados`; nulo fora da entrada + parcelas da venda normal."""
    if not parcelada(venda):
        return None
    return {
        "periodicidade": venda.periodicidade,
        "parcelas": venda.num_parcelas,
        "entrada_centavos": venda.entrada_centavos or 0,
        "modo": venda.parcela_modo,
        "juros_mes_pct": f"{Decimal(venda.juros_pct):.2f}",
        "parcela_centavos": venda.parcela_centavos,
        "juros_confirmados": _confirmados(venda, Decimal(venda.juros_pct)),
    }
