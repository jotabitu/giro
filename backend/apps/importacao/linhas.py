"""Cada linha da planilha: dos valores por campo para o corpo do cadastro do app dono, e a
conferência da linha (IMP-02, IMP-11, IMP-12, IMP-13).

A linha passa pelas mesmas validações do cadastro pela tela (`validar_novo` de veículos e de
clientes), mais o que só a planilha tem: célula em branco, número e data em texto e a repetição
dentro da própria planilha. A planilha de veículos não tem filial nem veículo (moto ou carro,
IMP-08): a filial é a da importação, e o veículo é escolhido na tela, por modelo, e guardado na
linha (`TIPO` e `TIPO_PROPRIO`, chaves internas que não são campos). O modelo sem escolha
começa em Moto (IMP-08, ADR 0043).

Cada erro tem a frase completa (`mensagem`) e a curta (`resumo`, a "situação" da linha,
IMP-11). Em clientes, nenhuma das duas repete o valor da célula: os `erros` não são cifrados.
O documento de quem já é cliente não é erro (IMP-12), e a CNH vencida é aviso (IMP-13).
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from apps.clientes import selectors as clientes_selectors
from apps.clientes import services as clientes
from apps.veiculos import selectors as veiculos_selectors
from apps.veiculos import services as veiculos
from apps.veiculos.models import TipoVeiculo
from comum import relogio
from comum.campos import buscar_por_hash
from comum.documentos import placa_com_hifen, so_digitos

from . import colunas
from .models import TipoImportacao
from .planilha import MAX_CELULA, normalizar_nome

Erro = dict[str, str]
# (campo, chave) → número da outra linha da planilha com a mesma chave, ou None.
Repetida = Callable[[str, str], int | None]
LONGA = "célula longa demais"  # resumo do erro da célula com mais de 1.000 caracteres

OBRIGATORIAS_VEICULO = (
    "placa",
    "chassi",
    "marca",
    "modelo",
    "ano_fabricacao",
    "ano_modelo",
    "km_atual",
    "cor",
)
OBRIGATORIAS_CLIENTE = ("nome", "cpf_cnpj", "celular")
# IMP-11: "sem celular", "ano em branco".
RESUMO_EM_BRANCO = {
    "nome": "sem nome",
    "cpf_cnpj": "sem CPF ou CNPJ",
    "celular": "sem celular",
    "ano_fabricacao": "ano em branco",
    "ano_modelo": "ano em branco",
}
# IMP-08: o veículo escolhido para a linha (pelo modelo ou como exceção em "Corrigir aqui").
TIPO = "_tipo_veiculo"
TIPO_PROPRIO = "_tipo_proprio"  # "1": a linha não segue o veículo do modelo
# IMP-12/IMP-15: o que o "Completar o cadastro" preencheu (JSON), para o desfazer.
PREENCHIDOS = "_preenchidos"
INTERNAS = (TIPO, TIPO_PROPRIO, PREENCHIDOS)
TIPO_INICIAL = TipoVeiculo.MOTO.value  # IMP-08: a escolha por modelo começa em Moto
# Campo do erro do serviço → campo da planilha.
COLUNA_DO_CAMPO = {
    "documento": "cpf_cnpj",
    "nascimento": "data_nascimento",
    "valor_compra_centavos": "valor_compra",
    "endereco.cep": "cep",
    "endereco.uf": "uf",
    "endereco.logradouro": "endereco",
    "referencia.telefone": "referencia_telefone",
    "responsavel.cpf": "responsavel_cpf",
    "cnh.categoria": "cnh_categoria",
    "rastreador.numero": "imei_rastreador",
}
DATAS_DE_CLIENTE = {
    "data_nascimento": "Data de nascimento inválida",
    "cnh_validade": "Validade da CNH inválida",
    "cnh_primeira_habilitacao": "Primeira habilitação inválida",
}
_KM = re.compile(r"^(\d+|\d{1,3}(\.\d{3})+)$")
_ANO = re.compile(r"^\d{4}$")


def minuscula(texto: str) -> str:
    """A primeira letra em minúscula, menos nas siglas ("CPF inválido", "UF inválida")."""
    if len(texto) > 1 and texto[1].isupper():
        return texto
    return texto[:1].lower() + texto[1:]


def erro(campo: str, mensagem: str, codigo: str = "validacao", resumo: str = "") -> Erro:
    mensagem = mensagem.rstrip(".")
    return {
        "campo": campo,
        "codigo": codigo,
        "mensagem": mensagem,
        "resumo": resumo or minuscula(mensagem),
    }


def em_branco(tipo: str, campo: str) -> Erro:
    rotulo = colunas.rotulo(tipo, campo)
    resumo = RESUMO_EM_BRANCO.get(campo) or f"{minuscula(rotulo)} em branco"
    return erro(campo, f"{rotulo} em branco", resumo=resumo)


def tipo_valido(tipo: Any) -> bool:
    return tipo in TipoVeiculo.values


def chave_do_modelo(marca: str, modelo: str) -> str:
    """Marca e modelo sem diferenciar maiúsculas, acentos e espaços (IMP-08)."""
    return f"{normalizar_nome(marca)}|{normalizar_nome(modelo)}"


def tipo_da_linha(valores: dict[str, Any]) -> str:
    """IMP-08: o veículo escolhido para a linha; sem escolha, Moto, como a tela começa."""
    escolhido = valores.get(TIPO, "")
    return str(escolhido) if tipo_valido(escolhido) else TIPO_INICIAL


@dataclass
class Contexto:
    """A filial da importação, lida uma vez por importação."""

    filial_padrao_id: int | None

    @classmethod
    def carregar(cls, filial_padrao_id: int | None) -> "Contexto":
        return cls(filial_padrao_id=filial_padrao_id)


@dataclass
class Resultado:
    erros: list[Erro] = field(default_factory=list)
    avisos: list[Erro] = field(default_factory=list)
    dados: dict[str, Any] = field(default_factory=dict)  # o corpo do cadastro
    chaves: dict[str, str] = field(default_factory=dict)  # placa, chassi ou documento (hash)
    existente_id: int | None = None  # IMP-12: o cliente que já tem esse CPF ou CNPJ

    @property
    def campos_com_erro(self) -> set[str]:
        return {e["campo"] for e in self.erros}


# --- Conversões ---


def data(texto: str) -> date | None:
    """`dd/mm/aaaa` ou `aaaa-mm-dd`. `ValueError` no resto."""
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    raise ValueError(texto)


def centavos(texto: str) -> int:
    """`13900`, `13.900,00` ou `13900.00` → 1390000. `ValueError` no resto."""
    limpo = texto.replace("R$", "").replace(" ", "")
    if "," in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", limpo):
        limpo = limpo.replace(".", "")
    try:
        valor = Decimal(limpo)
    except InvalidOperation as erro_decimal:
        raise ValueError(texto) from erro_decimal
    if valor < 0 or not valor.is_finite():
        raise ValueError(texto)
    return int((valor * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def cortar(valores: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """Célula com mais de 1.000 caracteres: a linha fica com erro, e a célula guardada com os
    primeiros 1.000 (as observações têm o limite delas, de 500)."""
    longas = []
    cortados = dict(valores)
    for campo, texto in valores.items():
        if campo in INTERNAS or campo == colunas.OBSERVACOES or len(texto) <= MAX_CELULA:
            continue
        longas.append(campo)
        cortados[campo] = texto[:MAX_CELULA]
    return cortados, longas


# --- Veículos ---


def _veiculo(valores: dict[str, str], contexto: Contexto) -> Resultado:
    r = Resultado()
    tipo = TipoImportacao.VEICULOS
    for coluna in OBRIGATORIAS_VEICULO:
        if not valores.get(coluna):
            r.erros.append(em_branco(tipo, coluna))
    dados: dict[str, Any] = {
        campo: valores.get(campo, "")
        for campo in ("placa", "chassi", "renavam", "marca", "modelo", "cor")
    }
    placa = veiculos.normalizar_placa(valores.get("placa", ""))
    chassi = veiculos.normalizar_chassi(valores.get("chassi", ""))
    if placa and not veiculos.PLACA.match(placa):
        if len(placa) < 7:
            mensagem, resumo = f"Placa {valores['placa']} está incompleta", "placa incompleta"
        else:
            mensagem = f"Placa {valores['placa']} fora do padrão ABC1234 ou ABC1D23"
            resumo = "placa fora do padrão"
        r.erros.append(erro("placa", mensagem, "VEI-01", resumo))
    if chassi and not veiculos.CHASSI.match(chassi):
        r.erros.append(
            erro(
                "chassi",
                f"Chassi {valores['chassi']} precisa ter 17 letras e números",
                "VEI-01",
                "chassi sem 17 letras e números",
            )
        )
    r.chaves = {"placa": placa[:10], "chassi": chassi[:20]}

    for coluna in ("ano_fabricacao", "ano_modelo"):
        texto = valores.get(coluna, "")
        if texto and not _ANO.match(texto):
            rotulo = colunas.rotulo(tipo, coluna)
            r.erros.append(erro(coluna, f"{rotulo} precisa ser um número", resumo="ano inválido"))
        elif texto:
            dados[coluna] = int(texto)
    km = valores.get("km_atual", "")
    if km and not _KM.match(km):
        r.erros.append(erro("km_atual", "Km precisa ser um número", resumo="km inválido"))
    elif km:
        dados["km_atual"] = int(km.replace(".", ""))

    # IMP-08: filial e veículo (moto ou carro) não vêm da planilha.
    if contexto.filial_padrao_id is not None:
        dados["filial_id"] = contexto.filial_padrao_id
    dados["tipo_veiculo"] = tipo_da_linha(valores)

    texto = valores.get("capacidade_tanque_litros", "")
    if texto:
        try:
            dados["capacidade_tanque_litros"] = Decimal(texto.replace(",", "."))
        except InvalidOperation:
            r.erros.append(erro("capacidade_tanque_litros", "Capacidade do tanque inválida"))
    texto = valores.get("valor_compra", "")
    if texto:
        try:
            dados["valor_compra_centavos"] = centavos(texto)
        except ValueError:
            r.erros.append(erro("valor_compra", "Valor de compra inválido"))
    texto = valores.get("data_compra", "")
    if texto:
        try:
            dados["data_compra"] = data(texto)
        except ValueError:
            r.erros.append(erro("data_compra", "Data da compra inválida"))
    imei = valores.get("imei_rastreador", "")
    if imei:
        dados["rastreador"] = {"numero": imei}  # VEI-09: "Rastreador · número ou IMEI"
    r.dados = dados
    return r


def _erro_do_veiculo(e: Erro, valores: dict[str, str]) -> Erro:
    """Os erros do `validar_novo` de veículos, na forma da planilha."""
    campo, mensagem = e["campo"], e["mensagem"]
    if campo == "placa":  # o formato já foi conferido: é repetição na empresa
        placa = placa_com_hifen(valores["placa"])
        return erro("placa", f"Placa {placa} já cadastrada", "VEI-01", "placa já cadastrada")
    if campo == "chassi":
        dono = veiculos_selectors.placa_do_chassi(veiculos.normalizar_chassi(valores["chassi"]))
        resumo = f"chassi já é da {dono}" if dono else "chassi já cadastrado"
        return erro("chassi", f"Chassi {valores['chassi']} já cadastrado", "VEI-01", resumo)
    if campo == "imei_rastreador":
        return erro(campo, f"Rastreador inválido. {mensagem}", resumo="rastreador inválido")
    return erro(campo, mensagem, e["codigo"])


# --- Clientes ---


def _cliente(valores: dict[str, str]) -> Resultado:
    r = Resultado()
    tipo_imp = TipoImportacao.CLIENTES
    for coluna in OBRIGATORIAS_CLIENTE:
        if not valores.get(coluna):
            r.erros.append(em_branco(tipo_imp, coluna))
    digitos = so_digitos(valores.get("cpf_cnpj", ""))
    tipo = valores.get("tipo", "").strip().lower()
    if tipo and tipo not in ("pf", "pj"):
        r.erros.append(erro("tipo", "Tipo precisa ser pf ou pj"))
    if tipo not in ("pf", "pj"):
        tipo = "pj" if len(digitos) == 14 else "pf"
    dados: dict[str, Any] = {"tipo": tipo}
    for coluna, campo in (
        ("nome", "nome"),
        ("cpf_cnpj", "documento"),
        ("celular", "celular"),
        ("email", "email"),
        ("profissao", "profissao"),
        ("observacoes", "observacoes"),
    ):
        if valores.get(coluna):
            dados[campo] = valores[coluna]
    observacoes = valores.get(colunas.OBSERVACOES, "")
    if len(observacoes) > colunas.MAX_OBSERVACOES:
        r.erros.append(
            erro(
                colunas.OBSERVACOES,
                "Observações com mais de 500 caracteres",
                resumo="observações longas demais",
            )
        )

    def em_data(coluna: str) -> date | None:
        texto = valores.get(coluna, "")
        if not texto:
            return None
        try:
            return data(texto)
        except ValueError:
            r.erros.append(erro(coluna, DATAS_DE_CLIENTE[coluna]))
            return None

    nascimento = em_data("data_nascimento")
    if nascimento:
        dados["nascimento"] = nascimento
    validade = em_data("cnh_validade")
    grupos: dict[str, dict[str, Any]] = {
        "cnh": {
            "numero": valores.get("cnh_numero", ""),
            "categoria": valores.get("cnh_categoria", "").upper(),
            "validade": validade,
            "primeira_habilitacao": em_data("cnh_primeira_habilitacao"),
        },
        "endereco": {
            "cep": valores.get("cep", ""),
            "logradouro": valores.get("endereco", ""),
            **{c: valores.get(c, "") for c in ("numero", "complemento", "bairro", "cidade", "uf")},
        },
        "referencia": {
            "nome": valores.get("referencia_nome", ""),
            "parentesco": valores.get("referencia_parentesco", ""),
            "telefone": valores.get("referencia_telefone", ""),
        },
        "responsavel": {
            "nome": valores.get("responsavel_nome", ""),
            "cpf": valores.get("responsavel_cpf", ""),
        },
    }
    for grupo, campos in grupos.items():
        presentes = {chave: valor for chave, valor in campos.items() if valor}
        if presentes:
            dados[grupo] = presentes
    # IMP-13: CNH vencida não é erro; a linha fica pronta, com o aviso.
    if validade is not None and validade < relogio.hoje():
        r.avisos.append(
            {
                "campo": "cnh_validade",
                "codigo": "IMP-13",
                "mensagem": f"CNH vencida em {validade:%m/%Y}",
            }
        )
    r.dados = dados
    r.chaves = {"documento": buscar_por_hash(digitos) if digitos else ""}
    return r


def _rotulo_do_documento(dados: dict[str, Any]) -> str:
    return "CNPJ" if dados.get("tipo") == "pj" else "CPF"


def _ja_existe(e: Erro) -> bool:
    return e["codigo"] == "CLI-01" and e["mensagem"].startswith("Já existe")


def _erro_do_cliente(e: Erro, dados: dict[str, Any]) -> Erro:
    campo = COLUNA_DO_CAMPO.get(e["campo"], e["campo"])
    mensagem = e["mensagem"]
    if mensagem == "Telefone inválido.":
        mensagem = f"{colunas.rotulo(TipoImportacao.CLIENTES, campo)} inválido"
    return erro(campo, mensagem, e["codigo"])


# --- Conferência da linha ---


def converter(tipo: str, valores: dict[str, str], contexto: Contexto) -> Resultado:
    """Só a conversão (sem a validação do app dono): para gravar uma linha já pronta."""
    return _veiculo(valores, contexto) if tipo == TipoImportacao.VEICULOS else _cliente(valores)


def validar(
    tipo: str,
    valores: dict[str, str],
    contexto: Contexto,
    repetida: Repetida,
    longas: list[str] | None = None,
) -> Resultado:
    """IMP-02, IMP-11: os erros da linha, uma mensagem por problema. A repetição dentro da
    planilha vem de `repetida` (a primeira ocorrência fica pronta, as seguintes com erro). Em
    clientes, o documento de quem já é cliente vai em `existente_id`, e não é erro (IMP-12)."""
    r = converter(tipo, valores, contexto)
    r.erros = [
        erro(c, "Célula com mais de 1.000 caracteres", resumo=LONGA) for c in longas or []
    ] + r.erros
    if tipo == TipoImportacao.VEICULOS:
        dono = veiculos.validar_novo(r.dados)
    else:
        dono = clientes.validar_novo(r.dados)
    for e in dono:
        coluna = COLUNA_DO_CAMPO.get(e["campo"], e["campo"])
        if coluna in r.campos_com_erro:
            continue
        if e["mensagem"] in ("Campo obrigatório.", "Informe o celular.", "Informe o nome."):
            r.erros.append(em_branco(tipo, coluna))
        elif tipo == TipoImportacao.VEICULOS:
            r.erros.append(_erro_do_veiculo({**e, "campo": coluna}, valores))
        elif _ja_existe(e):
            continue  # IMP-12: quem já é cliente não é erro
        else:
            r.erros.append(_erro_do_cliente(e, r.dados))

    for campo, chave in r.chaves.items():
        if not chave or campo in r.campos_com_erro:
            continue
        outra = repetida(campo, chave)
        if outra is None:
            continue
        if campo == "placa":
            r.erros.append(
                erro(
                    "placa",
                    f"Placa repetida na linha {outra}",
                    "VEI-01",
                    f"placa igual à da linha {outra}",
                )
            )
        elif campo == "chassi":
            r.erros.append(
                erro(
                    "chassi",
                    f"Chassi repetido na linha {outra}",
                    "VEI-01",
                    f"chassi igual ao da linha {outra}",
                )
            )
        else:
            texto = f"{_rotulo_do_documento(r.dados)} repetido na linha {outra}"
            r.erros.append(erro("cpf_cnpj", texto, "CLI-01", texto))
    if tipo == TipoImportacao.CLIENTES and "cpf_cnpj" not in r.campos_com_erro:
        r.existente_id = clientes_selectors.id_pelo_documento(
            so_digitos(valores.get("cpf_cnpj", ""))
        )
    if r.erros:
        r.avisos = []  # a linha com erro mostra o erro
    return r


def erros_do_cadastro(tipo: str, problema: Any, valores: dict[str, str]) -> list[Erro]:
    """O erro de negócio que o serviço do app dono levantou ao gravar, como erros da linha
    (alguém cadastrou a mesma placa pela tela no meio do caminho, por exemplo)."""
    campos = getattr(problema, "campos", None)
    if isinstance(campos, dict):
        return [
            erro(COLUNA_DO_CAMPO.get(str(campo), str(campo)), str(mensagem))
            for campo, mensagens in campos.items()
            for mensagem in mensagens
        ]
    detalhes = getattr(problema, "detalhes", None) or {}
    campo = str(detalhes.get("campo") or ("cpf_cnpj" if problema.codigo == "CLI-01" else ""))
    if tipo == TipoImportacao.VEICULOS and campo in ("placa", "chassi") and valores.get(campo):
        return [_erro_do_veiculo({"campo": campo, "codigo": "VEI-01", "mensagem": ""}, valores)]
    return [erro(campo, str(problema.mensagem), problema.codigo)]
