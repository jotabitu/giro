"""Consultas e representações da importação (docs/api/importacao.md, "Representação").

O suporte Giro vê as linhas de clientes resumidas (AUD-09): só nome, tipo, documento mascarado
e celular. O administrador vê a linha inteira.
"""

import json
from datetime import timedelta
from typing import Any

from django.db.models import QuerySet

from apps.filiais.models import Filial
from apps.plataforma.selectors import uso_do_plano
from comum import relogio
from comum.classificacao import mascarar_documento

from . import linhas
from .models import Importacao, LinhaImportacao, StatusImportacao, StatusLinha, TipoImportacao

DIAS_DA_LISTA = 30
FILTROS_DE_LINHA = (
    StatusLinha.COM_ERRO,
    StatusLinha.PRONTA,
    StatusLinha.IMPORTADA,
    StatusLinha.ACIMA_DO_LIMITE,
)


SEM_FILIAL = "Cadastre a filial antes de importar veículos."
A_GRAVAR = (StatusLinha.PRONTA, StatusLinha.ACIMA_DO_LIMITE)
ABERTAS = (StatusImportacao.VALIDADA, StatusImportacao.CONCLUIDA)


def valores(linha: LinhaImportacao, tipo: str) -> dict[str, str]:
    """Os textos das células da linha (decifrados em clientes, ADR 0014)."""
    if tipo == TipoImportacao.CLIENTES:
        claro = linha.dados_cifrados_claro()
        return dict(json.loads(claro)) if claro else {}
    return dict(linha.dados)


def recentes() -> QuerySet[Importacao]:
    desde = relogio.agora() - timedelta(days=DIAS_DA_LISTA)
    return Importacao.objects.filter(enviada_em__gte=desde).select_related("filial_padrao")


def _plano(importacao: Importacao) -> dict[str, Any] | None:
    """IMP-03. Clientes não têm limite de plano: `null`."""
    if importacao.tipo != TipoImportacao.VEICULOS:
        return None
    uso = uso_do_plano()["veiculos"]
    limite = uso["limite"]
    cabem = None if limite is None else max(0, limite - uso["usado"])
    return {"usado": uso["usado"], "limite": limite, "cabem": cabem}


def _tipos(importacao: Importacao) -> list[dict[str, Any]] | None:
    """IMP-08: "Veículo de cada modelo", com os modelos das linhas a gravar que seguem o
    modelo. O modelo sem escolha começa em Moto. Só em veículos."""
    if importacao.tipo != TipoImportacao.VEICULOS:
        return None
    modelos: dict[str, dict[str, Any]] = {}
    if importacao.status in ABERTAS:
        for item in importacao.itens.filter(status__in=A_GRAVAR).order_by("numero"):
            if item.dados.get(linhas.TIPO_PROPRIO) == "1":
                continue
            marca, modelo = str(item.dados.get("marca", "")), str(item.dados.get("modelo", ""))
            grupo = modelos.setdefault(
                linhas.chave_do_modelo(marca, modelo),
                {"marca": marca, "modelo": modelo, "veiculos": 0, "tipo_veiculo": None},
            )
            grupo["veiculos"] += 1
            if grupo["tipo_veiculo"] is None and linhas.tipo_valido(item.dados.get(linhas.TIPO)):
                grupo["tipo_veiculo"] = item.dados[linhas.TIPO]
    for grupo in modelos.values():
        grupo["tipo_veiculo"] = grupo["tipo_veiculo"] or linhas.TIPO_INICIAL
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


def representacao(importacao: Importacao) -> dict[str, Any]:
    filial = importacao.filial_padrao
    return {
        "id": importacao.pk,
        "tipo": importacao.tipo,
        "arquivo": importacao.arquivo_nome,
        "status": importacao.status,
        "filial_padrao": {"id": filial.pk, "nome": filial.nome} if filial else None,
        "contagens": {
            "linhas": importacao.linhas,
            "prontas": importacao.prontas,
            "com_erro": importacao.com_erro,
            "importadas": importacao.importadas,
            "acima_do_limite": importacao.acima_do_limite,
        },
        "plano": _plano(importacao),
        "tipos": _tipos(importacao),
        "aviso": importacao.aviso,
        "enviada_por": importacao.enviada_por_nome,
        "enviada_em": importacao.enviada_em,
        "concluida_em": importacao.concluida_em,
        "apagar_em": importacao.apagar_em,
    }


def _resumidos(dados: dict[str, str]) -> dict[str, str]:
    """AUD-09: o que o suporte vê de uma linha de cliente."""
    return {
        "nome": dados.get("nome", ""),
        "tipo": dados.get("tipo", ""),
        "documento_mascarado": mascarar_documento(dados["documento"])
        if dados.get("documento")
        else "",
        "celular": dados.get("celular", ""),
    }


def linha(item: LinhaImportacao, tipo: str, usuario: Any) -> dict[str, Any]:
    dados = valores(item, tipo)
    if tipo == TipoImportacao.CLIENTES and getattr(usuario, "e_suporte", False):
        dados = _resumidos(dados)
    tipo_da_linha = {
        "tipo_veiculo": linhas.tipo_da_linha(dados),
        "tipo_proprio": dados.get(linhas.TIPO_PROPRIO) == "1",
    }
    dados = {coluna: texto for coluna, texto in dados.items() if coluna not in linhas.INTERNAS}
    return {
        "numero": item.numero,
        "status": item.status,
        "dados": dados,
        **(tipo_da_linha if tipo == TipoImportacao.VEICULOS else {}),
        "erros": item.erros,
        "objeto": {"tipo": item.objeto_tipo, "id": item.objeto_id} if item.objeto_id else None,
    }
