"""Conferência diária das filiais excluídas (FIL-07, B-3 da Segurança no #855).

Roda os contadores `uso_<tipo>` sobre as filiais excluídas de cada empresa. Contador acima de 0
quer dizer que um registro gravado na janela da corrida (desativar e excluir entre a leitura da
filial ativa e o `INSERT`, `docs/api/filiais.md`) aponta para uma filial que não aparece em lugar
nenhum: vai ao Sentry, sem dado pessoal, para a equipe Giro conferir. Não muda nada.
"""

import logging
from typing import Any

from celery import shared_task

from comum.tarefas import para_cada_empresa, tarefa_de_empresa

from . import exclusao
from .models import Filial

logger = logging.getLogger(__name__)


def conferir_excluidas(schema_name: str) -> list[dict[str, Any]]:
    """As excluídas com uso, `[{filial_id, uso}]`, já mandadas ao Sentry."""
    achadas = []
    # Só a conferência abre as excluídas (B-1 da Segurança no #855).
    for filial_id in Filial.todas.filter(excluido_em__isnull=False).values_list("pk", flat=True):
        contados = exclusao.contagem(filial_id)
        uso = [tipo for tipo, quantos in contados.items() if quantos > 0]
        if uso:
            achadas.append({"filial_id": filial_id, "uso": uso})
            logger.error(
                "filial_excluida_com_uso: empresa=%s filial_id=%s uso=%s",
                schema_name,
                filial_id,
                ",".join(uso),
                extra={"empresa": schema_name, "filial_id": filial_id, "uso": uso},
            )
    return achadas


@shared_task(name="filiais.conferir_filiais_excluidas")
@tarefa_de_empresa
def conferir_filiais_excluidas(schema_name: str) -> int:
    return len(conferir_excluidas(schema_name))


@shared_task(name="filiais.conferir_filiais_excluidas_de_todas")
def conferir_filiais_excluidas_de_todas(**_: Any) -> int:
    """Chamada pelo Beat, uma vez por dia: uma tarefa por empresa que opera."""
    return para_cada_empresa(conferir_filiais_excluidas)
