"""T-503 · O que a tela `Vendas` da referência pede à API: a busca da lista, a comissão de
"Vendidas em <mês>" e a linha do cartão "Aguardando aprovação" (`docs/api/vendas.md`).

Cenário da fase 1c (`test_t502_fase_1c.vendas`): Moto Rápida, Filial Centro, 07 out 2026. As 4
vendidas da Bruna em outubro somam R$ 31.200,00, e a comissão de 3% dá R$ 936,00 (`FIN-10`,
CA-523-05). A VEN-0177 (R$ 21.068,00, 8% de desconto) espera o gerente, com a comissão
`pendente` de R$ 632,04.
"""

from decimal import Decimal
from types import SimpleNamespace
from typing import Any

from apps.empresas.models import ConfiguracaoEmpresa
from apps.financeiro.models import Comissao
from apps.veiculos.models import Veiculo
from apps.vendas import selectors
from apps.vendas.models import Venda
from comum.estados import transicionar

from .test_t015_locacoes import Cenario, cenario  # noqa: F401
from .test_t502_fase_1c import VENDAS, _resumo, _venda, vendas  # noqa: F401

CAMINHO = {"pendente": (), "confirmada": ("confirmada",), "paga": ("confirmada", "paga")}


def _comissao(venda: Venda, status: str, pct: int = 3) -> Comissao:
    """A comissão de venda nasce `pendente` e anda pela máquina de estados (`FIN-09`)."""
    assert venda.vendedor is not None
    base = venda.preco_final_centavos or 0
    comissao = Comissao.objects.create(
        usuario=venda.vendedor,
        base_centavos=base,
        regra="percentual_venda",
        pct=pct,
        valor_centavos=base * pct // 100,
        origem_tipo="venda",
        origem_id=venda.pk,
        origem_codigo=venda.codigo,
    )
    for passo in CAMINHO.get(status, ("estornada",)):
        _mudar(comissao, passo)
    return comissao


def _mudar(comissao: Comissao, status: str) -> None:
    transicionar(comissao, status, acao="comissao.teste", regra="FIN-09")


def _da_venda(venda: Venda) -> Comissao:
    return Comissao.objects.get(origem_tipo="venda", origem_id=venda.pk)


def _comissoes_de_outubro(vendas: dict[str, Venda]) -> None:  # noqa: F811
    """R$ 180,00 + R$ 216,00 + R$ 240,00 + R$ 300,00 = R$ 936,00 confirmados; a pendente da
    VEN-0177 (não vendida) e uma estornada não entram."""
    for chave in ("out0", "out1", "out2", "out3"):
        _comissao(vendas[chave], "confirmada")
    _comissao(vendas["ven_0177"], "pendente")
    _comissao(vendas["set0"], "estornada")


# --- Comissão de "Vendidas em outubro" (FIN-09) ---


def test_ven_12_fin_09_comissao_das_vendidas_de_outubro(cenario, vendas):  # noqa: F811
    _comissoes_de_outubro(vendas)
    vendido = _resumo(cenario)["vendido"]
    assert (vendido["soma_centavos"], vendido["comissao_centavos"]) == (3120000, 93600)
    # A estornada não conta: a venda de outubro cancelada pela VEN-07 sai, e a comissão também.
    _mudar(_da_venda(vendas["out3"]), "estornada")
    assert _resumo(cenario)["vendido"]["comissao_centavos"] == 63600
    # Mês sem venda: zero.
    assert _resumo(cenario, mes="2026-11")["vendido"]["comissao_centavos"] == 0


def test_ven_12_fin_09_a_paga_continua_contando(cenario, vendas):  # noqa: F811
    _comissoes_de_outubro(vendas)
    _mudar(_da_venda(vendas["out0"]), "paga")
    assert _resumo(cenario)["vendido"]["comissao_centavos"] == 93600


def test_usr_08_fin_09_vendedora_ve_so_a_comissao_dela(cenario, vendas):  # noqa: F811
    """A venda de outubro do Rodrigo (R$ 19.000,00, comissão R$ 570,00) soma para o gerente e
    não aparece para a Bruna, como na lista."""
    _comissoes_de_outubro(vendas)
    do_rodrigo = _venda(
        cenario,
        1900000,
        "vendida",
        criada="2026-10-04 09:00",
        proposta="2026-10-04 09:00",
        vendida="2026-10-04 15:00",
        veiculo=5,
        quem="Rodrigo",
    )
    _comissao(do_rodrigo, "confirmada")
    assert _resumo(cenario, "Rodrigo")["vendido"]["comissao_centavos"] == 93600 + 57000
    assert _resumo(cenario, "Bruna")["vendido"]["comissao_centavos"] == 93600


# --- A linha do cartão "Aguardando aprovação" (VEN-02) ---


def test_ven_02_cartao_aguardando_aprovacao_com_o_limite_da_venda(cenario, vendas):  # noqa: F811
    """O limite da venda é fixo em 5% (decisão do dono de 18 nov 2026): mudar o "desconto sem
    aprovação" da empresa, que é da locação, não muda o texto."""
    corpo = _resumo(cenario)["em_negociacao"]
    assert (corpo["aguardando_aprovacao"], corpo["aguardando_texto"]) == (
        1,
        "desconto acima de 5%",
    )
    configuracao = ConfiguracaoEmpresa.objects.first() or ConfiguracaoEmpresa()
    configuracao.desconto_sem_aprovacao_pct = Decimal("10.00")
    configuracao.save()
    assert _resumo(cenario)["em_negociacao"]["aguardando_texto"] == "desconto acima de 5%"


# --- Busca da lista ---


def _busca(cenario: Cenario, texto: str, quem: str = "Rodrigo", **params: Any) -> set[int]:  # noqa: F811
    resposta = cenario.moto.api(quem).get(VENDAS, {"busca": texto, **params})
    assert resposta.status_code == 200, resposta.json()
    return {v["id"] for v in resposta.json()["resultados"]}


def _preparar_busca(vendas: dict[str, Venda]) -> tuple[Venda, Venda, Venda]:  # noqa: F811
    """A proposta de R$ 21.800,00 passa a ser de uma Pop 110i; um interessado é a Larissa Souza,
    sem cadastro (VEN-14)."""
    proposta = vendas["proposta"]
    Veiculo.objects.filter(pk=proposta.veiculo_id).update(marca="Honda", modelo="Pop 110i")
    larissa = vendas["interessado0"]
    Venda.objects.filter(pk=larissa.pk).update(cliente=None, interessado_nome="Larissa Souza")
    return vendas["ven_0177"], proposta, larissa


def test_ven_busca_por_numero_placa_modelo_e_cliente(cenario, vendas):  # noqa: F811
    ven_0177, proposta, larissa = _preparar_busca(vendas)
    ven_0177.refresh_from_db()
    # Número da venda, inteiro ou só os dígitos, sem diferença de maiúsculas.
    assert _busca(cenario, ven_0177.codigo) == {ven_0177.pk}
    assert ven_0177.pk in _busca(cenario, ven_0177.codigo.lower())
    # Placa, com ou sem hífen.
    placa = ven_0177.veiculo.placa
    com_hifen = f"{placa[:3]}-{placa[3:]}"
    assert _busca(cenario, com_hifen) == {ven_0177.pk}
    assert _busca(cenario, placa.lower()) == {ven_0177.pk}
    # Modelo, sozinho ou com a marca.
    assert _busca(cenario, "pop 110") == {proposta.pk}
    assert _busca(cenario, "Honda Pop") == {proposta.pk}
    # Nome do cliente e do interessado sem cadastro.
    assert _busca(cenario, "Larissa") == {larissa.pk}
    diego = _busca(cenario, "diego")
    assert larissa.pk not in diego and ven_0177.pk in diego
    # Junto com os outros filtros.
    assert _busca(cenario, "diego", aba="aguardando") == {ven_0177.pk}
    assert _busca(cenario, "Nada parecido") == set()
    # Vazio não filtra.
    assert len(_busca(cenario, "  ")) == len(vendas)


def test_ven_busca_da_vendedora_so_nas_vendas_dela(cenario, vendas):  # noqa: F811
    do_rodrigo = vendas["set3"]
    do_rodrigo.refresh_from_db()
    assert _busca(cenario, do_rodrigo.codigo, "Rodrigo") == {do_rodrigo.pk}
    assert _busca(cenario, do_rodrigo.codigo, "Bruna") == set()


def test_aud_09_suporte_nao_busca_pelo_nome_do_interessado(cenario, vendas):  # noqa: F811
    """O suporte vê "L. S." no lugar do nome do interessado, então a busca não o procura ali; o
    cliente com cadastro aparece por inteiro e continua achado."""
    _, _, larissa = _preparar_busca(vendas)
    qs = Venda.objects.all()
    suporte = SimpleNamespace(e_suporte=True)
    equipe = SimpleNamespace(e_suporte=False)
    assert set(selectors.buscar(qs, "Larissa", equipe).values_list("id", flat=True)) == {larissa.pk}
    assert not selectors.buscar(qs, "Larissa", suporte).exists()
    assert selectors.buscar(qs, "Diego", suporte).exists()
