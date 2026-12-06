"""Textos prontos da auditoria para as ações da empresa. Registrados no `ready()` por
`comum.auditoria.registrar_formatador`, como os de `locacoes` e `veiculos`.
"""

from typing import Any

from comum.auditoria import Texto

LOCACAO_COMPRA = "Locação com intenção de compra"


def _posicao(ligada: object) -> str:
    return "ligada" if ligada else "desligada"


def mudar_locacao_compra(evento: Any, _: dict[str, Any]) -> Texto:
    """LOC-18, CA-523-12 e 13 (T-524): "Locação com intenção de compra desligada", o mesmo texto
    do aviso e do cartão, e o detalhe "De ligada para desligada" (ou o contrário)."""
    antes = (evento.antes or {}).get("locacao_compra_ligada")
    depois = (evento.depois or {}).get("locacao_compra_ligada")
    return Texto(
        f"{LOCACAO_COMPRA} {_posicao(depois)}",
        f"De {_posicao(antes)} para {_posicao(depois)}",
    )
