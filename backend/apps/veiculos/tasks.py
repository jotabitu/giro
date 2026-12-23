"""Tarefas automáticas de `veiculos` (ADR 0012), no fuso `America/Sao_Paulo`."""

from typing import Any

from celery import shared_task

from comum import relogio
from comum.tarefas import para_cada_empresa, tarefa_de_empresa


@shared_task(name="aut_06_vencimento_de_documentos")
@tarefa_de_empresa
def aut_06_vencimento_de_documentos(schema_name: str) -> dict[str, int]:
    """AUT-06 às 07:00: alerta 30 dias antes e aplica VEI-03 no dia. Idempotente."""
    from .services import aplicar_vencimento_de_documentos

    return aplicar_vencimento_de_documentos(relogio.hoje())


@shared_task(name="aut_06_vencimento_de_documentos_de_todas")
def aut_06_vencimento_de_documentos_de_todas(**_: Any) -> int:
    """Chamada pelo Beat: uma tarefa por empresa que opera."""
    return para_cada_empresa(aut_06_vencimento_de_documentos)


@shared_task(name="consolidar_precos_agendados")
@tarefa_de_empresa
def consolidar_precos_agendados(schema_name: str) -> dict[str, int]:
    """VEI-12 (ADR 0041, item 1), às 00:05: o preço agendado vencido vira o vigente, com
    histórico e auditoria do Sistema. Idempotente; a leitura por data já usa o preço certo."""
    from .services import consolidar_precos_agendados as consolidar

    return consolidar(relogio.hoje())


@shared_task(name="consolidar_precos_agendados_de_todas")
def consolidar_precos_agendados_de_todas(**_: Any) -> int:
    """Chamada pelo Beat: uma tarefa por empresa que opera."""
    return para_cada_empresa(consolidar_precos_agendados)


@shared_task(name="gerar_variantes_da_foto")
@tarefa_de_empresa
def gerar_variantes_da_foto(schema_name: str, foto_id: int) -> bool:
    """ADR 0045, item 8 (T-483): as variantes da foto da galeria para a vitrine pública, sem
    metadados. Disparada depois do commit do envio, da troca, do "No site" e do destaque.
    Idempotente: a foto que já tem as variantes não muda."""
    from .fotos import gerar_da_foto

    return gerar_da_foto(foto_id)


# --- Referência FIPE (T-422, ADR 0038, item 6) ---


@shared_task(name="fipe_rodada_do_dia", soft_time_limit=60 * 60, time_limit=65 * 60)
def fipe_rodada_do_dia(**_: Any) -> dict[str, Any]:
    """Beat, às 04:30, no `public`: os passos 1 a 4 e 6 da ADR 0038, item 6, com trava no cache
    do `public`. Teto de duração (B-02): 60 min, e a trava vence em 70."""
    from .rotina_fipe import rodada_do_dia

    return rodada_do_dia()


@shared_task(name="fipe_aplicar_referencias")
@tarefa_de_empresa
def fipe_aplicar_referencias(schema_name: str, referencia_mes: str) -> int:
    """Passo 5, por empresa: copia do `public` o que a rodada trouxe. Idempotente."""
    from datetime import date

    from .fipe import aplicar_referencias_fipe

    return aplicar_referencias_fipe(date.fromisoformat(referencia_mes))
