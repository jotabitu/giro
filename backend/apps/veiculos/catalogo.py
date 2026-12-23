"""Catálogo de marcas e modelos, "Da lista FIPE" da tela Veiculo-Novo (VEI-08, ADR 0026, item 7).

Marcas e modelos da Tabela FIPE, obtidos pela API aberta da Parallelum (provisório, ADR 0031),
mais a lista própria da equipe (`dados/catalogo_modelos_proprios.csv`, nomes genéricos como
"CG 160 Fan", que o seed usa). A carga é feita fora do servidor
(`scripts/baixar_catalogo_parallelum.py`) e entra pelo comando `atualizar_catalogo_modelos`, por
PR, a cada trimestre.

A lista é local: o arquivo versionado `dados/catalogo_modelos.csv` (`marca`, `modelo`, `tipo`),
lido uma vez por processo e guardado em memória, com a chave já normalizada. É igual para todas
as empresas. Nada aqui consulta a internet.
"""

import csv
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import cache
from pathlib import Path

DADOS = Path(__file__).resolve().parent / "dados"
ARQUIVO = DADOS / "catalogo_modelos.csv"
ARQUIVO_PROPRIO = DADOS / "catalogo_modelos_proprios.csv"
CABECALHO = ("marca", "modelo", "tipo")
# ADR 0038, item 4 (T-422): os ids da Parallelum (`code` das listas), vazios na lista própria.
CABECALHO_COM_IDS = (*CABECALHO, "marca_id", "modelo_id")
TIPOS = ("moto", "carro")
LIMITE_DA_LISTA = 50


def id_da_parallelum(texto: str | None) -> int | None:
    texto = (texto or "").strip()
    return int(texto) if texto.isdigit() and int(texto) > 0 else None


@dataclass(frozen=True)
class Modelo:
    marca: str
    modelo: str
    tipo: str
    # Os ids da Parallelum (T-422): fora da igualdade, que continua por marca, modelo e tipo.
    marca_id: int | None = field(default=None, compare=False)
    modelo_id: int | None = field(default=None, compare=False)
    # Calculadas uma vez, na criação (na leitura do CSV), e não a cada pedido.
    chave: str = field(init=False, compare=False, repr=False)
    marca_normalizada: str = field(init=False, compare=False, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "chave", normalizar(f"{self.marca} {self.modelo}"))
        object.__setattr__(self, "marca_normalizada", normalizar(self.marca))


def normalizar(texto: str) -> str:
    """Sem acento, maiúsculas, sem pontuação e com um espaço só entre as palavras."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", sem_acento.upper()).split())


def _ordem(modelo: Modelo) -> tuple[str, str]:
    return modelo.marca_normalizada, normalizar(modelo.modelo)


def organizar(modelos: Iterable[Modelo]) -> list[Modelo]:
    """Sem duplicata (pela chave normalizada e o tipo, fica a primeira) e em ordem de marca e
    modelo. É o formato que o CSV guarda."""
    vistos: dict[tuple[str, str], Modelo] = {}
    for modelo in modelos:
        vistos.setdefault((modelo.chave, modelo.tipo), modelo)
    return sorted(vistos.values(), key=lambda m: (*_ordem(m), m.tipo))


def ler_csv(caminho: Path) -> list[Modelo]:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return [
            Modelo(
                linha["marca"].strip(),
                linha["modelo"].strip(),
                linha["tipo"].strip(),
                id_da_parallelum(linha.get("marca_id")),
                id_da_parallelum(linha.get("modelo_id")),
            )
            for linha in csv.DictReader(arquivo)
        ]


def gravar_csv(modelos: Iterable[Modelo], caminho: Path | None = None) -> int:
    organizados = organizar(modelos)
    with (caminho or ARQUIVO).open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(CABECALHO_COM_IDS)
        escritor.writerows(
            (m.marca, m.modelo, m.tipo, m.marca_id or "", m.modelo_id or "") for m in organizados
        )
    return len(organizados)


@cache
def modelos() -> tuple[Modelo, ...]:
    """O catálogo inteiro, lido do arquivo na primeira chamada do processo."""
    return tuple(ler_csv(ARQUIVO))


def pelos_ids(tipo: str, marca_id: int, modelo_id: int) -> Modelo | None:
    """A linha do catálogo com os ids da Parallelum e do tipo dado (T-422, bloco `fipe`)."""
    return next(
        (
            m
            for m in modelos()
            if m.modelo_id == modelo_id and m.marca_id == marca_id and m.tipo == tipo
        ),
        None,
    )


def versoes_fipe(marca: str, modelo: str, tipo: str) -> list[Modelo]:
    """Casamento local (ADR 0038, item 5): as linhas com ids, da marca (também pelo apelido do
    Detran) e do tipo, cujo nome normalizado começa pelo modelo normalizado do veículo ("CG 160
    Fan" casa "CG 160 FAN Flex" e "CG 160 FAN ESDi FLEXONE")."""
    marcas = _marcas_pelo_apelido(normalizar(marca))
    inicio = normalizar(modelo)
    if not inicio:
        return []
    return [
        m
        for m in modelos()
        if m.tipo == tipo
        and m.marca_id is not None
        and m.modelo_id is not None
        and m.marca_normalizada in marcas
        and _comeca_com(normalizar(m.modelo), inicio)
    ]


def _marcas_pelo_apelido(marca_normalizada: str) -> set[str]:
    """A marca e as marcas do catálogo em que ela vale pelo apelido do Detran (T-415):
    "CHEVROLET" → {"CHEVROLET", "GM CHEVROLET"}."""
    return {marca_normalizada, *APELIDOS_DO_DETRAN.get(marca_normalizada, ())}


def _termo_bate(termo: str, chave: str) -> bool:
    return any(alternativa in chave for alternativa in _marcas_pelo_apelido(termo))


def listar(
    *, tipo: str | None = None, marca: str | None = None, busca: str | None = None
) -> list[Modelo]:
    """Para `GET /api/veiculos/modelos/`: até 50, em ordem de marca e modelo. A marca e cada
    palavra da busca valem também pelos apelidos do Detran (T-415): "Chevrolet" acha os modelos
    de "GM - Chevrolet", e "VW", os de "VW - VolksWagen"."""
    marcas = _marcas_pelo_apelido(normalizar(marca or "")) if marca and normalizar(marca) else None
    termos = normalizar(busca or "").split()
    achados = [
        m
        for m in modelos()
        if (not tipo or m.tipo == tipo)
        and (marcas is None or m.marca_normalizada in marcas)
        and all(_termo_bate(termo, m.chave) for termo in termos)
    ]
    return achados[:LIMITE_DA_LISTA]


def _comeca_com(texto: str, inicio: str) -> bool:
    return texto == inicio or texto.startswith(f"{inicio} ")


# A marca como o Detran escreve no CRLV-e (antes da "/", normalizada) → as marcas do catálogo
# (normalizadas) em que ela também vale (T-406). A FIPE escreve "GM - Chevrolet" e
# "VW - VolksWagen", e a lista própria "Chevrolet" e "Volkswagen": as duas valem.
APELIDOS_DO_DETRAN: dict[str, tuple[str, ...]] = {
    "RE": ("ROYAL ENFIELD",),
    "CHEVROLET": ("GM CHEVROLET",),
    "GM": ("GM CHEVROLET", "CHEVROLET"),
    "VW": ("VW VOLKSWAGEN", "VOLKSWAGEN"),
    "VOLKSWAGEN": ("VW VOLKSWAGEN",),
    "M BENZ": ("MERCEDES BENZ",),
    "MBENZ": ("MERCEDES BENZ",),
    "MMC": ("MITSUBISHI",),
    "KIA": ("KIA MOTORS",),
    "H DAVIDSON": ("HARLEY DAVIDSON",),
    "CHERY": ("CAOA CHERY", "CAOA CHERY CHERY"),
}
IMPORTADO = "I"  # "I/TOYOTA COROLLA": o "I/" do Detran marca o importado


def _lidos(texto: str) -> list[str]:
    """O texto normalizado e, com marca conhecida do Detran, a mesma leitura com cada marca do
    catálogo em que ela vale ("RE/CLASSIC 350" → "ROYAL ENFIELD CLASSIC 350")."""
    partes = [parte for parte in texto.split("/") if parte.strip()]
    if len(partes) > 1 and normalizar(partes[0]) == IMPORTADO:
        partes = partes[1:]
    lidos = [normalizar(" ".join(partes))]
    if len(partes) > 1:
        modelo = normalizar(" ".join(partes[1:]))
        lidos += [
            f"{marca} {modelo}" for marca in APELIDOS_DO_DETRAN.get(normalizar(partes[0]), ())
        ]
    return [lido for lido in dict.fromkeys(lidos) if lido]


def _pelas_versoes(lido: str) -> list[Modelo]:
    """O último passo (T-415): o começo mais longo do texto que ainda é o começo de algum modelo,
    com mais que a marca. Das palavras que sobram, as que existem nessas versões filtram; as que
    não existem em nenhuma (o "NB" de "CHEVROLET/CRUZE LT NB") são ignoradas."""
    palavras = lido.split()
    for tamanho in range(len(palavras) - 1, 0, -1):
        inicio = " ".join(palavras[:tamanho])
        versoes = [
            m
            for m in modelos()
            if _comeca_com(m.chave, inicio) and tamanho > len(m.marca_normalizada.split())
        ]
        if not versoes:
            continue
        conhecidas = {palavra for m in versoes for palavra in m.chave.split()}
        resto = [palavra for palavra in palavras[tamanho:] if palavra in conhecidas]
        filtradas = [m for m in versoes if set(resto) <= set(m.chave.split())]
        return filtradas or versoes
    return []


def candidatos(texto: str) -> list[Modelo]:
    """Os modelos do catálogo que batem com o texto lido do CRLV-e, em ordem de marca e modelo.

    Vale o `marca + modelo` igual ao texto normalizado; sem igual, o texto como começo de modelos,
    ou modelos como começo do texto; sem nenhum, o começo do texto sem as palavras que não existem
    nas versões (`_pelas_versoes`, T-415). A marca do Detran vale também pelos apelidos
    (`APELIDOS_DO_DETRAN`), e o "I/" do importado sai. Só a marca não basta.
    """
    lidos = _lidos(texto)
    if not lidos:
        return []
    passos = (
        lambda m, lido: m.chave == lido,
        lambda m, lido: _comeca_com(m.chave, lido),
        lambda m, lido: _comeca_com(lido, m.chave),
    )
    achados: list[Modelo] = []
    for passo in passos:
        achados = list(dict.fromkeys(m for lido in lidos for m in modelos() if passo(m, lido)))
        if achados:
            break
    achados = [m for m in achados if m.marca_normalizada not in lidos]
    if not achados:
        achados = list(dict.fromkeys(m for lido in lidos for m in _pelas_versoes(lido)))
    return sorted(achados, key=lambda m: (*_ordem(m), m.tipo))


def _partes(texto: str) -> list[str]:
    """O texto lido separado na "/", sem o "I/" do importado."""
    partes = [" ".join(parte.split()) for parte in texto.split("/") if parte.strip()]
    if len(partes) > 1 and normalizar(partes[0]) == IMPORTADO:
        partes = partes[1:]
    return partes


def por_semelhanca(texto: str, achados: Iterable[Modelo]) -> list[Modelo]:
    """Os candidatos do mais parecido com o modelo lido ao menos parecido (T-521): a semelhança
    do `difflib` entre o modelo do texto ("CRUZE LT NB") e o do catálogo, normalizados. No
    empate, fica a ordem de marca e modelo. O primeiro é o que a leitura preenche."""
    partes = _partes(texto)
    lido = normalizar(" ".join(partes[1:] if len(partes) > 1 else partes))
    return sorted(
        achados,
        key=lambda m: -SequenceMatcher(None, lido, normalizar(m.modelo), autojunk=False).ratio(),
    )


def separar(texto: str) -> tuple[str | None, str | None]:
    """A marca e o modelo como estão no texto lido, sem o catálogo (T-521): "SUZUKI/YES 125" →
    ("Suzuki", "YES 125"). O que vem antes da "/" é a marca, com o nome do catálogo quando ela
    está nele (`marca_do_catalogo`); o resto, o modelo. Sem outra "/"
    depois do "I/" do importado ("I/TOYOTA COROLLA"), a marca é a primeira palavra. Cortados no
    tamanho dos campos do veículo (40 e 60)."""
    partes = _partes(texto)
    if len(partes) == 1:
        partes = partes[0].split(" ", 1)
    if not partes:
        return None, None
    modelo = " ".join(partes[1:])
    return (marca_do_catalogo(partes[0]) or partes[0])[:40], (modelo[:60] or None)


@cache
def _marcas() -> dict[str, str]:
    """A marca normalizada → o nome como o catálogo escreve (a primeira grafia que aparece)."""
    marcas: dict[str, str] = {}
    for modelo in modelos():
        marcas.setdefault(modelo.marca_normalizada, modelo.marca)
    return marcas


def marca_do_catalogo(marca: str) -> str | None:
    """O nome da marca no catálogo, pelo nome ("SUZUKI" → "Suzuki") ou, sem ele, pelo apelido do
    Detran ("GM" → "GM - Chevrolet"), na ordem de `APELIDOS_DO_DETRAN`. Fora do catálogo: `None`."""
    normalizada = normalizar(marca)
    marcas = _marcas()
    for opcao in (normalizada, *APELIDOS_DO_DETRAN.get(normalizada, ())):
        if opcao in marcas:
            return marcas[opcao]
    return None


def achar_modelo(texto: str) -> Modelo | None:
    """O modelo do catálogo para o texto lido do CRLV-e ("HONDA/POP 110I ES"), só se for o único
    candidato. Mais de um, ou nenhum: `None` (ADR 0026, item 7; T-415). A leitura do CRLV-e
    preenche assim mesmo, com `por_semelhanca` ou `separar` (T-521)."""
    achados = candidatos(texto)
    return achados[0] if len(achados) == 1 else None
