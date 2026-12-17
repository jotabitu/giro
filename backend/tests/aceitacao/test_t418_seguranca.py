# ruff: noqa: F811 - as fixtures importadas voltam como parâmetro dos testes
"""T-418 · revisão da Segurança da vitrine (`VEN-20` a `VEN-23`, ADR 0044, item 5).

Completa `test_t418_vitrine.py` com o que a revisão sondou: limites do PDF e do link de vários,
perfis sem venda nas rotas da vitrine, seleção e `X-Filial` de outra filial, leitura sem o
Completo que não grava nada e o formato dos códigos públicos. Relatório:
`docs/seguranca/2026-12-01-t418-vitrine.md`.
"""

import io
import re
from urllib.parse import unquote

import pytest
from pypdf import PdfReader

from apps.auditoria.models import EventoAuditoria
from apps.veiculos.models import Veiculo
from apps.vendas import folheto, vitrine
from apps.vendas.models import (
    ALFABETO_DO_CODIGO,
    TAMANHO_CODIGO_SELECAO,
    TAMANHO_CODIGO_VEICULO,
    ConfiguracaoVitrine,
    SelecaoVitrine,
    VeiculoNaVitrine,
)
from comum.limites import PdfDoMostruarioPorUsuario, SelecaoDaVitrinePorUsuario

from .test_t019_seed_completo import _api, seed  # noqa: F401 - fixture
from .test_t127_seed import _seed_do_modulo, semeado  # noqa: F401 - fixtures
from .test_t418_vitrine import (
    MOSTRUARIO,
    PDF,
    PUBLICACAO,
    SELECAO,
    SUPORTE_SEM_LINK,
    VITRINE,
    _ids,
    _linha,
    _no_plano,
    _segunda_filial,
    _suporte,
    _veiculo,
    completo,  # noqa: F401 - fixture
    so_os_12_com_valor_de_venda,  # noqa: F401 - fixture autouse: o caso da T-543 · 7
)

# --- Limites (429) ---


def test_ven_21_limite_do_pdf_por_pessoa(seed, monkeypatch):
    monkeypatch.setitem(PdfDoMostruarioPorUsuario.THROTTLE_RATES, "pdf_mostruario_usuario", "2/min")
    bruna = _api(seed, "Bruna")
    for _ in range(2):
        assert bruna.post(PDF, _ids("PVG-3C29"), format="json").status_code == 200
    estourou = bruna.post(PDF, _ids("PVG-3C29"), format="json")
    assert estourou.status_code == 429
    assert _api(seed, "Mariana").post(PDF, _ids("PVG-3C29"), format="json").status_code == 200


def test_ven_21_limite_padrao_do_pdf_e_do_link():
    taxas = PdfDoMostruarioPorUsuario.THROTTLE_RATES
    assert taxas["pdf_mostruario_usuario"] == "10/min"
    assert taxas["selecao_vitrine_usuario"] == "60/hour"


def test_ven_21_limite_do_link_de_varios_por_pessoa(completo, monkeypatch):
    monkeypatch.setitem(
        SelecaoDaVitrinePorUsuario.THROTTLE_RATES, "selecao_vitrine_usuario", "2/hour"
    )
    bruna = _api(completo, "Bruna")
    for _ in range(2):
        assert bruna.post(SELECAO, _ids("PVE-1A07"), format="json").status_code == 201
    assert bruna.post(SELECAO, _ids("PVE-1A07"), format="json").status_code == 429
    assert SelecaoVitrine.objects.count() == 2


# --- Perfis e filial ---


def test_ven_22_financeiro_e_vistoriador_sem_as_rotas_da_vitrine(completo):
    pk = _veiculo("PVE-1A07").pk
    for quem in ("João", "Lúcia"):
        api = _api(completo, quem)
        for resposta in (
            api.post(SELECAO, _ids("PVE-1A07"), format="json"),
            api.get(VITRINE),
            api.patch(VITRINE, {"titulo": "x"}, format="json"),
            api.post(PUBLICACAO, {"publicada": False}),
            api.post(f"{VITRINE}veiculos/{pk}/no-site/", {"no_site": False}, format="json"),
            api.post(f"{VITRINE}veiculos/{pk}/destacar/"),
        ):
            assert resposta.status_code == 403, (quem, resposta.json())
    assert SelecaoVitrine.objects.count() == 0
    assert _linha("PVE-1A07").no_site  # type: ignore[union-attr]
    assert ConfiguracaoVitrine.objects.get().publicada is True


def test_ven_21_selecao_com_veiculo_de_outra_filial(completo):
    messejana = _segunda_filial()
    Veiculo.objects.filter(placa="PVE1A07").update(filial=messejana)
    resposta = _api(completo, "Rodrigo").post(SELECAO, _ids("PVF-2B18", "PVE-1A07"), format="json")
    assert resposta.status_code == 404
    assert SelecaoVitrine.objects.count() == 0


def test_usr_07_x_filial_de_outra_filial_no_mostruario(completo):
    messejana = _segunda_filial()
    Veiculo.objects.filter(placa="PVG3C29").update(filial=messejana)
    resposta = _api(completo, "Rodrigo", HTTP_X_FILIAL=str(messejana.pk)).get(MOSTRUARIO)
    if resposta.status_code == 200:
        assert "PVG-3C29" not in [c["placa"] for c in resposta.json()["veiculos"]]
    else:
        assert resposta.status_code in (403, 404)
    pedida = _api(completo, "Rodrigo").get(MOSTRUARIO, {"filial": messejana.pk})
    assert pedida.status_code == 404


# --- Plano: a leitura não grava (VEN-23) ---


def test_ven_23_leitura_sem_o_completo_nao_grava(seed):
    VeiculoNaVitrine.objects.all().delete()
    ConfiguracaoVitrine.objects.all().delete()
    _no_plano("Profissional")
    for quem in ("Mariana", "Rodrigo", "Bruna"):
        assert _api(seed, quem).get(MOSTRUARIO).status_code == 200
    assert _api(seed, "Bruna").post(PDF, _ids("PVE-1A07"), format="json").status_code == 200
    assert not ConfiguracaoVitrine.objects.exists()
    assert not VeiculoNaVitrine.objects.exists()


# --- Códigos públicos (VEN-21, ADR 0044, item 3) ---


def test_ven_21_codigos_publicos_sem_placa_nem_sequencial(completo):
    linha = _linha("PVE-1A07")
    assert linha is not None
    assert len(linha.codigo) == TAMANHO_CODIGO_VEICULO
    assert set(linha.codigo) <= set(ALFABETO_DO_CODIGO)
    link = vitrine.link_do_veiculo(linha)
    caminho = link.split("/vitrine/", 1)[1]
    assert caminho.endswith(f"-{linha.codigo}")
    assert "pve" not in caminho.lower() and "1a07" not in caminho.lower()
    assert not re.search(rf"(^|-){linha.veiculo_id}(-|$)", caminho.removesuffix(linha.codigo))
    criada = _api(completo, "Bruna").post(SELECAO, _ids("PVE-1A07"), format="json").json()
    codigo = criada["link"].rsplit("/", 1)[1]
    assert len(codigo) == TAMANHO_CODIGO_SELECAO and set(codigo) <= set(ALFABETO_DO_CODIGO)


def test_ven_21_codigo_tenta_de_novo_na_colisao():
    vistos: list[str] = []

    def existe(codigo: str) -> bool:
        vistos.append(codigo)
        return len(vistos) < 3

    codigo = vitrine.novo_codigo(TAMANHO_CODIGO_VEICULO, existe)
    assert len(vistos) == 3 and codigo == vistos[-1]


@pytest.mark.parametrize("tamanho", [TAMANHO_CODIGO_VEICULO, TAMANHO_CODIGO_SELECAO])
def test_ven_21_codigo_aleatorio(tamanho):
    codigos = {vitrine.novo_codigo(tamanho, lambda _: False) for _ in range(200)}
    assert len(codigos) == 200


# --- Teto do PDF de vários (VEN-21, S1) e suporte "só ver" no PDF (S3) ---

TETO = "Escolha até 24 veículos para o PDF."


def _mais_a_venda(quantos: int) -> list[int]:
    """Cópias do PVG-3C29 (sem foto) à venda na Filial Centro, para passar de 12 no mostruário."""
    base = _veiculo("PVG-3C29")
    novos = []
    for numero in range(quantos):
        copia = Veiculo.objects.get(pk=base.pk)
        copia.pk = None
        copia.placa = f"TST{numero:04d}"
        copia.chassi = f"9BWTESTE{numero:09d}"
        novos.append(copia)
    return [v.pk for v in Veiculo.objects.bulk_create(novos)]


def _todos_a_venda(cenario) -> list[int]:
    return [c["id"] for c in _api(cenario, "Bruna").get(MOSTRUARIO).json()["veiculos"]]


def test_ven_21_pdf_com_24_veiculos_e_recusa_com_25(seed, monkeypatch):
    """CA-418-24: 24 escolhidos baixam um PDF de 24 páginas; o 25º é recusado com 400, sem
    gerar o PDF."""
    _mais_a_venda(13)
    ids = _todos_a_venda(seed)
    assert len(ids) == 25
    bruna = _api(seed, "Bruna")
    resposta = bruna.post(PDF, {"veiculos": ids[:24]}, format="json")
    assert resposta.status_code == 200
    assert unquote(resposta["Giro-Mensagem"]) == "PDF com 24 veículos baixado."
    assert len(PdfReader(io.BytesIO(resposta.content)).pages) == 24

    def nao_gera(_veiculos):
        raise AssertionError("o PDF não pode ser gerado acima do teto")

    monkeypatch.setattr(folheto, "gerar", nao_gera)
    recusado = bruna.post(PDF, {"veiculos": ids}, format="json")
    assert recusado.status_code == 400
    corpo = recusado.json()
    assert (corpo["codigo"], corpo["mensagem"]) == ("VEN-21", TETO)
    assert corpo["detalhes"] == {"maximo": 24}


def test_ven_21_teto_do_pdf_conta_sem_repetir_e_antes_do_mostruario(seed):
    """A repetição não conta duas vezes, e o teto vem antes de procurar os veículos."""
    bruna = _api(seed, "Bruna")
    ids = _todos_a_venda(seed)  # os 12 do seed
    repetidos = bruna.post(PDF, {"veiculos": ids + ids}, format="json")
    assert repetidos.status_code == 200
    assert len(PdfReader(io.BytesIO(repetidos.content)).pages) == 12
    inexistentes = bruna.post(PDF, {"veiculos": list(range(900001, 900026))}, format="json")
    assert inexistentes.status_code == 400
    assert inexistentes.json()["mensagem"] == TETO


def test_ven_21_link_de_varios_sem_o_teto_do_pdf(completo):
    """O "Enviar link" leva os 25 escolhidos (só os que estão no site entram no link)."""
    _mais_a_venda(13)
    ids = _todos_a_venda(completo)
    resposta = _api(completo, "Bruna").post(SELECAO, {"veiculos": ids}, format="json")
    assert resposta.status_code == 201, resposta.json()
    assert (resposta.json()["levados"], resposta.json()["fora"]) == (2, 23)


def test_ven_21_mostruario_manda_o_teto_do_pdf(seed):
    """A tela trava o "Baixar PDF" com o teto e o motivo que a API manda, em qualquer plano."""
    esperado = {"maximo": 24, "motivo_acima": TETO}
    for quem in ("Mariana", "Rodrigo", "Bruna"):
        dados = _api(seed, quem).get(MOSTRUARIO).json()
        assert dados["pdf_de_varios"] == esperado, quem
    _no_plano("Completo")
    assert _api(seed, "Bruna").get(MOSTRUARIO).json()["pdf_de_varios"] == esperado


def test_ven_21_suporte_so_ver_baixa_o_pdf(completo):
    """CA-418-21: com "só ver", o PDF de um e de vários não responde 403 e não grava nada; o
    link segue com 403 PLT-07, e o teto de 24 vale também para o suporte."""
    so_ver = _suporte("ver")
    antes = EventoAuditoria.objects.count()
    um = so_ver.post(PDF, _ids("PVE-1A07"), format="json")
    assert um.status_code == 200 and um["Content-Type"] == "application/pdf"
    varios = so_ver.post(PDF, _ids("PVE-1A07", "PVF-2B18"), format="json")
    assert varios.status_code == 200
    assert unquote(varios["Giro-Mensagem"]) == "PDF com 2 veículos baixado."
    assert EventoAuditoria.objects.count() == antes
    link = so_ver.post(SELECAO, _ids("PVE-1A07", "PVF-2B18"), format="json")
    assert link.status_code == 403
    assert (link.json()["codigo"], link.json()["mensagem"]) == ("PLT-07", SUPORTE_SEM_LINK)
    acima = so_ver.post(PDF, {"veiculos": list(range(900001, 900026))}, format="json")
    assert acima.status_code == 400 and acima.json()["mensagem"] == TETO


def test_plt_07_post_de_leitura_so_na_view_que_declara(completo):
    """Só o PDF declara o `POST` como leitura: as outras escritas seguem com 403 em "só ver"."""
    from apps.vendas.api import vitrine as rotas

    assert rotas.PdfDoMostruarioView.suporte_metodos_de_leitura == frozenset({"POST"})
    for view in (rotas.SelecaoView, rotas.NoSiteView, rotas.DestacarView, rotas.PublicacaoView):
        assert not getattr(view, "suporte_metodos_de_leitura", frozenset()), view
    so_ver = _suporte("ver")
    pk = _veiculo("PVE-1A07").pk
    resposta = so_ver.post(f"{VITRINE}veiculos/{pk}/destacar/")
    assert resposta.status_code == 403 and resposta.json()["codigo"] == "PLT-07"
