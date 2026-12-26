"""T-544 · Entrada + parcelas da venda normal com as condições da `VEN-30` (`VEN-03`, `VEN-04`,
`VEN-15`; `docs/api/vendas.md`, "Entrada + parcelas da venda normal").

Cenário da T-015: Moto Rápida, Filial Centro, 07 out 2026, 10:00. A VEN-0177 (CB 300F, R$
22.900,00 com 8% aprovado pelo Rodrigo = R$ 21.068,00; `dados-de-teste.md`): com entrada de R$
5.000,00 e 52 semanais a 1,00% ao mês, R$ 328,19 (total a prazo R$ 22.065,88); sem entrada, 52
semanais digitadas: R$ 400,00 recusada e R$ 450,00 = 1,76% ao mês, com a confirmação dos juros.
"""

from datetime import date
from typing import Any

import pytest

from apps.aprovacoes import services as aprovacoes_services
from apps.auditoria.models import EventoAuditoria
from apps.financeiro.models import Comissao, ContaReceber
from apps.vendas.models import Venda

from .test_t015_locacoes import Cenario, cenario  # noqa: F401
from .test_t502_fluxo_de_venda import SIMULAR, VENDAS, _api, _cb, _criar, _pedido, _post
from .test_t502b_assinatura_e_vendida import _assinar, _assinatura, modelo_de_venda  # noqa: F401

pytestmark = pytest.mark.usefixtures("modelo_de_venda")

SEMANAIS_1_PCT: dict[str, Any] = {
    "periodicidade": "semanal",
    "parcelas": 52,
    "entrada_centavos": 500000,
    "modo": "calcular",
    "juros_mes_pct": "1.00",
}
SEM_ENTRADA_450: dict[str, Any] = {
    "periodicidade": "semanal",
    "parcelas": 52,
    "entrada_centavos": 0,
    "modo": "digitar",
    "parcela_centavos": 45000,
}


def _ven_0177(cenario: Cenario, parcelamento: dict[str, Any], **extra: Any) -> Venda:  # noqa: F811
    """A VEN-0177 com os 8% aprovados (volta a `proposta`, enviada)."""
    resposta = _criar(
        cenario,
        "pedir_aprovacao",
        forma="entrada_parcelas",
        desconto_pct="8.00",
        parcelamento=parcelamento,
        **extra,
    )
    assert resposta.status_code == 201, resposta.json()
    venda_id = resposta.json()["id"]
    aprovacoes_services.aprovar(_pedido(venda_id), cenario.pessoas["Rodrigo"])
    return Venda.objects.get(pk=venda_id)


def _detalhe(cenario: Cenario, venda: Venda, quem: str = "Bruna") -> dict[str, Any]:  # noqa: F811
    resposta = _api(cenario, quem).get(f"{VENDAS}{venda.pk}/")
    assert resposta.status_code == 200
    return dict(resposta.json())


def test_ven_04_ven_0177_52_semanais_a_1_pct_de_328_19(cenario):  # noqa: F811
    venda = _ven_0177(cenario, SEMANAIS_1_PCT)
    assert (venda.periodicidade, venda.parcela_modo, venda.num_parcelas) == (
        "semanal",
        "calcular",
        52,
    )
    assert (venda.parcela_centavos, str(venda.juros_pct)) == (32819, "1.00")
    detalhe = _detalhe(cenario, venda)
    conta = detalhe["calculo"]["parcelamento"]
    assert (conta["financiado_centavos"], conta["parcela_centavos"]) == (1606800, 32819)
    assert (conta["total_a_prazo_centavos"], conta["juros_no_prazo_centavos"]) == (2206588, 99788)
    assert (conta["juros_mes_pct"], conta["juros_ano_pct"]) == ("1.00", "12.68")
    assert conta["primeiro_vencimento_texto"] == "7 dias depois da conclusão da venda"
    assert len(conta["nas_periodicidades"]) == 4
    assert detalhe["forma_texto"] == "entrada + 52× semanais de R$ 328,19"
    assert detalhe["parcelamento"] == {
        "periodicidade": "semanal",
        "parcelas": 52,
        "entrada_centavos": 500000,
        "modo": "calcular",
        "juros_mes_pct": "1.00",
        "parcela_centavos": 32819,
        "juros_confirmados": None,
    }
    assert detalhe["condicoes_compra"] is None
    # USR-09 (ponto 7A): o custo, o lucro e a margem só para quem vê o custo.
    assert "lucro_centavos" not in conta and "alerta" not in conta
    gerente = _detalhe(cenario, venda, "Rodrigo")["calculo"]["parcelamento"]
    assert "lucro_centavos" in gerente and "sem_custo_compra" in gerente


def test_ven_04_percentuais_do_parcelamento_em_texto(cenario):  # noqa: F811
    """Achado da QA na T-543: percentuais e prazo vêm em texto com 2 casas, nunca número."""
    venda = _ven_0177(cenario, SEMANAIS_1_PCT)
    gerente = _detalhe(cenario, venda, "Rodrigo")
    conta = gerente["calculo"]["parcelamento"]
    textos = ("juros_mes_pct", "juros_ano_pct", "meses_do_prazo", "taxa_periodo_pct")
    assert all(isinstance(conta[campo], str) for campo in textos)
    margens = ("margem_sobre_pago_pct", "pago_sobre_recebe_pct", "lucro_sobre_recebe_pct")
    assert all(conta[campo] is None or isinstance(conta[campo], str) for campo in margens)
    assert gerente["parcelamento"]["juros_mes_pct"] == "1.00"


def test_ven_04_campos_soltos_e_parcelamento_fora_da_forma_recusados(cenario):  # noqa: F811
    soltos = _criar(
        cenario, "enviar", forma="entrada_parcelas", entrada_centavos=500000, num_parcelas=12
    )
    assert soltos.status_code == 400
    assert "Use o parcelamento." in str(soltos.json())
    a_vista = _criar(cenario, "enviar", forma="a_vista", parcelamento=SEMANAIS_1_PCT)
    assert a_vista.status_code == 400
    assert "Use o parcelamento só na entrada + parcelas." in str(a_vista.json())
    fora = _criar(cenario, "enviar", forma="entrada_parcelas", parcelamento={"parcelas": 1001})
    assert fora.status_code == 400
    assert "Use de 2 a 1000 parcelas." in str(fora.json())


def test_ven_04_interessado_com_parcelamento_parcial_e_enviar_pede_completo(cenario):  # noqa: F811
    criada = _criar(cenario, "interessado", forma="entrada_parcelas", parcelamento={"parcelas": 52})
    assert criada.status_code == 201, criada.json()
    venda_id = criada.json()["id"]
    enviar = _post(cenario, venda_id, "enviar")
    assert enviar.status_code == 400
    assert "Escolha a periodicidade." in str(enviar.json())


def test_ven_04_simular_sem_entrada_400_nao_cobre(cenario):  # noqa: F811
    resposta = _api(cenario).post(
        SIMULAR,
        {
            "veiculo_id": _cb(cenario).pk,
            "forma": "entrada_parcelas",
            "parcelamento": {**SEM_ENTRADA_450, "parcela_centavos": 40000},
        },
        format="json",
    )
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json()["erros"] == {
        "parcelamento.parcela_centavos": ["A parcela não cobre o preço final."]
    }
    assert resposta.json()["parcelamento"] is None


def test_ven_30_ven_04_juros_acima_de_1_pct_pedem_confirmacao(cenario):  # noqa: F811
    corpo: dict[str, Any] = {
        "forma": "entrada_parcelas",
        "desconto_pct": "8.00",
        "parcelamento": SEM_ENTRADA_450,
    }
    recusa = _criar(cenario, "pedir_aprovacao", **corpo)
    assert recusa.status_code == 409, recusa.json()
    assert recusa.json()["codigo"] == "VEN-30"
    assert recusa.json()["detalhes"]["confirmar"] == "Entendo e confirmo os juros de 1,76% ao mês"
    venda = _ven_0177(cenario, SEM_ENTRADA_450, confirmar_juros=True)
    assert (str(venda.juros_pct), str(venda.juros_confirmados_pct)) == ("1.76", "1.76")
    assert EventoAuditoria.objects.filter(acao="venda.confirmar_juros", objeto_id=venda.pk).exists()
    parcelamento = _detalhe(cenario, venda)["parcelamento"]
    assert parcelamento["juros_confirmados"]["juros_mes_pct"] == "1.76"
    # Mudar a parcela muda os juros e limpa a confirmação.
    editada = _api(cenario).patch(
        f"{VENDAS}{venda.pk}/",
        {"parcelamento": {"parcela_centavos": 46000}},
        format="json",
    )
    assert editada.status_code == 200, editada.json()
    assert editada.json()["parcelamento"]["juros_confirmados"] is None
    reenvio = _post(cenario, venda.pk, "enviar")
    assert (reenvio.status_code, reenvio.json()["codigo"]) == (409, "VEN-30")


def test_ven_04_sem_entrada_conclui_so_com_a_assinatura_e_parcelas_semanais(cenario):  # noqa: F811
    venda = _ven_0177(cenario, SEM_ENTRADA_450, confirmar_juros=True)
    preparada = _assinatura(cenario, venda)
    assert preparada.status_code == 200, preparada.json()
    assert preparada.json()["conta_entrada"] is None
    venda.refresh_from_db()
    assert venda.conta_entrada_id is None
    texto = venda.contrato.versao_texto_html if venda.contrato else ""
    for trecho in (
        "52 parcelas semanais de R$ 450,00, a primeira 7 dias depois da conclusão da venda",
        "com juros de 1,76% ao mês",
        "total a prazo de R$ 23.400,00",
    ):
        assert trecho in texto, trecho
    _assinar(venda)
    venda.refresh_from_db()
    assert venda.status == "vendida"
    parcelas = ContaReceber.objects.filter(
        origem_tipo="venda", origem_id=venda.pk, tipo="parcela"
    ).order_by("numero_parcela")
    assert parcelas.count() == 52
    primeira, segunda, ultima = parcelas[0], parcelas[1], parcelas[51]
    assert (primeira.vencimento, segunda.vencimento) == (date(2026, 10, 14), date(2026, 10, 21))
    assert {p.valor_centavos for p in parcelas} == {45000}
    assert (ultima.numero_parcela, ultima.total_parcelas) == (52, 52)
    # FIN-09 (ponto 8A): a comissão sobre o preço final, sem os juros, confirmada na assinatura.
    comissao = Comissao.objects.get(origem_tipo="venda", origem_id=venda.pk)
    assert (comissao.valor_centavos, comissao.status) == (63204, "confirmada")
