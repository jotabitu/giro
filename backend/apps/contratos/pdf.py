"""PDF do contrato com a marca da locadora (WeasyPrint; S-09).

O `url_fetcher` só entrega o logo da própria empresa, por um endereço interno fixo
(`giro-logo:empresa`), lido no schema atual, e as fontes Geist guardadas no próprio app
(`giro-fonte:*`, lista fechada, T-530). Qualquer outra URL (`http`, `https`, `file`, `data`,
IP interno, Google Fonts) é recusada antes de abrir conexão. O texto do modelo já chega
sanitizado, sem `img`, `style` nem `link`, e sem atributos; o CSS é só o daqui.

Layout (T-530, `docs/telas/html/Contrato-Documento.dc.html`): folha A4, cabeçalho com o logo e
o código do contrato, tabelas como blocos rebaixados, cláusulas, assinaturas depois de um `hr` e
o registro da assinatura eletrônica no fim. Tokens do design system white label; a cor da marca
só entra como preenchimento (o selo do código), com o texto na cor calculada para ela.
"""

import hashlib
import html
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

URL_DO_LOGO = "giro-logo:empresa"

# Endereço interno → arquivo em `fontes/` (Geist, SIL OFL 1.1, `fontes/OFL.txt`).
FONTES = {
    "giro-fonte:geist-400": "Geist-Regular.ttf",
    "giro-fonte:geist-600": "Geist-SemiBold.ttf",
    "giro-fonte:geist-mono-400": "GeistMono-Regular.ttf",
}
_PASTA_DAS_FONTES = Path(__file__).resolve().parent / "fontes"

TINTA = "#111114"
BRANCO = "#ffffff"
MINIMO_CONTRASTE = 4.5  # texto sobre a cor da marca (WCAG AA)
_CSS = """
@font-face { font-family: "Geist"; font-weight: 400; src: url("giro-fonte:geist-400"); }
@font-face { font-family: "Geist"; font-weight: 600; src: url("giro-fonte:geist-600"); }
@font-face { font-family: "Geist Mono"; src: url("giro-fonte:geist-mono-400"); }
@page { size: A4; margin: 16mm 18mm 18mm 18mm;
  @bottom-left { content: "%(rodape)s"; font: 7.5pt "Geist", "DejaVu Sans", sans-serif;
    color: #686873; }
  @bottom-right { content: "Página " counter(page) " de " counter(pages);
    font: 7.5pt "Geist", "DejaVu Sans", sans-serif; color: #686873; } }
body { font-family: "Geist", "DejaVu Sans", sans-serif; font-size: 10pt; line-height: 1.5;
  color: #111114; margin: 0; }
strong, b, th { font-weight: 600; }
.mono { font-family: "Geist Mono", "DejaVu Sans Mono", monospace; letter-spacing: .02em; }
header.topo { display: flex; justify-content: space-between; align-items: flex-start;
  padding-bottom: 12pt; margin-bottom: 4pt; border-bottom: .75pt solid #e4e4ea; }
header.topo .marca { display: flex; align-items: center; }
header.topo img { height: 30pt; max-width: 120pt; margin-right: 10pt; }
header.topo .nome { font-size: 12pt; font-weight: 600; }
header.topo .meta { text-align: right; font-size: 8.5pt; color: #686873; }
header.topo .meta > span { display: block; }
header.topo .codigo { display: inline-block; margin: 2pt 0; padding: 1.5pt 7pt;
  border-radius: 6pt; background: %(cor)s; color: %(cor_sobre)s; font-size: 11pt; }
h1 { font-size: 14pt; } h2 { font-size: 11pt; margin-top: 12pt; } h3 { font-size: 10pt; }
table { border-collapse: collapse; width: 100%%; margin: 6pt 0; }
th, td { border: .75pt solid #e4e4ea; padding: 3pt 5pt; text-align: left; vertical-align: top; }

body.contrato main h1 { font-size: 20pt; line-height: 1.15; font-weight: 600;
  margin: 18pt 0 4pt; }
body.contrato main h1 + p { margin: 0 0 12pt; }
body.contrato main h1 + p > em:only-child { font-style: normal; color: #686873; }
body.contrato main h2 { font-size: 12pt; font-weight: 600; margin: 16pt 0 6pt;
  break-after: avoid; }
body.contrato main h3 { font-size: 10pt; font-weight: 600; margin: 10pt 0 1pt;
  break-after: avoid; }
body.contrato main h3 + p { margin-top: 0; }
body.contrato main p { margin: 4pt 0; }
body.contrato main table { border-collapse: separate; border-spacing: 0; background: #f3f3f6;
  border-radius: 12pt; padding: 4pt 12pt; margin: 6pt 0 10pt; font-size: 9.5pt;
  break-inside: avoid; table-layout: fixed; }
body.contrato main th, body.contrato main td { border: 0; border-bottom: .75pt solid #e4e4ea;
  padding: 5pt 0; overflow-wrap: anywhere; }
body.contrato main td + td, body.contrato main th + th, body.contrato main th + td {
  padding-left: 12pt; }
body.contrato main tr:last-child > td, body.contrato main tr:last-child > th {
  border-bottom: 0; }
body.contrato main thead tr:last-child > th { border-bottom: .75pt solid #e4e4ea; }
body.contrato main th { color: #686873; font-size: 8.5pt; }
body.contrato main tbody th { width: 32%%; font-weight: 400; font-size: 9pt; }
body.contrato main thead ~ tbody td:nth-child(n+3):last-child,
body.contrato main thead th:nth-child(n+3):last-child { text-align: right;
  white-space: nowrap; }
body.contrato main hr { border: 0; height: 0; margin: 28pt 0 0; }
body.contrato main hr + table { background: none; border-radius: 0; padding: 0;
  border-spacing: 16pt 0; margin: 0 -16pt; width: calc(100%% + 32pt); }
body.contrato main hr + table td { border: 0; border-top: .75pt solid #111114;
  padding: 6pt 0 0; color: #686873; font-size: 8.5pt; }
body.contrato main hr + table td + td { padding-left: 0; }
body.contrato main hr + table td strong { color: #111114; font-size: 10pt; }

.registro { margin-top: 20pt; background: #f3f3f6; border-radius: 10pt; padding: 8pt 12pt;
  break-inside: avoid; font-size: 8pt; color: #686873; }
.registro h2 { font-size: 9pt; font-weight: 600; color: #111114; margin: 0 0 4pt; }
.registro table { margin: 0; }
.registro td { border: 0; padding: 1.5pt 0; }
.registro td:first-child { width: 32%%; }
.registro td + td { color: #111114; }
.registro .mono { word-break: break-all; }
"""

# T-532: o layout da referência do dono (contrato de compra e venda), que vale também para o
# contrato da locação (decisão do dono de 07 dez 2026). Cor da marca só no preenchimento das
# iniciais (texto na cor calculada) e na borda da faixa da garantia; nunca em texto. A tabela de
# preço é a de duas colunas no `thead`; a de vencimentos da locação (três) fica com a caixa.
_TABELA_DO_PRECO = "body.referencia main table:has(thead th + th):not(:has(thead th + th + th))"
_CSS_DA_REFERENCIA = """
@page {
  @bottom-left { border-top: .75pt solid #e4e4ea; vertical-align: top; padding-top: 5pt; }
  @bottom-right { border-top: .75pt solid #e4e4ea; vertical-align: top; padding-top: 5pt; } }
body.referencia header.topo { padding-bottom: 14pt; }
body.referencia header.topo .marca { align-items: flex-start; }
body.referencia header.topo .iniciais { display: block; width: 32pt; height: 32pt;
  line-height: 32pt; margin-right: 10pt; border-radius: 9pt;
  background: %(cor)s; color: %(cor_sobre)s; text-align: center; font-size: 11pt;
  font-weight: 600; }
body.referencia header.topo .dados span { display: block; }
body.referencia header.topo .nome { text-transform: uppercase; font-size: 12pt; }
body.referencia header.topo .linha { font-size: 8.5pt; color: #686873; line-height: 1.45; }
body.referencia header.topo .data { margin: 1pt 0; font-size: 12pt; font-weight: 600;
  color: #111114; }
body.referencia main h1 { font-size: 22pt; margin-top: 20pt; }
body.referencia main h3 { font-size: 10.5pt; margin: 16pt 0 4pt; }
body.referencia main table { table-layout: auto; margin: 8pt 0; break-inside: auto;
  box-decoration-break: clone; }
body.referencia main tr { break-inside: avoid; }
body.referencia main tbody th { width: 26%%; }
body.referencia main thead th[colspan] { padding: 4pt 0 0; border-bottom: 0; font-size: 7.5pt;
  font-weight: 600; letter-spacing: .08em; text-transform: uppercase; }
body.referencia main td[colspan] { padding: 2pt 0 4pt; }
body.referencia main td[colspan] strong { font-size: 10.5pt; text-transform: uppercase; }
%(preco)s { background: none; border-radius: 0; padding: 0; }
%(preco)s th:last-child, %(preco)s td:last-child { text-align: right; white-space: nowrap; }
%(preco)s tbody tr:last-child td { border-top: .75pt solid #111114; padding-top: 6pt;
  font-size: 10.5pt; }
body.referencia main ul { margin: 2pt 0 6pt; padding-left: 14pt; }
body.referencia main li { margin: 2pt 0; }
body.referencia main ul + p { margin: 8pt 0; padding: 7pt 10pt; background: #f3f3f6;
  border-left: 3pt solid %(cor)s; border-radius: 0 8pt 8pt 0; }
body.referencia main hr { margin: 6pt 0 0; break-after: avoid; }
body.referencia main p:has(+ hr) { break-after: avoid; }
body.referencia main hr + table { border-spacing: 16pt 30pt; table-layout: fixed;
  break-inside: avoid; }
body.referencia main hr + table td { font-family: "Geist Mono", "DejaVu Sans Mono", monospace;
  font-size: 8pt; }
body.referencia main hr + table td strong { font-family: "Geist", "DejaVu Sans", sans-serif; }
"""


class UrlRecusada(ValueError):
    """O PDF tentou buscar uma URL que não é o logo nem uma fonte da lista (S-09)."""


@dataclass(frozen=True)
class Marca:
    nome: str
    cor: str = TINTA
    logo_svg: bytes | None = None
    # O logo PNG da marca (T-418, ADR 0044, item 8), pelo mesmo endereço interno do SVG.
    logo_png: bytes | None = None
    # A cor do texto sobre a cor da marca (`empresas.marca.cor_sobre`), para o selo do código.
    # Vazia, ou abaixo de 4,5:1 sobre a cor, o `documento()` calcula (`cor_sobre`).
    cor_sobre: str = ""

    @property
    def logo(self) -> tuple[bytes, str] | None:
        if self.logo_svg is not None:
            return self.logo_svg, "image/svg+xml"
        if self.logo_png is not None:
            return self.logo_png, "image/png"
        return None


@dataclass(frozen=True)
class Cabecalho:
    """O canto direito do cabeçalho e o rodapé do contrato (T-530): "Contrato nº", o código,
    a linha de detalhe ("Modelo v3 · emitido em 07/10/2026") e o texto do rodapé."""

    codigo: str
    rotulo: str = "Contrato nº"
    detalhe: str = ""
    rodape: str = ""
    # T-532, layout da referência do dono: `variante="referencia"` troca o cabeçalho (logo ou
    # iniciais, nome, as linhas de CNPJ, telefone e endereço; à direita "Data do contrato", a
    # data, a cidade e, na locação, o código) e o desenho do corpo (`body.referencia`).
    variante: str = ""
    linhas_da_marca: tuple[str, ...] = ()
    iniciais: str = ""
    codigo_documento: str = ""


# Imagem já lida do armazenamento privado por quem monta o PDF (ex.: as fotos do recibo da
# devolução): endereço interno `giro-imagem:<id>` → (conteúdo, tipo).
Imagens = dict[str, tuple[bytes, str]]


@cache
def _fonte(url: str) -> bytes:
    return (_PASTA_DAS_FONTES / FONTES[url]).read_bytes()


def buscador(marca: Marca, imagens: Imagens | None = None) -> Any:
    """O `url_fetcher` do WeasyPrint: só o logo da empresa, se ela tiver um, as fontes da lista
    fechada `FONTES` e as imagens entregues por quem monta o PDF, pelos endereços internos.

    A WeasyPrint 70 pede uma instância de `URLFetcher` (lê `_fail_on_errors` nela, T-333). O
    `fetch` daqui nunca chama o da classe-mãe, que abriria a conexão: o que não é endereço
    interno é recusado antes, e a recusa vira aviso, sem parar o PDF (`fail_on_errors=False`).
    """
    from weasyprint.urls import (  # type: ignore[import-untyped]
        URLFetcher,
        URLFetcherResponse,
    )

    class Buscador(URLFetcher):
        def fetch(self, url: str, headers: Any = None) -> Any:
            if imagens and url in imagens:
                conteudo, tipo = imagens[url]
                return URLFetcherResponse(url, body=conteudo, headers={"Content-Type": tipo})
            if url in FONTES:
                return URLFetcherResponse(
                    url, body=_fonte(url), headers={"Content-Type": "font/ttf"}
                )
            logo = marca.logo
            if url != URL_DO_LOGO or logo is None:
                raise UrlRecusada(f"URL recusada no PDF do contrato: {url[:80]}")
            return URLFetcherResponse(url, body=logo[0], headers={"Content-Type": logo[1]})

    return Buscador(fail_on_errors=False)


def _linha_do_registro(rotulo: str, valor: str) -> str:
    classe = ' class="mono"' if rotulo.startswith("Hash") else ""
    return f"<tr><td>{html.escape(rotulo)}</td><td{classe}>{html.escape(valor)}</td></tr>"


def documento(
    corpo: str,
    marca: Marca,
    registro: list[tuple[str, str]] | None = None,
    cabecalho: Cabecalho | None = None,
) -> str:
    """O HTML completo: cabeçalho com a marca (e, no contrato, o código), o corpo já montado
    e, se houver, o registro da assinatura eletrônica no fim."""
    logo = f'<img src="{URL_DO_LOGO}" alt="">' if marca.logo is not None else ""
    meta = ""
    if cabecalho is not None:
        detalhe = f"<span>{html.escape(cabecalho.detalhe)}</span>" if cabecalho.detalhe else ""
        meta = (
            f'<div class="meta"><span>{html.escape(cabecalho.rotulo)}</span>'
            f'<span><span class="codigo mono">{html.escape(cabecalho.codigo)}</span></span>'
            f"{detalhe}</div>"
        )
    linhas = "".join(_linha_do_registro(rotulo, valor) for rotulo, valor in registro or [])
    registro_html = (
        f'<section class="registro"><h2>Registro da assinatura eletrônica</h2>'
        f"<table>{linhas}</table></section>"
        if registro
        else ""
    )
    cor = marca.cor if _cor_valida(marca.cor) else TINTA
    cor_sobre = (
        marca.cor_sobre
        if _cor_valida(marca.cor_sobre) and contraste(cor, marca.cor_sobre) >= MINIMO_CONTRASTE
        else texto_sobre(cor)
    )
    css = _CSS % {
        "cor": cor,
        "cor_sobre": cor_sobre,
        "rodape": _texto_css(cabecalho.rodape if cabecalho else ""),
    }
    classe = ' class="contrato"' if cabecalho is not None else ""
    topo = (
        f'<header class="topo"><div class="marca">{logo}'
        f'<span class="nome">{html.escape(marca.nome)}</span></div>{meta}</header>'
    )
    if cabecalho is not None and cabecalho.variante == "referencia":
        classe = ' class="contrato referencia"'
        topo = _topo_da_referencia(marca, cabecalho, logo)
        css += _css_da_referencia(cor, cor_sobre)
    return (
        '<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
        f"<style>{css}</style></head><body{classe}>{topo}"
        f"<main>{corpo}</main>{registro_html}</body></html>"
    )


def _css_da_referencia(cor: str, cor_sobre: str) -> str:
    return _CSS_DA_REFERENCIA % {"cor": cor, "cor_sobre": cor_sobre, "preco": _TABELA_DO_PRECO}


def _topo_da_referencia(marca: Marca, cabecalho: Cabecalho, logo: str) -> str:
    """Cabeçalho da referência do dono (T-532): à esquerda o logo (ou as iniciais num quadrado
    preenchido com a cor da marca), o nome e as linhas da marca; à direita a data, a cidade e,
    se houver, o código do documento."""
    simbolo = logo or (
        f'<span class="iniciais">{html.escape(cabecalho.iniciais)}</span>'
        if cabecalho.iniciais
        else ""
    )
    linhas = "".join(
        f'<span class="linha">{html.escape(linha)}</span>' for linha in cabecalho.linhas_da_marca
    )
    detalhe = f"<span>{html.escape(cabecalho.detalhe)}</span>" if cabecalho.detalhe else ""
    if cabecalho.codigo_documento:
        detalhe += f'<span class="mono">{html.escape(cabecalho.codigo_documento)}</span>'
    return (
        f'<header class="topo"><div class="marca">{simbolo}<div class="dados">'
        f'<span class="nome">{html.escape(marca.nome)}</span>{linhas}</div></div>'
        f'<div class="meta"><span>{html.escape(cabecalho.rotulo)}</span>'
        f'<span class="data mono">{html.escape(cabecalho.codigo)}</span>{detalhe}</div></header>'
    )


def _cor_valida(cor: str) -> bool:
    return len(cor) == 7 and cor[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in cor[1:])


def _luminancia(cor: str) -> float:
    def linear(canal: str) -> float:
        c = int(canal, 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (linear(cor[i : i + 2]) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(uma: str, outra: str) -> float:
    """Razão de contraste WCAG entre duas cores `#rrggbb`."""
    claro, escuro = sorted((_luminancia(uma), _luminancia(outra)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)


def texto_sobre(cor: str) -> str:
    """A cor do texto sobre a cor da marca, pela regra do `corSobreMarca` do design system: a
    tinta ou o branco, o de maior contraste; preto se nenhum chegar a 4,5:1."""
    melhor = TINTA if contraste(cor, TINTA) >= contraste(cor, BRANCO) else BRANCO
    return melhor if contraste(cor, melhor) >= MINIMO_CONTRASTE else "#000000"


def _texto_css(texto: str) -> str:
    """Texto do rodapé dentro de `content: "..."`: só letras, números, espaço e `·.,/-º|@()`.
    Aspas, barra invertida, chaves e ponto e vírgula saem: o texto não fecha a string do CSS."""
    return re.sub(r"[^\w ·.,/º|@()-]", "", texto)[:140]


def gerar(
    corpo: str,
    marca: Marca,
    registro: list[tuple[str, str]] | None = None,
    imagens: Imagens | None = None,
    cabecalho: Cabecalho | None = None,
) -> bytes:
    from weasyprint import HTML  # type: ignore[import-untyped]

    pdf = HTML(
        string=documento(corpo, marca, registro, cabecalho),
        url_fetcher=buscador(marca, imagens),
    ).write_pdf()
    if not isinstance(pdf, bytes):
        raise TypeError("O WeasyPrint não devolveu o PDF.")
    return pdf


def sha256(conteudo: bytes) -> str:
    return hashlib.sha256(conteudo).hexdigest()
