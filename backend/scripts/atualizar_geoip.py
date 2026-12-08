"""Baixa e instala a base local de IP para cidade (ADR 0048, USR-14): DB-IP "IP to City Lite".

    python scripts/atualizar_geoip.py [pasta]        (padrão: a pasta de GIRO_GEOIP_ARQUIVO, /geoip)

Licença CC BY 4.0, sem conta nem chave. É o único contato com a rede: baixa um arquivo público
de URL fixa, e nenhum IP de usuário sai do servidor. Só biblioteca padrão e `maxminddb`.

Tenta o arquivo do mês e, se ainda não saiu, o do mês anterior. Confere o arquivo (tamanho,
tipo da base e uma consulta de teste) antes de trocar o antigo por renomeação atômica: se algo
falhar, a base que já estava instalada continua valendo. Fica um arquivo só, `dbip-city-lite.mmdb`.
"""

import gzip
import os
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import IO, Any

import maxminddb

URL = "https://download.db-ip.com/free/dbip-city-lite-{ano:04d}-{mes:02d}.mmdb.gz"
NOME = "dbip-city-lite.mmdb"
TAMANHO_MINIMO = 20 * 1024 * 1024  # a base de 2026 tem mais de 100 MB
TETO_BAIXADO = 200 * 1024 * 1024  # hoje 59 MB
TETO_DESCOMPACTADO = 400 * 1024 * 1024  # hoje 125 MB
PAIS_DE_TESTE = ("8.8.8.8", "US")


def meses(hoje: date) -> list[tuple[int, int]]:
    anterior = (hoje.year, hoje.month - 1) if hoje.month > 1 else (hoje.year - 1, 12)
    return [(hoje.year, hoje.month), anterior]


def copiar_com_teto(origem: Any, saida: IO[bytes], teto: int) -> None:
    """Copia e para acima do teto: origem comprometida ou bomba de gzip não enche o disco."""
    total = 0
    while bloco := origem.read(1024 * 1024):
        total += len(bloco)
        if total > teto:
            raise SystemExit(f"Arquivo acima de {teto} bytes; nada foi trocado.")
        saida.write(bloco)


def baixar(url: str, destino: Path) -> bool:
    requisicao = urllib.request.Request(url, headers={"User-Agent": "giro-atualizar-geoip"})  # noqa: S310
    try:
        with (
            urllib.request.urlopen(requisicao, timeout=120) as resposta,  # noqa: S310
            destino.open("wb") as saida,
        ):
            copiar_com_teto(resposta, saida, TETO_BAIXADO)
    except urllib.error.HTTPError as erro:
        if erro.code == 404:
            return False
        raise
    return True


def conferir(arquivo: Path) -> None:
    if arquivo.stat().st_size < TAMANHO_MINIMO:
        raise SystemExit(
            f"Arquivo pequeno demais ({arquivo.stat().st_size} bytes); nada foi trocado."
        )
    with maxminddb.open_database(str(arquivo)) as base:
        tipo = base.metadata().database_type
        if "City" not in tipo:
            raise SystemExit(f"Tipo de base inesperado: {tipo}; nada foi trocado.")
        achado: Any = base.get(PAIS_DE_TESTE[0])
        pais = achado.get("country", {}).get("iso_code") if isinstance(achado, dict) else None
        if pais != PAIS_DE_TESTE[1]:
            raise SystemExit("A consulta de teste não bateu; nada foi trocado.")


def main(pasta: Path) -> int:
    pasta.mkdir(parents=True, exist_ok=True)
    compactado = pasta / ".baixando.gz"
    novo = pasta / ".novo.mmdb"
    try:
        for ano, mes in meses(date.today()):
            url = URL.format(ano=ano, mes=mes)
            if baixar(url, compactado):
                print(f"Baixado {url}")
                break
        else:
            print("A DB-IP não publicou o arquivo deste mês nem do anterior.", file=sys.stderr)
            return 1
        with gzip.open(compactado, "rb") as origem, novo.open("wb") as saida:
            copiar_com_teto(origem, saida, TETO_DESCOMPACTADO)
        conferir(novo)
        novo.chmod(0o644)
        os.replace(novo, pasta / NOME)
        print(f"Base instalada em {pasta / NOME}")
    finally:
        compactado.unlink(missing_ok=True)
        novo.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        destino = Path(sys.argv[1])
    elif os.environ.get("GIRO_GEOIP_ARQUIVO"):
        destino = Path(os.environ["GIRO_GEOIP_ARQUIVO"]).parent
    else:
        destino = Path("/geoip")
    sys.exit(main(destino))
