"""T-543 · PR 2: o preço de tabela digitado na venda e a locação com compra na negociação
(`VEN-01`, `VEN-02`, `VEN-29`, `VEN-30`, `VEI-13`, `VEI-15`, `LOC-16`, `LOC-18`).

Caso "Preço de tabela digitado na venda" de `dados-de-teste.md`: a CG 160 Fan SAK-1D39,
`disponivel` com o aluguel desativado e sem valor de venda; em 07 out a Bruna abre a VEN-0180 para
o Lucas Ferreira, digita R$ 12.480,00 e dá 8% de desconto (critérios CA-543-07 a 12).
"""

from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.auditoria import textos
from apps.auditoria.models import EventoAuditoria
from apps.clientes import services as clientes_services
from apps.clientes.models import Cliente
from apps.contratos import prontos
from apps.contratos.models import ModeloContrato
from apps.empresas import services as empresas_services
from apps.financeiro import services as financeiro
from apps.financeiro.models import Comissao, ContaReceber
from apps.locacoes import services as locacoes_services
from apps.locacoes.models import Locacao
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import HistoricoPrecoVeiculo, PlanoCompraVeiculo, Veiculo
from apps.vendas import envio, mostruario, services
from apps.vendas.models import Venda
from comum import relogio as relogio_do_giro
from comum.auditoria import Texto
from comum.documentos import placa_com_hifen

from .test_t015_locacoes import Cenario, _assinar, _vistoriar, cenario  # noqa: F401
from .test_t016_vistorias import _completar, _concluir, _preencher, _saida
from .test_t502_fluxo_de_venda import VENDAS, _api, _pedido
from .test_t502b_assinatura_e_vendida import _assinar as _assinar_venda
from .test_t502b_assinatura_e_vendida import _preparada, modelo_de_venda  # noqa: F401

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


PERCENTUAIS_DA_COMPRA = (
    "meses_do_prazo",
    "taxa_periodo_pct",
    "juros_mes_pct",
    "margem_sobre_pago_pct",
    "pago_sobre_recebe_pct",
    "lucro_sobre_recebe_pct",
)


def test_ven_30_percentuais_da_compra_em_texto(cenario, pop, proposta_da_pop):  # noqa: F811
    """Achado da QA na T-543: `calculo.compra` mandava os percentuais e o prazo como número
    (1, 24, 0.23, 28.76) e a tela quebrava; o contrato é texto com 2 casas ("1.00"). Com o
    pago na moto do exemplo do contrato (R$ 13.800,00), a margem é "28.76"."""
    pop.valor_compra_centavos = 1380000
    pop.save(update_fields=["valor_compra_centavos"])
    corpo = {
        "veiculo_id": pop.pk,
        "modalidade": "locacao_compra",
        "condicoes_compra": CONDICOES_POP,
    }
    simulada = _api(cenario, "Rodrigo").post(f"{VENDAS}simular/", corpo, format="json").json()
    detalhe = _api(cenario, "Rodrigo").get(f"{VENDAS}{proposta_da_pop.pk}/").json()
    for bloco in (simulada["compra"], detalhe["calculo"]["compra"]):
        assert {campo: bloco[campo] for campo in PERCENTUAIS_DA_COMPRA} == {
            "meses_do_prazo": "24.00",
            "taxa_periodo_pct": "0.23",
            "juros_mes_pct": "1.00",
            "margem_sobre_pago_pct": "28.76",
            "pago_sobre_recebe_pct": "77.66",
            "lucro_sobre_recebe_pct": "22.34",
        }
    assert detalhe["condicoes_compra"]["juros_mes_pct"] == "1.00"
    vendedora = _api(cenario).post(f"{VENDAS}simular/", corpo, format="json").json()["compra"]
    assert (vendedora["juros_mes_pct"], vendedora["meses_do_prazo"]) == ("1.00", "24.00")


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
    assert (venda.modalidade, str(venda.juros_confirmados_pct)) == ("locacao_compra", "1.46")
    assert criada.json()["forma_texto"] == "entrada + 104× semanais"


# --- "Gerar locação" (VEN-29, VEN-30, LOC-16; CA-543-33 a 41) ---

LOCACOES = "/api/locacoes/"
RASCUNHO_EM_VENDAS = (
    "A locação com intenção de compra agora começa em Vendas. "
    "Mude para Comum ou descarte este rascunho."
)
DESLIGADA = "A locação com intenção de compra está desligada em Configurações › Regras de negócio."


def _modelo_da_compra() -> ModeloContrato:
    return ModeloContrato.objects.create(
        nome="Locação com intenção de compra",
        finalidade="locacao_compra",
        texto=prontos.TEXTO_COMPRA,
        publicado=True,
        publicado_em=relogio_do_giro.agora(),
    )


@pytest.fixture
def proposta_da_pop(cenario: Cenario, pop: Veiculo) -> Venda:  # noqa: F811
    """A proposta da Pop enviada ao Diego (cadastro completo), com as condições da TBC-5H21 e o
    modelo da compra publicado."""
    _completar(cenario.cliente("Diego"))
    _modelo_da_compra()
    corpo = {
        "veiculo_id": pop.pk,
        "cliente_id": cenario.cliente("Diego").pk,
        "acao": "enviar",
        "modalidade": "locacao_compra",
        "condicoes_compra": CONDICOES_POP,
    }
    criada = _api(cenario).post(VENDAS, corpo, format="json")
    assert criada.status_code == 201, criada.json()
    return Venda.objects.get(pk=criada.json()["id"])


def _gerar(cenario: Cenario, venda: Venda, quem: str = "Bruna", **corpo: Any) -> Any:  # noqa: F811
    return _api(cenario, quem).post(f"{VENDAS}{venda.pk}/locacao/", corpo, format="json")


def _gerada(cenario: Cenario, venda: Venda) -> Locacao:  # noqa: F811
    resposta = _gerar(cenario, venda)
    assert resposta.status_code == 201, resposta.json()
    return Locacao.objects.get(pk=resposta.json()["locacao"]["id"])


def test_ven_29_gerar_locacao_da_proposta(cenario, pop, proposta_da_pop):  # noqa: F811
    """CA-543-34: a locação nasce em `aguardando_retirada`, com as condições congeladas, a Bruna
    como vendedora e o veículo reservado; sem contrato de compra e venda nem entrada da venda."""
    venda = proposta_da_pop
    detalhe = _api(cenario).get(f"{VENDAS}{venda.pk}/").json()
    assert detalhe["acoes"]["gerar_locacao"] is True
    assert detalhe["acoes"]["preparar_assinatura"] is False
    resposta = _gerar(cenario, venda)
    assert resposta.status_code == 201, resposta.json()
    corpo = resposta.json()
    locacao = Locacao.objects.get(pk=corpo["locacao"]["id"])
    assert corpo["locacao"] == {
        "id": locacao.pk,
        "codigo": locacao.codigo,
        "link": f"/locacoes/{locacao.pk}",
    }
    assert (locacao.status, locacao.tipo, locacao.compra_da_venda) == (
        "aguardando_retirada",
        "intencao_compra",
        True,
    )
    assert (locacao.vendedor_id, locacao.forma_pagamento) == (cenario.pessoas["Bruna"].pk, "pix")
    assert (locacao.compra_parcelas, locacao.compra_valor_parcela_centavos) == (104, 19101)
    assert (locacao.compra_entrada_centavos, locacao.caucao_centavos) == (100000, 30000)
    assert locacao.compra_valor_venda_centavos == 1590000
    pop.refresh_from_db()
    assert pop.status == "reservado"
    venda.refresh_from_db()
    assert (venda.status, venda.locacao_id) == ("proposta", locacao.pk)
    assert (venda.contrato_id, venda.conta_entrada_id) == (None, None)
    assert corpo["venda"]["situacao_texto"] == f"Aguardando retirada · {locacao.codigo}"
    acoes = corpo["venda"]["acoes"]
    assert not any(
        acoes[chave] for chave in ("editar", "enviar", "pedir_aprovacao", "perder", "gerar_locacao")
    )
    assert acoes["mudar_modalidade"] is False
    assert EventoAuditoria.objects.filter(acao="venda.gerar_locacao", objeto_id=venda.pk).exists()


def test_ven_29_recusas_do_gerar_locacao(cenario, pop, proposta_da_pop):  # noqa: F811
    """CA-543-35: sem o modelo, 422 com o atalho; a chave desligada, 409 LOC-18; o cliente
    bloqueado, 409 CLI-05; a venda normal e a locação já gerada, 409 VEN-29."""
    venda = proposta_da_pop
    ModeloContrato.objects.filter(finalidade="locacao_compra").update(publicado=False)
    sem_modelo = _gerar(cenario, venda)
    assert sem_modelo.status_code == 422, sem_modelo.json()
    assert sem_modelo.json()["mensagem"] == (
        "Publique o modelo de contrato da locação com intenção de compra antes de gerar a locação."
    )
    assert sem_modelo.json()["detalhes"] == {"link": "/admin/contratos"}
    ModeloContrato.objects.filter(finalidade="locacao_compra").update(publicado=True)

    empresas_services.mudar_locacao_compra(False)
    desligada = _gerar(cenario, venda)
    assert (desligada.status_code, desligada.json()["mensagem"]) == (409, DESLIGADA)
    empresas_services.mudar_locacao_compra(True)

    clientes_services.bloquear(Cliente.objects.get(pk=venda.cliente_id), "Cheque devolvido")
    bloqueado = _gerar(cenario, venda)
    assert (bloqueado.status_code, bloqueado.json()["codigo"]) == (409, "CLI-05")
    clientes_services.desbloquear(Cliente.objects.get(pk=venda.cliente_id), "Pago")
    assert not Locacao.objects.exists()

    _gerada(cenario, venda)
    de_novo = _gerar(cenario, venda)
    assert (de_novo.status_code, de_novo.json()["mensagem"]) == (
        409,
        "A locação desta venda já foi gerada.",
    )
    normal = _criar(
        cenario, cenario.veiculo("Street 150–160"), "enviar", preco_tabela_centavos=PRECO
    )
    assert normal.status_code == 201, normal.json()
    recusa = _gerar(cenario, Venda.objects.get(pk=normal.json()["id"]))
    assert (recusa.status_code, recusa.json()["mensagem"]) == (
        409,
        "Esta venda é uma venda normal e não gera locação.",
    )


def test_ven_29_so_da_proposta_enviada(cenario, pop):  # noqa: F811
    """O interessado ainda não gera: 409 "A locação só sai de uma proposta enviada."."""
    _modelo_da_compra()
    corpo = {
        "veiculo_id": pop.pk,
        "cliente_id": cenario.cliente("Diego").pk,
        "acao": "interessado",
        "modalidade": "locacao_compra",
        "condicoes_compra": CONDICOES_POP,
    }
    venda = Venda.objects.get(pk=_api(cenario).post(VENDAS, corpo, format="json").json()["id"])
    resposta = _gerar(cenario, venda)
    assert (resposta.status_code, resposta.json()["codigo"]) == (409, "transicao_venda")
    assert resposta.json()["mensagem"] == "A locação só sai de uma proposta enviada."


def test_ven_29_depois_de_gerada_nao_edita_nem_vence(cenario, relogio, pop, proposta_da_pop):  # noqa: F811
    """CA-543-36: editar responde 409 VEN-29 com o código da locação; a AUT-19 não a perde."""
    venda = proposta_da_pop
    locacao = _gerada(cenario, venda)
    texto = f"A locação {locacao.codigo} já foi gerada. Cancele a locação para mudar a proposta."
    editar = _api(cenario).patch(f"{VENDAS}{venda.pk}/", {"desconto_pct": "1.00"}, format="json")
    assert (editar.status_code, editar.json()["mensagem"]) == (409, texto)
    perder = _api(cenario).post(f"{VENDAS}{venda.pk}/perder/", {"motivo": "x"}, format="json")
    assert (perder.status_code, perder.json()["codigo"]) == (409, "VEN-29")
    relogio.em("2026-12-30 09:00")
    services.vencer_propostas()
    venda.refresh_from_db()
    assert venda.status == "proposta"


def test_ven_29_locacao_cancelada_antes_da_retirada_perde_a_venda(cenario, pop, proposta_da_pop):  # noqa: F811
    """CA-543-37: a venda vai para `perdida` e o veículo volta."""
    venda = proposta_da_pop
    locacao = _gerada(cenario, venda)
    locacoes_services.cancelar(locacao, cenario.pessoas["Rodrigo"], motivo="Desistiu")
    venda.refresh_from_db()
    motivo = f"Locação {locacao.codigo} cancelada antes da retirada"
    assert (venda.status, venda.motivo_perda) == ("perdida", motivo)
    detalhe = _api(cenario).get(f"{VENDAS}{venda.pk}/").json()
    assert detalhe["situacao_texto"] == f"Perdida · {motivo}"
    pop.refresh_from_db()
    assert pop.status == "disponivel"


def test_ven_29_retirada_conclui_a_venda_sem_comissao_de_venda(cenario, pop, proposta_da_pop):  # noqa: F811
    """CA-543-38: na retirada, a venda vira `vendida` com o preço final, sem comissão de venda."""
    venda = proposta_da_pop
    locacao = _gerada(cenario, venda)
    _vistoriar(locacao.pk)
    _assinar(locacao.pk)
    for conta in ContaReceber.objects.filter(origem_tipo="locacao", origem_id=locacao.pk):
        if conta.tipo in ("entrada", "caucao") or conta.numero_parcela == 1:
            financeiro.marcar_paga(conta, forma="pix")
    locacao.refresh_from_db()
    assert locacao.status == "ativa"
    venda.refresh_from_db()
    assert (venda.status, venda.preco_final_centavos) == ("vendida", 1590000)
    assert Venda.objects.count() == 1  # não nasce outra venda na retirada
    assert not Comissao.objects.filter(origem_tipo="venda").exists()


def test_ven_30_enviar_pede_a_confirmacao_dos_juros(cenario, pop):  # noqa: F811
    """CA-543-31: o interessado com juros de 1,46% só se envia com `confirmar_juros`."""
    digitada = {**CONDICOES_POP, "modo": "digitar", "parcela_moto_centavos": 17000}
    corpo = {
        "veiculo_id": pop.pk,
        "cliente_id": cenario.cliente("Diego").pk,
        "acao": "interessado",
        "modalidade": "locacao_compra",
        "condicoes_compra": digitada,
    }
    venda_id = _api(cenario).post(VENDAS, corpo, format="json").json()["id"]
    recusa = _api(cenario).post(f"{VENDAS}{venda_id}/enviar/", {}, format="json")
    assert (recusa.status_code, recusa.json()["codigo"]) == (409, "VEN-30")
    assert Venda.objects.get(pk=venda_id).status == "interessado"
    enviada = _api(cenario).post(
        f"{VENDAS}{venda_id}/enviar/", {"confirmar_juros": True}, format="json"
    )
    assert enviada.status_code == 200, enviada.json()
    assert enviada.json()["venda"]["condicoes_compra"]["juros_confirmados"]["juros_mes_pct"] == (
        "1.46"
    )
    # O reenvio com os mesmos juros não pede de novo.
    assert _api(cenario).post(f"{VENDAS}{venda_id}/enviar/", {}, format="json").status_code == 200


def test_ven_30_pdf_e_email_da_proposta_da_compra(cenario, pop, proposta_da_pop):  # noqa: F811
    """CA-543-33: as condições e "Ao quitar a última parcela, o veículo passa para o seu nome."."""
    venda = Venda.objects.select_related("filial", "cliente", "veiculo", "vendedor").get(
        pk=proposta_da_pop.pk
    )
    html = envio.corpo(venda)
    for trecho in ("Entrada", "Semanal", "104", "R$ 191,01", "Caução", "R$ 300,00"):
        assert trecho in html
    assert "Ao quitar a última parcela, o veículo passa para o seu nome." in html
    texto = envio.texto_do_email(venda, "Moto Rápida")
    assert "entrada + 104× semanais de R$ 191,01" in texto
    assert "Ao quitar a última parcela, o veículo passa para o seu nome." in texto


def test_loc_16_nova_locacao_so_tem_a_comum(cenario, pop):  # noqa: F811
    """CA-543-40: criar e simular a compra pela Nova locação é 409 LOC-16."""
    _modelo_da_compra()
    corpo = {
        "tipo": "intencao_compra",
        "cliente_id": cenario.cliente("Lucas").pk,
        "veiculo_id": pop.pk,
        "inicio": "2026-10-07T13:00:00Z",
        "forma_pagamento": "pix",
    }
    api = _api(cenario)
    for resposta in (
        api.post(LOCACOES, corpo, format="json"),
        api.post(f"{LOCACOES}simular/", corpo, format="json"),
    ):
        assert (resposta.status_code, resposta.json()["codigo"]) == (409, "LOC-16")
        assert resposta.json()["mensagem"] == RASCUNHO_EM_VENDAS


def test_loc_18_chave_desligada_volta_para_a_venda_normal(cenario, pop):  # noqa: F811
    """CA-543-41: com a chave desligada, enviar é 409 LOC-18; a venda pode voltar à normal."""
    corpo = {
        "veiculo_id": pop.pk,
        "cliente_id": cenario.cliente("Diego").pk,
        "acao": "interessado",
        "modalidade": "locacao_compra",
        "condicoes_compra": CONDICOES_POP,
    }
    venda_id = _api(cenario).post(VENDAS, corpo, format="json").json()["id"]
    empresas_services.mudar_locacao_compra(False)
    enviar = _api(cenario).post(f"{VENDAS}{venda_id}/enviar/", {}, format="json")
    assert (enviar.status_code, enviar.json()["mensagem"]) == (409, DESLIGADA)
    detalhe = _api(cenario).get(f"{VENDAS}{venda_id}/").json()
    assert detalhe["acoes"]["mudar_modalidade"] is True
    volta = _api(cenario).patch(
        f"{VENDAS}{venda_id}/", {"modalidade": "venda", "forma": "a_vista"}, format="json"
    )
    assert volta.status_code == 200, volta.json()
    assert (volta.json()["modalidade"], volta.json()["condicoes_compra"]) == ("venda", None)


def test_loc_18_texto_de_desligar_a_chave(cenario):  # noqa: F811
    """CA-543-41 (D2 da QA, confirmado pelo Produto no #947): a chave é da Nova venda."""
    tela = _api(cenario, "Mariana").get("/api/regras-de-negocio/").json()
    (chave,) = tela["regras"]
    assert chave["desligar"]["texto"] == (
        "A Nova venda deixa de oferecer a locação com intenção de compra. As locações desse "
        "tipo já confirmadas continuam até o fim, com as parcelas, a quitação e a venda."
    )


def test_ven_21_faixa_do_mostruario():
    """CA-543-24 (D3 da QA): "do mostruário", não "à venda" (o estado que acabou)."""
    assert mostruario.texto_da_faixa(2, 12, 0) == (
        "2 de 12 veículos do mostruário aparecem no site · 0 contatos nos últimos 7 dias"
    )
    assert mostruario.texto_da_faixa(1, 1, 1).startswith(
        "1 de 1 veículo do mostruário aparece no site"
    )


def _resumo(acao: str) -> str:
    evento = EventoAuditoria.objects.filter(acao=acao).latest("id")
    return textos.texto(evento, {}).resumo


def test_aud_01_reserva_e_volta_da_venda_com_placa_e_codigo(cenario, pop):  # noqa: F811
    """D4 da QA: "Veículo: reservar para venda" saía cru; agora com a placa e a venda."""
    origem = veiculos_services.OrigemDaMudanca("venda", 177, "VEN-0177")
    antes = veiculos_services.reservar_para_venda(pop, origem)
    placa = placa_com_hifen(pop.placa)
    assert _resumo("veiculo.reservar_para_venda") == f"Reservou o veículo {placa} para a VEN-0177"
    veiculos_services.soltar_da_venda(pop, antes, origem)
    assert _resumo("veiculo.soltar_da_venda") == f"Liberou o veículo {placa} da VEN-0177"


def test_aud_01_gerar_contrato_com_o_codigo_da_origem(cenario, modelo_de_venda):  # noqa: F811
    """D4 da QA: "Contrato: gerar" saía cru; agora "Gerou o contrato da VEN-NNNN". A assinatura
    preparada gera o contrato e reserva o veículo, com a placa e a venda no texto."""
    venda = _preparada(cenario)
    assert _resumo("contrato.gerar") == f"Gerou o contrato da {venda.codigo}"
    assert _resumo("veiculo.reservar_para_venda") == (
        f"Reservou o veículo {placa_com_hifen(venda.veiculo.placa)} para a {venda.codigo}"
    )
    # Rodada 2 da QA: o envio e a assinatura também saíam crus ("Contrato: enviado").
    _assinar_venda(venda)
    assert _resumo("contrato.enviado") == f"Contrato da {venda.codigo} enviado para assinatura"
    assert _resumo("contrato.assinado") == f"O cliente assinou o contrato da {venda.codigo}"
    assert _resumo("contratos.contrato_assinado").startswith(
        f"Assinatura do contrato da {venda.codigo}: link "
    )


def test_aud_01_locacao_gerada_da_venda_ate_a_retirada(cenario, pop, proposta_da_pop):  # noqa: F811
    """Rodada da QA na data real (#947): na locação gerada da venda, os eventos do veículo, da
    vistoria, da locação, da venda e do pagamento saíam crus ou sem dizer qual conta."""
    venda = proposta_da_pop
    locacao = _gerada(cenario, venda)
    loc, ven, placa = locacao.codigo, venda.codigo, placa_com_hifen(pop.placa)
    assert _resumo("venda.gerar_locacao") == f"Gerou a locação {loc} da {ven}"
    assert _resumo("veiculo.reservado") == f"Veículo {placa} reservado para a {loc}"
    vistoria = _saida(cenario, locacao.pk)
    assert _resumo("vistoria.iniciar_saida") == f"Iniciou a vistoria de saída da {loc}"
    _preencher(cenario, vistoria, (pop.km_atual or 0) + 5)
    concluida = _concluir(cenario, vistoria["id"])
    assert concluida.status_code == 200, concluida.json()
    evento = EventoAuditoria.objects.filter(acao="vistoria.concluir_saida").latest("id")
    assert textos.texto(evento, {}) == Texto(f"Concluiu a vistoria de saída da {loc}", placa)
    assert _resumo("locacao.vistoria_saida") == f"Vistoria de saída da {loc} registrada"
    _assinar(locacao.pk)
    parcela = None
    for conta in ContaReceber.objects.filter(origem_tipo="locacao", origem_id=locacao.pk):
        if conta.tipo in ("entrada", "caucao") or conta.numero_parcela == 1:
            financeiro.marcar_paga(conta, forma="pix")
            parcela = conta if conta.numero_parcela == 1 else parcela
    assert parcela is not None
    pagamento = EventoAuditoria.objects.get(acao="conta_receber.pagar", objeto_id=parcela.pk)
    assert textos.texto(pagamento, {}).resumo == (
        f"Registrou o pagamento da parcela 1 de {parcela.total_parcelas} da {loc}"
    )
    assert textos.texto(pagamento, {}).detalhe.endswith("· Pix")
    assert _resumo("locacao.primeiro_pagamento") == f"1º pagamento da {loc} recebido"
    assert _resumo("locacao.retirada") == f"Retirada da {loc} registrada"
    assert _resumo("veiculo.alugado") == f"Veículo {placa} alugado na {loc}"
    assert _resumo("venda.concluir_da_locacao") == f"Venda {ven} concluída na retirada"


def test_aud_01_cancelar_locacao_diz_qual_conta(cenario, pop, proposta_da_pop):  # noqa: F811
    """Rodada da QA (#947): a locação cancelada dava 105 linhas iguais "Cancelou a conta a
    receber"; agora cada linha diz a conta, e a página inteira lê as contas numa consulta."""
    locacao = _gerada(cenario, proposta_da_pop)
    locacoes_services.cancelar(locacao, cenario.pessoas["Rodrigo"], motivo="Desistiu")
    eventos = list(EventoAuditoria.objects.filter(acao="conta_receber.cancelar").order_by("id"))
    contas = ContaReceber.objects.filter(origem_tipo="locacao", origem_id=locacao.pk)
    assert len(eventos) == contas.count() > 2
    apoio: dict[str, Any] = {}
    resumos = {textos.texto(e, apoio).resumo for e in eventos}
    total = contas.filter(tipo="parcela").first().total_parcelas  # type: ignore[union-attr]
    loc = locacao.codigo
    assert f"Cancelou a parcela 1 de {total} da {loc}" in resumos
    # LOC-16: a caução maior que a parcela leva a última (R$ 0,00), que não nasce.
    ultima = max(contas.filter(tipo="parcela").values_list("numero_parcela", flat=True))
    assert f"Cancelou a parcela {ultima} de {total} da {loc}" in resumos
    assert f"Cancelou a caução da {loc}" in resumos
    assert f"Cancelou a entrada da {loc}" in resumos
    assert len(resumos) == len(eventos)  # nenhuma linha igual à outra
    # A página toda pede as contas uma vez (a 1ª conta traz as da mesma origem).
    pagina: dict[str, Any] = {}
    with CaptureQueriesContext(connection) as consultas:
        for evento in eventos:
            textos.texto(evento, pagina)
    das_contas = [q for q in consultas.captured_queries if "financeiro_contareceber" in q["sql"]]
    assert len(das_contas) == 2  # não uma por linha (o SET search_path da empresa não conta)


def test_aud_01_rotina_da_fipe_com_o_mes_e_as_placas():
    """Rodada 2 da QA: "Veículo: referencia fipe rotina" saía cru."""
    lote = EventoAuditoria(
        acao="veiculo.referencia_fipe_rotina",
        depois={"mes": "2026-10", "veiculos": [{"placa": "SAK-1D39"}, {"placa": "RTA-2C55"}]},
    )
    texto = textos.texto(lote, {})
    assert (texto.resumo, texto.detalhe) == (
        "Rotina da FIPE: referência de 10/2026 atualizada em 2 veículos",
        "SAK-1D39, RTA-2C55",
    )
    antigo = EventoAuditoria(acao="contrato.gerar", depois={}, objeto_codigo="")
    assert textos.texto(antigo, {}).resumo == "Gerou o contrato"
