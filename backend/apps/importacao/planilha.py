"""Leitura da planilha (docs/api/importacao.md, "Planilha" e "Dados temporários e segurança").

A planilha nunca é executada: só valores de célula, sem fórmulas, macros nem links externos. O
tipo é conferido pelo conteúdo, não pela extensão. O `.xlsx` passa por limites de zip antes de
abrir e é lido em streaming pelo `openpyxl`, com o `defusedxml` instalado.

A leitura devolve os cabeçalhos e as células de cada linha, como vieram: a ligação de cada
coluna a um campo é do `colunas.py` (IMP-10), e se refaz no "Ajustar" sem reler o arquivo.
"""

import csv
import io
import unicodedata
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from openpyxl import load_workbook

from comum.erros import ErroDeNegocio, ErroDeValidacao

MAX_BYTES = 5 * 1024 * 1024
MAX_LINHAS = 5000
MAX_CELULA = 1000
# A célula é guardada com um caractere a mais, para a conferência saber que passou de 1.000.
GUARDADO_DA_CELULA = MAX_CELULA + 1
MAX_DESCOMPACTADO = 50 * 1024 * 1024
MAX_ENTRADAS_ZIP = 200
EXTENSOES = ("xlsx", "csv")


@dataclass
class Linha:
    numero: int  # a linha na planilha; o cabeçalho é a 1
    celulas: list[str]


@dataclass
class Leitura:
    cabecalhos: list[str]
    linhas: list[Linha]


def normalizar_nome(texto: str) -> str:
    """Sem acento, minúsculo, espaços e traços viram `_`: "Ano Fabricação" → "ano_fabricacao";
    "Street 150–160" e "street 150-160" dão o mesmo nome."""
    tracos = "".join(" " if unicodedata.category(c) == "Pd" else c for c in texto)
    sem_acento = unicodedata.normalize("NFKD", tracos).encode("ascii", "ignore").decode()
    return "_".join(sem_acento.lower().split())


def _arquivo_invalido(mensagem: str) -> ErroDeValidacao:
    return ErroDeValidacao({"arquivo": [mensagem]})


def texto(valor: Any) -> str:
    """Só o valor da célula, como texto."""
    if valor is None:
        return ""
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


def extensao(nome: str) -> str:
    return nome.rsplit(".", 1)[-1].lower() if "." in nome else ""


def conferir_arquivo(nome: str, conteudo: bytes) -> str:
    """Extensão, tamanho, vazio e o conteúdo bater com a extensão. Devolve a extensão."""
    ext = extensao(nome)
    if ext not in EXTENSOES:
        raise _arquivo_invalido("Envie a planilha em .xlsx ou .csv.")
    if not conteudo:
        raise _arquivo_invalido("O arquivo está vazio.")
    if len(conteudo) > MAX_BYTES:
        raise _arquivo_invalido("O arquivo passa de 5 MB.")
    if ext == "xlsx":
        _conferir_zip(conteudo)
    return ext


def _conferir_zip(conteudo: bytes) -> None:
    """Antes de abrir: precisa ser um zip com `[Content_Types].xml`, com no máximo 200 entradas
    e 50 MB descompactado (somando o que cada entrada declara)."""
    try:
        with zipfile.ZipFile(io.BytesIO(conteudo)) as pacote:
            entradas = pacote.infolist()
    except (zipfile.BadZipFile, ValueError) as erro:
        raise _arquivo_invalido("O arquivo não é uma planilha .xlsx.") from erro
    if not any(e.filename == "[Content_Types].xml" for e in entradas):
        raise _arquivo_invalido("O arquivo não é uma planilha .xlsx.")
    if len(entradas) > MAX_ENTRADAS_ZIP or sum(e.file_size for e in entradas) > MAX_DESCOMPACTADO:
        raise _arquivo_invalido("A planilha é grande demais para importar.")


def _linhas_xlsx(conteudo: bytes) -> Iterator[list[Any]]:
    livro = load_workbook(
        io.BytesIO(conteudo), read_only=True, data_only=True, keep_links=False, keep_vba=False
    )
    try:
        folha = livro.worksheets[0]
        for valores in folha.iter_rows(values_only=True):
            yield list(valores)
    finally:
        livro.close()


def _linhas_csv(conteudo: bytes) -> Iterator[list[Any]]:
    try:
        texto = conteudo.decode("utf-8-sig")  # o BOM sai aqui
    except UnicodeDecodeError as erro:
        raise _arquivo_invalido("Salve o .csv em UTF-8 e envie de novo.") from erro
    primeira = texto.split("\n", 1)[0]
    separador = ";" if primeira.count(";") >= primeira.count(",") else ","
    # T-164: o limite de leitura é o do arquivo (5 MB), para nenhuma célula interromper a leitura.
    # Os 1.000 caracteres são da conferência da linha, como no .xlsx.
    anterior = csv.field_size_limit(MAX_BYTES)
    try:
        leitor = csv.reader(io.StringIO(texto, newline=""), delimiter=separador)
        inicio = 1
        for valores in leitor:
            if any(len(v) > MAX_CELULA and ("\n" in v or "\r" in v) for v in valores):
                # Célula longa com quebra de linha é aspas sem fechar: o resto do arquivo
                # viraria uma célula só, e as linhas seguintes sumiriam sem aviso.
                raise _arquivo_invalido(
                    f"A linha {inicio} tem aspas sem fechar. Confira o arquivo e envie de novo."
                )
            yield valores
            inicio = leitor.line_num + 1
    finally:
        csv.field_size_limit(anterior)


def ler(nome: str, conteudo: bytes) -> Leitura:
    """Lê o cabeçalho e as linhas (sem as vazias), contando no streaming até 5.001.

    400 `validacao` no arquivo ilegível, grande demais, vazio ou sem linha preenchida. A coluna
    obrigatória que falta não é erro aqui: vira problema das colunas, que o "Ajustar" resolve.
    """
    ext = conferir_arquivo(nome, conteudo)
    try:
        brutas = _linhas_xlsx(conteudo) if ext == "xlsx" else _linhas_csv(conteudo)
        return _montar(brutas)
    except ErroDeNegocio:
        raise
    except Exception as erro:  # qualquer falha do leitor: entidade XML, zip corrompido...
        raise _arquivo_invalido("Não conseguimos ler a planilha. Confira o arquivo.") from erro


def _montar(brutas: Iterator[list[Any]]) -> Leitura:
    cabecalhos: list[str] | None = None
    linhas: list[Linha] = []
    for numero, valores in enumerate(brutas, start=1):
        if cabecalhos is None:
            cabecalhos = [texto(v)[:120] for v in valores]
            while cabecalhos and not cabecalhos[-1]:
                cabecalhos.pop()
            continue
        textos = [texto(v) for v in valores][: len(cabecalhos)]
        if not any(textos):
            continue
        if len(linhas) >= MAX_LINHAS:
            raise _arquivo_invalido("A planilha passa de 5.000 linhas.")
        linhas.append(Linha(numero=numero, celulas=[t[:GUARDADO_DA_CELULA] for t in textos]))
    if not cabecalhos:
        raise _arquivo_invalido("O arquivo está vazio.")
    if not linhas:
        raise _arquivo_invalido("A planilha não tem nenhuma linha preenchida.")
    return Leitura(cabecalhos=cabecalhos, linhas=linhas)
