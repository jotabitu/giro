"""T-538 · Backend 4: o sino (AUT-22, CA-538-26; `docs/api/perfil.md`, seção "Sino").

Moto Rápida com a Filial Centro e as pessoas do seed. Os avisos são gravados por
`notificacoes.avisar`, como as tarefas e os serviços fazem.
"""

from typing import Any

from apps.notificacoes import services as notificacoes
from apps.notificacoes.models import Notificacao
from apps.notificacoes.selectors import link_interno

from .test_t012_filiais import MotoRapida
from .test_t012_filiais import moto as moto
from .test_t014_clientes import _suporte

SINO = "/api/notificacoes/"


def _avisar(moto: MotoRapida, quem: str, quantos: int = 1, **extra: Any) -> list[int]:
    pessoa = moto.pessoas[quem]
    for numero in range(quantos):
        dados = {"titulo": f"Aviso {numero + 1}", "link": "/financeiro/receber?conta=1", **extra}
        notificacoes.avisar([pessoa.pk], tipo="parcela_atrasada", **dados)
    ids: list[int] = list(
        Notificacao.objects.filter(destinatario=pessoa).order_by("id").values_list("pk", flat=True)
    )
    return ids


def _sino(moto: MotoRapida, quem: str = "Mariana", **parametros: str) -> dict[str, Any]:
    resposta = moto.api(quem).get(SINO, parametros)
    assert resposta.status_code == 200, resposta.json()
    corpo: dict[str, Any] = resposta.json()
    return corpo


def test_aut_22_sino_so_os_avisos_da_propria_pessoa(moto):
    (da_mariana,) = _avisar(moto, "Mariana")
    (do_rodrigo,) = _avisar(moto, "Rodrigo")
    corpo = _sino(moto)
    assert [a["id"] for a in corpo["resultados"]] == [da_mariana]
    assert set(corpo["resultados"][0]) == {
        "id",
        "tipo",
        "titulo",
        "link",
        "urgente",
        "criado_em",
        "lida_em",
    }
    assert corpo["resultados"][0]["link"] == "/financeiro/receber?conta=1"

    # O aviso de outra pessoa: 404, e ele continua não lido.
    resposta = moto.api().post(f"{SINO}{do_rodrigo}/ler/")
    assert resposta.status_code == 404
    assert Notificacao.objects.get(pk=do_rodrigo).lida_em is None
    assert moto.api().post(f"{SINO}999999/ler/").status_code == 404


def test_aut_22_sino_ler_e_ler_todas(moto, relogio):
    ids = _avisar(moto, "Mariana", 3)
    _avisar(moto, "Rodrigo", 2)
    assert _sino(moto)["nao_lidas"] == 3

    # Abrir a lista não marca como lida; clicar num aviso marca aquele.
    assert _sino(moto)["nao_lidas"] == 3
    assert moto.api().post(f"{SINO}{ids[0]}/ler/").status_code == 204
    primeira = Notificacao.objects.get(pk=ids[0]).lida_em
    assert primeira is not None
    assert _sino(moto)["nao_lidas"] == 2

    # Ler de novo não muda a hora.
    relogio.em("2026-10-07 11:00")
    assert moto.api().post(f"{SINO}{ids[0]}/ler/").status_code == 204
    assert Notificacao.objects.get(pk=ids[0]).lida_em == primeira

    # "Não lidas" e "Marcar todas como lidas", só as da própria pessoa.
    assert [a["id"] for a in _sino(moto, nao_lidas="true")["resultados"]] == [ids[2], ids[1]]
    assert moto.api().post(f"{SINO}ler-todas/").status_code == 204
    assert _sino(moto)["nao_lidas"] == 0
    assert _sino(moto, nao_lidas="true")["resultados"] == []
    assert _sino(moto, "Rodrigo")["nao_lidas"] == 2


def test_aut_22_sino_contador_de_nao_lidas(moto):
    """A API manda o número; o "9+" é da tela."""
    _avisar(moto, "Mariana", 12)
    corpo = _sino(moto)
    assert corpo["nao_lidas"] == 12
    assert [a["titulo"] for a in corpo["resultados"][:2]] == ["Aviso 12", "Aviso 11"]


def test_aut_22_sino_20_por_pagina(moto):
    _avisar(moto, "Mariana", 21)
    primeira = _sino(moto)
    assert len(primeira["resultados"]) == 20
    assert primeira["proxima"] == 2
    segunda = _sino(moto, pagina="2")
    assert [a["titulo"] for a in segunda["resultados"]] == ["Aviso 1"]
    assert segunda["proxima"] is None
    assert segunda["nao_lidas"] == 21


# M1 da Segurança no #868: os mesmos casos do S1 do #864 (`linkSeguro` do frontend).
LINKS_DE_FORA = (
    "/\t/mal.com",
    "/\n/mal.com",
    "/\r/mal.com",
    "/\x00/mal.com",
    "/\x7f/mal.com",
    "/ /mal.com",
    "/\\mal.com",
    "//mal.com",
    "https://mal.com/x",
    "javascript:alert(1)",
    "",
)


def test_aut_22_link_sempre_interno(moto):
    for link in LINKS_DE_FORA:
        _avisar(moto, "Mariana", link=link, titulo=repr(link))
    # Gravados antes da regra, direto no banco (o Postgres não guarda o byte nulo num texto).
    for link in (x for x in LINKS_DE_FORA if "\x00" not in x):
        Notificacao.objects.create(
            destinatario=moto.pessoas["Mariana"], tipo="antigo", titulo=repr(link), link=link
        )
    assert {a["link"] for a in _sino(moto, pagina="1")["resultados"]} == {""}
    assert {a["link"] for a in _sino(moto, pagina="2")["resultados"]} == {""}
    gravados = Notificacao.objects.filter(tipo="parcela_atrasada").values_list("link", flat=True)
    assert set(gravados) == {""}  # nem chega a ser gravado

    # O caminho interno passa inteiro, com busca e âncora.
    for link in ("/financeiro/receber?conta=1", "/locacoes/7#pagamento", "/aprovacoes"):
        assert link_interno(link) == link


def test_aut_22_pagina_ate_1000(moto):
    """B1 da Segurança no #868: página sem teto passava o OFFSET do bigint (500)."""
    _avisar(moto, "Mariana", 2)
    for pagina in ("1001", "99999999999999999999", "-5", "abc"):
        resposta = moto.api().get(SINO, {"pagina": pagina})
        assert resposta.status_code == 200, (pagina, resposta.content)
    assert _sino(moto, pagina="99999999999999999999")["resultados"] == []
    assert _sino(moto, pagina="99999999999999999999")["proxima"] is None
    assert len(_sino(moto, pagina="-5")["resultados"]) == 2


def test_plt_07_suporte_recebe_403_no_sino(moto, relogio_jwt):
    moto.centro()
    (aviso,) = _avisar(moto, "Mariana")
    for permissao in ("ver", "ver_editar"):
        api = _suporte(moto, permissao)
        for metodo, rota in (
            ("get", SINO),
            ("post", f"{SINO}{aviso}/ler/"),
            ("post", f"{SINO}ler-todas/"),
        ):
            resposta = getattr(api, metodo)(rota)
            assert resposta.status_code == 403, (metodo, rota)
            assert resposta.json()["codigo"] == "PLT-07"
    assert Notificacao.objects.get(pk=aviso).lida_em is None
