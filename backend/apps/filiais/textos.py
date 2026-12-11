"""Textos da auditoria das filiais."""

from typing import Any

from comum.auditoria import Texto


def excluir(evento: Any, _: dict[str, Any]) -> Texto:
    """FIL-07: "Excluiu a filial", "Filial Messejana" (o nome guardado no evento: a busca acha o
    evento mesmo depois de outra filial ser criada com ele)."""
    return Texto("Excluiu a filial", str(evento.antes.get("nome") or ""))
