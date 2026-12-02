"""Variantes das fotos da galeria para a vitrine pública (T-483, ADR 0045, item 8; `VEI-10`,
`VEN-25`; segurança ponto 5).

Cada foto ativa ganha duas cópias reduzidas, recodificadas do zero: `cartao` (640 px no lado maior,
cartões, destaque e prévia do link) e `grande` (1600 px, página do veículo). Só os pixels vão para
a imagem nova: sem EXIF, XMP, IPTC nem perfil de cor de origem. O original fica como está.

Sempre numa tarefa Celery por empresa (`gerar_variantes_da_foto`), nunca na requisição pública:
`agendar` enfileira depois do commit. A geração é idempotente: foto inativa ou que já tem as duas
variantes não muda.
"""

import io
import logging
import warnings
from collections.abc import Iterable

from django.db import transaction
from django.db.models import Q, QuerySet

from comum import arquivos, relogio
from comum.conexao import schema_atual

from .models import FotoVeiculo

logger = logging.getLogger(__name__)

TAMANHOS = {"cartao": 640, "grande": 1600}
QUALIDADE = 80
# O objeto da variante pode ficar 2 minutos no navegador de quem recebeu a URL assinada.
CACHE_DA_VARIANTE = "private, max-age=120"


def _imagem_limpa(conteudo: bytes, lado: int) -> bytes:
    from PIL import Image, ImageCms, ImageOps

    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(conteudo)) as original:
            largura, altura = original.size
            if largura < 1 or altura < 1 or largura * altura > arquivos.PIXELS_MAXIMOS:
                raise ValueError("Imagem fora do tamanho em pixels aceito.")
            if original.format == "JPEG":
                # Decodifica já reduzida, quando der (menos memória numa VPS pequena).
                original.draft("RGB", (lado, lado))
            original.load()
            imagem = ImageOps.exif_transpose(original)
            perfil = original.info.get("icc_profile")
            if perfil:
                try:
                    origem = ImageCms.ImageCmsProfile(io.BytesIO(perfil))
                    destino = ImageCms.createProfile("sRGB")
                    base = imagem if imagem.mode in ("RGB", "RGBA") else imagem.convert("RGB")
                    convertida = ImageCms.profileToProfile(base, origem, destino, outputMode="RGB")
                    if convertida is not None:
                        imagem = convertida
                except (ImageCms.PyCMSError, OSError, ValueError):
                    pass  # perfil quebrado: segue com os pixels como estão
            if imagem.mode != "RGB":
                fundo = Image.new("RGB", imagem.size, (255, 255, 255))
                if imagem.mode in ("RGBA", "LA", "PA", "P"):
                    rgba = imagem.convert("RGBA")
                    fundo.paste(rgba, mask=rgba.getchannel("A"))
                else:
                    fundo.paste(imagem.convert("RGB"))
                imagem = fundo
            imagem.thumbnail((lado, lado), Image.Resampling.LANCZOS)
            # Uma imagem nova só com os pixels: nada do arquivo de origem vai junto.
            nova = Image.new("RGB", imagem.size)
            nova.paste(imagem)
    saida = io.BytesIO()
    nova.save(saida, format="JPEG", quality=QUALIDADE, progressive=True, optimize=True)
    return saida.getvalue()


def _gravar(foto: FotoVeiculo, tamanho: str, conteudo: bytes) -> str:
    caminho = arquivos.caminho_privado(foto, f"{tamanho}.jpg")
    arquivos.provedor().salvar(caminho, conteudo, "image/jpeg", cache_control=CACHE_DA_VARIANTE)
    return caminho


def tem_variantes(foto: FotoVeiculo) -> bool:
    return bool(foto.variante_cartao and foto.variante_grande)


def gerar_variantes(foto: FotoVeiculo) -> bool:
    """Gera as duas variantes da foto ativa que ainda não as tem. Devolve se gerou."""
    if not foto.ativo or not foto.arquivo or tem_variantes(foto):
        return False
    original = arquivos.provedor().ler(foto.arquivo.name)
    caminhos: dict[str, str] = {}
    for tamanho, lado in TAMANHOS.items():
        caminhos[tamanho] = _gravar(foto, tamanho, _imagem_limpa(original, lado))
    with transaction.atomic():
        travada = FotoVeiculo.objects.select_for_update().filter(pk=foto.pk).first()
        if travada is None or tem_variantes(travada):
            return False
        travada.variante_cartao.name = caminhos["cartao"]
        travada.variante_grande.name = caminhos["grande"]
        travada.variantes_em = relogio.agora()
        travada.save(update_fields=["variante_cartao", "variante_grande", "variantes_em"])
    foto.variante_cartao.name = caminhos["cartao"]
    foto.variante_grande.name = caminhos["grande"]
    return True


def gerar_da_foto(foto_id: int) -> bool:
    """Corpo da tarefa: a foto pelo id, no schema da empresa."""
    foto = FotoVeiculo.objects.filter(pk=foto_id).first()
    if foto is None:
        return False
    try:
        return gerar_variantes(foto)
    except (OSError, ValueError, SyntaxError, EOFError) as erro:
        logger.warning("Variantes da foto %s não geradas: %s", foto_id, erro)
        return False


def agendar(foto_ids: Iterable[int]) -> None:
    """Enfileira a geração depois do commit, uma tarefa por foto (ADR 0012)."""
    ids = list(dict.fromkeys(foto_ids))
    if not ids:
        return
    from .tasks import gerar_variantes_da_foto

    schema = schema_atual()

    def _enfileirar() -> None:
        for foto_id in ids:
            gerar_variantes_da_foto.delay(schema, foto_id)

    transaction.on_commit(_enfileirar)


def agendar_as_que_faltam(veiculo_id: int) -> None:
    """As fotos ativas do veículo ainda sem variante ("No site" e "Destacar", ADR 0045, item 8)."""
    agendar(
        FotoVeiculo.ativos.filter(veiculo_id=veiculo_id)
        .filter(_sem_variante())
        .values_list("pk", flat=True)
    )


def _sem_variante() -> Q:
    return (
        Q(variante_cartao__isnull=True)
        | Q(variante_cartao="")
        | Q(variante_grande__isnull=True)
        | Q(variante_grande="")
    )


def sem_variante() -> QuerySet[FotoVeiculo]:
    """As fotos ativas sem as duas variantes (o comando `gerar_variantes_das_fotos`)."""
    return FotoVeiculo.ativos.filter(_sem_variante()).order_by("pk")
