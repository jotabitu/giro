"""Consultas da manutenção para os outros apps (ADR 0015).

O app ainda não tem as ordens de serviço (a tarefa da Manutenção cria o modelo). Até lá, as
leituras devolvem vazio, e quem as usa mostra "sem nenhuma".
"""

from collections.abc import Iterable


def concluidas_por_veiculo(veiculo_ids: Iterable[int]) -> dict[int, int]:
    """`{veiculo_id: n}` das ordens de serviço `concluida` de cada veículo, de qualquer tipo,
    desde o cadastro dele, sem as canceladas, numa consulta agrupada (`VEN-25`, "Revisões";
    ADR 0045, item 5). Veículo sem nenhuma não aparece.

    Sem o modelo de ordem de serviço (T-483: combinado com o Orquestrador em 01 dez 2026), nenhum
    veículo tem revisão: `{}`. Quando o modelo existir, é um `values("veiculo_id")
    .annotate(Count("id"))` com `status="concluida"`."""
    list(veiculo_ids)
    return {}
