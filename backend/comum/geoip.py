"""Cidade de um IP por base local (ADR 0048, USR-14).

Lê o `.mmdb` da DB-IP "IP to City Lite" (ou da GeoLite2 City, mesmo formato) do disco. Nenhum
IP sai do servidor e nenhum cliente HTTP é usado aqui. Sem a base (variável vazia, arquivo
ausente ou ilegível), a resposta é vazia: a falta da base nunca derruba o login.

Devolve só o texto pronto: "Fortaleza, CE" no Brasil, "Lisboa, Portugal" fora dele, e vazio
quando a base não acha, quando o IP é privado ou de rede local, ou quando só sabe o país.
Latitude, longitude, precisão e o resto do registro não saem desta função.
"""

import ipaddress
import logging
import os
import unicodedata
from threading import Lock
from typing import Any

import maxminddb
from django.conf import settings

logger = logging.getLogger(__name__)

TAMANHO_MAXIMO = 80

# ADR 0048, item 6 (decisão do dono de 08 dez 2026): a licença CC BY 4.0 da base pede atribuição.
# Ligada à base em uso; a tela só mostra o que vem aqui, ao lado das sessões com cidade.
ATRIBUICAO = {"texto": "IP Geolocation by DB-IP", "url": "https://db-ip.com"}


def atribuicao_se_houver_cidade(cidades: list[str]) -> dict[str, str] | None:
    """`atribuicao_cidade` das listas de sessões: só quando algum item tem cidade."""
    return dict(ATRIBUICAO) if any(cidades) else None


# A DB-IP traz o estado só pelo nome em inglês, sem `iso_code`; a GeoLite2 traz os dois.
_UF_POR_NOME = {
    "acre": "AC",
    "alagoas": "AL",
    "amapa": "AP",
    "amazonas": "AM",
    "bahia": "BA",
    "ceara": "CE",
    "distrito federal": "DF",
    "federal district": "DF",
    "espirito santo": "ES",
    "goias": "GO",
    "maranhao": "MA",
    "mato grosso": "MT",
    "mato grosso do sul": "MS",
    "minas gerais": "MG",
    "para": "PA",
    "paraiba": "PB",
    "parana": "PR",
    "pernambuco": "PE",
    "piaui": "PI",
    "rio de janeiro": "RJ",
    "rio grande do norte": "RN",
    "rio grande do sul": "RS",
    "rondonia": "RO",
    "roraima": "RR",
    "santa catarina": "SC",
    "sao paulo": "SP",
    "sergipe": "SE",
    "tocantins": "TO",
}
_UFS = frozenset(_UF_POR_NOME.values())

_trava = Lock()
_aberta: tuple[tuple[str, int], maxminddb.Reader] | None = None


def _sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c)).casefold().strip()


def _leitor() -> maxminddb.Reader | None:
    """Abre o arquivo uma vez; se a atualização mensal trocar o arquivo, abre o novo."""
    global _aberta
    caminho = str(getattr(settings, "GIRO_GEOIP_ARQUIVO", "") or "")
    if not caminho:
        return None
    try:
        chave = (caminho, os.stat(caminho).st_mtime_ns)
    except OSError:
        return None
    with _trava:
        if _aberta is not None and _aberta[0] == chave:
            return _aberta[1]
        try:
            novo = maxminddb.open_database(caminho)
        except (OSError, ValueError, maxminddb.InvalidDatabaseError):
            logger.warning("Base de localização por IP ilegível; a cidade fica vazia.")
            return None
        antigo, _aberta = _aberta, (chave, novo)
        if antigo is not None:
            antigo[1].close()
        return novo


def _nome(bloco: Any, *idiomas: str) -> str:
    nomes = bloco.get("names") if isinstance(bloco, dict) else None
    if not isinstance(nomes, dict):
        return ""
    for idioma in idiomas:
        valor = nomes.get(idioma)
        if isinstance(valor, str) and valor.strip():
            return valor.strip()
    return ""


def _uf(registro: dict[str, Any]) -> str:
    divisoes = registro.get("subdivisions")
    if not isinstance(divisoes, list) or not divisoes or not isinstance(divisoes[0], dict):
        return ""
    sigla = str(divisoes[0].get("iso_code") or "").upper()
    if sigla in _UFS:
        return sigla
    return _UF_POR_NOME.get(_sem_acento(_nome(divisoes[0], "en", "pt-BR")), "")


def _texto(registro: dict[str, Any]) -> str:
    cidade = _nome(registro.get("city"), "pt-BR", "en")
    if not cidade:
        return ""
    bloco_pais = registro.get("country")
    pais: dict[str, Any] = bloco_pais if isinstance(bloco_pais, dict) else {}
    if str(pais.get("iso_code") or "").upper() == "BR":
        uf = _uf(registro)
        return f"{cidade}, {uf}" if uf else cidade
    nome_pais = _nome(pais, "pt-BR", "en")
    return f"{cidade}, {nome_pais}" if nome_pais else cidade


def _publico(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip).is_global
    except ValueError:
        return False


def cidade_do_ip(ip: str | None) -> str:
    """ "Fortaleza, CE", "Lisboa, Portugal" ou "" (ADR 0048, item 3). Nunca levanta erro."""
    if not ip or not _publico(ip):
        return ""
    try:
        leitor = _leitor()
        if leitor is None:
            return ""
        registro = leitor.get(ip)
        if not isinstance(registro, dict):
            return ""
        return _texto(registro)[:TAMANHO_MAXIMO]
    except Exception:
        # Troca mensal do arquivo com outra thread lendo, registro fora do formato: a cidade é
        # enfeite, nunca pode virar 500 no login. O aviso não leva o IP.
        logger.warning("Falha ao achar a cidade do IP; a cidade fica vazia.", exc_info=False)
        return ""
