"""Referência de preço FIPE atrás de uma interface (ADR 0038, T-422, `VEN-01`, `VEI-08`).

`provedor()` escolhe por `GIRO_PROVEDOR_FIPE`: `falso` (padrão: desenvolvimento, testes e CI) ou
`parallelum` (a API aberta da Parallelum, homologação e produção). Só a rotina da madrugada e a
consulta por placa chamam; o cadastro e a ficha nunca esperam a API.

Segurança (revisão da T-422):
- M-01: tudo o que entra no caminho da URL tem formato fechado, conferido aqui antes de montar a
  URL (`conferir_*`), mesmo já validado no serializer;
- M-02: a resposta é limitada e validada (`preco_em_centavos`, `mes_da_referencia`, `texto`);
- M-04: a trava da rotina e a marca de cota esgotada da placa ficam sempre no cache do `public`
  (`cache_publico`), nunca no da empresa.
"""

import re
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol

from django.conf import settings
from django.core.cache import cache
from django_tenants.utils import get_public_schema_name, schema_context

# --- Formatos fechados (ADR 0038, item 9.1) ---

CODIGO_FIPE = re.compile(r"^\d{6}-\d$")
ANO_CODIGO = re.compile(r"^\d{4,5}-\d$")
REFERENCIA = re.compile(r"^\d{1,4}$")
PLACA = re.compile(r"^[A-Z]{3}\d[A-Z0-9]\d{2}$")
PRECO = re.compile(r"^R\$ \d{1,3}(\.\d{3})*,\d{2}$")
PRECO_MAXIMO_CENTAVOS = 2_000_000_000  # R$ 20.000.000,00
MAXIMO_DE_ANOS = 60
MAXIMO_DE_VERSOES = 5
TAMANHO_DO_MODELO = 120
TAMANHO_DO_ANO = 30
TIPOS_DA_API = {"moto": "motorcycles", "carro": "cars"}
MESES = (
    "janeiro",
    "fevereiro",
    "marco",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)
NOMES_DOS_MESES = (
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)
_CONTROLE = re.compile(r"[\x00-\x1f\x7f]")


class ErroDoProvedor(Exception):
    """A API não respondeu, respondeu fora do formato ou a entrada estava fora do formato.

    A mensagem é só o tipo do erro e o status (`"HTTPError 503"`, `"formato: price"`), sem URL,
    corpo nem cabeçalho: vai para `RodadaFipe.ultimo_erro` e para o log."""


class NaoEncontrado(ErroDoProvedor):
    """404: o código, o ano ou a placa não existem na FIPE."""


class LimiteDaApi(ErroDoProvedor):
    """429: a cota acabou. `espera_segundos` vem de `x-ratelimit-reset`, já limitado (B-03)."""

    def __init__(self, espera_segundos: int) -> None:
        super().__init__("HTTPError 429")
        self.espera_segundos = espera_segundos


@dataclass(frozen=True)
class Referencia:
    codigo: str  # "339"
    mes: date  # dia 1 do mês


@dataclass(frozen=True)
class Ano:
    codigo: str  # "2017-5"
    nome: str  # "2017 Flex"


@dataclass(frozen=True)
class Preco:
    codigo_fipe: str
    valor_centavos: int
    modelo_nome: str
    ano_nome: str
    mes: date


@dataclass(frozen=True)
class VersaoDaPlaca:
    codigo_fipe: str
    versao: str
    ano: str
    valor_centavos: int | None
    mes: date | None


@dataclass(frozen=True)
class ResultadoDaPlaca:
    marca: str
    modelo: str
    ano_modelo: int | None
    combustivel: str | None
    versoes: list[VersaoDaPlaca] = field(default_factory=list)


class ProvedorFipe(Protocol):
    # `x-ratelimit-remaining` da última resposta; `None` quando não veio ou não é número (B-03).
    restantes: int | None
    # `X-Plate-Quota-Remaining` da última consulta por placa; `None` sem o cabeçalho.
    restantes_da_placa: int | None

    def referencias(self) -> list[Referencia]: ...

    def anos_do_modelo(self, tipo: str, marca_id: int, modelo_id: int) -> list[Ano]: ...

    def anos_do_codigo(self, tipo: str, codigo_fipe: str) -> list[Ano]: ...

    def preco(
        self, tipo: str, codigo_fipe: str, ano_codigo: str, referencia: Referencia
    ) -> Preco: ...

    def preco_do_modelo(
        self, tipo: str, marca_id: int, modelo_id: int, ano_codigo: str, referencia: Referencia
    ) -> Preco: ...

    def placa(self, placa: str) -> ResultadoDaPlaca: ...


def provedor() -> ProvedorFipe:
    nome = getattr(settings, "GIRO_PROVEDOR_FIPE", "falso")
    if nome == "parallelum":
        from .parallelum import Parallelum

        return Parallelum()
    from .falso import FipeFalsa

    return FipeFalsa()


# --- Conferência da entrada, antes da URL (M-01) ---


def conferir(padrao: re.Pattern[str], valor: Any, nome: str) -> str:
    if not isinstance(valor, str) or not padrao.fullmatch(valor):
        raise ErroDoProvedor(f"entrada: {nome}")
    return valor


def conferir_id(valor: Any, nome: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise ErroDoProvedor(f"entrada: {nome}")
    return int(valor)


def tipo_da_api(tipo: str) -> str:
    """Só pelo mapa; nunca o texto recebido."""
    try:
        return TIPOS_DA_API[tipo]
    except KeyError:
        raise ErroDoProvedor("entrada: tipo") from None


def normalizar_placa(placa: str) -> str:
    return re.sub(r"[\s-]", "", placa or "").upper()


# --- Validação da resposta (M-02) ---


def preco_em_centavos(texto: Any) -> int:
    """`"R$ 13.023,00"` → 1302300, por texto, nunca por `float` (ADR 0003)."""
    if not isinstance(texto, str) or not PRECO.fullmatch(texto):
        raise ErroDoProvedor("formato: price")
    valor = int(texto.removeprefix("R$ ").replace(".", "").replace(",", ""))
    if not 0 < valor <= PRECO_MAXIMO_CENTAVOS:
        raise ErroDoProvedor("formato: price")
    return valor


def sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii").lower()


def mes_da_referencia(texto: Any) -> date:
    """`"outubro/2026"` e `"outubro de 2026"` → 2026-10-01."""
    if not isinstance(texto, str):
        raise ErroDoProvedor("formato: month")
    achado = re.fullmatch(r"\s*([a-zç]+)\s*(?:/|de)\s*(\d{4})\s*", sem_acento(texto))
    if not achado or achado.group(1) not in MESES:
        raise ErroDoProvedor("formato: month")
    return date(int(achado.group(2)), MESES.index(achado.group(1)) + 1, 1)


def nome_do_mes(mes: date) -> str:
    """2026-10-01 → "outubro de 2026"."""
    return f"{NOMES_DOS_MESES[mes.month - 1]} de {mes.year}"


def texto(valor: Any, tamanho: int, nome: str) -> str:
    """Texto curto da FIPE: sem caractere de controle e no tamanho do campo; senão, erro, sem
    cortar em silêncio."""
    if not isinstance(valor, str | int) or isinstance(valor, bool):
        raise ErroDoProvedor(f"formato: {nome}")
    limpo = " ".join(str(valor).split(" "))
    if not limpo.strip() or len(limpo) > tamanho or _CONTROLE.search(limpo):
        raise ErroDoProvedor(f"formato: {nome}")
    return limpo


def anos_da_resposta(dados: Any) -> list[Ano]:
    if not isinstance(dados, list) or len(dados) > MAXIMO_DE_ANOS:
        raise ErroDoProvedor("formato: years")
    anos = []
    for item in dados:
        if not isinstance(item, dict):
            raise ErroDoProvedor("formato: years")
        codigo = conferir(ANO_CODIGO, item.get("code"), "years.code")
        anos.append(Ano(codigo, texto(item.get("name"), TAMANHO_DO_ANO, "years.name")))
    return anos


def preco_da_resposta(dados: Any, codigo_fipe: str | None, referencia: Referencia) -> Preco:
    """Confere que o código (quando pedido por ele) e o mês são os pedidos; senão, erro, e nada
    é gravado."""
    if not isinstance(dados, dict):
        raise ErroDoProvedor("formato: price")
    codigo = conferir(CODIGO_FIPE, dados.get("codeFipe"), "codeFipe")
    if codigo_fipe is not None and codigo != codigo_fipe:
        raise ErroDoProvedor("formato: codeFipe")
    if mes_da_referencia(dados.get("referenceMonth")) != referencia.mes:
        raise ErroDoProvedor("formato: referenceMonth")
    ano = dados.get("modelYear")
    combustivel = dados.get("fuel")
    ano_nome = f"{ano} {combustivel}" if ano and combustivel else ""
    return Preco(
        codigo_fipe=codigo,
        valor_centavos=preco_em_centavos(dados.get("price")),
        modelo_nome=texto(dados.get("model"), TAMANHO_DO_MODELO, "model"),
        ano_nome=texto(ano_nome, TAMANHO_DO_ANO, "modelYear") if ano_nome else "",
        mes=referencia.mes,
    )


def referencias_da_resposta(dados: Any) -> list[Referencia]:
    if not isinstance(dados, list) or not dados or len(dados) > 1000:
        raise ErroDoProvedor("formato: references")
    referencias = []
    for item in dados[:24]:  # só os dois anos mais novos interessam
        if not isinstance(item, dict):
            raise ErroDoProvedor("formato: references")
        codigo = conferir(REFERENCIA, str(item.get("code", "")), "references.code")
        referencias.append(Referencia(codigo, mes_da_referencia(item.get("month"))))
    return sorted(referencias, key=lambda r: r.mes, reverse=True)


def inteiro_do_cabecalho(valor: str | None, maximo: int) -> int | None:
    """B-03: cabeçalho de cota lido com limite; inválido ou fora de `0..maximo` é `None`."""
    try:
        numero = int(str(valor).strip())
    except (TypeError, ValueError):
        return None
    return numero if 0 <= numero <= maximo else None


# --- Cache no `public` (M-04, ADR 0038, item 9.3) ---


class cache_publico:
    """A trava da rotina e a marca de cota esgotada da placa, sempre no `public`.

    O cache usa `django_tenants.cache.make_key`, que põe o schema na chave: sem isso, cada
    empresa leria a sua própria marca de cota, e a cota de todas ficaria sem controle."""

    TRAVA_DA_ROTINA = "fipe:rotina:trava"
    COTA_DA_PLACA = "fipe:placa:cota"

    @staticmethod
    def get(chave: str) -> Any:
        with schema_context(get_public_schema_name()):
            return cache.get(chave)

    @staticmethod
    def set(chave: str, valor: Any, segundos: int) -> None:
        with schema_context(get_public_schema_name()):
            cache.set(chave, valor, segundos)

    @staticmethod
    def add(chave: str, valor: Any, segundos: int) -> bool:
        with schema_context(get_public_schema_name()):
            return bool(cache.add(chave, valor, segundos))

    @staticmethod
    def delete(chave: str) -> None:
        with schema_context(get_public_schema_name()):
            cache.delete(chave)

    @classmethod
    @contextmanager
    def trava(cls, segundos: int) -> Iterator[bool]:
        """`True` com a trava; `False` se outra rodada já corre. Solta no `finally` (B-02)."""
        pegou = cls.add(cls.TRAVA_DA_ROTINA, 1, segundos)
        try:
            yield pegou
        finally:
            if pegou:
                cls.delete(cls.TRAVA_DA_ROTINA)

    @classmethod
    def cota_da_placa_acabou(cls) -> bool:
        return bool(cls.get(cls.COTA_DA_PLACA))

    @classmethod
    def marcar_cota_da_placa_acabou(cls, segundos: int) -> None:
        """Só o fato de ter acabado, sem a placa (B-05)."""
        cls.set(cls.COTA_DA_PLACA, 1, segundos)
