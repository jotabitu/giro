"""PDF de um ou de vários veículos à venda (`VEN-21`; ADR 0044, item 8; T-418).

Uma página por veículo, na ordem pedida (a do mostruário), com a marca da locadora: logo e nome,
a capa e até 3 outras fotos da galeria, marca e modelo, ano, km, cor, o final da placa, o preço e
o contato da filial exibida. Nunca custo, compra, margem nem FIPE. As fotos vão reduzidas em
memória (no máximo 1600 px no lado maior, JPEG qualidade 80); nada é gravado, e a foto guardada
não muda. Síncrono: o PDF volta na própria resposta.
"""

import html
import io
from dataclasses import dataclass

from PIL import Image, ImageOps

from apps.contratos import pdf
from apps.contratos.selectors import marca_e_host
from apps.empresas import selectors as empresas_selectors
from apps.filiais.models import Filial
from apps.veiculos import selectors as veiculos_selectors
from apps.veiculos.models import FotoVeiculo, Veiculo
from apps.veiculos.services import formatar_km
from comum.dinheiro import formatar_reais

from . import selectors, vitrine
from .textos import whatsapp_texto

FOTOS_POR_PAGINA = 4  # a capa e até 3 outras
LADO_MAIOR = 1600
QUALIDADE = 80

_CSS_DA_PAGINA = """
<style>
.veiculo { page-break-after: always; page-break-inside: avoid; }
.veiculo:last-child { page-break-after: auto; }
.veiculo h1 { font-size: 18pt; margin: 0 0 4pt; }
.preco { font-size: 16pt; font-weight: bold; margin: 2pt 0 8pt; }
.fotos { margin: 4pt 0 8pt; }
.fotos .capa { display: block; width: 100%; height: 95mm; object-fit: contain;
  margin-bottom: 4pt; }
.fotos .menores img { display: inline-block; width: 32%; height: 36mm; object-fit: cover;
  margin-right: 1%; }
.dados td:first-child { width: 30%; font-weight: bold; }
.contato { margin-top: 10pt; font-size: 9pt; color: #444; }
</style>
"""


@dataclass(frozen=True)
class Folheto:
    conteudo: bytes
    nome_arquivo: str
    mensagem: str


def placa_final(veiculo: Veiculo) -> str:
    """Os 4 últimos caracteres da placa: a placa inteira não vai no PDF (`VEN-21`)."""
    return veiculo.placa[-4:]


def reduzir(conteudo: bytes) -> bytes:
    """A foto em JPEG com no máximo 1600 px no lado maior, qualidade 80, só em memória."""
    with Image.open(io.BytesIO(conteudo)) as original:
        # O JPEG já decodifica numa escala menor (1/2, 1/4, 1/8) que ainda cobre os 1600 px.
        original.draft("RGB", (LADO_MAIOR, LADO_MAIOR))
        imagem = ImageOps.exif_transpose(original).convert("RGB")
        imagem.thumbnail((LADO_MAIOR, LADO_MAIOR))
        saida = io.BytesIO()
        imagem.save(saida, format="JPEG", quality=QUALIDADE)
    return saida.getvalue()


def _ler(foto: FotoVeiculo) -> bytes | None:
    try:
        with foto.arquivo.open("rb") as arquivo:
            return reduzir(arquivo.read())
    except (OSError, ValueError):  # foto que não abre: a página sai sem ela
        return None


def _marca() -> pdf.Marca:
    base, _ = marca_e_host()
    dados = empresas_selectors.marca()
    logo = empresas_selectors.logo()
    svg = logo[0] if logo and logo[1] == "image/svg+xml" else None
    png = logo[0] if logo and logo[1] == "image/png" else None
    return pdf.Marca(
        nome=base.nome, cor=str(dados.get("cor") or base.cor), logo_svg=svg, logo_png=png
    )


def _telefone(digitos: str) -> str:
    """ "(85) 3333-1000" ou "(85) 99999-0000"; fora disso, como está."""
    if len(digitos) == 10:
        return f"({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}"
    return whatsapp_texto(digitos)


def _contato(filial: Filial | None) -> str:
    if filial is None:
        return ""
    endereco = (
        f"{filial.logradouro}, {filial.numero}"
        + (f", {filial.complemento}" if filial.complemento else "")
        + f" · {filial.bairro} · {filial.cidade}, {filial.uf}"
    )
    telefone = _telefone(filial.telefone)
    partes = [html.escape(filial.nome), html.escape(endereco)]
    if telefone:
        partes.append(f"Telefone {html.escape(telefone)}")
    return '<p class="contato">' + "<br>".join(partes) + "</p>"


def _pagina(veiculo: Veiculo, imagens: pdf.Imagens, contato: str) -> str:
    fotos = veiculos_selectors.galeria(veiculo)[:FOTOS_POR_PAGINA]
    enderecos: list[str] = []
    for foto in fotos:
        conteudo = _ler(foto)
        if conteudo is None:
            continue
        endereco = f"giro-imagem:{foto.pk}"
        imagens[endereco] = (conteudo, "image/jpeg")
        enderecos.append(endereco)
    blocos = ""
    if enderecos:
        menores = "".join(f'<img src="{e}" alt="">' for e in enderecos[1:])
        blocos = (
            f'<div class="fotos"><img class="capa" src="{enderecos[0]}" alt="">'
            + (f'<div class="menores">{menores}</div>' if menores else "")
            + "</div>"
        )
    nome = html.escape(f"{veiculo.marca} {veiculo.modelo}".strip())
    preco = (
        formatar_reais(veiculo.valor_venda_centavos)
        if veiculo.valor_venda_centavos is not None
        else ""
    )
    linhas = [
        ("Ano", str(veiculo.ano_modelo)),
        ("Km", f"{formatar_km(veiculo.km_atual)} km"),
        ("Cor", veiculo.cor),
        ("Placa", f"Placa final …{placa_final(veiculo)}"),
    ]
    tabela = "".join(
        f"<tr><td>{html.escape(rotulo)}</td><td>{html.escape(valor)}</td></tr>"
        for rotulo, valor in linhas
    )
    return (
        f'<section class="veiculo"><h1>{nome}</h1><p class="preco">{html.escape(preco)}</p>'
        f'{blocos}<table class="dados">{tabela}</table>{contato}</section>'
    )


def gerar(veiculos: list[Veiculo]) -> Folheto:
    """O PDF dos veículos, na ordem pedida, com a mensagem pronta para a tela."""
    imagens: pdf.Imagens = {}
    contato = _contato(selectors.filial_exibida())
    corpo = _CSS_DA_PAGINA + "".join(_pagina(v, imagens, contato) for v in veiculos)
    conteudo = pdf.gerar(corpo, _marca(), imagens=imagens)
    if len(veiculos) == 1:
        unico = veiculos[0]
        nome = f"{unico.marca} {unico.modelo}".strip()
        mensagem = f"PDF de {nome} ({vitrine.placa(unico)}) baixado."
        arquivo = f"{vitrine.slug(f'{nome} {placa_final(unico)}')}.pdf"
    else:
        mensagem = f"PDF com {len(veiculos)} veículos baixado."
        arquivo = "veiculos-a-venda.pdf"
    return Folheto(conteudo, arquivo, mensagem)
