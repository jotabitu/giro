"""Consulta por placa na FIPE (ADR 0038, item 8; T-422), desligada por padrão.

Não grava nada. A placa não vai para log nem Sentry (M-03); o cache guarda só o fato de a cota
global ter acabado, sempre no `public` (M-04), e o limite de 3 por dia é por empresa, de
propósito (o cache da empresa, com o schema na chave). Em todos os casos sem resultado, a mesma
resposta, sem o motivo (texto do produto, `VEN-01`).
"""

import logging
from typing import Any

from django.conf import settings
from django.core.cache import cache

from comum import relogio
from comum.erros import ErroDeValidacao
from integracoes import fipe
from integracoes.fipe import PLACA, ErroDoProvedor, cache_publico, normalizar_placa

logger = logging.getLogger(__name__)

LIMITE_POR_DIA = 3
UM_DIA = 86_400
INDISPONIVEL = {
    "disponivel": False,
    "mensagem": (
        "A busca pela placa não está disponível agora. Preencha pelo CRLV-e ou escolha a versão "
        "na lista FIPE."
    ),
}
COMBUSTIVEIS = {
    "gasolina": "gasolina",
    "alcool": "etanol",
    "etanol": "etanol",
    "flex": "flex",
    "diesel": "diesel",
    "eletrico": "eletrico",
    "hibrido": "hibrido",
}


def _ativa() -> bool:
    return bool(getattr(settings, "GIRO_FIPE_PLACA_ATIVA", False))


def _chave_do_dia() -> str:
    return f"fipe:placa:empresa:{relogio.hoje().isoformat()}"  # o schema entra pelo `make_key`


def _usadas_hoje() -> int:
    return int(cache.get(_chave_do_dia()) or 0)


def situacao() -> dict[str, Any]:
    if not _ativa():
        return {"ativa": False}
    return {"ativa": True, "restantes_hoje": max(LIMITE_POR_DIA - _usadas_hoje(), 0)}


def consultar(placa: str) -> dict[str, Any]:
    normalizada = normalizar_placa(placa)
    if not PLACA.fullmatch(normalizada):
        raise ErroDeValidacao({"placa": ["Placa inválida. Use o padrão ABC1234 ou ABC1D23."]})
    if not _ativa() or cache_publico.cota_da_placa_acabou():
        return INDISPONIVEL
    if _usadas_hoje() >= LIMITE_POR_DIA:
        return INDISPONIVEL
    cache.set(_chave_do_dia(), _usadas_hoje() + 1, UM_DIA)
    provedor = fipe.provedor()
    try:
        resultado = provedor.placa(normalizada)
    except ErroDoProvedor as erro:
        logger.info("FIPE: consulta por placa sem resultado (%s)", erro)  # sem a placa (M-03)
        if provedor.restantes_da_placa == 0 or isinstance(erro, fipe.LimiteDaApi):
            cache_publico.marcar_cota_da_placa_acabou(UM_DIA)
        return INDISPONIVEL
    if provedor.restantes_da_placa == 0:
        cache_publico.marcar_cota_da_placa_acabou(UM_DIA)
    combustivel = fipe.sem_acento(resultado.combustivel or "")
    return {
        "disponivel": True,
        "marca": resultado.marca,
        "modelo": resultado.modelo,
        "ano_modelo": resultado.ano_modelo,
        "combustivel": COMBUSTIVEIS.get(combustivel),
        "versoes": [
            {
                "codigo_fipe": v.codigo_fipe,
                "versao": v.versao,
                "ano": v.ano,
                "valor_centavos": v.valor_centavos,
                "mes": v.mes.strftime("%Y-%m") if v.mes else None,
            }
            for v in resultado.versoes
        ],
    }
