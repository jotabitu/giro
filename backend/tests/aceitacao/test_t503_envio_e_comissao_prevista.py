"""T-503 · Ajustes de API da página da proposta e do início do vendedor (`docs/api/vendas.md`).

- `POST /api/vendas/` com `acao=enviar` devolve o mesmo `texto` e `email_enviado` do
  `POST /enviar/` (`VEN-15`, `VEN-19`).
- O detalhe traz `envio_texto` enquanto a proposta enviada vale, para não sumir ao recarregar.
- O resumo do vendedor traz a `comissao_prevista` com a data do pagamento (`FIN-09`, `FIN-10`):
  outubro da Bruna, R$ 936,00 das vendas + R$ 32,00 das locações = R$ 968,00, paga em 05 nov.
- `propostas_para_retornar` com `status` e `forma_texto`, como a lista.

Moto Rápida, Filial Centro, 07 out 2026 (`test_t502_fase_1c`).
"""

from datetime import date
from typing import Any

from django.core.cache import cache
from django.db import connection

from apps.financeiro.models import Comissao
from apps.plataforma.models import Empresa
from apps.vendas import envio
from apps.vendas.models import Venda

from .test_t015_locacoes import Cenario, cenario  # noqa: F401
from .test_t502_fase_1c import (
    VENDAS,
    _com_email,
    _enviada,
    _resumo,
    vendas,  # noqa: F401
)
from .test_t502_fluxo_de_venda import VEN_0177, _api, _criada, _post
from .test_t503_busca_e_comissao import _comissao, _mudar

COM_EMAIL = (
    "Proposta enviada para diego@exemplo.com em 07 out. "
    "Sem resposta do cliente, ela vence em 14 out."
)
SEM_EMAIL = (
    "A proposta foi salva, mas este cliente não tem e-mail cadastrado. "
    "Copie o link e envie para ele."
)
NOVEMBRO = date(2026, 11, 1)


def _detalhe(cenario: Cenario, venda_id: int) -> dict[str, Any]:  # noqa: F811
    resposta = _api(cenario).get(f"{VENDAS}{venda_id}/")
    assert resposta.status_code == 200, resposta.json()
    return dict(resposta.json())


# --- O envio na criação e no detalhe (VEN-15, VEN-19) ---


def test_ven_19_criar_com_enviar_traz_o_texto_do_envio(
    cenario,  # noqa: F811
    django_capture_on_commit_callbacks,
):
    _com_email(cenario)
    corpo = _enviada(cenario, django_capture_on_commit_callbacks)
    assert corpo["status"] == "proposta"
    assert corpo["email_enviado"] is True
    assert corpo["texto"] == COM_EMAIL
    assert corpo["envio_texto"] == COM_EMAIL


def test_ven_19_criar_com_enviar_sem_email(cenario, django_capture_on_commit_callbacks):  # noqa: F811
    _com_email(cenario, email="")
    corpo = _enviada(cenario, django_capture_on_commit_callbacks)
    assert corpo["email_enviado"] is False
    assert corpo["texto"] == SEM_EMAIL
    assert _detalhe(cenario, corpo["id"])["envio_texto"] == SEM_EMAIL


def test_ven_19_criar_sem_enviar_nao_traz_texto(cenario):  # noqa: F811
    corpo = _criada(cenario, "interessado", **{**VEN_0177, "desconto_pct": "5.00"})
    assert (corpo["email_enviado"], corpo["texto"], corpo["envio_texto"]) == (None, None, None)
    pedido = _criada(cenario, "pedir_aprovacao", **VEN_0177)
    assert pedido["status"] == "aguardando_aprovacao"
    assert (pedido["email_enviado"], pedido["texto"], pedido["envio_texto"]) == (None, None, None)


def test_ven_19_detalhe_guarda_o_texto_do_envio(cenario, django_capture_on_commit_callbacks):  # noqa: F811
    """Ao recarregar, o texto do estado "Proposta enviada" continua; em `negociacao` a proposta
    não vence e fica só a primeira frase; o suporte vê o e-mail mascarado (`AUD-09`)."""
    _com_email(cenario)
    venda = _enviada(cenario, django_capture_on_commit_callbacks)
    assert _detalhe(cenario, venda["id"])["envio_texto"] == COM_EMAIL
    resposta = _post(cenario, venda["id"], "resposta", nota="Quer pensar até sexta")
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json()["status"] == "negociacao"
    assert resposta.json()["envio_texto"] == "Proposta enviada para diego@exemplo.com em 07 out."
    mascarado = envio.texto_do_envio(Venda.objects.get(pk=venda["id"]), suporte=True)
    assert "diego@exemplo.com" not in mascarado
    assert mascarado.startswith("Proposta enviada para ")
    perdida = _post(cenario, venda["id"], "perder", motivo="Comprou em outra loja")
    assert perdida.status_code == 200, perdida.json()
    assert perdida.json()["envio_texto"] is None


# --- A comissão prevista do vendedor (FIN-09, FIN-10) ---


def _comissoes_da_bruna(cenario: Cenario, vendas: dict[str, Venda]) -> None:  # noqa: F811
    """Outubro: as 4 vendas confirmadas (R$ 936,00) e 2 locações confirmadas (R$ 16,00 cada),
    pagas em novembro. Fora: a pendente da VEN-0177 (R$ 632,04), a de setembro (paga em
    outubro) e a do Rodrigo."""
    for chave in ("out0", "out1", "out2", "out3"):
        Comissao.objects.filter(pk=_comissao(vendas[chave], "confirmada").pk).update(
            mes_pagamento=NOVEMBRO
        )
    _comissao(vendas["ven_0177"], "pendente")
    setembro = _comissao(vendas["set0"], "confirmada")
    Comissao.objects.filter(pk=setembro.pk).update(mes_pagamento=date(2026, 10, 1))
    Comissao.objects.filter(pk=_comissao(vendas["set3"], "confirmada").pk).update(
        mes_pagamento=NOVEMBRO
    )
    for i in range(2):
        locacao = Comissao.objects.create(
            usuario=cenario.pessoas["Bruna"],
            base_centavos=1600,
            regra="fixo_locacao",
            valor_centavos=1600,
            origem_tipo="locacao",
            origem_id=9000 + i,
            origem_codigo=f"LOC-{2900 + i}",
        )
        _mudar(locacao, "confirmada")
        Comissao.objects.filter(pk=locacao.pk).update(mes_pagamento=NOVEMBRO)


def test_fin_10_comissao_prevista_de_outubro_da_bruna(cenario, vendas):  # noqa: F811
    _comissoes_da_bruna(cenario, vendas)
    corpo = _resumo(cenario, "Bruna")
    assert corpo["comissao_prevista"] == {
        "valor_centavos": 96800,
        "paga_em": "2026-11-05",
        "texto": "paga em 05 nov",
    }
    assert corpo["vendido"]["comissao_centavos"] == 93600  # "Vendidas em outubro": só as vendas
    assert _resumo(cenario, "Rodrigo")["comissao_prevista"] is None  # USR-08: só do vendedor


def test_fin_09_comissao_prevista_no_inicio_da_vendedora(cenario, vendas):  # noqa: F811
    _comissoes_da_bruna(cenario, vendas)
    cache.clear()
    inicio = cenario.moto.api("Bruna").get("/api/painel/inicio/")
    assert inicio.status_code == 200, inicio.json()
    assert inicio.json()["comissao_prevista"] == {
        "valor_centavos": 96800,
        "paga_em": "2026-11-05",
        "texto": "paga em 05 nov",
    }
    dezembro = _resumo(cenario, "Bruna", mes="2026-12")["comissao_prevista"]
    assert dezembro == {"valor_centavos": 0, "paga_em": "2027-01-05", "texto": "paga em 05 jan"}


def test_fin_09_comissao_prevista_isolada_entre_empresas(cenario, vendas):  # noqa: F811
    """As comissões da empresa A não aparecem no schema da empresa B."""
    _comissoes_da_bruna(cenario, vendas)
    assert Comissao.objects.count() == 9
    connection.set_tenant(Empresa.objects.get(schema_name="empresa_b"))
    try:
        assert not Comissao.objects.exists()
    finally:
        connection.set_tenant(Empresa.objects.get(schema_name="empresa_a"))


# --- Propostas para retornar (VEN-16) ---


def test_ven_16_propostas_para_retornar_com_status_e_forma(cenario, vendas):  # noqa: F811
    retornar = {p["venda_id"]: p for p in _resumo(cenario)["propostas_para_retornar"]}
    ven_0177 = retornar[vendas["ven_0177"].pk]
    assert (ven_0177["status"], ven_0177["forma_texto"]) == ("aguardando_aprovacao", "Pix à vista")
    assert retornar[vendas["proposta"].pk]["status"] == "proposta"
    lista = {v["id"]: v for v in _api(cenario, "Rodrigo").get(VENDAS).json()["resultados"]}
    for venda_id, proposta in retornar.items():
        assert proposta["forma_texto"] == lista[venda_id]["forma_texto"]
        assert proposta["status"] == lista[venda_id]["status"]
