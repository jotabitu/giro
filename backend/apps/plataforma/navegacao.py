"""Menu do painel da plataforma (`plataforma.md`, "Menu: `navegacao` em `GET auth/eu/`").

A API manda o menu pronto, como o `eu` da empresa: um item vem com a permissão da pessoa
(`PLT-09`) e com a tela entregue (`GIRO_TELAS_PLATAFORMA`); nunca desabilitado, e grupo vazio
não vem. Sem o item "Suporte": não há chamados no Giro (`PLT-07`). Os contadores andam com o
menu: `contadores` só traz as chaves dos itens que a pessoa recebeu.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.core.cache import cache

from comum import relogio

from .permissoes import pode

CACHE_DOS_CONTADORES = 60  # segundos, por função


@dataclass(frozen=True)
class Item:
    chave: str
    rotulo: str
    quem_ve: Callable[[str], bool]
    contador: str | None = None


def _todas(funcao: str) -> bool:
    return bool(funcao)


def _com(permissao: str) -> Callable[[str], bool]:
    return lambda funcao: pode(funcao)[permissao]


def _so_o_dono(funcao: str) -> bool:
    return funcao == "dono"


# Na ordem do menu novo das telas da T-409. Os itens das levas 2 a 4 entram com o contrato delas.
MENU: list[tuple[str | None, list[Item]]] = [
    (
        None,
        [
            Item("visao_geral", "Visão geral", _todas),
            Item("empresas", "Empresas", _com("ver_empresas"), "empresas"),
            # PLT-10, "Quem vê": Dono e Financeiro (T-525 leva 2).
            Item(
                "cancelamentos",
                "Cancelamentos",
                _com("cobranca_e_faturas"),
                "cancelamentos",
            ),
            # PLT-24 (T-543): as quatro funções; o contador são as em andamento e em revisão.
            Item("demandas", "Demandas do Giro", _com("demandas"), "demandas"),
        ],
    ),
    (
        "Finanças",
        [
            Item(
                "cobranca",
                "Cobrança das assinaturas",
                _com("cobranca_e_faturas"),
                "cobranca",
            )
        ],
    ),
    (
        "Configurar",
        [
            # PLT-09, PLT-21: só o Dono (rodada de planos da T-525), sem contador.
            Item("planos", "Planos e preços", _com("planos_e_precos")),
            Item("equipe", "Equipe interna", _com("equipe_interna")),
            Item("auditoria", "Auditoria de acessos", _so_o_dono),
        ],
    ),
]


def _itens(funcao: str) -> list[tuple[str | None, list[Item]]]:
    telas = set(settings.GIRO_TELAS_PLATAFORMA)
    grupos = []
    for grupo, itens in MENU:
        visiveis = [i for i in itens if i.chave in telas and i.quem_ve(funcao)]
        if visiveis:
            grupos.append((grupo, visiveis))
    return grupos


def navegacao(funcao: str) -> dict[str, Any]:
    return {
        "inicio": {"rota": "/"},  # adendo de 07 dez 2026 à ADR 0046: painel na raiz
        "menu": [
            {
                "grupo": grupo,
                "itens": [
                    {"chave": i.chave, "rotulo": i.rotulo, "contador": i.contador} for i in itens
                ],
            }
            for grupo, itens in _itens(funcao)
        ],
    }


def _contar(chave: str) -> int:
    from .selectors import contagens_das_empresas

    if chave == "empresas":
        return int(contagens_das_empresas()["todas"])
    if chave == "cancelamentos":  # T-525 leva 2: o `contagens.saindo` de `GET empresas/`
        return int(contagens_das_empresas()["saindo"])
    if chave == "cobranca":  # T-525 leva 2: o `resumo.atrasadas` de `GET faturas/`
        from .cobranca import quantas_atrasadas

        return quantas_atrasadas()
    if chave == "demandas":
        from .demandas import contar_em_andamento

        return contar_em_andamento()
    raise ValueError(f"Contador sem cálculo: {chave}")


def contadores(funcao: str) -> dict[str, Any]:
    """`GET /api/plataforma/contadores/`, com cache de até 60 segundos por função."""
    chave_do_cache = f"plataforma:contadores:{funcao}"
    guardado = cache.get(chave_do_cache)
    if isinstance(guardado, dict):
        return guardado
    chaves = [i.contador for _, itens in _itens(funcao) for i in itens if i.contador]
    resposta = {"contadores": {c: _contar(c) for c in chaves}, "atualizado_em": relogio.agora()}
    cache.set(chave_do_cache, resposta, CACHE_DOS_CONTADORES)
    return resposta
