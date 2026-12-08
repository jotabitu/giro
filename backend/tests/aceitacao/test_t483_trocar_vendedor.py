# ruff: noqa: F811 - as fixtures importadas voltam como parâmetro dos testes
"""T-483 · "Trocar vendedor" (`VEN-28`, "Trocar o vendedor"; pontos T-483 qa · 2, 3 e 4, padrão A;
`FIN-09`; `docs/api/vendas.md`).

Cenário da T-015: Moto Rápida, Filial Centro, 07 out 2026, 10:00. A Bruna (vendedora) cria a
venda; o Rodrigo (gerente) troca o vendedor. A venda do site sem vendedor e o modo suporte ficam em
`test_t483_vitrine_publica.py`, com o seed da vitrine.
"""

from typing import Any

from apps.auditoria.models import EventoAuditoria
from apps.contas.models import StatusUsuario, Usuario
from apps.financeiro.models import Comissao
from apps.vendas.models import Venda
from comum.estados import transicionar
from seed.ator import como

from .test_t013_veiculos import _caucaia
from .test_t015_locacoes import Cenario, cenario  # noqa: F401
from .test_t420_venda_da_quitacao import quitada  # noqa: F401
from .test_t502_fluxo_de_venda import VEN_0177, _api, _criada

VENDAS = "/api/vendas/"
FRASE = "{} passa a ser o vendedor desta venda e recebe a comissão dela."


def _trocar(cenario: Cenario, venda_id: int, pessoa: Any, quem: str = "Rodrigo", **cab: str):
    api = _api(cenario, quem)
    if cab:
        api = cenario.moto.api(quem, **cab)
    return api.patch(f"{VENDAS}{venda_id}/vendedor/", {"vendedor_id": pessoa}, format="json")


def _detalhe(cenario: Cenario, venda_id: int, quem: str = "Rodrigo") -> dict[str, Any]:
    resposta = _api(cenario, quem).get(f"{VENDAS}{venda_id}/")
    assert resposta.status_code == 200, resposta.json()
    return dict(resposta.json())


def test_ven_28_trocar_vendedor_janela_e_lista(cenario):
    """A janela vem da API: a frase sem nome, as pessoas ativas que vendem na filial (vendedor,
    gerente e administrador), cada uma com a sua frase, e o vendedor atual marcado."""
    criada = _criada(cenario, "enviar", forma="a_vista", desconto_pct="2.00")
    acao = _detalhe(cenario, criada["id"])["acoes"]["trocar_vendedor"]
    assert (acao["permitido"], acao["motivo"]) == (True, None)
    janela = acao["janela"]
    assert (janela["titulo"], janela["botao"]) == ("Trocar vendedor", "Trocar vendedor")
    assert janela["texto"] == FRASE.format("Quem você escolher")
    bruna, mariana, rodrigo = (cenario.pessoas[n].nome for n in ("Bruna", "Mariana", "Rodrigo"))
    assert [(p["nome"], p["atual"]) for p in janela["pessoas"]] == [
        (bruna, True),
        (mariana, False),
        (rodrigo, False),
    ]
    assert janela["pessoas"][1]["texto"] == FRASE.format(mariana)
    assert set(janela["pessoas"][0]) == {"id", "nome", "texto", "atual"}
    # Na lista, sem a janela.
    lista = _api(cenario, "Rodrigo").get(VENDAS).json()["resultados"]
    item = next(v for v in lista if v["id"] == criada["id"])
    assert item["acoes"]["trocar_vendedor"] == {"permitido": True, "motivo": None, "janela": None}
    # O vendedor não troca nem vê a ação.
    pela_bruna = _detalhe(cenario, criada["id"], "Bruna")["acoes"]["trocar_vendedor"]
    assert pela_bruna == {"permitido": False, "motivo": None, "janela": None}
    # Pessoa inativa não entra.
    mariana_db = Usuario.objects.get(pk=cenario.pessoas["Mariana"].pk)
    with como(mariana_db):
        transicionar(mariana_db, StatusUsuario.DESATIVADO, motivo="Teste")
    nomes = [
        p["nome"]
        for p in _detalhe(cenario, criada["id"])["acoes"]["trocar_vendedor"]["janela"]["pessoas"]
    ]
    assert nomes == [bruna, rodrigo]


def test_ven_28_trocar_vendedor_mensagem_e_evento(cenario):
    criada = _criada(cenario, "enviar", forma="a_vista", desconto_pct="2.00")
    mariana = cenario.pessoas["Mariana"]
    resposta = _trocar(cenario, criada["id"], mariana.pk)
    assert resposta.status_code == 200, resposta.json()
    assert set(resposta.json()) == {"mensagem", "venda"}
    assert resposta.json()["mensagem"] == f"Vendedor trocado para {mariana.nome}."
    venda = resposta.json()["venda"]
    assert venda["vendedor"]["nome"] == mariana.nome
    pessoas = venda["acoes"]["trocar_vendedor"]["janela"]["pessoas"]
    assert [p["id"] for p in pessoas if p["atual"]] == [mariana.pk]
    evento = EventoAuditoria.objects.get(acao="venda.trocar_vendedor", objeto_id=criada["id"])
    assert (evento.antes, evento.depois) == (
        {"vendedor": cenario.pessoas["Bruna"].nome},
        {"vendedor": mariana.nome},
    )
    # Escolher o vendedor atual não muda nada.
    de_novo = _trocar(cenario, criada["id"], mariana.pk)
    assert de_novo.status_code == 200
    assert EventoAuditoria.objects.filter(acao="venda.trocar_vendedor").count() == 1


def test_ven_28_fin_09_comissao_pendente_passa_ao_novo(cenario):
    """VEN-0177 com o pedido de desconto: a comissão `pendente` de R$ 632,04 da Bruna é estornada
    e lançada para a Mariana."""
    criada = _criada(cenario, "pedir_aprovacao", motivo="Cliente fiel", **VEN_0177)
    resposta = _trocar(cenario, criada["id"], cenario.pessoas["Mariana"].pk)
    assert resposta.status_code == 200, resposta.json()
    comissoes = {
        (c.usuario_id, c.status): c.valor_centavos
        for c in Comissao.objects.filter(origem_tipo="venda", origem_id=criada["id"])
    }
    assert comissoes[(cenario.pessoas["Mariana"].pk, "pendente")] == 63204
    assert (cenario.pessoas["Bruna"].pk, "pendente") not in comissoes


def test_ven_28_trocar_vendedor_recusas(cenario):
    criada = _criada(cenario, "enviar", forma="a_vista", desconto_pct="2.00")
    venda_id = criada["id"]
    # Pessoa fora da lista (o João é vistoriador): 400 no campo.
    errado = _trocar(cenario, venda_id, cenario.pessoas["João"].pk)
    assert errado.status_code == 400
    assert errado.json()["campos"] == {
        "vendedor_id": ["Escolha uma pessoa ativa que vende nesta filial."]
    }
    # Outro perfil: 403.
    pela_bruna = _trocar(cenario, venda_id, cenario.pessoas["Mariana"].pk, "Bruna")
    assert pela_bruna.status_code == 403
    assert pela_bruna.json()["mensagem"] == "Seu perfil não tem acesso a esta ação."
    # Filial de fora: 403 USR-07.
    caucaia = _caucaia(cenario.moto)
    fora = _trocar(cenario, venda_id, cenario.pessoas["Mariana"].pk, HTTP_X_FILIAL=str(caucaia.pk))
    assert fora.status_code == 403
    assert (fora.json()["codigo"], fora.json()["mensagem"]) == (
        "USR-07",
        "Você não tem acesso a esta filial",
    )
    # Fora de andamento: 409, e a ação some.
    perdida = _api(cenario, "Rodrigo").post(
        f"{VENDAS}{venda_id}/perder/", {"motivo": "Desistiu"}, format="json"
    )
    assert perdida.status_code == 200, perdida.json()
    assert perdida.json()["acoes"]["trocar_vendedor"]["permitido"] is False
    depois = _trocar(cenario, venda_id, cenario.pessoas["Mariana"].pk)
    assert depois.status_code == 409
    assert depois.json()["mensagem"] == "Esta venda não troca mais de vendedor."
    assert Venda.objects.get(pk=venda_id).vendedor == cenario.pessoas["Bruna"]


def test_ven_28_ven_29_venda_da_locacao_nao_troca_vendedor(cenario, quitada):
    venda = Venda.objects.select_related("locacao").get()
    assert venda.locacao is not None
    assert _detalhe(cenario, venda.pk)["acoes"]["trocar_vendedor"]["permitido"] is False
    resposta = _trocar(cenario, venda.pk, cenario.pessoas["Mariana"].pk)
    assert resposta.status_code == 409
    assert resposta.json()["mensagem"] == (
        f"Esta venda segue a locação {venda.locacao.codigo}. Mude pela locação."
    )
