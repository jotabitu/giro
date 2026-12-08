# ruff: noqa: F811 - as fixtures importadas voltam como parâmetro dos testes
"""T-530 · Design do contrato gerado (`docs/telas/html/Contrato-Documento.dc.html`).

O PDF e a prévia seguem o modelo de contrato do dono: folha A4, cabeçalho com o logo da
locadora e o código, blocos rebaixados, cláusulas numeradas, assinaturas e o registro da
assinatura eletrônica no fim. Muda só o layout do PDF e os modelos prontos novos: o modelo já
salvo é versionado (`LOC-15`) e o PDF assinado, que guarda hash, não é gerado de novo. O
`url_fetcher` continua só com o logo e as fontes guardadas no app (S-09).
"""

from zoneinfo import ZoneInfo

import pytest

from apps.contratos import marcadores, pdf, prontos, sanitizacao, tasks
from apps.contratos.models import ModeloContrato
from apps.empresas import marca as empresas_marca

from .test_t015_locacoes import LISTA
from .test_t090_contratos import (  # noqa: F401 - `moto` é fixture
    MODELOS,
    _assinar,
    _contrato,
    _gerar,
    _tarefas,
    _token,
    moto,
)

TEXTOS_PRONTOS = [(p.chave, p.texto, p.finalidade) for p in prontos.PRONTOS] + [
    ("aditivo", prontos.TEXTO_ADITIVO, "locacao")
]


class _Espiao:
    """Guarda o HTML que vai para o WeasyPrint, sem mudar o PDF."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.htmls: list[str] = []
        original = pdf.documento

        def documento(*args: object, **kwargs: object) -> str:
            html = original(*args, **kwargs)  # type: ignore[arg-type]
            self.htmls.append(html)
            return html

        monkeypatch.setattr(pdf, "documento", documento)


# --- S-09 ---


@pytest.mark.parametrize(("chave", "texto", "finalidade"), TEXTOS_PRONTOS)
def test_s_09_prontos_novos_so_com_tags_e_marcadores_da_lista(chave, texto, finalidade):
    """Os prontos do layout novo passam pela lista branca do nh3 sem perder nada (nenhuma tag
    nem atributo fora da lista) e só usam marcadores da lista fechada da finalidade."""
    assert sanitizacao.limpar(texto) == texto, chave
    assert "class=" not in texto and "style" not in texto
    marcadores.conferir(texto, finalidade)
    # FIN-03: os de locação; o aditivo segue o contrato, a compra e venda é o texto do dono.
    assert marcadores.tem_clausula_juros(texto) or chave in ("aditivo", "compra_venda")


def test_s_09_pdf_do_contrato_so_busca_logo_e_fontes_locais():
    """O layout novo usa Geist e Geist Mono guardadas no app, por endereço interno: nada de
    Google Fonts nem outra URL. Endereço de fonte fora da lista é recusado."""
    from weasyprint import HTML  # type: ignore[import-untyped]

    marca = pdf.Marca(nome="Moto Rápida", cor="#C8F04A", cor_sobre="#111114", logo_svg=b"<svg/>")
    corpo = marcadores.substituir(
        prontos.POR_CHAVE["locacao_semanal_moto"].texto, marcadores.EXEMPLOS
    )
    documento = pdf.documento(corpo, marca, cabecalho=pdf.Cabecalho(codigo="LOC-2856"))
    assert "http" not in documento and "googleapis" not in documento

    buscar = pdf.buscador(marca)
    pedidos: list[str] = []

    def espiao(url: str, *args: object, **kwargs: object) -> object:
        pedidos.append(url)
        return buscar(url)

    HTML(string=documento, url_fetcher=espiao).write_pdf()
    assert set(pedidos) == {*pdf.FONTES, pdf.URL_DO_LOGO}
    assert buscar("giro-fonte:geist-400").read()[:4] == b"\x00\x01\x00\x00"  # TrueType
    for url in (
        "https://fonts.googleapis.com/css2?family=Geist",
        "https://fonts.gstatic.com/s/geist/v1/geist.woff2",
        "giro-fonte:geist-700",
        "giro-fonte:../../settings.py",
        "file:///app/apps/contratos/fontes/Geist-Regular.ttf",
    ):
        with pytest.raises(pdf.UrlRecusada):
            buscar(url)


def test_s_09_rodape_e_cabecalho_escapados():
    """O código e o rodapé entram escapados no HTML e no `content` do CSS."""
    documento = pdf.documento(
        "<p>x</p>",
        pdf.Marca(nome="<b>Moto</b>"),
        cabecalho=pdf.Cabecalho(codigo="<i>LOC</i>", rodape='LOC-2856"; } body { x: "'),
    )
    assert "<b>Moto</b>" not in documento and "<i>LOC</i>" not in documento
    assert 'content: "LOC-2856  body  x ";' in documento


@pytest.mark.parametrize(
    "cor",
    ["#C8F04A", "#FFD60A", "#FFFFFF", "#7A5AF8", "#1F3A8A", "#111114", "#E5484D", "#777777"],
)
def test_imp_marca_selo_do_codigo_com_texto_por_contraste(cor):
    """Sem `cor_sobre`, ou com uma que não chega a 4,5:1, o texto do selo é calculado pela cor
    da marca, pela mesma regra do design system: marca clara (limão) nunca fica com texto
    branco."""
    esperado = pdf.texto_sobre(cor)
    assert pdf.contraste(cor, esperado) >= pdf.MINIMO_CONTRASTE
    do_backend = empresas_marca.cor_sobre(cor)  # a regra de `empresas.marca`
    if empresas_marca.contraste(cor, do_backend) >= pdf.MINIMO_CONTRASTE:
        assert esperado.lower() == do_backend.lower()
    else:  # cinza médio: nem tinta nem branco chegam a 4,5:1; preto, como no `corSobreMarca`
        assert esperado == "#000000"
    cabecalho = pdf.Cabecalho(codigo="LOC-2856")
    for marca in (
        pdf.Marca(nome="M", cor=cor),  # sem `cor_sobre`
        pdf.Marca(nome="M", cor=cor, cor_sobre="#ffffff" if esperado != "#ffffff" else pdf.TINTA),
    ):
        documento = pdf.documento("<p>x</p>", marca, cabecalho=cabecalho)
        assert f"background: {cor}; color: {esperado};" in documento


def test_imp_marca_selo_do_codigo_limao_com_texto_escuro():
    documento = pdf.documento(
        "<p>x</p>", pdf.Marca(nome="M", cor="#C8F04A"), cabecalho=pdf.Cabecalho(codigo="X")
    )
    assert "background: #C8F04A; color: #111114;" in documento


def test_s_09_cor_da_marca_so_no_preenchimento_do_selo():
    """A cor da locadora só preenche o selo do código, com o texto na cor calculada para ela;
    nome, títulos e linhas ficam na tinta do design system (nunca verde-limão sobre branco)."""
    documento = pdf.documento(
        "<h1>T</h1>",
        pdf.Marca(nome="Moto Rápida", cor="#C8F04A", cor_sobre="#111114"),
        cabecalho=pdf.Cabecalho(codigo="LOC-2856"),
    )
    assert documento.count("#C8F04A") == 1
    assert "background: #C8F04A; color: #111114;" in documento
    invalida = pdf.documento("", pdf.Marca(nome="M", cor="red;x", cor_sobre="url(x)"))
    assert "red;x" not in invalida and "url(x)" not in invalida


# --- LOC-15 ---


def test_loc_15_contrato_com_o_layout_novo_e_o_texto_da_versao(
    moto, django_capture_on_commit_callbacks, monkeypatch
):
    """O PDF da LOC-2856 sai com o cabeçalho da referência do dono (T-532: iniciais ou logo, a
    marca à esquerda; "Data do contrato", a data, a cidade e o código à direita) e o corpo é o
    texto da versão publicada, como foi salvo."""
    espiao = _Espiao(monkeypatch)
    locacao = moto.confirmada()
    assert locacao["codigo"] == "LOC-2856"
    _gerar(moto, django_capture_on_commit_callbacks, locacao["id"])

    contrato = _contrato(locacao["id"])
    assert contrato.versao_texto_html == "<p>Lucas Ferreira</p>"  # o modelo salvo, sem mudança
    ((html,),) = [espiao.htmls]
    assert '<body class="contrato referencia">' in html
    assert '<span class="iniciais">MR</span>' in html  # a Moto Rápida do cenário não tem logo
    assert "<span>Data do contrato</span>" in html
    # A data é a da criação do contrato no fuso da filial (o `relogio` dos testes não congela o
    # `criado_em`): o PDF assinado repete o mesmo cabeçalho.
    emitido = contrato.criado_em.astimezone(ZoneInfo(contrato.filial.fuso)).strftime("%d/%m/%Y")
    filial = contrato.filial
    assert f'<span class="data mono">{emitido}</span>' in html
    assert f"<span>{filial.cidade}-{filial.uf}</span>" in html
    assert '<span class="mono">LOC-2856</span>' in html
    assert 'content: "MOTO RÁPIDA' in html
    assert "<main><p>Lucas Ferreira</p></main>" in html
    assert 'src: url("giro-fonte:geist-400")' in html
    assert contrato.pdf.open().read().startswith(b"%PDF-")


def test_loc_15_modelo_salvo_nao_muda_com_os_prontos_novos(moto):
    """Os prontos novos valem para o modelo criado a partir de agora; o modelo publicado da
    empresa continua com o texto e a versão dele."""
    antes = ModeloContrato.objects.get(pk=moto.modelo.pk)
    api = moto.moto.api("Mariana")
    criado = api.post(MODELOS, {"a_partir_de": "locacao_semanal_moto"}, format="json")
    assert criado.status_code == 201, criado.json()
    novo = ModeloContrato.objects.get(pk=criado.json()["id"])
    assert novo.texto == prontos.POR_CHAVE["locacao_semanal_moto"].texto
    assert "<h3>Cláusula 1 · Objeto</h3>" in novo.texto and "<hr>" in novo.texto
    depois = ModeloContrato.objects.get(pk=moto.modelo.pk)
    assert (depois.texto, depois.versao, depois.publicado) == (
        antes.texto,
        antes.versao,
        antes.publicado,
    )
    previa = api.post(f"{MODELOS}{moto.modelo.pk}/previa/", {}, format="json")
    assert previa.json()["html"] == "<p>Lucas Ferreira</p>"


def test_loc_15_pdf_assinado_nao_e_gerado_de_novo(
    moto, django_capture_on_commit_callbacks, monkeypatch
):
    """O PDF assinado sai uma vez, com o registro da assinatura no fim e o hash do PDF enviado.
    A tarefa de novo e o reenvio não geram outro PDF: o arquivo e o hash ficam."""
    locacao = moto.confirmada()
    _gerar(moto, django_capture_on_commit_callbacks, locacao["id"])
    espiao = _Espiao(monkeypatch)
    assert _assinar(_token(), capturar=django_capture_on_commit_callbacks).status_code == 200

    contrato = _contrato(locacao["id"])
    ((html,),) = [espiao.htmls]
    assert '<section class="registro"><h2>Registro da assinatura eletrônica</h2>' in html
    assert f'<td class="mono">{contrato.hash_pdf}</td>' in html
    assert html.index("</main>") < html.index('class="registro"')
    assert '<span class="mono">LOC-2856</span>' in html
    nome, hash_assinado = contrato.pdf_assinado.name, contrato.hash_pdf_assinado

    with _tarefas(django_capture_on_commit_callbacks):
        tasks.contratos_registrar_assinatura("empresa_a", contrato.pk)
        moto.moto.api("Bruna").post(f"{LISTA}{locacao['id']}/contrato/reenviar/")
    contrato.refresh_from_db()
    assert (contrato.pdf_assinado.name, contrato.hash_pdf_assinado) == (nome, hash_assinado)
    assert len(espiao.htmls) == 1
