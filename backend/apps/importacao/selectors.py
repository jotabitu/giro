"""Consultas e representações da importação (docs/api/importacao.md, "Representação").

O suporte Giro vê as linhas de clientes resumidas (AUD-09): só nome, tipo, documento mascarado
e celular. O administrador vê a linha inteira. Os números da tela ("Prontas · 22", "Importar 56
clientes", "Frota passa de 86 para 108") saem daqui (IMP-11, IMP-14, IMP-16).
"""

import json
from datetime import datetime, timedelta
from typing import Any

from apps.filiais.models import Filial
from apps.plataforma.selectors import uso_do_plano
from comum import relogio
from comum.classificacao import mascarar_documento

from . import colunas
from .models import (
    EscolhaJaCadastrados,
    Importacao,
    LinhaImportacao,
    StatusImportacao,
    StatusLinha,
    TipoImportacao,
)

ANTERIORES = 20  # IMP-15: "Importações anteriores"
ABERTAS_NA_TELA = (  # a tela volta a elas (conferir, acompanhar)
    StatusImportacao.VALIDANDO,
    StatusImportacao.VALIDADA,
    StatusImportacao.IMPORTANDO,
    StatusImportacao.DESFAZENDO,
)
PRAZO_PARA_DESFAZER = timedelta(hours=24)  # IMP-15
FORA_DO_PRAZO = "Não dá mais para desfazer."
SEM_FILIAL = "Cadastre a filial antes de importar veículos."
A_GRAVAR = (StatusLinha.PRONTA, StatusLinha.ACIMA_DO_LIMITE)
ABERTAS = (StatusImportacao.VALIDADA, StatusImportacao.CONCLUIDA)
# Chaves internas da linha (linhas.py), que não voltam em `dados`.
_TIPO, _TIPO_PROPRIO, _PREENCHIDOS = "_tipo_veiculo", "_tipo_proprio", "_preenchidos"
_INTERNAS = (_TIPO, _TIPO_PROPRIO, _PREENCHIDOS)
_TIPOS_DE_VEICULO = ("moto", "carro")
SITUACAO = {
    StatusLinha.PRONTA: "pronto",
    StatusLinha.JA_CADASTRADO: "já é cliente",
    StatusLinha.IMPORTADA: "importado",
    StatusLinha.ACIMA_DO_LIMITE: "acima do limite",
    StatusLinha.IGNORADA: "ignorada",
    StatusLinha.DESFEITA: "desfeito",
}


def _chave_do_modelo(marca: str, modelo: str) -> str:
    from .linhas import chave_do_modelo  # linhas importa os apps donos; só na hora

    return chave_do_modelo(marca, modelo)


def valores(linha: LinhaImportacao, tipo: str) -> dict[str, str]:
    """Os valores por campo da linha (decifrados em clientes, ADR 0014), com as chaves de hoje
    também nas linhas guardadas antes da T-542 (`km` → `km_atual`, `documento` → `cpf_cnpj`)."""
    if tipo == TipoImportacao.CLIENTES:
        claro = linha.dados_cifrados_claro()
        guardados: dict[str, str] = dict(json.loads(claro)) if claro else {}
    else:
        guardados = dict(linha.dados)
    antigas = colunas.CHAVES_ANTIGAS[tipo]
    return {antigas.get(campo, campo): texto for campo, texto in guardados.items()}


def celulas_da_linha(linha: LinhaImportacao) -> list[str] | None:
    """As células que vieram na planilha (IMP-10). `None` antes da T-542."""
    claro = linha.celulas_claro()
    return list(json.loads(claro)) if claro else None


def anteriores(tipo: str | None) -> list[Importacao]:
    """IMP-15: a importação aberta do tipo (sendo conferida, importada ou desfeita) sempre
    vem, na frente; depois, as 20 mais recentes do histórico. A cancelada e a que falhou sem
    ter gravado nada ficam de fora: cada "Trocar" cria uma cancelada, e elas tomavam as vagas
    (conferência da T-542, D1)."""
    qs = Importacao.objects.select_related("filial_padrao").order_by("-enviada_em", "-id")
    if tipo in TipoImportacao.values:
        qs = qs.filter(tipo=tipo)
    abertas = list(qs.filter(status__in=ABERTAS_NA_TELA))
    historico = qs.exclude(status__in=ABERTAS_NA_TELA).exclude(
        status__in=(StatusImportacao.CANCELADA, StatusImportacao.FALHOU),
        importada_em__isnull=True,
    )
    return abertas + list(historico[:ANTERIORES])


def prazo_para_desfazer(importacao: Importacao) -> datetime | None:
    """24 horas a partir do primeiro "Importar" (IMP-15)."""
    if importacao.importada_em is None:
        return None
    return importacao.importada_em + PRAZO_PARA_DESFAZER


def _desfazer(importacao: Importacao) -> dict[str, Any]:
    ate = prazo_para_desfazer(importacao)
    no_prazo = ate is not None and relogio.agora() <= ate
    pode = (
        importacao.status == StatusImportacao.CONCLUIDA and no_prazo and importacao.importadas > 0
    )
    passou = ate is not None and not no_prazo and importacao.status == StatusImportacao.CONCLUIDA
    return {"pode": pode, "ate": ate, "motivo": FORA_DO_PRAZO if passou else None}


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def frase_do_desfazer(tipo: str, resultado: dict[str, Any]) -> str:
    """IMP-15: o que a lista escreve depois de "Desfeita:". "21 veículos saíram.", "3
    cadastros voltaram ao que eram.", "50 clientes saíram e 3 cadastros voltaram ao que eram."
    e, no fim, a `mensagem` de quem ficou (conferência da T-542, D3)."""
    sairam = int(resultado.get("sairam") or 0)
    completados = int(resultado.get("completados_desfeitos") or 0)
    veiculos = tipo == TipoImportacao.VEICULOS
    partes = []
    if sairam:
        if veiculos:
            partes.append(_plural(sairam, "veículo saiu", "veículos saíram"))
        else:
            partes.append(_plural(sairam, "cliente saiu", "clientes saíram"))
    if completados:
        partes.append(
            _plural(completados, "cadastro voltou ao que era", "cadastros voltaram ao que eram")
        )
    if not partes:
        partes.append("nenhum veículo saiu" if veiculos else "nenhum cliente saiu")
    frase = " e ".join(partes)
    frase = f"{frase[0].upper()}{frase[1:]}."
    mensagem = resultado.get("mensagem")
    return f"{frase} {mensagem}" if mensagem else frase


def _desfeita(importacao: Importacao) -> dict[str, Any] | None:
    resultado = importacao.resultado_desfazer
    if not resultado:
        return None
    return {
        **resultado,
        "frase": frase_do_desfazer(importacao.tipo, resultado),
        "por": importacao.desfeita_por_nome,
    }


def _plano(importacao: Importacao) -> dict[str, Any] | None:
    """IMP-03. Clientes não têm limite de plano: `null`."""
    if importacao.tipo != TipoImportacao.VEICULOS:
        return None
    uso = uso_do_plano()["veiculos"]
    limite = uso["limite"]
    cabem = None if limite is None else max(0, limite - uso["usado"])
    return {"usado": uso["usado"], "limite": limite, "cabem": cabem}


def _resumo(importacao: Importacao, plano: dict[str, Any] | None) -> dict[str, Any]:
    """IMP-14, "O que vai acontecer"."""
    if importacao.tipo == TipoImportacao.VEICULOS and plano is not None:
        a_importar = importacao.prontas + importacao.acima_do_limite
        cabem = plano["cabem"]
        entram = a_importar if cabem is None else min(a_importar, cabem)
        return {
            "a_importar": a_importar,
            "novos": a_importar,
            "ja_cadastrados": 0,
            "cnh_vencida": 0,
            "com_erro": importacao.com_erro,
            "frota_antes": plano["usado"],
            "frota_depois": plano["usado"] + entram,
            "limite": plano["limite"],
            "acima_do_limite": a_importar - entram,
        }
    completar = importacao.escolha_ja_cadastrados != EscolhaJaCadastrados.PULAR
    return {
        "a_importar": importacao.prontas + (importacao.ja_cadastrados if completar else 0),
        "novos": importacao.prontas,
        "ja_cadastrados": importacao.ja_cadastrados,
        "cnh_vencida": importacao.com_aviso,
        "com_erro": importacao.com_erro,
        "frota_antes": None,
        "frota_depois": None,
        "limite": None,
        "acima_do_limite": 0,
    }


def _colunas(importacao: Importacao, usuario: Any) -> dict[str, Any] | None:
    if importacao.colunas is None:
        return None
    pode = importacao.status == StatusImportacao.VALIDADA and importacao.importada_em is None
    resumida = importacao.tipo == TipoImportacao.CLIENTES and getattr(usuario, "e_suporte", False)
    return colunas.representacao(importacao.tipo, importacao.colunas, pode, resumida=resumida)


def _tipos(importacao: Importacao) -> list[dict[str, Any]] | None:
    """IMP-08: "Veículo de cada modelo", com os modelos das linhas a gravar que seguem o
    modelo. O modelo sem escolha começa em Moto. Só em veículos."""
    if importacao.tipo != TipoImportacao.VEICULOS:
        return None
    modelos: dict[str, dict[str, Any]] = {}
    if importacao.status in ABERTAS:
        for item in importacao.itens.filter(status__in=A_GRAVAR).order_by("numero"):
            if item.dados.get(_TIPO_PROPRIO) == "1":
                continue
            marca, modelo = str(item.dados.get("marca", "")), str(item.dados.get("modelo", ""))
            grupo = modelos.setdefault(
                _chave_do_modelo(marca, modelo),
                {"marca": marca, "modelo": modelo, "veiculos": 0, "tipo_veiculo": None},
            )
            grupo["veiculos"] += 1
            if grupo["tipo_veiculo"] is None and item.dados.get(_TIPO) in _TIPOS_DE_VEICULO:
                grupo["tipo_veiculo"] = item.dados[_TIPO]
    for grupo in modelos.values():
        grupo["tipo_veiculo"] = grupo["tipo_veiculo"] or "moto"
    return list(modelos.values())


def preparo(filial_id: int | None) -> dict[str, Any]:
    """IMP-08, antes do envio de veículos: a filial (a única ativa, ou a escolhida) e se dá para
    importar. Com mais de uma filial ativa, a tela pede "Filial dos veículos"."""
    ativas = list(Filial.ativos.order_by("nome", "id"))
    filial = ativas[0] if len(ativas) == 1 else None
    if filial_id is not None:
        filial = next((f for f in ativas if f.pk == filial_id), filial)
    return {
        "filiais": [{"id": f.pk, "nome": f.nome} for f in ativas],
        "pede_filial": len(ativas) > 1,
        "filial": {"id": filial.pk, "nome": filial.nome} if filial else None,
        "pode_importar": bool(ativas),
        "motivo": None if ativas else SEM_FILIAL,
    }


def representacao(importacao: Importacao, usuario: Any = None) -> dict[str, Any]:
    filial = importacao.filial_padrao
    plano = _plano(importacao)
    clientes = importacao.tipo == TipoImportacao.CLIENTES
    return {
        "id": importacao.pk,
        "tipo": importacao.tipo,
        "arquivo": _arquivo(importacao, usuario),
        "status": importacao.status,
        "origem": importacao.origem,
        "filial_padrao": {"id": filial.pk, "nome": filial.nome} if filial else None,
        "colunas": _colunas(importacao, usuario),
        "contagens": {
            "linhas": importacao.linhas,
            "prontas": importacao.prontas,
            "com_erro": importacao.com_erro,
            "ja_cadastrados": importacao.ja_cadastrados,
            "com_aviso": importacao.com_aviso,
            "para_ver": importacao.com_erro + importacao.ja_cadastrados,
            "importadas": importacao.importadas,
            "acima_do_limite": importacao.acima_do_limite,
            "ignoradas": importacao.ignoradas,
            "desfeitas": importacao.desfeitas,
        },
        "ja_cadastrados": (importacao.escolha_ja_cadastrados or "completar") if clientes else None,
        "resumo": _resumo(importacao, plano),
        "plano": plano,
        "tipos": _tipos(importacao),
        "aviso": importacao.aviso,
        "desfazer": _desfazer(importacao),
        "desfeita": _desfeita(importacao),
        "enviada_por": importacao.enviada_por_nome,
        "enviada_em": importacao.enviada_em,
        "importada_em": importacao.importada_em,
        "concluida_em": importacao.concluida_em,
        "apagar_em": importacao.apagar_em,
    }


def _resumidos(dados: dict[str, str]) -> dict[str, str]:
    """AUD-09: o que o suporte vê de uma linha de cliente."""
    return {
        "nome": dados.get("nome", ""),
        "tipo": dados.get("tipo", ""),
        "documento_mascarado": mascarar_documento(dados["cpf_cnpj"])
        if dados.get("cpf_cnpj")
        else "",
        "celular": dados.get("celular", ""),
    }


def _com_resumo(erro: dict[str, str], tipo: str) -> dict[str, str]:
    """O erro guardado antes da T-542 ganha a forma curta e a chave de hoje do campo."""
    campo = colunas.CHAVES_ANTIGAS[tipo].get(erro.get("campo", ""), erro.get("campo", ""))
    if erro.get("resumo"):
        return {**erro, "campo": campo}
    mensagem = erro.get("mensagem", "")
    sigla = len(mensagem) > 1 and mensagem[1].isupper()
    resumo = mensagem if sigla else mensagem[:1].lower() + mensagem[1:]
    return {**erro, "campo": campo, "resumo": resumo}


def _situacao(item: LinhaImportacao, erros: list[dict[str, str]]) -> str:
    """IMP-11: o que a tela escreve na linha."""
    if item.status == StatusLinha.COM_ERRO and erros:
        return erros[0]["resumo"]
    if item.status == StatusLinha.PRONTA and item.avisos:
        return str(item.avisos[0]["mensagem"])
    return SITUACAO.get(StatusLinha(item.status), "pronto")


def linha(item: LinhaImportacao, tipo: str, usuario: Any) -> dict[str, Any]:
    dados = valores(item, tipo)
    if tipo == TipoImportacao.CLIENTES and getattr(usuario, "e_suporte", False):
        dados = _resumidos(dados)
    escolhido = dados.get(_TIPO, "")
    tipo_da_linha = {
        "tipo_veiculo": escolhido if escolhido in _TIPOS_DE_VEICULO else "moto",
        "tipo_proprio": dados.get(_TIPO_PROPRIO) == "1",
    }
    dados = {coluna: texto for coluna, texto in dados.items() if coluna not in _INTERNAS}
    erros = [_com_resumo(e, tipo) for e in item.erros or []]
    return {
        "numero": item.numero,
        "status": item.status,
        "situacao": _situacao(item, erros),
        "dados": dados,
        **(tipo_da_linha if tipo == TipoImportacao.VEICULOS else {}),
        "erros": erros,
        "avisos": item.avisos or [],
        "objeto": {"tipo": item.objeto_tipo, "id": item.objeto_id} if item.objeto_id else None,
    }


def nome_generico(importacao: Importacao) -> str:
    """O nome de arquivo que não identifica ninguém: "planilha de clientes.csv"."""
    nome = importacao.arquivo_nome
    extensao = nome.rsplit(".", 1)[-1].lower() if "." in nome else "csv"
    return f"planilha de {importacao.tipo}.{extensao}"


def _arquivo(importacao: Importacao, usuario: Any) -> str:
    """Segurança no #907 (médio 2): o nome do arquivo de clientes pode trazer o nome de uma
    pessoa; o suporte vê o nome genérico (AUD-09)."""
    if importacao.tipo == TipoImportacao.CLIENTES and getattr(usuario, "e_suporte", False):
        return nome_generico(importacao)
    return importacao.arquivo_nome
