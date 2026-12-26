"""Textos da auditoria dos contratos (AUD-01, D4 da QA na T-543): "Contrato da VEN-0177 enviado
para assinatura", em vez do rótulo cru "Contrato: enviado". Registrados no `ready()` por
`comum.auditoria.registrar_formatador`.

O evento do contrato não guarda o código da origem (só o que mudou); ele vem do próprio contrato,
uma consulta por requisição para todos os eventos da página (`apoio`)."""

from typing import Any

from comum.auditoria import Texto

CANAIS = {
    "copiado": "link entregue por cópia",
    "whatsapp_email": "link enviado por WhatsApp ou e-mail",
}
MESMO_IP = "Assinado do mesmo IP de quem copiou o link"


def _da_origem(evento: Any, apoio: dict[str, Any]) -> str:
    """O trecho " da VEN-0177", ou vazio quando o contrato não é achado."""
    if evento.objeto_id is None:
        return ""
    codigos: dict[int, str] = apoio.setdefault("contratos_origem", {})
    if evento.objeto_id not in codigos:
        from .models import Contrato

        codigos.update(
            Contrato._base_manager.filter(pk=evento.objeto_id).values_list("pk", "origem_codigo")
        )
    codigo = codigos.get(evento.objeto_id) or ""
    return f" da {codigo}" if codigo else ""


def _enviado(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(f"Contrato{_da_origem(evento, apoio)} enviado para assinatura", evento.motivo)


def _assinado(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(f"O cliente assinou o contrato{_da_origem(evento, apoio)}")


def _canal_da_assinatura(evento: Any, apoio: dict[str, Any]) -> Texto:
    """LOC-15 (T-411): por onde chegou o link da assinatura."""
    depois = evento.depois or {}
    canal = CANAIS.get(str(depois.get("token_assinatura_canal", "")), "canal não informado")
    detalhe = MESMO_IP if depois.get("mesmo_ip_de_quem_copiou") else ""
    return Texto(f"Assinatura do contrato{_da_origem(evento, apoio)}: {canal}", detalhe)


FORMATADORES = {
    "contrato.enviado": _enviado,
    "contrato.assinado": _assinado,
    "contratos.contrato_assinado": _canal_da_assinatura,
}


def registrar() -> None:
    from comum.auditoria import registrar_formatador

    for acao, funcao in FORMATADORES.items():
        registrar_formatador(acao, funcao)
