"""T-543 · PR 2: o preço de tabela digitado na venda e a locação com compra na negociação
(`VEN-01`, `VEN-02`, `VEN-29`, `VEN-30`, `VEI-13`, `VEI-15`, `LOC-16`, `LOC-18`).

Caso "Preço de tabela digitado na venda" de `dados-de-teste.md`: a CG 160 Fan SAK-1D39,
`disponivel` com o aluguel desativado e sem valor de venda; em 07 out a Bruna abre a VEN-0180 para
o Lucas Ferreira, digita R$ 12.480,00 e dá 8% de desconto (critérios CA-543-07 a 12).
"""

from typing import Any

import pytest

from apps.auditoria.models import EventoAuditoria
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import HistoricoPrecoVeiculo, PlanoCompraVeiculo, Veiculo
from apps.vendas.models import Venda

from .test_t015_locacoes import Cenario, cenario  # noqa: F401
from .test_t502_fluxo_de_venda import VENDAS, _api, _pedido

PRECO = 1248000


@pytest.fixture
def sak(cenario: Cenario) -> Veiculo:  # noqa: F811
    """A SAK-1D39 do caso: sem valor de venda e com o aluguel desativado."""
    veiculo = Veiculo.objects.get(placa="SAK1D39")
    veiculo.valor_venda_centavos = None
    veiculo.aluguel_ligado = False
    veiculo.save(update_fields=["valor_venda_centavos", "aluguel_ligado"])
    return veiculo


def _criar(cenario: Cenario, veiculo: Veiculo, acao: str, **campos: Any) -> Any:  # noqa: F811
    corpo = {
        "veiculo_id": veiculo.pk,
        "cliente_id": cenario.cliente("Diego").pk,
        "acao": acao,
        "forma": "a_vista",
        **campos,
    }
    return _api(cenario).post(VENDAS, corpo, format="json")


def test_ven_01_aviso_sem_valor_de_venda_na_simulacao(cenario, sak):  # noqa: F811
    """CA-543-07: sem o valor de venda, o campo abre e vem o aviso."""
    resposta = _api(cenario).post(f"{VENDAS}simular/", {"veiculo_id": sak.pk}, format="json")
    assert resposta.status_code == 200, resposta.json()
    dados = resposta.json()
    assert (dados["preco_tabela_travado"], dados["preco_tabela_centavos"]) == (False, None)
    assert dados["aviso_preco"] == (
        "Este veículo não tem valor de venda. Informe o preço de tabela na proposta."
    )


def test_ven_01_enviar_sem_preco_e_recusado(cenario, sak):  # noqa: F811
    resposta = _criar(cenario, sak, "enviar")
    assert resposta.status_code == 400
    assert "Informe o preço de tabela." in str(resposta.json())
    # O interessado se registra sem o preço.
    assert _criar(cenario, sak, "interessado").status_code == 201


def test_ven_01_preco_digitado_grava_o_valor_de_venda_do_veiculo(cenario, sak):  # noqa: F811
    """CA-543-09, CA-543-11: R$ 12.480,00 com 8% vai à aprovação; o veículo ganha o valor de
    venda, com o evento e a linha no histórico de preços; o pedido diz quem digitou."""
    resposta = _criar(
        cenario,
        sak,
        "pedir_aprovacao",
        preco_tabela_centavos=PRECO,
        desconto_pct="8.00",
        motivo="Cliente à vista",
    )
    assert resposta.status_code == 201, resposta.json()
    venda = Venda.objects.get(pk=resposta.json()["id"])
    assert (venda.status, venda.preco_final_centavos) == ("aguardando_aprovacao", 1148160)
    assert venda.desconto_centavos == 99840
    detalhe = _api(cenario).get(f"{VENDAS}{venda.pk}/").json()
    bruna = cenario.pessoas["Bruna"].nome  # "Bruna Alves" no seed
    assert detalhe["preco_tabela_travado"] is False
    assert detalhe["preco_tabela_digitado_por"]["nome"] == bruna
    assert detalhe["preco_tabela_digitado_texto"] == f"Preço de tabela digitado por {bruna}"
    sak.refresh_from_db()
    assert sak.valor_venda_centavos == PRECO
    linha = HistoricoPrecoVeiculo.objects.get(veiculo=sak, campo="valor_venda_centavos")
    assert (linha.origem, linha.de, linha.para) == ("venda", None, PRECO)
    evento = EventoAuditoria.objects.filter(acao="veiculo.precos_salvar", objeto_id=sak.pk).last()
    assert evento is not None and evento.depois["venda"] == venda.codigo
    assert f"Preço de tabela digitado por {bruna}." in str(_pedido(venda.pk).resumo)


def test_ven_01_so_o_primeiro_preco_grava_e_a_outra_venda_vem_travada(cenario, sak):  # noqa: F811
    """CA-543-10, CA-543-12: mudar o preço da venda não muda o veículo; a nova venda vem com o
    valor do veículo, travado."""
    primeira = _criar(cenario, sak, "interessado", preco_tabela_centavos=PRECO).json()
    resposta = _api(cenario).patch(
        f"{VENDAS}{primeira['id']}/", {"preco_tabela_centavos": 1290000}, format="json"
    )
    assert resposta.status_code == 200, resposta.json()
    assert Venda.objects.get(pk=primeira["id"]).preco_tabela_centavos == 1290000
    sak.refresh_from_db()
    assert sak.valor_venda_centavos == PRECO
    simulada = _api(cenario).post(f"{VENDAS}simular/", {"veiculo_id": sak.pk}, format="json")
    assert simulada.json()["preco_tabela_travado"] is True
    assert simulada.json()["preco_tabela_centavos"] == PRECO
    diferente = _api(cenario).post(
        f"{VENDAS}simular/", {"veiculo_id": sak.pk, "preco_tabela_centavos": 1}, format="json"
    )
    assert diferente.status_code == 400
    assert "Use o desconto." in str(diferente.json())


def test_vei_15_so_a_compra_ligada_nao_conta_como_preco(cenario):  # noqa: F811
    """CA-543-18: com só o plano de compra ligado, o veículo fica sem preço e continua vendável."""
    veiculo = cenario.veiculo("Street 150–160")
    PlanoCompraVeiculo.objects.create(
        veiculo=veiculo,
        ligado=True,
        periodicidade="semanal",
        parcelas=104,
        modo="digitar",
        parcela_moto_centavos=16124,
    )
    assert veiculos_services.tem_plano_ligado(veiculo)
    veiculo.planos.update(ligado=False)
    assert not veiculos_services.tem_plano_ligado(veiculo)


CONDICOES_POP = {
    "periodicidade": "semanal",
    "parcelas": 104,
    "entrada_centavos": 100000,
    "modo": "calcular",
    "juros_mes_pct": "1.00",
    "adicional_centavos": 2977,
    "caucao_centavos": 30000,
}


@pytest.fixture
def pop(cenario: Cenario) -> Veiculo:  # noqa: F811
    """Uma Pop com o valor de venda da TBC-5H21 (R$ 15.900,00, VEN-29 ponto 13)."""
    veiculo = cenario.veiculo("Urbana 110–125")
    veiculo.valor_venda_centavos = 1590000
    veiculo.save(update_fields=["valor_venda_centavos"])
    return veiculo


def test_ven_30_simulacao_da_pop_com_as_4_periodicidades(cenario, pop):  # noqa: F811
    """CA-543-29: R$ 161,24 da moto + R$ 29,77 = R$ 191,01 por semana."""
    corpo = {
        "veiculo_id": pop.pk,
        "modalidade": "locacao_compra",
        "condicoes_compra": CONDICOES_POP,
    }
    resposta = _api(cenario, "Rodrigo").post(f"{VENDAS}simular/", corpo, format="json")
    assert resposta.status_code == 200, resposta.json()
    bloco = resposta.json()["compra"]
    assert (bloco["parcela_moto_centavos"], bloco["parcela_cliente_centavos"]) == (16124, 19101)
    assert bloco["recebe_pela_moto_centavos"] == 1776896
    assert [p["parcelas"] for p in bloco["nas_periodicidades"]] == [730, 104, 52, 24]
    assert "lucro_centavos" in bloco  # o gerente vê o custo (USR-09)
    vendedora = _api(cenario).post(f"{VENDAS}simular/", corpo, format="json").json()["compra"]
    assert "lucro_centavos" not in vendedora and "pago_na_moto_centavos" not in vendedora


def test_ven_30_juros_acima_de_1_pedem_confirmacao(cenario, pop):  # noqa: F811
    """CA-543-31: R$ 170,00 por semana = 1,46% ao mês; sem confirmar, 409 VEN-30."""
    digitada = {**CONDICOES_POP, "modo": "digitar", "parcela_moto_centavos": 17000}
    campos = {"modalidade": "locacao_compra", "condicoes_compra": digitada}
    campos.pop("forma", None)
    corpo = {
        "veiculo_id": pop.pk,
        "cliente_id": cenario.cliente("Diego").pk,
        "acao": "enviar",
        **campos,
    }
    recusa = _api(cenario).post(VENDAS, corpo, format="json")
    assert recusa.status_code == 409, recusa.json()
    assert recusa.json()["codigo"] == "VEN-30"
    assert recusa.json()["detalhes"]["confirmar"] == "Entendo e confirmo os juros de 1,46% ao mês"
    criada = _api(cenario).post(VENDAS, {**corpo, "confirmar_juros": True}, format="json")
    assert criada.status_code == 201, criada.json()
    venda = Venda.objects.get(pk=criada.json()["id"])
    assert (venda.modalidade, str(venda.compra_juros_confirmados_pct)) == ("locacao_compra", "1.46")
    assert criada.json()["forma_texto"] == "entrada + 104× semanais"
