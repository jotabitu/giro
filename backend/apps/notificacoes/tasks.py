"""Tarefas automáticas de `notificacoes` (ADR 0012), no fuso `America/Sao_Paulo`."""

from typing import Any

from celery import shared_task

from comum import relogio
from comum.tarefas import para_cada_empresa, tarefa_de_empresa


@shared_task(name="aut_20_resumo_do_dia")
@tarefa_de_empresa
def aut_20_resumo_do_dia(schema_name: str) -> int:
    """AUT-20, às 19:00: o resumo do dia por e-mail a quem ligou a chave (USR-17). Execução
    perdida não manda depois: a tarefa usa o dia de hoje."""
    from .services import mandar_resumo_do_dia as mandar

    return mandar(relogio.hoje())


@shared_task(name="aut_20_resumo_do_dia_de_todas")
def aut_20_resumo_do_dia_de_todas(**_: Any) -> int:
    """Chamada pelo Beat: uma tarefa por empresa que opera."""
    return para_cada_empresa(aut_20_resumo_do_dia)
