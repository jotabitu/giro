"""Textos da auditoria das vistorias (AUD-01, D4 da QA na T-543): "Iniciou a vistoria de saída
da LOC-2871", em vez do rótulo cru "Vistoria: iniciar saida". Registrados no `ready()` por
`comum.auditoria.registrar_formatador`.

O evento não guarda a locação nem a placa; elas vêm da própria vistoria, uma consulta por
requisição para todos os eventos da página (`apoio`)."""

from typing import Any

from comum.auditoria import Texto
from comum.documentos import placa_com_hifen

VERBOS = {"iniciar": "Iniciou", "concluir": "Concluiu"}
TIPOS = {"saida": "de saída", "devolucao": "de devolução"}
ACOES = tuple(f"vistoria.{verbo}_{tipo}" for verbo in VERBOS for tipo in TIPOS)


def _da_vistoria(evento: Any, apoio: dict[str, Any]) -> tuple[str, str]:
    """O código da locação e a placa com hífen, ou vazios quando a vistoria não é achada."""
    if evento.objeto_id is None:
        return "", ""
    vistorias: dict[int, tuple[str, str]] = apoio.setdefault("vistorias_locacao_placa", {})
    if evento.objeto_id not in vistorias:
        from .models import Vistoria

        for pk, codigo, placa in Vistoria.objects.filter(pk=evento.objeto_id).values_list(
            "pk", "locacao__codigo", "veiculo__placa"
        ):
            vistorias[pk] = (codigo or "", placa_com_hifen(placa) if placa else "")
    return vistorias.get(evento.objeto_id, ("", ""))


def vistoria(evento: Any, apoio: dict[str, Any]) -> Texto:
    """ "Iniciou a vistoria de saída da LOC-2871", com a placa no detalhe ("SAK-1D39")."""
    verbo, _, tipo = evento.acao.removeprefix("vistoria.").partition("_")
    codigo, placa = _da_vistoria(evento, apoio)
    resumo = f"{VERBOS[verbo]} a vistoria {TIPOS[tipo]}"
    return Texto(f"{resumo} da {codigo}" if codigo else resumo, placa)


def registrar() -> None:
    from comum.auditoria import registrar_formatador

    registrar_formatador(ACOES, vistoria)
