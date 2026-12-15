"""Os campos de cada planilha e a ligação das colunas (IMP-09, IMP-10; docs/api/importacao.md).

Cada coluna se liga a um campo pelo nome do cabeçalho, sem diferenciar maiúsculas, acentos,
espaços e pontuação, e por uma lista de nomes comuns de cada campo, mantida aqui. A coluna não
reconhecida vai para Observações na de clientes (com o nome antes do valor) e fica de fora na de
veículos. As ligações ficam em `Importacao.colunas` (`[{"cabecalho", "campo"}]`, `campo` vazio
= "Não importar") e se refazem no "Ajustar".
"""

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from comum.documentos import cnpj_valido, cpf_valido

from .models import TipoImportacao

OBSERVACOES = "observacoes"
# Segurança no #907: cabeçalho com estas palavras (inteiras) ou trechos parece documento.
PALAVRAS_DE_DOCUMENTO = frozenset({"rg", "cnh", "conta", "agencia", "banco", "cartao"})
TRECHOS_DE_DOCUMENTO = (
    "cpf",
    "cnpj",
    "documento",
    "senha",
    "cartao",
    "pix",
    "renda",
    "salario",
    "passaporte",
)
SEM_CABECALHO = "A primeira linha parece ser de dados. Inclua o cabeçalho e envie de novo."
_TELEFONE = re.compile(r"[\d\s().+-]{10,20}")
# 11 ou 14 dígitos, com ou sem pontuação, sem dígito colado antes ou depois.
_DOCUMENTO = re.compile(r"(?<!\d)(?:\d[.\-/\s]?){10}\d(?:(?:[.\-/\s]?\d){3})?(?!\d)")
ANO_JUNTO = "ano_fabricacao_modelo"  # "ANO FAB/MOD": preenche os dois anos (IMP-10)
MAX_OBSERVACOES = 500
SEPARADOR_OBSERVACOES = "; "


@dataclass(frozen=True)
class Campo:
    nome: str
    rotulo: str
    obrigatorio: bool = False
    modelo: bool = True  # vai no modelo para baixar
    exemplo: str = ""
    nomes: tuple[str, ...] = ()  # nomes comuns do cabeçalho, além do próprio nome


CAMPOS: dict[str, tuple[Campo, ...]] = {
    TipoImportacao.VEICULOS: (
        Campo("placa", "Placa", True, exemplo="ABC-1D23", nomes=("placa do veiculo",)),
        Campo(
            "chassi",
            "Chassi",
            True,
            exemplo="9C2KC2210PR009999",
            nomes=("nº chassi", "n chassi", "num chassi", "numero do chassi", "vin"),
        ),
        Campo("renavam", "Renavam", exemplo="01289934410", nomes=("codigo renavam", "cod renavam")),
        Campo("marca", "Marca", True, exemplo="Honda", nomes=("fabricante", "montadora")),
        Campo("modelo", "Modelo", True, exemplo="CG 160 Fan", nomes=("modelo do veiculo",)),
        Campo(
            "ano_fabricacao",
            "Ano de fabricação",
            True,
            exemplo="2023",
            nomes=("ano fab", "ano de fabricacao", "fabricacao"),
        ),
        Campo(
            "ano_modelo", "Ano do modelo", True, exemplo="2023", nomes=("ano mod", "ano do modelo")
        ),
        Campo(
            "km_atual",
            "Km atual",
            True,
            exemplo="18950",
            nomes=("km", "quilometragem", "hodometro", "odometro"),
        ),
        Campo("cor", "Cor", True, exemplo="Vermelha"),
        Campo(
            "valor_compra",
            "Valor de compra",
            exemplo="13900,00",
            nomes=("valor de compra", "valor nf", "valor da nota", "valor pago", "preco de compra"),
        ),
        Campo(
            "data_compra",
            "Data da compra",
            exemplo="15/03/2023",
            nomes=("data de compra", "data da compra", "data nf", "data de aquisicao"),
        ),
        Campo(
            "imei_rastreador",
            "Rastreador · número ou IMEI",
            exemplo="862104059871111",
            nomes=("imei", "rastreador", "imei do rastreador", "numero do rastreador"),
        ),
        Campo(
            ANO_JUNTO,
            "Ano de fabricação / modelo",
            modelo=False,
            nomes=(
                "ano",
                "ano fab/mod",
                "ano fab mod",
                "ano fabricacao/modelo",
                "ano fab/modelo",
            ),
        ),
        Campo(
            "capacidade_tanque_litros",
            "Capacidade do tanque",
            modelo=False,
            nomes=("tanque", "capacidade do tanque"),
        ),
    ),
    TipoImportacao.CLIENTES: (
        Campo(
            "nome",
            "Nome",
            True,
            exemplo="Maria Exemplo",
            nomes=("nome completo", "cliente", "razao social", "nome/razao social"),
        ),
        Campo(
            "cpf_cnpj",
            "CPF ou CNPJ",
            True,
            exemplo="123.456.789-09",
            nomes=("cpf", "cnpj", "documento", "cpf/cnpj", "doc"),
        ),
        Campo(
            "celular",
            "Celular",
            True,
            exemplo="(85) 99876-1234",
            nomes=("whatsapp", "whats", "telefone", "fone", "tel", "cel", "contato"),
        ),
        Campo("email", "E-mail", exemplo="maria@exemplo.com", nomes=("e-mail",)),
        Campo(
            "data_nascimento",
            "Data de nascimento",
            exemplo="12/05/1991",
            nomes=("nascimento", "data de nascimento", "dt nascimento", "aniversario"),
        ),
        Campo(
            "cnh_numero",
            "CNH · número",
            exemplo="04512345678",
            nomes=("cnh", "numero cnh", "numero da cnh", "nº cnh", "registro cnh"),
        ),
        Campo(
            "cnh_categoria",
            "CNH · categoria",
            exemplo="A",
            nomes=("categoria", "categoria cnh", "categoria da cnh", "cat cnh"),
        ),
        Campo(
            "cnh_validade",
            "CNH · validade",
            exemplo="20/08/2029",
            nomes=("validade", "validade cnh", "validade da cnh", "venc cnh", "vencimento cnh"),
        ),
        Campo("cep", "CEP", exemplo="60115-000"),
        Campo("endereco", "Endereço", exemplo="Rua Exemplo", nomes=("logradouro", "rua")),
        Campo("numero", "Número", exemplo="100", nomes=("nº", "n")),
        Campo("bairro", "Bairro", exemplo="Aldeota"),
        Campo("cidade", "Cidade", exemplo="Fortaleza", nomes=("municipio",)),
        Campo("uf", "UF", exemplo="CE", nomes=("estado",)),
        Campo(OBSERVACOES, "Observações", nomes=("observacao", "obs", "anotacoes")),
        Campo("tipo", "Tipo", modelo=False, nomes=("tipo pessoa", "pessoa")),
        Campo("profissao", "Profissão", modelo=False),
        Campo("complemento", "Complemento", modelo=False),
        Campo(
            "cnh_primeira_habilitacao",
            "CNH · primeira habilitação",
            modelo=False,
            nomes=("primeira habilitacao",),
        ),
        Campo("referencia_nome", "Referência · nome", modelo=False),
        Campo("referencia_parentesco", "Referência · parentesco", modelo=False),
        Campo("referencia_telefone", "Referência · telefone", modelo=False),
        Campo("responsavel_nome", "Responsável · nome", modelo=False),
        Campo("responsavel_cpf", "Responsável · CPF", modelo=False),
    ),
}

# As chaves de antes da T-542, nas linhas já guardadas (a API só devolve as novas).
CHAVES_ANTIGAS: dict[str, dict[str, str]] = {
    TipoImportacao.VEICULOS: {"km": "km_atual"},
    TipoImportacao.CLIENTES: {
        "documento": "cpf_cnpj",
        "nascimento": "data_nascimento",
        "logradouro": "endereco",
    },
}


def chave(texto: str) -> str:
    """Só letras e números, sem acento e em minúsculas: "Nº Chassi" → "nochassi"."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return "".join(c for c in sem_acento.lower() if c.isalnum())


def campos(tipo: str) -> tuple[Campo, ...]:
    return CAMPOS[tipo]


def por_nome(tipo: str) -> dict[str, Campo]:
    return {c.nome: c for c in CAMPOS[tipo]}


def rotulo(tipo: str, campo: str) -> str:
    achado = por_nome(tipo).get(campo)
    return achado.rotulo if achado else campo


def _nomes(tipo: str) -> dict[str, str]:
    """Chave do cabeçalho → campo."""
    nomes: dict[str, str] = {}
    for campo in CAMPOS[tipo]:
        for nome in (campo.nome, *campo.nomes):
            nomes.setdefault(chave(nome), campo.nome)
    return nomes


def reconhecer(tipo: str, cabecalho: str) -> str:
    """O campo do cabeçalho, ou "" quando não é reconhecido."""
    return _nomes(tipo).get(chave(cabecalho), "")


def parece_documento(cabecalho: str) -> bool:
    """Segurança no #907 (médio 1, AUD-04, LGPD art. 6º, III): cabeçalho não reconhecido que
    parece documento ou dado financeiro ("CPF do responsável", "RG", "Renda", "Chave PIX") não
    vai sozinho para Observações, que é texto em claro: nasce em "Não importar"."""
    sem_acento = unicodedata.normalize("NFKD", cabecalho).encode("ascii", "ignore").decode()
    palavras = set(re.split(r"[^a-z0-9]+", sem_acento.lower()))
    junto = chave(cabecalho)
    return bool(palavras & PALAVRAS_DE_DOCUMENTO) or any(t in junto for t in TRECHOS_DE_DOCUMENTO)


def ligar(tipo: str, cabecalhos: list[str]) -> list[dict[str, str]]:
    """IMP-10: a ligação de cada coluna. Duas colunas no mesmo campo: a primeira fica com ele, a
    segunda vai para "Não importar". A não reconhecida de clientes vai para Observações, menos a
    que parece documento, que vai para "Não importar" (o "Ajustar" pode mandar para lá)."""
    ligacoes: list[dict[str, str]] = []
    usados: set[str] = set()
    for cabecalho in cabecalhos:
        campo = reconhecer(tipo, cabecalho) if cabecalho else ""
        if campo and campo != OBSERVACOES and campo in usados:
            campo = ""
        elif (
            not campo
            and cabecalho
            and tipo == TipoImportacao.CLIENTES
            and not parece_documento(cabecalho)
        ):
            campo = OBSERVACOES
        usados.add(campo)
        ligacoes.append({"cabecalho": cabecalho, "campo": campo})
    return ligacoes


def e_sobra(tipo: str, ligacao: dict[str, str]) -> bool:
    """Coluna de clientes ligada a Observações cujo cabeçalho não é de observações ("INDICOU"):
    o valor vai com o nome da coluna antes."""
    return ligacao["campo"] == OBSERVACOES and reconhecer(tipo, ligacao["cabecalho"]) != OBSERVACOES


def problemas(tipo: str, ligacoes: list[dict[str, str]]) -> list[str]:
    """As frases que impedem importar: obrigatória sem ligação (IMP-10)."""
    ligados = {lig["campo"] for lig in ligacoes}
    faltando = []
    for campo in CAMPOS[tipo]:
        if not campo.obrigatorio or campo.nome in ligados:
            continue
        if campo.nome in ("ano_fabricacao", "ano_modelo") and ANO_JUNTO in ligados:
            continue
        faltando.append(f"Falta a coluna {campo.rotulo}.")
    if any(parece_dado(lig["cabecalho"]) for lig in ligacoes):
        faltando.insert(0, SEM_CABECALHO)
    return faltando


def parece_dado(cabecalho: str) -> bool:
    """Segurança no #907 (médio 2, item 3): a planilha sem cabeçalho põe a primeira linha de
    dados no lugar dele. Cabeçalho com e-mail, CPF ou CNPJ válido ou telefone não segue."""
    if "@" in cabecalho:
        return True
    digitos = "".join(c for c in cabecalho if c.isdigit())
    if len(digitos) in (11, 14) and (cpf_valido(digitos) or cnpj_valido(digitos)):
        return True
    return bool(_TELEFONE.fullmatch(cabecalho.strip()))


def repetidas(tipo: str, ligacoes: list[dict[str, str]]) -> list[str]:
    """ "Duas colunas vão para Celular. Escolha uma." (Observações junta, não conta)."""
    vistos: set[str] = set()
    frases = []
    for lig in ligacoes:
        campo = lig["campo"]
        if not campo or campo == OBSERVACOES:
            continue
        if campo in vistos:
            frase = f"Duas colunas vão para {rotulo(tipo, campo)}. Escolha uma."
            if frase not in frases:
                frases.append(frase)
        vistos.add(campo)
    return frases


def _anos(texto: str) -> tuple[str, str]:
    """ "2023/2024" → ("2023", "2024"); "2026" → ("2026", "2026"). O que não for ano vai como
    veio para a fabricação, e a conferência aponta o erro."""
    partes = [p for p in texto.replace("-", "/").replace(" ", "/").split("/") if p]
    if len(partes) == 2:
        return partes[0], partes[1]
    return texto, texto


def valores(tipo: str, ligacoes: list[dict[str, str]], celulas: list[str]) -> dict[str, str]:
    """Os valores por campo de uma linha, a partir das células e das ligações (IMP-10)."""
    saida: dict[str, str] = {}
    observacoes: list[str] = []
    ano_junto = ""
    for indice, lig in enumerate(ligacoes):
        campo = lig["campo"]
        texto = celulas[indice] if indice < len(celulas) else ""
        if not campo or not texto:
            continue
        if campo == OBSERVACOES:
            observacoes.append(f"{lig['cabecalho']}: {texto}" if e_sobra(tipo, lig) else texto)
        elif campo == ANO_JUNTO:
            ano_junto = ano_junto or texto
        else:
            saida.setdefault(campo, texto)
    if ano_junto:
        fabricacao, modelo = _anos(ano_junto)
        saida.setdefault("ano_fabricacao", fabricacao)
        saida.setdefault("ano_modelo", modelo)
    if observacoes:
        saida[OBSERVACOES] = mascarar_documentos(SEPARADOR_OBSERVACOES.join(observacoes))
    return saida


def _mascara(achado: re.Match[str]) -> str:
    digitos = "".join(c for c in achado.group(0) if c.isdigit())
    if len(digitos) == 11 and cpf_valido(digitos):
        return f"***.{digitos[3:6]}.{digitos[6:9]}-**"
    if len(digitos) == 14 and cnpj_valido(digitos):
        return f"**.{digitos[2:5]}.{digitos[5:8]}/****-**"
    return achado.group(0)


def mascarar_documentos(texto: str) -> str:
    """Segurança no #907 (médio 1, item 2): CPF ou CNPJ válido que chega a Observações (texto
    em claro) entra mascarado: "CPF CÔNJUGE: ***.218.330-**"."""
    return _DOCUMENTO.sub(_mascara, texto)


def representacao(
    tipo: str, ligacoes: list[dict[str, str]], pode_ajustar: bool, *, resumida: bool = False
) -> dict[str, Any]:
    """`resumida` (o suporte, em clientes; AUD-09 e Segurança no #907, médio 2): o cabeçalho
    pode trazer dado pessoal (a planilha sem cabeçalho põe a primeira linha ali). O suporte vê o
    rótulo do campo, ou "Coluna N" na coluna não reconhecida."""
    nomes = por_nome(tipo)
    itens = []
    nomes_na_tela: dict[int, str] = {}
    for indice, lig in enumerate(ligacoes):
        if not lig["cabecalho"]:
            continue
        campo = lig["campo"] or None
        reconhecida = bool(campo) and not e_sobra(tipo, lig)
        rotulo_do_campo = nomes[campo].rotulo if campo in nomes else None
        if resumida:
            nomes_na_tela[indice] = (
                rotulo_do_campo if reconhecida and rotulo_do_campo else f"Coluna {indice + 1}"
            )
        else:
            nomes_na_tela[indice] = lig["cabecalho"]
        itens.append(
            {
                "indice": indice,
                "cabecalho": nomes_na_tela[indice],
                "campo": campo,
                "rotulo": rotulo_do_campo,
                "reconhecida": reconhecida,
            }
        )
    ordem = sorted(CAMPOS[tipo], key=lambda c: not c.modelo)  # estável: as antigas no fim
    return {
        "ligacoes": itens,
        "reconhecidas": sum(1 for i in itens if i["reconhecida"]),
        "total": len(itens),
        "para_observacoes": [
            nomes_na_tela[i]
            for i, lig in enumerate(ligacoes)
            if i in nomes_na_tela and e_sobra(tipo, lig)
        ],
        "parecem_documento": [
            nomes_na_tela[i]
            for i, lig in enumerate(ligacoes)
            if i in nomes_na_tela
            and tipo == TipoImportacao.CLIENTES
            and not lig["campo"]
            and not reconhecer(tipo, lig["cabecalho"])
            and parece_documento(lig["cabecalho"])
        ],
        "problemas": problemas(tipo, ligacoes) + repetidas(tipo, ligacoes),
        "opcoes": [
            {"campo": c.nome, "rotulo": c.rotulo, "obrigatoria": c.obrigatorio} for c in ordem
        ],
        "pode_ajustar": pode_ajustar,
    }


def modelo_csv(tipo: str) -> bytes:
    """O modelo para baixar: cabeçalho e uma linha de exemplo, separados por ";" (IMP-09)."""
    do_modelo = [c for c in CAMPOS[tipo] if c.modelo]
    linhas = [";".join(c.nome for c in do_modelo), ";".join(c.exemplo for c in do_modelo)]
    return ("\n".join(linhas) + "\n").encode()
