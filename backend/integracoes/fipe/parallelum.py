"""API aberta da Parallelum (fipe.parallelum.com.br/api/v2), só com a biblioteca padrão (ADR 0038).

Sem token por padrão (500 pedidos por dia). Com `GIRO_FIPE_TOKEN` (plano Pro, do cofre de
segredos), ele vai no cabeçalho `X-Subscription-Token`, nunca na URL nem no log.

Revisão de segurança da T-422:
- B-01: nenhum redirecionamento é seguido (vira erro), e a base tem de ser `https://`;
- B-02: 10 s por operação de socket e 20 s por pedido, conferidos no laço de leitura;
- M-02: até 256 KB, só `application/json`, `parse_float=Decimal`;
- M-03: o erro guarda só o tipo e o status, nunca a URL (que pode ter a placa) nem o corpo.
"""

import json
import logging
import time
import urllib.error
import urllib.request
from decimal import Decimal
from typing import Any
from urllib.parse import quote, urlsplit

from django.conf import settings

from . import (
    ANO_CODIGO,
    CODIGO_FIPE,
    MAXIMO_DE_VERSOES,
    PLACA,
    TAMANHO_DO_ANO,
    TAMANHO_DO_MODELO,
    Ano,
    ErroDoProvedor,
    LimiteDaApi,
    NaoEncontrado,
    Preco,
    Referencia,
    ResultadoDaPlaca,
    VersaoDaPlaca,
    anos_da_resposta,
    conferir,
    conferir_id,
    inteiro_do_cabecalho,
    mes_da_referencia,
    preco_da_resposta,
    preco_em_centavos,
    referencias_da_resposta,
    texto,
    tipo_da_api,
)

logger = logging.getLogger(__name__)

URL_BASE = "https://fipe.parallelum.com.br/api/v2"
TEMPO_LIMITE_SOCKET = 10
PRAZO_DO_PEDIDO = 20
LIMITE_DE_BYTES = 256 * 1024
UM_DIA = 86_400
USER_AGENT = "Giro/1.0"  # genérico, sem dado de empresa nem de pessoa


class _SemRedirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # o 3xx sobe como HTTPError e vira erro do provedor (B-01)


_ABRIDOR = urllib.request.build_opener(_SemRedirecionamento)


def _base() -> str:
    base = str(getattr(settings, "GIRO_FIPE_URL_BASE", "") or URL_BASE).rstrip("/")
    partes = urlsplit(base)
    if partes.scheme != "https" or not partes.netloc:
        raise ErroDoProvedor("configuração: GIRO_FIPE_URL_BASE")
    return base


def _caminho(*partes: str) -> str:
    return "/".join(quote(parte, safe="") for parte in partes)


class Parallelum:
    def __init__(self) -> None:
        self.restantes: int | None = None
        self.restantes_da_placa: int | None = None

    def _pedir(self, caminho: str, consulta: str = "") -> Any:
        url = f"{_base()}/{caminho}" + (f"?{consulta}" if consulta else "")
        cabecalhos = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        token = getattr(settings, "GIRO_FIPE_TOKEN", "")
        if token:
            cabecalhos["X-Subscription-Token"] = token
        pedido = urllib.request.Request(url, headers=cabecalhos)  # noqa: S310 (https conferido)
        inicio = time.monotonic()
        try:
            with _ABRIDOR.open(pedido, timeout=TEMPO_LIMITE_SOCKET) as resposta:
                self._ler_cotas(resposta.headers)
                tipo = resposta.headers.get_content_type()
                if tipo != "application/json":
                    raise ErroDoProvedor("formato: content-type")
                corpo = self._ler(resposta, inicio)
        except urllib.error.HTTPError as erro:
            self._ler_cotas(erro.headers)
            if erro.code == 429:
                espera = inteiro_do_cabecalho(erro.headers.get("x-ratelimit-reset"), UM_DIA)
                raise LimiteDaApi(UM_DIA if espera is None else espera) from None
            if erro.code == 404:
                raise NaoEncontrado("HTTPError 404") from None
            raise ErroDoProvedor(f"HTTPError {erro.code}") from None
        except ErroDoProvedor:
            raise
        except (urllib.error.URLError, OSError, ValueError) as erro:
            raise ErroDoProvedor(type(erro).__name__) from None
        try:
            return json.loads(corpo, parse_float=Decimal)
        except ValueError:
            raise ErroDoProvedor("formato: json") from None

    def _ler(self, resposta: Any, inicio: float) -> bytes:
        partes: list[bytes] = []
        total = 0
        while True:
            if time.monotonic() - inicio > PRAZO_DO_PEDIDO:
                raise ErroDoProvedor("TimeoutError")
            pedaco = resposta.read(16 * 1024)
            if not pedaco:
                return b"".join(partes)
            total += len(pedaco)
            if total > LIMITE_DE_BYTES:
                raise ErroDoProvedor("formato: tamanho")
            partes.append(pedaco)

    def _ler_cotas(self, cabecalhos: Any) -> None:
        if cabecalhos is None:
            return
        self.restantes = inteiro_do_cabecalho(cabecalhos.get("x-ratelimit-remaining"), 1_000_000)
        placa = cabecalhos.get("x-plate-quota-remaining")
        if placa is not None:
            self.restantes_da_placa = inteiro_do_cabecalho(placa, 1_000_000)
        logger.info("FIPE: restantes=%s", self.restantes)  # só números (B-03)

    def referencias(self) -> list[Referencia]:
        return referencias_da_resposta(self._pedir("references"))

    def anos_do_modelo(self, tipo: str, marca_id: int, modelo_id: int) -> list[Ano]:
        caminho = _caminho(
            tipo_da_api(tipo),
            "brands",
            str(conferir_id(marca_id, "marca_id")),
            "models",
            str(conferir_id(modelo_id, "modelo_id")),
            "years",
        )
        return anos_da_resposta(self._pedir(caminho))

    def anos_do_codigo(self, tipo: str, codigo_fipe: str) -> list[Ano]:
        codigo = conferir(CODIGO_FIPE, codigo_fipe, "codigo_fipe")
        return anos_da_resposta(self._pedir(_caminho(tipo_da_api(tipo), codigo, "years")))

    def preco(self, tipo: str, codigo_fipe: str, ano_codigo: str, referencia: Referencia) -> Preco:
        codigo = conferir(CODIGO_FIPE, codigo_fipe, "codigo_fipe")
        ano = conferir(ANO_CODIGO, ano_codigo, "ano_codigo")
        caminho = _caminho(tipo_da_api(tipo), codigo, "years", ano)
        dados = self._pedir(caminho, f"reference={quote(referencia.codigo, safe='')}")
        return preco_da_resposta(dados, codigo, referencia)

    def preco_do_modelo(
        self, tipo: str, marca_id: int, modelo_id: int, ano_codigo: str, referencia: Referencia
    ) -> Preco:
        caminho = _caminho(
            tipo_da_api(tipo),
            "brands",
            str(conferir_id(marca_id, "marca_id")),
            "models",
            str(conferir_id(modelo_id, "modelo_id")),
            "years",
            conferir(ANO_CODIGO, ano_codigo, "ano_codigo"),
        )
        dados = self._pedir(caminho, f"reference={quote(referencia.codigo, safe='')}")
        return preco_da_resposta(dados, None, referencia)

    def placa(self, placa: str) -> ResultadoDaPlaca:
        """A rota está em Alpha: qualquer resposta fora do que se espera é erro, e a tela segue
        pelo CRLV-e. Só os campos pedidos saem daqui (B-05); chassi, município, cor e o resto
        são descartados."""
        dados = self._pedir(_caminho("plates", conferir(PLACA, placa, "placa")))
        if not isinstance(dados, dict):
            raise ErroDoProvedor("formato: plate")
        versoes = []
        for item in (dados.get("fipes") or dados.get("fipe") or [])[:MAXIMO_DE_VERSOES]:
            if not isinstance(item, dict):
                raise ErroDoProvedor("formato: plate")
            preco = item.get("price")
            mes = item.get("referenceMonth")
            ano = f"{item.get('modelYear', '')} {item.get('fuel', '')}".strip()
            versoes.append(
                VersaoDaPlaca(
                    codigo_fipe=conferir(CODIGO_FIPE, item.get("codeFipe"), "codeFipe"),
                    versao=texto(item.get("model"), TAMANHO_DO_MODELO, "model"),
                    ano=texto(ano, TAMANHO_DO_ANO, "modelYear") if ano else "",
                    valor_centavos=preco_em_centavos(preco) if preco else None,
                    mes=mes_da_referencia(mes) if mes else None,
                )
            )
        ano_modelo = dados.get("modelYear")
        return ResultadoDaPlaca(
            marca=texto(dados.get("brand"), TAMANHO_DO_MODELO, "brand"),
            modelo=texto(dados.get("model"), TAMANHO_DO_MODELO, "model"),
            ano_modelo=ano_modelo if isinstance(ano_modelo, int) else None,
            combustivel=texto(dados["fuel"], TAMANHO_DO_ANO, "fuel") if dados.get("fuel") else None,
            versoes=versoes,
        )
