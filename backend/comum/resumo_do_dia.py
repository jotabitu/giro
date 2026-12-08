"""Porta do resumo do dia (AUT-20): `notificacoes` manda o e-mail, e quem monta os números é
`relatorios`, que já lê os selectors dos apps donos (ADR 0011, ADR 0015). `relatorios` registra
a montagem no `ready()`; `notificacoes` só chama `montar`.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class Resumo:
    """O e-mail pronto de uma pessoa. `tem_movimento`: algum número do dia diferente de zero
    (leitura do Produto no #861); sem movimento, o e-mail não sai."""

    assunto: str
    linhas: list[str]
    tem_movimento: bool


_montar: Callable[[Any, date], Resumo | None] | None = None


def registrar(funcao: Callable[[Any, date], Resumo | None]) -> None:
    global _montar
    _montar = funcao


def montar(usuario: Any, dia: date) -> Resumo | None:
    """`None` para quem o perfil não recebe o resumo. Sem montagem registrada, falha na hora."""
    if _montar is None:
        raise RuntimeError("Resumo do dia sem montagem registrada (app relatorios)")
    return _montar(usuario, dia)
