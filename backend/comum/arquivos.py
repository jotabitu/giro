"""Arquivos privados (ADR 0009, AUD-05): fotos de documentos e vistorias, comprovantes, PDFs.

Use num `FileField`:

    arquivo = models.FileField(
        storage=arquivos.armazenamento_privado, upload_to=arquivos.caminho_privado,
        null=True, blank=True,
    )

- O caminho é `<schema>/<app>/<model>/<id>/<uuid>.<ext>`: grave o objeto antes do arquivo
  (`objeto.arquivo.save(nome, conteudo)`), para o id existir.
- `arquivo.url` é assinada e vale 15 minutos; cada leitura gera outra (`url_assinada`).
- `validar(arquivo)` recusa o que não é PDF, JPG ou PNG pelo conteúdo, não pelo nome, e o que
  passa de 10 MB (400 `validacao`).

O provedor vem de `GIRO_ARMAZENAMENTO`: `falso` (na memória, desenvolvimento e testes) ou `s3`
(qualquer serviço compatível com S3, com `boto3`, carregado só quando usado).
"""

import hashlib
import hmac
import io
import os
import re
import secrets
import uuid
import warnings
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import IO, Any, Protocol
from urllib.parse import quote, urlencode

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.db import models
from django.utils.deconstruct import deconstructible

from comum import relogio
from comum.conexao import schema_atual
from comum.erros import ErroDeValidacao

VALIDADE_DA_URL = timedelta(minutes=15)  # AUD-05
TAMANHO_MAXIMO = 10 * 1024 * 1024  # 10 MB

# Assinatura do conteúdo → (extensão, tipo). Vale o conteúdo, não a extensão do nome.
FORMATOS: tuple[tuple[bytes, str, str], ...] = (
    (b"%PDF-", "pdf", "application/pdf"),
    (b"\xff\xd8\xff", "jpg", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "png", "image/png"),
)
EXTENSOES_ACEITAS = frozenset({"pdf", "jpg", "jpeg", "png"})
MENSAGEM_FORMATO = "Envie um arquivo PDF, JPG ou PNG."
MENSAGEM_TAMANHO = "O arquivo passa de 10 MB."


@dataclass(frozen=True)
class Formato:
    extensao: str
    tipo_conteudo: str


def _formato_do_conteudo(inicio: bytes) -> Formato | None:
    for assinatura, extensao, tipo in FORMATOS:
        if inicio.startswith(assinatura):
            return Formato(extensao, tipo)
    # WebP: "RIFF", o tamanho em 4 bytes e "WEBP" (só a foto de perfil aceita, USR-15).
    if inicio[:4] == b"RIFF" and inicio[8:12] == b"WEBP":
        return Formato("webp", "image/webp")
    return None


def validar(
    arquivo: Any,
    campo: str = "arquivo",
    *,
    formatos: frozenset[str] | None = None,
    tamanho_maximo: int = TAMANHO_MAXIMO,
    mensagem: str | None = None,
) -> Formato:
    """PDF, JPG ou PNG de verdade (pelo conteúdo e pela extensão), até 10 MB. Senão, 400.

    Uma rota pode pedir outros `formatos` (pela extensão do conteúdo: `jpg`, `png`, `webp`,
    `pdf`), outro `tamanho_maximo` e uma `mensagem` só para qualquer recusa (a foto de perfil,
    USR-15). Com `formatos`, vale só o conteúdo: o nome do arquivo não conta.
    """
    if arquivo.size > tamanho_maximo:
        raise ErroDeValidacao({campo: [mensagem or MENSAGEM_TAMANHO]})
    arquivo.seek(0)
    formato = _formato_do_conteudo(arquivo.read(16))
    arquivo.seek(0)
    if formatos is not None:
        if formato is None or formato.extensao not in formatos:
            raise ErroDeValidacao({campo: [mensagem or MENSAGEM_FORMATO]})
        return formato
    extensao = os.path.splitext(arquivo.name or "")[1].lower().lstrip(".")
    if formato is None or formato.extensao == "webp" or extensao not in EXTENSOES_ACEITAS:
        raise ErroDeValidacao({campo: [mensagem or MENSAGEM_FORMATO]})
    return formato


def sem_metadados(arquivo: Any, formato: Formato) -> Any:
    """Foto (JPG ou PNG) reprocessada: só os pixels, sem EXIF, GPS nem texto embutido (AUD-05).

    PDF volta como veio. Imagem que não abre: 400 `validacao`, como formato errado.
    """
    if formato.extensao == "pdf":
        arquivo.seek(0)
        return arquivo
    from PIL import Image, ImageOps, UnidentifiedImageError

    arquivo.seek(0)
    try:
        # O aviso de bomba do Pillow (de 89 a 179 MP) vira erro, sem mexer no limite global.
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            limpa = _pixels_limpos(Image, ImageOps, arquivo)
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,  # PNG quebrado ("broken PNG file"), B-01 da revisão de 10 nov 2026
        EOFError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as erro:
        raise ErroDeValidacao({"arquivo": [MENSAGEM_FORMATO]}) from erro
    saida = io.BytesIO()
    if formato.extensao == "jpg":
        if limpa.mode not in ("RGB", "L"):
            limpa = limpa.convert("RGB")
        limpa.save(saida, format="JPEG", quality=90)
    else:
        limpa.save(saida, format="PNG")
    nome = f"{os.path.splitext(arquivo.name or 'arquivo')[0]}.{formato.extensao}"
    return ContentFile(saida.getvalue(), name=nome)


# Teto em pixels antes de decodificar (M-02 da revisão de 10 nov 2026): as fotos da vistoria
# chegam a 48 MP, e uma imagem lisa de 169 MP cabe em 518 KB e pede cerca de 2 GB para abrir.
PIXELS_MAXIMOS = 50_000_000


def _pixels_limpos(Image: Any, ImageOps: Any, arquivo: Any) -> Any:
    with Image.open(arquivo) as original:
        largura, altura = original.size
        if largura < 1 or altura < 1 or largura * altura > PIXELS_MAXIMOS:
            raise ValueError("Imagem fora do tamanho em pixels aceito.")
        original.load()
        # A orientação do EXIF vai para os pixels antes de o EXIF sair.
        imagem = ImageOps.exif_transpose(original)
        # A imagem nova não leva a paleta nem o `tRNS` (T-165): as cores vão para os pixels
        # antes, e a transparência para o canal alfa.
        if imagem.mode in ("P", "PA") or "transparency" in imagem.info:
            tem_alfa = imagem.mode == "PA" or "transparency" in imagem.info
            imagem = imagem.convert("RGBA" if tem_alfa else "RGB")
        limpa = Image.new(imagem.mode, imagem.size)
        limpa.paste(imagem)
    return limpa


def sem_links(foto: dict[str, Any]) -> dict[str, Any]:
    """A foto sem os links assinados, para o suporte em "só ver" (ADR 0013, item 2)."""
    return {**foto, "url": None, "url_download": None, "url_expira_em": None}


def nota_limpa(nota: Any) -> Any:
    """Nota de despesa (FIN-06): imagem ou PDF pelo conteúdo; a imagem sai sem EXIF nem GPS, como
    as fotos (B-03 da T-315). Vale para toda nota gravada."""
    return sem_metadados(nota, validar(nota, "nota"))


def caminho_privado(instancia: models.Model, nome: str) -> str:
    """`<schema>/<app>/<model>/<id>/<uuid>.<ext>`. O nome original não vai para o caminho."""
    if instancia.pk is None:
        raise ValueError("Grave o objeto antes do arquivo: o caminho leva o id (ADR 0009).")
    meta = instancia._meta
    extensao = os.path.splitext(nome)[1].lower()
    prefixo = f"{schema_atual()}/{meta.app_label}/{meta.model_name}/{instancia.pk}"
    return f"{prefixo}/{uuid.uuid4().hex}{extensao}"


@dataclass(frozen=True)
class UrlAssinada:
    url: str
    expira_em: datetime


class Provedor(Protocol):
    def salvar(
        self, caminho: str, conteudo: bytes, tipo_conteudo: str, cache_control: str = ""
    ) -> None: ...
    def ler(self, caminho: str) -> bytes: ...
    def existe(self, caminho: str) -> bool: ...
    def tamanho(self, caminho: str) -> int: ...
    def url(self, caminho: str, expira_em: datetime, baixar_como: str | None = None) -> str: ...
    def apagar(self, caminho: str) -> None: ...
    def apagar_prefixo(self, prefixo: str, antes_de: datetime | None = None) -> int: ...
    def listar(self, prefixo: str) -> list[str]: ...


# --- Falso: na memória, para desenvolvimento e testes ---

guardados: dict[str, tuple[bytes, str]] = {}
# Quando cada arquivo da memória foi gravado (hora real, não a simulada): o `antes_de`.
gravados_em: dict[str, datetime] = {}


def _agora_real() -> datetime:
    return datetime.now(UTC)


def assinar(caminho: str, expira: str, nonce: str, baixar: str = "") -> str:
    """Sem `baixar`, a mensagem assinada é a de antes da T-414: os links atuais continuam
    valendo. Com ele, o nome do arquivo baixado entra na assinatura (ADR 0036, item 4)."""
    mensagem = f"{caminho}|{expira}|{nonce}" + (f"|{baixar}" if baixar else "")
    return hmac.new(settings.SECRET_KEY.encode(), mensagem.encode(), hashlib.sha256).hexdigest()


def _diretorio_falso() -> Path | None:
    """Pasta do armazenamento falso em disco (só no desenvolvimento, T-218). Vazia = memória."""
    pasta = getattr(settings, "GIRO_ARQUIVOS_FALSOS_DIRETORIO", "")
    return Path(pasta) if pasta else None


def _arquivo_em_disco(pasta: Path, caminho: str) -> Path:
    alvo = (pasta / caminho).resolve()
    if not alvo.is_relative_to(pasta.resolve()):
        raise ValueError("Caminho fora da pasta de arquivos.")
    return alvo


def ler_falso(caminho: str) -> tuple[bytes, str] | None:
    """Conteúdo e tipo guardados no provedor falso, ou None se não existir."""
    pasta = _diretorio_falso()
    if pasta is None:
        return guardados.get(caminho)
    try:
        alvo = _arquivo_em_disco(pasta, caminho)
        tipo = alvo.with_name(alvo.name + ".tipo").read_text(encoding="utf-8")
        return alvo.read_bytes(), tipo
    except (OSError, ValueError):
        return None


class ProvedorFalso:
    """Guarda na memória (testes) ou numa pasta em disco (desenvolvimento, quando
    `GIRO_ARQUIVOS_FALSOS_DIRETORIO` está definida) e assina a URL com HMAC da SECRET_KEY, com um
    `nonce`, para cada leitura gerar uma URL diferente, como o S3 faz."""

    def salvar(
        self, caminho: str, conteudo: bytes, tipo_conteudo: str, cache_control: str = ""
    ) -> None:
        pasta = _diretorio_falso()
        if pasta is None:
            guardados[caminho] = (conteudo, tipo_conteudo)
            gravados_em[caminho] = _agora_real()
            return
        alvo = _arquivo_em_disco(pasta, caminho)
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_bytes(conteudo)
        alvo.with_name(alvo.name + ".tipo").write_text(tipo_conteudo, encoding="utf-8")

    def ler(self, caminho: str) -> bytes:
        guardado = ler_falso(caminho)
        if guardado is None:
            raise KeyError(caminho)
        return guardado[0]

    def existe(self, caminho: str) -> bool:
        return ler_falso(caminho) is not None

    def tamanho(self, caminho: str) -> int:
        return len(self.ler(caminho))

    def apagar(self, caminho: str) -> None:
        pasta = _diretorio_falso()
        if pasta is None:
            guardados.pop(caminho, None)
            gravados_em.pop(caminho, None)
            return
        alvo = _arquivo_em_disco(pasta, caminho)
        alvo.unlink(missing_ok=True)
        alvo.with_name(alvo.name + ".tipo").unlink(missing_ok=True)

    def _gravado_em(self, caminho: str) -> datetime:
        pasta = _diretorio_falso()
        if pasta is None:
            return gravados_em.get(caminho, datetime.min.replace(tzinfo=UTC))
        segundos = _arquivo_em_disco(pasta, caminho).stat().st_mtime
        return datetime.fromtimestamp(segundos, tz=UTC)

    def listar(self, prefixo: str) -> list[str]:
        pasta = _diretorio_falso()
        if pasta is None:
            return sorted(caminho for caminho in guardados if caminho.startswith(prefixo))
        raiz = _arquivo_em_disco(pasta, prefixo)
        if not raiz.exists():
            return []
        arquivos = [a for a in raiz.rglob("*") if a.is_file() and not a.name.endswith(".tipo")]
        return sorted(a.relative_to(pasta.resolve()).as_posix() for a in arquivos)

    def apagar_prefixo(self, prefixo: str, antes_de: datetime | None = None) -> int:
        """Com `antes_de`, só os gravados antes dele (o gravado depois fica)."""
        caminhos = [
            caminho
            for caminho in self.listar(prefixo)
            if antes_de is None or self._gravado_em(caminho) < antes_de
        ]
        for caminho in caminhos:
            self.apagar(caminho)
        return len(caminhos)

    def url(self, caminho: str, expira_em: datetime, baixar_como: str | None = None) -> str:
        expira = str(int(expira_em.timestamp()))
        nonce = secrets.token_hex(8)
        assinatura = assinar(caminho, expira, nonce, baixar_como or "")
        parametros = {"expira": expira, "nonce": nonce, "assinatura": assinatura}
        if baixar_como:
            parametros["baixar"] = baixar_como
        consulta = urlencode(parametros)
        base = settings.GIRO_ARQUIVOS_FALSOS_BASE
        return f"{base}/{quote(caminho)}?{consulta}"


# --- S3 (ou compatível) ---


class ProvedorS3:
    """Bucket privado; leitura só por URL assinada."""

    def __init__(self) -> None:
        import boto3  # type: ignore[import-untyped,import-not-found,unused-ignore]

        self.bucket = settings.S3_BUCKET
        self.cliente = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL or None,
            region_name=settings.S3_REGIAO or None,
            aws_access_key_id=settings.S3_CHAVE_DE_ACESSO or None,
            aws_secret_access_key=settings.S3_CHAVE_SECRETA or None,
        )

    def salvar(
        self, caminho: str, conteudo: bytes, tipo_conteudo: str, cache_control: str = ""
    ) -> None:
        extras = {"CacheControl": cache_control} if cache_control else {}
        self.cliente.put_object(
            Bucket=self.bucket,
            Key=caminho,
            Body=conteudo,
            ContentType=tipo_conteudo,
            ServerSideEncryption="AES256",
            **extras,
        )

    def ler(self, caminho: str) -> bytes:
        resposta = self.cliente.get_object(Bucket=self.bucket, Key=caminho)
        return bytes(resposta["Body"].read())

    def existe(self, caminho: str) -> bool:
        try:
            self.cliente.head_object(Bucket=self.bucket, Key=caminho)
        except self.cliente.exceptions.ClientError:
            return False
        return True

    def tamanho(self, caminho: str) -> int:
        return int(self.cliente.head_object(Bucket=self.bucket, Key=caminho)["ContentLength"])

    def apagar(self, caminho: str) -> None:
        """Com versionamento no bucket, apaga também as versões antigas e o marcador de
        exclusão: o arquivo temporário não fica recuperável (importação de clientes)."""
        self.cliente.delete_object(Bucket=self.bucket, Key=caminho)
        resposta = self.cliente.list_object_versions(Bucket=self.bucket, Prefix=caminho)
        for item in [*resposta.get("Versions", []), *resposta.get("DeleteMarkers", [])]:
            if item["Key"] == caminho and item.get("VersionId") not in (None, "null"):
                self.cliente.delete_object(
                    Bucket=self.bucket, Key=caminho, VersionId=item["VersionId"]
                )

    def listar(self, prefixo: str) -> list[str]:
        """As chaves atuais do prefixo (sem as versões antigas)."""
        paginas = self.cliente.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=prefixo
        )
        return sorted(item["Key"] for pagina in paginas for item in pagina.get("Contents", []))

    def apagar_prefixo(self, prefixo: str, antes_de: datetime | None = None) -> int:
        """Todos os objetos do prefixo, com as versões antigas e os marcadores de exclusão
        (AUD-08, ADR 0025): nada fica recuperável pelo bucket. Devolve quantos arquivos saíram.

        Com `antes_de`, só as chaves cuja versão atual foi gravada antes dele (T-517): o arquivo
        gravado depois fica. O `LastModified` do S3 vem em segundos, então o corte é o segundo
        inteiro de `antes_de` (o gravado no mesmo segundo fica)."""
        if antes_de is not None:
            corte = antes_de.replace(microsecond=0)
            paginas_atuais = self.cliente.get_paginator("list_objects_v2").paginate(
                Bucket=self.bucket, Prefix=prefixo
            )
            chaves = [
                item["Key"]
                for pagina in paginas_atuais
                for item in pagina.get("Contents", [])
                if item["LastModified"] < corte
            ]
            for chave in chaves:
                self.apagar(chave)
            return len(chaves)
        apagados = 0
        paginas = self.cliente.get_paginator("list_object_versions").paginate(
            Bucket=self.bucket, Prefix=prefixo
        )
        for pagina in paginas:
            versoes = [*pagina.get("Versions", []), *pagina.get("DeleteMarkers", [])]
            apagados += sum(1 for item in pagina.get("Versions", []) if item.get("IsLatest"))
            objetos = [
                {"Key": item["Key"], "VersionId": item["VersionId"]}
                for item in versoes
                if item["Key"].startswith(prefixo)
            ]
            for inicio in range(0, len(objetos), 1000):  # o limite do DeleteObjects
                self.cliente.delete_objects(
                    Bucket=self.bucket, Delete={"Objects": objetos[inicio : inicio + 1000]}
                )
        return apagados

    def url(self, caminho: str, expira_em: datetime, baixar_como: str | None = None) -> str:
        # `round`, e não `int`: os microssegundos desde o cálculo de `expira_em` não tiram 1 s.
        segundos = max(1, round((expira_em - relogio.agora()).total_seconds()))
        parametros = {"Bucket": self.bucket, "Key": caminho}
        if baixar_como:
            # Entra na assinatura: o S3 devolve o arquivo com este cabeçalho (ADR 0036, item 4).
            parametros["ResponseContentDisposition"] = disposicao_de_download(baixar_como)
        return str(
            self.cliente.generate_presigned_url("get_object", Params=parametros, ExpiresIn=segundos)
        )


def provedor() -> Provedor:
    nome = getattr(settings, "GIRO_ARMAZENAMENTO", "falso")
    if nome == "falso":
        return ProvedorFalso()
    if nome == "s3":
        return ProvedorS3()
    raise ValueError(f"Armazenamento desconhecido: {nome}")


# Nome do arquivo baixado: só letras sem acento, dígitos, hífen e ponto (ADR 0036, item 4), para
# não abrir espaço a injeção no cabeçalho `Content-Disposition`.
_NOME_DE_DOWNLOAD = re.compile(r"[A-Za-z0-9][A-Za-z0-9.-]{0,149}")


def disposicao_de_download(nome: str) -> str:
    if not _NOME_DE_DOWNLOAD.fullmatch(nome):
        raise ValueError(f"Nome de download fora de [A-Za-z0-9.-]: {nome!r}")
    return f'attachment; filename="{nome}"'


def url_assinada(
    caminho: str, baixar_como: str | None = None, validade: timedelta = VALIDADE_DA_URL
) -> UrlAssinada:
    """Nova a cada chamada; vale 15 minutos (AUD-05), ou a `validade` pedida (a foto da vitrine
    pública, 120 s, ADR 0045, item 8). Com `baixar_como`, o link baixa o arquivo com esse nome
    (`Content-Disposition: attachment`, ADR 0036, item 4)."""
    if baixar_como is not None:
        disposicao_de_download(baixar_como)  # recusa o nome fora do formato antes de assinar
    expira_em = relogio.agora() + validade
    return UrlAssinada(provedor().url(caminho, expira_em, baixar_como), expira_em)


def apagar_temporario(caminho: str) -> None:
    """Só para arquivo temporário (exportação vencida, AUD-07; planilha da importação). Arquivo
    de negócio não sai."""
    provedor().apagar(caminho)


def apagar_foto_de_perfil(caminho: str) -> None:
    """A foto de perfil não é registro de negócio: uma por pessoa, e trocar ou remover apaga a
    anterior (USR-15). Só pelo `contas`, depois do commit."""
    if not caminho or "/contas/usuario/" not in caminho:
        raise ValueError("Só a foto de perfil sai por aqui.")
    provedor().apagar(caminho)


def apagar_arquivos_da_empresa(schema_name: str) -> int:
    """AUD-08 (ADR 0025): todos os arquivos do prefixo `<schema>/` da empresa apagada no 90º dia.
    Só pelo `plataforma.services.apagar_empresa`. Pode rodar de novo (prefixo vazio: 0)."""
    if not schema_name or "/" in schema_name or schema_name in ("public", "."):
        raise ValueError(f"Prefixo de empresa inválido: {schema_name!r}")
    return provedor().apagar_prefixo(f"{schema_name}/")


@deconstructible
class ArmazenamentoPrivado(Storage):
    """O `Storage` do Django por cima do provedor. Nada é apagado (registro de negócio)."""

    def _save(self, name: str, content: Any) -> str:
        content.seek(0)
        dados = content.read()
        formato = _formato_do_conteudo(dados[:16])
        tipo = formato.tipo_conteudo if formato else "application/octet-stream"
        provedor().salvar(name, dados, tipo)
        return name

    def _open(self, name: str, mode: str = "rb") -> IO[Any]:
        return ContentFile(provedor().ler(name), name=name)

    def exists(self, name: str) -> bool:
        return provedor().existe(name)

    def size(self, name: str) -> int:
        return provedor().tamanho(name)

    def url(self, name: str | None) -> str:
        return url_assinada(name or "").url

    def delete(self, name: str) -> None:
        raise NotImplementedError("Arquivo de negócio não é apagado (ADR 0009).")

    def get_available_name(self, name: str, max_length: int | None = None) -> str:
        return name  # o caminho já leva um uuid


_armazenamento = ArmazenamentoPrivado()


def armazenamento_privado() -> ArmazenamentoPrivado:
    """Callable para `FileField(storage=...)`, para a migração não guardar a instância."""
    return _armazenamento
