"""Catálogo de planos (PLT-11): os textos de cada plano.

Desde a rodada de planos da T-525 (ADR 0047, item 4), os textos e o selo "Mais escolhido" são
campos do `Plano`, editados pelo Dono no painel (`Plano.descricao`, `inclui`, `a_mais` e
`destaque`). Aqui fica só o título do cartão da oferta e a leitura dos textos, usada na
`Compra-Planos`, na `Admin-Assinatura` (Mudar de plano, Comparar planos e o cartão do plano
acima, a `oferta`) e no painel. Cada plano só promete o que existe no sistema ou o que a equipe
Giro faz à mão (CA-ASS-20): quem escreve é o Dono, com a dica "Prometa só o que já existe no
Giro.".
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .models import Plano

TITULO_DA_OFERTA = "Precisa de mais veículos ou filiais?"


@dataclass(frozen=True)
class TextosDoPlano:
    # "O que inclui", na ordem em que o Dono escreveu.
    inclui: tuple[str, ...]
    # O que este plano tem e o plano de baixo não: os itens do cartão do plano acima.
    a_mais: tuple[str, ...]
    # A frase curta da `Compra-Planos`, abaixo do nome.
    descricao: str = ""


def textos(plano: "Plano") -> TextosDoPlano:
    """Os textos do plano; o plano sem textos não promete nada."""
    return TextosDoPlano(
        inclui=tuple(plano.inclui or ()),
        a_mais=tuple(plano.a_mais or ()),
        descricao=plano.descricao or "",
    )
