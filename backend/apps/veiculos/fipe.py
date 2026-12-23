"""Referência FIPE do veículo (T-422, ADR 0038; `VEN-01`, `VEI-08`, `VEI-13`).

A versão FIPE (os ids da Parallelum ou o código), o ano e o mês do preço. Nada aqui chama a API:
a rotina da madrugada (`veiculos.rotina_fipe`) pede ao provedor e guarda no `public`, e
`aplicar_referencias_fipe` copia, em cada schema, o que já está guardado. O cadastro, o editar e
a ficha nunca esperam a Parallelum.

Re-exportado por `veiculos.services` (`casar_fipe`, `aplicar_referencias_fipe`,
`escolher_versao_fipe`) e `veiculos.selectors` (`pendencias_fipe`, `bloco_referencia_fipe`).
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from django.db import connection, transaction

from apps.plataforma import fipe as fipe_publico
from comum import relogio
from comum.auditoria import Categoria as CategoriaAuditoria
from comum.auditoria import diferenca, registrar_evento, retrato
from comum.documentos import placa_com_hifen
from comum.erros import Conflito, ErroDeValidacao
from integracoes.fipe import CODIGO_FIPE, MAXIMO_DE_VERSOES, nome_do_mes

from . import catalogo
from .models import OrigemFipe, SituacaoFipe, StatusVeiculo, Veiculo

S = SituacaoFipe
FORA_DA_ROTINA = (StatusVeiculo.VENDIDO, StatusVeiculo.BAIXADO)
LIMITE_DE_VARIACAO = 50  # % contra o mês anterior do mesmo código e ano (B-06 da T-422)

MENSAGEM_VERSAO = "Escolha uma versão da lista FIPE."
MENSAGEM_CODIGO = "Digite o código FIPE no formato 811134-0."
CHEGA_DE_MADRUGADA = "A referência FIPE chega na próxima atualização, feita de madrugada."
AVISOS = {
    S.ESCOLHER_VERSAO: (
        "Escolha a versão FIPE para ver a referência.",
        "Falta escolher a versão FIPE. O gerente ou o administrador escolhe.",
    ),
    S.NAO_ENCONTRADO: (
        "Versão FIPE não encontrada. Escolha a versão ou digite o código.",
        "Versão FIPE não encontrada. O gerente ou o administrador escolhe a versão ou digita o "
        "código.",
    ),
}
ROTULO_MANUAL = "Referência FIPE · informada à mão"

# Os campos FIPE do veículo. Mudar marca, modelo, ano do modelo ou combustível os limpa.
CAMPOS_DA_VERSAO = (
    "fipe_codigo",
    "fipe_ano_codigo",
    "fipe_ano_nome",
    "fipe_marca_id",
    "fipe_modelo_id",
    "fipe_versao",
    "fipe_versoes",
    "fipe_situacao",
)
CAMPOS_DO_VALOR = ("referencia_fipe_centavos", "referencia_fipe_mes", "referencia_fipe_origem")
CAMPOS_FIPE = (*CAMPOS_DA_VERSAO, *CAMPOS_DO_VALOR)
CAMPOS_QUE_LIMPAM = ("marca", "modelo", "ano_modelo", "combustivel")

# O combustível do nome do ano na FIPE ("2017 Flex") → o do veículo.
COMBUSTIVEL_DA_FIPE = {
    "GASOLINA": "gasolina",
    "ALCOOL": "etanol",
    "ETANOL": "etanol",
    "FLEX": "flex",
    "DIESEL": "diesel",
    "ELETRICO": "eletrico",
    "HIBRIDO": "hibrido",
}


def _sem_versao() -> dict[str, Any]:
    return {
        "fipe_codigo": "",
        "fipe_ano_codigo": "",
        "fipe_ano_nome": "",
        "fipe_marca_id": None,
        "fipe_modelo_id": None,
        "fipe_versao": "",
        "fipe_versoes": [],
        "fipe_situacao": S.SEM_VERSAO,
    }


def campos_limpos() -> dict[str, Any]:
    """`fipe: null` (e a troca de marca, modelo, ano do modelo ou combustível): sem versão,
    sem código, sem valor e sem mês; o veículo volta ao casamento na próxima rodada."""
    return {
        **_sem_versao(),
        "referencia_fipe_centavos": None,
        "referencia_fipe_mes": None,
        "referencia_fipe_origem": None,
    }


# --- A escolha da pessoa (cadastro, editar e `POST .../fipe/`) ---


def _inteiro_positivo(valor: Any) -> int | None:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        return None
    return int(valor)


def campos_da_escolha(
    tipo: str, bloco: dict[str, Any] | None, versoes: Iterable[Any] = ()
) -> dict[str, Any]:
    """O bloco `fipe` → os campos do veículo. Formatos fechados (ADR 0038, item 9.1, M-01).

    `{marca_id, modelo_id}`: uma linha do catálogo do mesmo tipo ou uma das `versoes` guardadas;
    `{codigo_fipe}`: `^\\d{6}-\\d$`, conferido na rotina; `None` ou `{limpar: true}`: limpa."""
    if bloco is None or bloco.get("limpar"):
        return campos_limpos()
    if "codigo_fipe" in bloco and bloco.get("codigo_fipe") not in (None, ""):
        codigo = bloco.get("codigo_fipe")
        if not isinstance(codigo, str) or not CODIGO_FIPE.fullmatch(codigo.strip()):
            raise ErroDeValidacao({"fipe.codigo_fipe": [MENSAGEM_CODIGO]})
        return {**_sem_versao(), "fipe_codigo": codigo.strip(), "fipe_situacao": S.AGUARDANDO}
    marca_id = _inteiro_positivo(bloco.get("marca_id"))
    modelo_id = _inteiro_positivo(bloco.get("modelo_id"))
    if marca_id is None or modelo_id is None:
        raise ErroDeValidacao({"fipe": [MENSAGEM_VERSAO]})
    guardada = next(
        (
            v
            for v in versoes
            if isinstance(v, dict)
            and v.get("marca_id") == marca_id
            and v.get("modelo_id") == modelo_id
        ),
        None,
    )
    linha = catalogo.pelos_ids(tipo, marca_id, modelo_id)
    if guardada is None and linha is None:
        raise ErroDeValidacao({"fipe": [MENSAGEM_VERSAO]})
    nome = linha.modelo if linha else str(guardada["versao"])  # type: ignore[index]
    return {
        **_sem_versao(),
        "fipe_marca_id": marca_id,
        "fipe_modelo_id": modelo_id,
        "fipe_versao": nome[:120],
        "fipe_situacao": S.AGUARDANDO,
    }


def mudou_a_identidade(veiculo: Veiculo, limpos: dict[str, Any]) -> bool:
    """Marca, modelo, ano do modelo ou combustível mudaram (ADR 0038, item 3)."""
    return any(c in limpos and limpos[c] != getattr(veiculo, c) for c in CAMPOS_QUE_LIMPAM)


def escolher_versao_fipe(veiculo: Veiculo, bloco: dict[str, Any] | None) -> Veiculo:
    """`POST /api/veiculos/{id}/fipe/`: a escolha pela ficha, com o evento de edição do veículo
    (os campos FIPE de antes e de depois, `AUD-01`). O valor e o mês antigos ficam até a rotina
    trazer o novo; `limpar` os tira. Sem chamada à API."""
    if veiculo.status in FORA_DA_ROTINA:
        raise Conflito("transicao_veiculo", "Este veículo não pode mais ser editado.")
    campos = campos_da_escolha(veiculo.tipo_veiculo, bloco, veiculo.fipe_versoes)
    with transaction.atomic():
        travado = Veiculo.objects.select_for_update().get(pk=veiculo.pk)
        antes = retrato(travado)
        for campo, valor in campos.items():
            setattr(travado, campo, valor)
        travado.save(update_fields=[*campos, "atualizado_em"])
        mudou_antes, mudou_depois = diferenca(antes, retrato(travado))
        if mudou_depois:
            registrar_evento(
                "veiculo.editar",
                CategoriaAuditoria.OPERACAO,
                objeto=travado,
                antes=mudou_antes,
                depois=mudou_depois,
                regra="VEN-01",
                codigo=placa_com_hifen(travado.placa),
            )
    return travado  # type: ignore[no-any-return]


# --- O ano FIPE do veículo ---


def _normalizar(texto: str) -> str:
    return catalogo.normalizar(texto)


def resolver_ano(
    anos: list[dict[str, str]], ano_modelo: int, combustivel: str | None
) -> dict[str, str] | None:
    """O ano da FIPE com o ano do modelo e o combustível do veículo; sem combustível no
    veículo, só o ano, e precisa ser um só."""
    achados = []
    for ano in anos:
        codigo, nome = str(ano.get("code", "")), str(ano.get("name", ""))
        if codigo.split("-")[0] != str(ano_modelo):
            continue
        palavras = _normalizar(nome).split()
        do_ano = next((COMBUSTIVEL_DA_FIPE[p] for p in palavras if p in COMBUSTIVEL_DA_FIPE), None)
        if combustivel and do_ano != combustivel:
            continue
        achados.append({"code": codigo, "name": nome})
    return achados[0] if len(achados) == 1 else None


# --- A rotina, dentro do schema da empresa ---


@dataclass
class Pendencias:
    """Só chaves, sem nada da empresa (ADR 0038, item 6.2). `anos`: `(tipo, chave)` com a chave
    "marca_id/modelo_id" ou o código; `precos`: `(tipo, codigo, ano)`; `precos_do_modelo`:
    `(tipo, marca_id, modelo_id, ano)`; `primeiro`: as dos veículos `aguardando`."""

    anos: set[tuple[str, str]] = field(default_factory=set)
    precos: set[tuple[str, str, str]] = field(default_factory=set)
    precos_do_modelo: set[tuple[str, int, int, str]] = field(default_factory=set)
    primeiro: set[tuple[Any, ...]] = field(default_factory=set)

    def juntar(self, outra: "Pendencias") -> None:
        self.anos |= outra.anos
        self.precos |= outra.precos
        self.precos_do_modelo |= outra.precos_do_modelo
        self.primeiro |= outra.primeiro

    def __bool__(self) -> bool:
        return bool(self.anos or self.precos or self.precos_do_modelo)


def _na_rotina() -> Any:
    return Veiculo.objects.exclude(status__in=FORA_DA_ROTINA).filter(
        fipe_situacao__in=[S.SEM_VERSAO, S.AGUARDANDO, S.OK]
    )


def _chave_do_modelo(marca_id: int | None, modelo_id: int | None) -> str:
    return fipe_publico.chave_do_modelo(marca_id or 0, modelo_id or 0)


def _precisa_de_preco(veiculo: Veiculo, mes: date) -> bool:
    return bool(veiculo.fipe_ano_codigo) and (
        veiculo.fipe_situacao == S.AGUARDANDO
        or veiculo.referencia_fipe_mes is None
        or veiculo.referencia_fipe_mes < mes
    )


def pendencias_fipe(referencia_mes: date) -> Pendencias:
    """O que falta pedir para os veículos ativos desta empresa, depois do casamento local.
    O que já está no `public` sai na rotina."""
    pendencias = Pendencias()
    for v in _na_rotina().only(*CAMPOS_FIPE, "tipo_veiculo", "status"):
        tipo = v.tipo_veiculo
        aguardando = v.fipe_situacao == S.AGUARDANDO
        chaves: list[tuple[Any, ...]] = []
        if aguardando and v.fipe_versoes and v.fipe_marca_id is None:
            for versao in v.fipe_versoes:
                chave = (tipo, _chave_do_modelo(versao.get("marca_id"), versao.get("modelo_id")))
                pendencias.anos.add(chave)
                chaves.append(chave)
        elif aguardando and not v.fipe_ano_codigo:
            chave = (
                (tipo, v.fipe_codigo)
                if v.fipe_codigo
                else (tipo, _chave_do_modelo(v.fipe_marca_id, v.fipe_modelo_id))
            )
            pendencias.anos.add(chave)
            chaves.append(chave)
        elif _precisa_de_preco(v, referencia_mes):
            if v.fipe_codigo:
                preco = (tipo, v.fipe_codigo, v.fipe_ano_codigo)
                pendencias.precos.add(preco)
            elif v.fipe_marca_id and v.fipe_modelo_id:
                preco = (tipo, v.fipe_marca_id, v.fipe_modelo_id, v.fipe_ano_codigo)  # type: ignore[assignment]
                pendencias.precos_do_modelo.add(preco)  # type: ignore[arg-type]
            else:
                continue
            chaves.append(preco)
        if aguardando:
            pendencias.primeiro.update(chaves)
    return pendencias


def casar_fipe(veiculo: Veiculo) -> dict[str, Any]:
    """Casamento local pelo catálogo (ADR 0038, item 5), sem pedido: os campos que mudam."""
    candidatas = catalogo.versoes_fipe(veiculo.marca, veiculo.modelo, veiculo.tipo_veiculo)
    if not candidatas:
        return {"fipe_situacao": S.NAO_ENCONTRADO, "fipe_versoes": []}
    if len(candidatas) == 1:
        unica = candidatas[0]
        return {
            "fipe_marca_id": unica.marca_id,
            "fipe_modelo_id": unica.modelo_id,
            "fipe_versao": unica.modelo[:120],
            "fipe_versoes": [],
            "fipe_situacao": S.AGUARDANDO,
        }
    versoes = [
        {"marca_id": c.marca_id, "modelo_id": c.modelo_id, "versao": c.modelo[:120]}
        for c in candidatas[:MAXIMO_DE_VERSOES]
    ]
    situacao = S.AGUARDANDO if len(candidatas) <= MAXIMO_DE_VERSOES else S.ESCOLHER_VERSAO
    return {"fipe_versoes": versoes, "fipe_situacao": situacao}


@dataclass
class _Guardados:
    mes: date
    anos: dict[tuple[str, str], list[dict[str, str]]]
    precos: dict[tuple[str, str, str], Any]
    precos_do_modelo: dict[tuple[str, int, int, str], Any]


def _guardados(referencia_mes: date, veiculos: list[Veiculo]) -> _Guardados:
    chaves: set[tuple[str, str]] = set()
    for v in veiculos:
        chaves.add((v.tipo_veiculo, v.fipe_codigo))
        chaves.add((v.tipo_veiculo, _chave_do_modelo(v.fipe_marca_id, v.fipe_modelo_id)))
        for versao in v.fipe_versoes or []:
            chaves.add(
                (v.tipo_veiculo, _chave_do_modelo(versao.get("marca_id"), versao.get("modelo_id")))
            )
    precos = fipe_publico.precos_do_mes(referencia_mes)
    return _Guardados(
        mes=referencia_mes,
        anos=fipe_publico.anos_guardados(chaves),
        precos={(p.tipo, p.codigo_fipe, p.ano_codigo): p for p in precos},
        precos_do_modelo={
            (p.tipo, p.marca_id, p.modelo_id, p.ano_codigo): p
            for p in precos
            if p.marca_id and p.modelo_id
        },
    )


def _variacao_grande(tipo: str, codigo: str, ano: str, valor: int, mes: date) -> bool:
    anterior = fipe_publico.preco_anterior(tipo, codigo, ano, mes)
    if not anterior:
        return False
    return abs(valor - anterior) * 100 > anterior * LIMITE_DE_VARIACAO


def _avancar(v: Veiculo, g: _Guardados) -> dict[str, Any]:
    """Um passo da máquina da versão FIPE com o que já está guardado; os campos que mudam."""
    novos: dict[str, Any] = {}

    def atual(campo: str) -> Any:
        return novos.get(campo, getattr(v, campo))

    tipo = v.tipo_veiculo
    if atual("fipe_situacao") == S.SEM_VERSAO:
        novos.update(casar_fipe(v))
    if atual("fipe_situacao") != S.AGUARDANDO and atual("fipe_situacao") != S.OK:
        return novos
    if atual("fipe_versoes") and atual("fipe_marca_id") is None and not atual("fipe_codigo"):
        servem = []
        for versao in atual("fipe_versoes"):
            anos = g.anos.get(
                (tipo, _chave_do_modelo(versao.get("marca_id"), versao.get("modelo_id")))
            )
            if anos is None:
                return novos  # falta pedir os anos de uma delas
            if resolver_ano(anos, v.ano_modelo, v.combustivel):
                servem.append(versao)
        if not servem:
            return {**novos, "fipe_situacao": S.NAO_ENCONTRADO, "fipe_versoes": []}
        if len(servem) > 1:
            return {**novos, "fipe_situacao": S.ESCOLHER_VERSAO, "fipe_versoes": servem}
        novos.update(
            fipe_marca_id=servem[0]["marca_id"],
            fipe_modelo_id=servem[0]["modelo_id"],
            fipe_versao=str(servem[0]["versao"])[:120],
            fipe_versoes=[],
        )
    if not atual("fipe_ano_codigo"):
        chave = atual("fipe_codigo") or _chave_do_modelo(
            atual("fipe_marca_id"), atual("fipe_modelo_id")
        )
        anos = g.anos.get((tipo, chave))
        if anos is None:
            return novos
        ano = resolver_ano(anos, v.ano_modelo, v.combustivel)
        if ano is None:
            return {**novos, "fipe_situacao": S.NAO_ENCONTRADO}
        novos.update(fipe_ano_codigo=ano["code"], fipe_ano_nome=ano["name"][:30])
    mes_atual = atual("referencia_fipe_mes")
    if atual("fipe_situacao") == S.OK and mes_atual is not None and mes_atual >= g.mes:
        return novos
    ano_codigo = atual("fipe_ano_codigo")
    if atual("fipe_codigo"):
        preco = g.precos.get((tipo, atual("fipe_codigo"), ano_codigo))
    else:
        preco = g.precos_do_modelo.get(
            (tipo, atual("fipe_marca_id"), atual("fipe_modelo_id"), ano_codigo)
        )
    if preco is None:
        return novos
    if preco.valor_centavos is None:
        # A FIPE tirou a versão: o veículo `ok` fica com o último valor e o mês dele (item 7).
        if atual("fipe_situacao") == S.AGUARDANDO:
            novos["fipe_situacao"] = S.NAO_ENCONTRADO
        return novos
    if _variacao_grande(tipo, preco.codigo_fipe, ano_codigo, preco.valor_centavos, g.mes):
        return novos  # B-06: fica o valor antigo; a rotina avisa o Sentry
    novos.update(
        fipe_codigo=preco.codigo_fipe,
        fipe_versao=atual("fipe_versao") or preco.modelo_nome[:120],
        fipe_ano_nome=atual("fipe_ano_nome") or preco.ano_nome[:30],
        fipe_situacao=S.OK,
        referencia_fipe_centavos=preco.valor_centavos,
        referencia_fipe_mes=g.mes,
        referencia_fipe_origem=OrigemFipe.FIPE,
    )
    return novos


def _resumo(v: Veiculo) -> dict[str, Any]:
    return {
        "situacao": v.fipe_situacao,
        "valor_centavos": v.referencia_fipe_centavos,
        "mes": v.referencia_fipe_mes.strftime("%Y-%m") if v.referencia_fipe_mes else None,
    }


def aplicar_referencias_fipe(referencia_mes: date) -> int:
    """Passo 5 da rotina (ADR 0038, item 6), no schema da empresa: casa os `sem_versao`, resolve
    os anos e copia do `public` valor, mês, versão e código. Sem pedido à API. Um evento de lote
    por aplicação (`veiculo.referencia_fipe_rotina`, ator Sistema, B-04) com os veículos que
    mudaram de situação, valor ou mês. Devolve quantos veículos mudaram."""
    veiculos = list(_na_rotina())
    if not veiculos:
        return 0
    guardados = _guardados(referencia_mes, veiculos)
    mudancas = []
    with transaction.atomic():
        for v in veiculos:
            novos = {
                c: valor for c, valor in _avancar(v, guardados).items() if getattr(v, c) != valor
            }
            if not novos:
                continue
            antes = _resumo(v)
            for campo, valor in novos.items():
                setattr(v, campo, valor)
            v.save(update_fields=[*novos, "atualizado_em"])
            depois = _resumo(v)
            if antes != depois:
                mudancas.append(
                    {"placa": placa_com_hifen(v.placa), "antes": antes, "depois": depois}
                )
        if mudancas:
            registrar_evento(
                "veiculo.referencia_fipe_rotina",
                CategoriaAuditoria.OPERACAO,
                objeto=getattr(connection, "tenant", None),  # a empresa (ADR 0038, item 9.4)
                depois={"mes": referencia_mes.strftime("%Y-%m"), "veiculos": mudancas},
                regra="VEN-01",
            )
    return len(mudancas)


# --- A representação ---


def _meses_de_atraso(mes: date, hoje: date) -> int:
    return (hoje.year * 12 + hoje.month) - (mes.year * 12 + mes.month)


def bloco_referencia_fipe(
    veiculo: Veiculo, pode_escolher: bool, hoje: date | None = None
) -> dict[str, Any]:
    """O bloco `referencia_fipe` da Frota e da ficha (contrato, "Referência FIPE"). Os textos
    são do produto (`VEN-01`); a tela mostra como vêm."""
    hoje = hoje or relogio.hoje()
    valor = veiculo.referencia_fipe_centavos
    origem = veiculo.referencia_fipe_origem if valor is not None else None
    if origem is None and valor is not None:
        origem = OrigemFipe.MANUAL  # o valor digitado antes da T-422
    mes = veiculo.referencia_fipe_mes if origem == OrigemFipe.FIPE else None
    if origem == OrigemFipe.FIPE and mes is not None:
        rotulo: str | None = f"Referência FIPE · {nome_do_mes(mes)}"
    else:
        rotulo = ROTULO_MANUAL if valor is not None else None
    situacao = veiculo.fipe_situacao
    aviso: str | None = None
    if situacao in (S.AGUARDANDO, S.SEM_VERSAO):
        aviso = CHEGA_DE_MADRUGADA
    elif situacao in AVISOS:
        aviso = AVISOS[S(situacao)][0 if pode_escolher else 1]
    elif situacao == S.OK and mes is not None and _meses_de_atraso(mes, hoje) >= 2:
        aviso = f"Esta referência é de {nome_do_mes(mes)} e não foi atualizada."
    return {
        "valor_centavos": valor,
        "mes": mes.strftime("%Y-%m") if mes else None,
        "rotulo": rotulo,
        "origem": origem,
        "situacao": situacao,
        "aviso": aviso,
        "versao": veiculo.fipe_versao or None,
        "codigo_fipe": veiculo.fipe_codigo or None,
        "ano": veiculo.fipe_ano_nome or None,
        "versoes": list(veiculo.fipe_versoes) if situacao == S.ESCOLHER_VERSAO else [],
    }
