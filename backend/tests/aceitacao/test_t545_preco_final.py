"""T-545 · Preço final digitado na venda (`VEN-02`, `VEI-13`, `APR-01`; pontos T-545 · 1A, 2A, 3A,
4B e 5A; `docs/api/vendas.md`, "Preço final digitado"; critérios CA-545-01 a 19).

Cenário da T-015: Moto Rápida, Filial Centro, 07 out 2026, 10:00. VEN-0177: CB 300F, preço de
tabela R$ 22.900,00 (o valor de venda do veículo), limite sem aprovação R$ 1.145,00 (5%). Casos
"VEN-0177 à vista com o preço final digitado (T-545)" e "VEN-0177 entrada + parcelas com o preço
final digitado (T-545)" de `dados-de-teste.md`: R$ 21.000,00 = 8,30% (vai ao gerente, comissão
R$ 630,00); R$ 21.800,00 = 4,81%; R$ 21.755,00 = 5,00%; R$ 21.754,99 = 5,01%; R$ 23.000,00 sobe o
preço de tabela e o valor de venda do veículo (comissão R$ 690,00).
"""

from typing import Any

import pytest

from apps.aprovacoes import services as aprovacoes_services
from apps.auditoria.models import EventoAuditoria
from apps.veiculos.models import HistoricoPrecoVeiculo, Veiculo
from apps.vendas import envio
from apps.vendas.models import Venda

from .test_t015_locacoes import Cenario, cenario  # noqa: F401
from .test_t502_fluxo_de_venda import SIMULAR, VENDAS, _api, _cb, _comissao, _criar, _pedido
from .test_t502b_assinatura_e_vendida import modelo_de_venda  # noqa: F401
from .test_t543_venda import CONDICOES_POP, pop, sak  # noqa: F401

pytestmark = pytest.mark.usefixtures("modelo_de_venda")

ACIMA = "Acima de 5% precisa do gerente. Use Pedir aprovação."
MENSAIS_12: dict[str, Any] = {
    "periodicidade": "mensal",
    "parcelas": 12,
    "entrada_centavos": 500000,
    "modo": "calcular",
    "juros_mes_pct": "0.00",
}


def _simular(cenario: Cenario, veiculo: Veiculo, quem: str = "Bruna", **campos: Any) -> Any:  # noqa: F811
    resposta = _api(cenario, quem).post(
        SIMULAR, {"veiculo_id": veiculo.pk, **campos}, format="json"
    )
    assert resposta.status_code == 200, resposta.json()
    return resposta.json()


def _patch(cenario: Cenario, venda_id: int, quem: str = "Bruna", **campos: Any) -> Any:  # noqa: F811
    return _api(cenario, quem).patch(f"{VENDAS}{venda_id}/", campos, format="json")


def _detalhe(cenario: Cenario, venda_id: int, quem: str = "Bruna") -> dict[str, Any]:  # noqa: F811
    resposta = _api(cenario, quem).get(f"{VENDAS}{venda_id}/")
    assert resposta.status_code == 200
    return dict(resposta.json())


def _pedida(cenario: Cenario, **campos: Any) -> int:  # noqa: F811
    """A VEN-0177 com o preço final de R$ 21.000,00, à vista, no pedido ao gerente."""
    corpo = {"forma": "a_vista", "preco_final_centavos": 2100000, "motivo": "Cliente à vista"}
    resposta = _criar(cenario, "pedir_aprovacao", **{**corpo, **campos})
    assert resposta.status_code == 201, resposta.json()
    return int(resposta.json()["id"])


# --- Os dois campos e a conta (pontos 2A e 3A) ---


def test_ven_02_campos_ligados_vale_o_ultimo_digitado(cenario):  # noqa: F811
    """CA-545-01, 02: o preço final dá o desconto; o percentual dá o preço, como antes."""
    cb = _cb(cenario)
    pelo_preco = _simular(cenario, cb, forma="a_vista", preco_final_centavos=2100000)
    assert (pelo_preco["desconto_por"], pelo_preco["desconto_pct"]) == ("preco_final", "8.30")
    assert (pelo_preco["desconto_centavos"], pelo_preco["preco_final_centavos"]) == (
        190000,
        2100000,
    )
    assert pelo_preco["precisa_aprovacao"] is True
    assert (pelo_preco["preco_tabela_sobe"], pelo_preco["aviso_preco_tabela"]) == (None, None)
    pelo_pct = _simular(cenario, cb, forma="a_vista", desconto_pct="5.00")
    assert (pelo_pct["desconto_por"], pelo_pct["preco_final_centavos"]) == ("percentual", 2175500)
    oito = _simular(cenario, cb, forma="a_vista", desconto_pct="8.00")
    assert (oito["desconto_centavos"], oito["preco_final_centavos"]) == (183200, 2106800)
    assert oito["precisa_aprovacao"] is True


def test_ven_02_percentual_para_cima_e_alcada_pela_conta_exata(cenario):  # noqa: F811
    """CA-545-04 a 06: 4,81% e 5,00% passam sozinhos; 5,01% (R$ 1.145,01) pede o gerente, e
    enviar sem a aprovação recebe a recusa de hoje no campo do preço."""
    cb = _cb(cenario)
    casos: list[tuple[int, int, str, bool]] = [
        (2180000, 110000, "4.81", False),
        (2175500, 114500, "5.00", False),
        (2175499, 114501, "5.01", True),
    ]
    for preco, desconto, pct, pede in casos:
        conta = _simular(cenario, cb, forma="a_vista", preco_final_centavos=preco)
        assert (conta["desconto_centavos"], conta["desconto_pct"]) == (desconto, pct)
        assert conta["precisa_aprovacao"] is pede
    recusada = _criar(cenario, "enviar", forma="a_vista", preco_final_centavos=2175499)
    assert recusada.status_code == 400
    assert recusada.json()["campos"]["preco_final_centavos"] == [ACIMA]
    enviada = _criar(cenario, "enviar", forma="a_vista", preco_final_centavos=2180000)
    assert enviada.status_code == 201, enviada.json()
    venda = Venda.objects.get(pk=enviada.json()["id"])
    assert (venda.status, venda.preco_final_centavos, str(venda.desconto_pct)) == (
        "proposta",
        2180000,
        "4.81",
    )


# --- O que se grava, o pedido e a decisão (pontos 1A e 2A, APR-01) ---


def test_ven_02_apr_01_grava_o_preco_exato_depois_da_aprovacao(cenario):  # noqa: F811
    """CA-545-03, 07, 18: o pedido leva o preço; aprovado, a venda volta com R$ 21.000,00 exato
    (não R$ 20.999,30 de 8,30%), e a comissão é de R$ 630,00."""
    venda_id = _pedida(cenario)
    rodrigo = cenario.pessoas["Rodrigo"]
    detalhe = _detalhe(cenario, venda_id)
    assert detalhe["aprovacao"]["texto"] == (
        f"Pedido de 8,30% (preço final de R$ 21.000,00) enviado para {rodrigo.nome}. Você não "
        "edita a proposta até ele decidir."
    )
    pedido = _pedido(venda_id)
    assert pedido.detalhe.endswith("desconto de 8,30% · preço final R$ 21.000,00")
    assert pedido.dados["desconto_por"] == "preco_final"
    assert pedido.dados["preco_final_centavos"] == 2100000
    assert pedido.valor_centavos == 190000
    assert _comissao(venda_id).valor_centavos == 63000
    aprovacoes_services.aprovar(pedido, rodrigo)
    venda = Venda.objects.get(pk=venda_id)
    assert (venda.status, venda.desconto_por) == ("proposta", "preco_final")
    assert (venda.preco_final_centavos, venda.desconto_centavos) == (2100000, 190000)
    assert (str(venda.desconto_pct), venda.desconto_aprovado_centavos) == ("8.30", 190000)
    depois = _detalhe(cenario, venda_id)
    assert depois["calculo"]["preco_final_centavos"] == 2100000
    assert depois["calculo"]["desconto_por"] == "preco_final"
    assert depois["calculo"]["precisa_aprovacao"] is False
    assert depois["calculo"]["comissao_centavos"] == 63000
    assert depois["aprovacao"]["desconto_aprovado_centavos"] == 190000


def test_apr_01_aprovado_se_compara_em_reais(cenario):  # noqa: F811
    """`vendas.md`, "Já aprovado": o gerente aprovou R$ 1.900,00; 8,30% digitado depois dá
    R$ 1.900,70 e pede de novo; o mesmo preço passa."""
    venda_id = _pedida(cenario)
    aprovacoes_services.aprovar(_pedido(venda_id), cenario.pessoas["Rodrigo"])
    mais = _patch(cenario, venda_id, desconto_pct="8.30")
    assert mais.status_code == 400
    assert mais.json()["campos"]["desconto_pct"] == [ACIMA]
    igual = _patch(cenario, venda_id, preco_final_centavos=2100000)
    assert igual.status_code == 200, igual.json()


def test_apr_01_recusa_do_preco_final_volta_ao_preco_de_tabela(cenario):  # noqa: F811
    """CA-545-07: recusado, o preço volta a R$ 22.900,00 com desconto zero, e o texto traz 8,30%."""
    venda_id = _pedida(cenario)
    rodrigo = cenario.pessoas["Rodrigo"]
    aprovacoes_services.recusar(_pedido(venda_id), rodrigo, "Margem baixa neste mês")
    venda = Venda.objects.get(pk=venda_id)
    assert (venda.desconto_por, venda.desconto_centavos, venda.preco_final_centavos) == (
        "percentual",
        0,
        2290000,
    )
    assert _detalhe(cenario, venda_id)["aprovacao"]["texto"] == (
        f"Desconto de 8,30% recusado por {rodrigo.nome}: margem baixa neste mês. Dê até 5% ou "
        "peça uma nova aprovação."
    )
    assert _comissao(venda_id).valor_centavos == 68700


def test_apr_01_pedir_aprovacao_com_o_preco_final(cenario):  # noqa: F811
    """`POST /pedir-aprovacao/` aceita `preco_final_centavos` no lugar de `desconto_pct`."""
    criada = _criar(cenario, "enviar", forma="a_vista")
    assert criada.status_code == 201, criada.json()
    venda_id = criada.json()["id"]
    pedido = _api(cenario).post(
        f"{VENDAS}{venda_id}/pedir-aprovacao/", {"preco_final_centavos": 2100000}, format="json"
    )
    assert pedido.status_code == 200, pedido.json()
    venda = Venda.objects.get(pk=venda_id)
    assert (venda.status, venda.desconto_por, venda.preco_final_centavos) == (
        "aguardando_aprovacao",
        "preco_final",
        2100000,
    )
    assert venda.desconto_pedido_por == "preco_final"


# --- Limites (CA-545-08) ---


def test_ven_02_limites_do_preco_final(cenario):  # noqa: F811
    zero = _criar(cenario, "interessado", forma="a_vista", preco_final_centavos=0)
    assert zero.status_code == 400
    assert zero.json()["campos"]["preco_final_centavos"] == ["Informe o preço final."]
    os_dois = _criar(
        cenario, "interessado", forma="a_vista", preco_final_centavos=2100000, desconto_pct="1"
    )
    assert os_dois.status_code == 400
    assert os_dois.json()["campos"]["preco_final_centavos"] == [
        "Mande o desconto ou o preço final, não os dois."
    ]
    entrada = _criar(
        cenario,
        "interessado",
        forma="entrada_parcelas",
        preco_final_centavos=2100000,
        parcelamento={**MENSAIS_12, "entrada_centavos": 2100000},
    )
    assert entrada.status_code == 400
    assert "A entrada tem que ser menor que o preço final." in str(entrada.json())


# --- Preço acima do preço de tabela (ponto 4B; VEN-01, VEI-13, VEI-17) ---


def test_ven_02_preco_acima_da_tabela_ao_vivo_nao_grava(cenario):  # noqa: F811
    """CA-545-09: no `simular`, a tabela nova e o aviso; o veículo e a auditoria não mudam."""
    cb = _cb(cenario)
    eventos = EventoAuditoria.objects.filter(acao="veiculo.precos_salvar").count()
    conta = _simular(cenario, cb, forma="a_vista", preco_final_centavos=2300000)
    assert (conta["preco_tabela_centavos"], conta["desconto_centavos"]) == (2300000, 0)
    assert (conta["desconto_pct"], conta["precisa_aprovacao"]) == ("0.00", False)
    assert conta["preco_tabela_sobe"] == {
        "de_centavos": 2290000,
        "para_centavos": 2300000,
        "veiculo_sobe": True,
    }
    assert conta["aviso_preco_tabela"] == (
        "O preço de tabela passa a R$ 23.000,00, e o valor de venda do veículo também."
    )
    cb.refresh_from_db()
    assert cb.valor_venda_centavos == 2290000
    assert EventoAuditoria.objects.filter(acao="veiculo.precos_salvar").count() == eventos


def test_vei_13_preco_acima_da_tabela_sobe_o_valor_de_venda_ao_salvar(cenario):  # noqa: F811
    """CA-545-10 a 12: a venda e a CB 300F passam a R$ 23.000,00 na mesma gravação, com o evento,
    o histórico e quem subiu; depois, o desconto é sobre a tabela nova, o veículo não desce, a
    venda aberta antes fica com R$ 22.900,00, a nova vem com R$ 23.000,00, e perder não desfaz."""
    cb = _cb(cenario)
    antes = _criar(cenario, "interessado", forma="a_vista")
    assert antes.status_code == 201, antes.json()
    criada = _criar(cenario, "enviar", forma="a_vista", preco_final_centavos=2300000)
    assert criada.status_code == 201, criada.json()
    venda_id = criada.json()["id"]
    venda = Venda.objects.get(pk=venda_id)
    assert (venda.preco_tabela_centavos, venda.desconto_centavos, venda.preco_final_centavos) == (
        2300000,
        0,
        2300000,
    )
    bruna = cenario.pessoas["Bruna"]
    assert venda.preco_tabela_aumentado_por == bruna
    assert venda.preco_tabela_digitado_por is None
    cb.refresh_from_db()
    assert cb.valor_venda_centavos == 2300000
    linha = HistoricoPrecoVeiculo.objects.get(veiculo=cb, campo="valor_venda_centavos")
    assert (linha.origem, linha.de, linha.para) == ("venda", 2290000, 2300000)
    evento = EventoAuditoria.objects.filter(acao="veiculo.precos_salvar", objeto_id=cb.pk).last()
    assert evento is not None and evento.depois["venda"] == venda.codigo
    detalhe = _detalhe(cenario, venda_id)
    assert detalhe["calculo"]["comissao_centavos"] == 69000
    assert detalhe["preco_tabela_aumentado_por"]["nome"] == bruna.nome
    assert detalhe["preco_tabela_aumentado_texto"] == (
        f"Preço de tabela aumentado por {bruna.nome} na {venda.codigo}"
    )
    # CA-545-11: R$ 21.850,00 = R$ 1.150,00 = 5,00% sobre R$ 23.000,00, sem aprovação.
    menor = _patch(cenario, venda_id, preco_final_centavos=2185000)
    assert menor.status_code == 200, menor.json()
    assert (
        menor.json()["calculo"]["desconto_centavos"],
        menor.json()["calculo"]["desconto_pct"],
    ) == (
        115000,
        "5.00",
    )
    cb.refresh_from_db()
    assert cb.valor_venda_centavos == 2300000
    outra = antes.json()["id"]
    assert Venda.objects.get(pk=outra).preco_tabela_centavos == 2290000
    assert _patch(cenario, outra, forma="a_vista").status_code == 200
    assert Venda.objects.get(pk=outra).preco_tabela_centavos == 2290000
    nova = _simular(cenario, cb)
    assert (nova["preco_tabela_centavos"], nova["preco_tabela_travado"]) == (2300000, True)
    # CA-545-12: perder a venda não desfaz o valor de venda.
    perdida = _api(cenario).post(
        f"{VENDAS}{venda_id}/perder/", {"motivo": "Desistiu"}, format="json"
    )
    assert perdida.status_code == 200, perdida.json()
    cb.refresh_from_db()
    assert cb.valor_venda_centavos == 2300000
    assert (
        HistoricoPrecoVeiculo.objects.filter(veiculo=cb, campo="valor_venda_centavos").count() == 1
    )


def test_vei_13_veiculo_ja_maior_nao_desce_e_o_aviso_perde_o_fim(cenario):  # noqa: F811
    """Leitura 1 do arquiteto: o veículo fica com o maior; o aviso diz só a tabela."""
    cb = _cb(cenario)
    antes = _criar(cenario, "interessado", forma="a_vista")
    assert antes.status_code == 201, antes.json()
    Veiculo.objects.filter(pk=cb.pk).update(valor_venda_centavos=2400000)
    conta = (
        _api(cenario)
        .post(
            SIMULAR,
            {"venda_id": antes.json()["id"], "forma": "a_vista", "preco_final_centavos": 2300000},
            format="json",
        )
        .json()
    )
    assert conta["preco_tabela_sobe"]["veiculo_sobe"] is False
    assert conta["aviso_preco_tabela"] == "O preço de tabela passa a R$ 23.000,00."
    salva = _patch(cenario, antes.json()["id"], preco_final_centavos=2300000)
    assert salva.status_code == 200, salva.json()
    cb.refresh_from_db()
    assert cb.valor_venda_centavos == 2400000
    assert not HistoricoPrecoVeiculo.objects.filter(veiculo=cb, origem="venda").exists()


def test_vei_13_sem_preco_de_tabela_o_preco_final_vira_a_tabela(cenario, sak):  # noqa: F811
    """CA-545-13: a CG 160 Fan sem valor de venda; R$ 12.480,00 digitado vira o preço de tabela,
    como o preço digitado da T-543."""
    corpo = {
        "veiculo_id": sak.pk,
        "cliente_id": cenario.cliente("Diego").pk,
        "acao": "enviar",
        "forma": "a_vista",
        "preco_final_centavos": 1248000,
    }
    resposta = _api(cenario).post(VENDAS, corpo, format="json")
    assert resposta.status_code == 201, resposta.json()
    venda = Venda.objects.get(pk=resposta.json()["id"])
    assert (venda.preco_tabela_centavos, venda.desconto_centavos) == (1248000, 0)
    assert venda.preco_tabela_digitado_por == cenario.pessoas["Bruna"]
    assert venda.preco_tabela_aumentado_por is None
    sak.refresh_from_db()
    assert sak.valor_venda_centavos == 1248000
    linha = HistoricoPrecoVeiculo.objects.get(veiculo=sak, campo="valor_venda_centavos")
    assert (linha.de, linha.para) == (None, 1248000)


# --- Em qualquer forma (ponto 5A; VEN-04, VEN-29, VEN-30) ---


def test_ven_04_entrada_e_parcelas_saem_do_preco_digitado(cenario):  # noqa: F811
    """CA-545-14: R$ 21.000,00 aprovado, entrada R$ 5.000,00, 12 mensais: sem juros, 11 de
    R$ 1.333,33 e a última de R$ 1.333,37; a 1,00%, 12 de R$ 1.421,58 (total R$ 22.058,96)."""
    venda_id = _pedida(cenario, forma="entrada_parcelas", parcelamento=MENSAIS_12)
    aprovacoes_services.aprovar(_pedido(venda_id), cenario.pessoas["Rodrigo"])
    conta = _detalhe(cenario, venda_id)["calculo"]
    assert conta["parcelamento"]["financiado_centavos"] == 1600000
    assert (conta["parcela_centavos"], conta["ultima_parcela_centavos"]) == (133333, 133337)
    assert conta["comissao_centavos"] == 63000
    com_juros = _patch(cenario, venda_id, parcelamento={**MENSAIS_12, "juros_mes_pct": "1.00"})
    assert com_juros.status_code == 200, com_juros.json()
    parcelamento = com_juros.json()["calculo"]["parcelamento"]
    assert parcelamento["parcela_centavos"] == 142158
    assert (parcelamento["total_a_prazo_centavos"], parcelamento["juros_no_prazo_centavos"]) == (
        2205896,
        105896,
    )
    assert com_juros.json()["calculo"]["preco_final_centavos"] == 2100000
    assert com_juros.json()["calculo"]["comissao_centavos"] == 63000


def test_ven_29_mudar_a_forma_mantem_o_preco_digitado(cenario):  # noqa: F811
    """CA-545-15: R$ 21.800,00 no à vista continua com 4,81% na entrada + parcelas e na volta."""
    criada = _criar(cenario, "interessado", forma="a_vista", preco_final_centavos=2180000)
    assert criada.status_code == 201, criada.json()
    venda_id = criada.json()["id"]
    parcelada = _patch(cenario, venda_id, forma="entrada_parcelas")
    assert parcelada.status_code == 200, parcelada.json()
    assert (
        parcelada.json()["calculo"]["preco_final_centavos"],
        parcelada.json()["calculo"]["desconto_pct"],
    ) == (
        2180000,
        "4.81",
    )
    assert parcelada.json()["parcelamento"]["parcelas"] is None
    volta = _patch(cenario, venda_id, forma="a_vista")
    assert volta.json()["calculo"]["preco_final_centavos"] == 2180000


def test_ven_30_locacao_com_compra_com_o_preco_digitado(cenario, pop):  # noqa: F811
    """CA-545-16: a Pop de R$ 15.900,00 por R$ 15.500,00 (2,52%), entrada R$ 1.000,00: R$ 156,91
    da moto + R$ 29,77 = R$ 186,68 por semana; recebe pela moto R$ 17.318,64. Mudar para a venda
    normal mantém o preço."""
    corpo: dict[str, Any] = {
        "modalidade": "locacao_compra",
        "condicoes_compra": CONDICOES_POP,
        "preco_final_centavos": 1550000,
    }
    conta = _simular(cenario, pop, **corpo)
    assert (conta["desconto_centavos"], conta["desconto_pct"]) == (40000, "2.52")
    assert conta["precisa_aprovacao"] is False
    compra = conta["compra"]
    assert (compra["parcela_moto_centavos"], compra["parcela_cliente_centavos"]) == (15691, 18668)
    assert compra["recebe_pela_moto_centavos"] == 1731864
    criada = _api(cenario).post(
        VENDAS,
        {
            "veiculo_id": pop.pk,
            "cliente_id": cenario.cliente("Diego").pk,
            "acao": "interessado",
            **corpo,
        },
        format="json",
    )
    assert criada.status_code == 201, criada.json()
    venda_id = criada.json()["id"]
    normal = _patch(cenario, venda_id, modalidade="venda", forma="a_vista")
    assert normal.status_code == 200, normal.json()
    assert normal.json()["calculo"]["preco_final_centavos"] == 1550000


# --- PDF e quem digita (CA-545-17, 19) ---


def test_ven_15_pdf_mostra_o_desconto_com_2_casas_e_o_valor(cenario):  # noqa: F811
    venda_id = _pedida(cenario)
    aprovacoes_services.aprovar(_pedido(venda_id), cenario.pessoas["Rodrigo"])
    html = envio.corpo(Venda.objects.get(pk=venda_id))
    assert "Desconto de 8,30% (R$ 1.900,00)" in html
    assert "R$ 21.000,00" in html and "R$ 22.900,00" in html
    oito = _criar(
        cenario, "pedir_aprovacao", veiculo=_cb(cenario, 1), forma="a_vista", desconto_pct="8.00"
    )
    assert oito.status_code == 201, oito.json()
    assert "Desconto de 8,00% (R$ 1.832,00)" in envio.corpo(Venda.objects.get(pk=oito.json()["id"]))


def test_ven_13_quem_digita_o_preco_final(cenario):  # noqa: F811
    """CA-545-19: a vendedora numa venda que não é dela recebe a mesma recusa do desconto (a
    venda nem aparece para ela, USR-08: 404); em `aguardando_aprovacao`, mudar o preço é recusado
    com 409 `APR-01`. O gerente e o administrador digitam nas da filial."""
    do_gerente = _criar(cenario, "interessado", quem="Rodrigo", forma="a_vista")
    assert do_gerente.status_code == 201, do_gerente.json()
    alheia = _patch(cenario, do_gerente.json()["id"], preco_final_centavos=2200000)
    pelo_pct = _patch(cenario, do_gerente.json()["id"], desconto_pct="2.00")
    assert alheia.status_code == pelo_pct.status_code == 404
    for quem in ("Rodrigo", "Mariana"):
        feita = _patch(cenario, do_gerente.json()["id"], quem, preco_final_centavos=2200000)
        assert feita.status_code == 200, feita.json()
    venda_id = _pedida(cenario)
    esperando = _patch(cenario, venda_id, preco_final_centavos=2200000)
    assert esperando.status_code == 409
    assert esperando.json()["codigo"] == "APR-01"
