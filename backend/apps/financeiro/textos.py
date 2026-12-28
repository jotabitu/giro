"""Textos da auditoria das contas a receber (AUD-01, D4 da QA na T-543): "Registrou o pagamento
da parcela 1 de 104 da LOC-2871", em vez de "Registrou o pagamento da conta a receber", que não
diz qual conta. Registrados no `ready()` por `comum.auditoria.registrar_formatador`.

O evento não guarda a origem nem a parcela; elas vêm da própria conta, uma consulta por
requisição para todos os eventos da página (`apoio`). Sem o nome do cliente (AUD-01)."""

from typing import Any

from comum.auditoria import Texto
from comum.dinheiro import formatar_reais

from .models import FormaPagamento, TipoConta


def _conta(evento: Any, apoio: dict[str, Any]) -> dict[str, Any]:
    if evento.objeto_id is None:
        return {}
    contas: dict[int, dict[str, Any]] = apoio.setdefault("contas_a_receber", {})
    if evento.objeto_id not in contas:
        from .models import ContaReceber

        # A locação cancelada cancela as 105 contas de uma vez: a primeira traz as da origem.
        origem = (
            ContaReceber.objects.filter(pk=evento.objeto_id)
            .values_list("origem_tipo", "origem_id")
            .first()
        )
        if origem is None:
            contas[evento.objeto_id] = {}
            return {}
        for conta in ContaReceber.objects.filter(origem_tipo=origem[0], origem_id=origem[1]).values(
            "pk", "tipo", "numero_parcela", "total_parcelas", "origem_codigo", "valor_centavos"
        ):
            contas[conta["pk"]] = conta
    return contas.get(evento.objeto_id) or {}


def _qual(conta: dict[str, Any]) -> str:
    """ "a parcela 1 de 104 da LOC-2871", "a entrada da VEN-0017", "a caução da LOC-2871"."""
    if not conta:
        return "a conta a receber"
    tipo = conta.get("tipo") or ""
    if tipo == TipoConta.PARCELA and conta.get("numero_parcela"):
        qual = f"a parcela {conta['numero_parcela']}"
        if conta.get("total_parcelas"):
            qual += f" de {conta['total_parcelas']}"
    elif tipo in TipoConta.values:
        qual = f"a {TipoConta(tipo).label.lower()}"
    else:
        qual = "a conta"
    origem = conta.get("origem_codigo") or ""
    return f"{qual} da {origem}" if origem else qual


def pagar(evento: Any, apoio: dict[str, Any]) -> Texto:
    """ "Registrou o pagamento da parcela 1 de 104 da LOC-2871", "R$ 191,01 · Pix"."""
    conta = _conta(evento, apoio)
    forma = str((evento.depois or {}).get("forma") or "")
    partes = [
        formatar_reais(conta["valor_centavos"]) if conta.get("valor_centavos") else "",
        FormaPagamento(forma).label if forma in FormaPagamento.values else "",
    ]
    return Texto(f"Registrou o pagamento d{_qual(conta)}", " · ".join(p for p in partes if p))


def cancelar(evento: Any, apoio: dict[str, Any]) -> Texto:
    """ "Cancelou a parcela 1 de 104 da LOC-2872", com o motivo ("Locação cancelada")."""
    return Texto(f"Cancelou {_qual(_conta(evento, apoio))}", evento.motivo or "")


def registrar() -> None:
    from comum.auditoria import registrar_formatador

    registrar_formatador("conta_receber.pagar", pagar)
    registrar_formatador("conta_receber.cancelar", cancelar)
