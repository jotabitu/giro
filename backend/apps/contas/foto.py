"""Foto de perfil (`USR-15`; contrato `docs/api/perfil.md`, "Foto"; A-4 da Segurança no #859).

`foto_de_perfil(arquivo)` é a única entrada: confere o conteúdo (JPG, PNG ou WebP, até 5 MB),
o tamanho em pixels pelo cabeçalho antes de decodificar (até 50 MP, sem mexer no
`Image.MAX_IMAGE_PIXELS` global, como o `empresas/logo.py`), aplica a orientação do EXIF,
recorta o quadrado do centro, reduz para 256 x 256 e grava de novo, do zero, em JPG qualidade
85, sem EXIF, GPS, ICC nem texto. O original nunca é guardado.
"""

import io
import warnings
from typing import Any

from django.core.files.base import ContentFile

from comum import arquivos
from comum.erros import ErroDeValidacao

FORMATOS_DA_FOTO = frozenset({"jpg", "png", "webp"})
TAMANHO_MAXIMO = 5 * 1024 * 1024  # 5 MB
PIXELS_MAXIMOS = 50_000_000  # A-4: lido do cabeçalho, antes de decodificar
# M1 da Segurança no #866: o JPG é decodificado já reduzido (`draft`, 1/2 a 1/8 do tamanho),
# então chega a 50 MP sem ocupar a memória inteira. PNG e WebP não têm essa redução: até 16 MP,
# que decodificam em até cerca de 64 MB.
PIXELS_MAXIMOS_SEM_REDUCAO = 16_000_000
LADO = 256
QUALIDADE = 85
MENSAGEM = "Envie uma foto JPG, PNG ou WebP de até 5 MB."
PILLOW_PARA_FORMATO = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}


def _recusar() -> ErroDeValidacao:
    return ErroDeValidacao({"arquivo": [MENSAGEM]})


def _quadrado_do_centro(imagem: Any) -> Any:
    largura, altura = imagem.size
    lado = min(largura, altura)
    esquerda = (largura - lado) // 2
    topo = (altura - lado) // 2
    return imagem.crop((esquerda, topo, esquerda + lado, topo + lado))


def _pixels(conteudo: bytes, formato: str) -> Any:
    """A imagem em RGB, já de pé, com só o primeiro quadro (WebP e PNG animados)."""
    from PIL import Image, ImageOps

    with Image.open(io.BytesIO(conteudo)) as original:
        # O formato do Pillow tem que ser o mesmo do conteúdo conferido.
        if PILLOW_PARA_FORMATO.get(str(original.format)) != formato:
            raise ValueError("Formato diferente do conteúdo.")
        largura, altura = original.size
        teto = PIXELS_MAXIMOS if formato == "jpg" else PIXELS_MAXIMOS_SEM_REDUCAO
        if largura < 1 or altura < 1 or largura * altura > teto:
            raise ValueError("Imagem fora do tamanho em pixels aceito.")
        if formato == "jpg":
            # Decodifica na menor escala que ainda cobre o dobro dos 256 px (M1).
            original.draft("RGB", (LADO * 2, LADO * 2))
        original.seek(0)
        original.load()
        de_pe = ImageOps.exif_transpose(original)
        if de_pe.mode in ("RGBA", "LA", "PA", "P") or "transparency" in de_pe.info:
            # O transparente vira branco, não preto.
            com_alfa = de_pe.convert("RGBA")
            fundo = Image.new("RGB", com_alfa.size, (255, 255, 255))
            fundo.paste(com_alfa, mask=com_alfa.getchannel("A"))
            return fundo
        return de_pe.convert("RGB")


def foto_de_perfil(arquivo: Any) -> "ContentFile[bytes]":
    """O JPG de 256 px a gravar, montado de novo. Qualquer recusa: 400 com uma mensagem só."""
    from PIL import Image, UnidentifiedImageError

    formato = arquivos.validar(
        arquivo, formatos=FORMATOS_DA_FOTO, tamanho_maximo=TAMANHO_MAXIMO, mensagem=MENSAGEM
    )
    arquivo.seek(0)
    conteudo = arquivo.read()
    erros = (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        EOFError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    )
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            imagem = _pixels(conteudo, formato.extensao)
    except erros as erro:
        raise _recusar() from erro
    except Exception as erro:  # B1 do #866: EXIF estranho é foto recusada, não 500
        raise _recusar() from erro
    reduzida = _quadrado_do_centro(imagem).resize((LADO, LADO), Image.Resampling.LANCZOS)
    # Imagem nova, sem `info`: nada de EXIF, GPS, ICC nem texto (ADR 0036, item 2).
    limpa = Image.new("RGB", reduzida.size)
    limpa.paste(reduzida)
    saida = io.BytesIO()
    limpa.save(saida, format="JPEG", quality=QUALIDADE)
    return ContentFile(saida.getvalue(), name="foto.jpg")
