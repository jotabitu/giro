"""Textos prontos da auditoria para as ações de `vendas` (`VEN-11`, T-420; A5 da conferência
de 13 nov 2026). Registrados no `ready()` por `comum.auditoria.registrar_formatador`.
"""

from collections.abc import Callable
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from comum.auditoria import Texto

from .models import Venda


def _codigo(evento: Any) -> str:
    return f" {evento.objeto_codigo}" if evento.objeto_codigo else ""


def criar_da_quitacao(evento: Any, _: dict[str, Any]) -> Texto:
    """ "Criou a venda VEN-0003 da quitação", "Quitação da LOC-2877" (a descrição da venda)."""
    depois = evento.depois or {}
    descricao = depois.get("descricao") if isinstance(depois.get("descricao"), str) else ""
    if not descricao and evento.objeto_id is not None:
        achada = Venda.objects.filter(pk=evento.objeto_id).values_list("descricao", flat=True)
        descricao = achada.first() or ""
    return Texto(f"Criou a venda{_codigo(evento)} da quitação", str(descricao or evento.motivo))


def _descricao(evento: Any) -> str:
    depois = evento.depois or {}
    descricao = depois.get("descricao") if isinstance(depois.get("descricao"), str) else ""
    if not descricao and evento.objeto_id is not None:
        achada = Venda.objects.filter(pk=evento.objeto_id).values_list("descricao", flat=True)
        descricao = achada.first() or ""
    return str(descricao or "")


def criar_da_locacao(evento: Any, _: dict[str, Any]) -> Texto:
    """VEN-29: "Criou a venda VEN-0179 da locação com compra", "Locação com compra da LOC-2910"."""
    return Texto(f"Criou a venda{_codigo(evento)} da locação com compra", _descricao(evento))


def quitacao_da_locacao(evento: Any, _: dict[str, Any]) -> Texto:
    """VEN-29: "Registrou a quitação na VEN-0179", "Locação com compra da LOC-2910"."""
    return Texto(f"Registrou a quitação na{_codigo(evento) or ' venda'}", _descricao(evento))


def cancelar_da_locacao(evento: Any, _: dict[str, Any]) -> Texto:
    """VEN-29: "Cancelou a VEN-0179", "Locação LOC-2910 encerrada antes da quitação"."""
    return Texto(f"Cancelou a{_codigo(evento) or ' venda'}", str(evento.motivo or ""))


def registrar_transferencia(evento: Any, _: dict[str, Any]) -> Texto:
    """ "Registrou a transferência no Detran da VEN-0003", "Feita em 13/11/2026"."""
    feita = (evento.depois or {}).get("transferencia_feita_em")
    detalhe = ""
    if isinstance(feita, str):
        try:
            detalhe = f"Feita em {date.fromisoformat(feita[:10]):%d/%m/%Y}"
        except ValueError:
            detalhe = ""
    return Texto(f"Registrou a transferência no Detran da{_codigo(evento) or ' venda'}", detalhe)


# --- Fluxo da venda de balcão (VEN-13, T-502) ---

ROTULOS = {
    "interessado": "Interessado",
    "proposta": "Proposta enviada",
    "negociacao": "Em negociação",
    "aguardando_aprovacao": "Aguardando gerente",
}


def _da(evento: Any) -> str:
    return f"da{_codigo(evento) or ' venda'}"


def _pct(evento: Any) -> str:
    pct = (evento.depois or {}).get("desconto_pct")
    if pct in (None, ""):
        return ""
    try:
        return f"{Decimal(str(pct)):.2f}%".replace(".", ",")
    except (InvalidOperation, ValueError):
        return ""


def criar(evento: Any, _: dict[str, Any]) -> Texto:
    """ "Criou a venda VEN-0177", "Aguardando gerente"."""
    status = (evento.depois or {}).get("status")
    return Texto(f"Criou a venda{_codigo(evento)}", ROTULOS.get(str(status), ""))


def editar(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Editou a proposta {_da(evento)}", evento.motivo)


def enviar_proposta(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Enviou a proposta {_da(evento)}", evento.motivo)


def reenviar_proposta(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Reenviou a proposta {_da(evento)}", evento.motivo)


def registrar_resposta(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Registrou a resposta do cliente {_da(evento)}", evento.motivo)


def pedir_desconto(evento: Any, _: dict[str, Any]) -> Texto:
    """ "Pediu desconto de 8,00% na VEN-0177", com o motivo do pedido."""
    pct = _pct(evento)
    de = f" de {pct}" if pct else ""
    return Texto(f"Pediu desconto{de} na{_codigo(evento) or ' venda'}", evento.motivo)


def aprovar_desconto(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Desconto {_da(evento)} aprovado", evento.motivo)


def recusar_desconto(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Desconto {_da(evento)} recusado", evento.motivo)


def cancelar_desconto(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Pedido de desconto {_da(evento)} cancelado", evento.motivo)


def perder(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Marcou como perdida a venda{_codigo(evento)}", evento.motivo)


def vencer_proposta(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Proposta {_da(evento)} vencida", "7 dias sem resposta do cliente")


def perdida_pela_outra(evento: Any, _: dict[str, Any]) -> Texto:
    """`VEN-10`: o interessado perdido porque o veículo foi vendido em outra venda."""
    return Texto(f"Venda{_codigo(evento)} perdida", evento.motivo)


# --- Fase 1b: assinatura e conclusão (VEN-15, VEN-06, T-502) ---


def preparar_assinatura(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(
        f"Preparou a assinatura {_da(evento)}", "Contrato gerado e entrada em Contas a receber"
    )


def cancelar_assinatura(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(
        f"Cancelou a assinatura {_da(evento)}", "Contrato e cobrança da entrada cancelados"
    )


def registrar_assinatura(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Cliente assinou o contrato {_da(evento)}", evento.motivo)


def registrar_entrada(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Entrada {_da(evento)} paga", evento.motivo)


def concluir(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Venda{_codigo(evento)} concluída", "Contrato assinado e entrada paga")


# --- Site da vitrine (VEN-28, T-483, ADR 0045, item 10) ---


def criar_pelo_site(evento: Any, _: dict[str, Any]) -> Texto:
    """ "Contato pelo site: Honda Biz 125 (PVE-1A07)", "Formulário do site"."""
    depois = evento.depois or {}
    veiculo = depois.get("veiculo") if isinstance(depois.get("veiculo"), str) else ""
    origem = str(depois.get("origem") or "")
    return Texto(f"Contato pelo site: {veiculo}" if veiculo else "Contato pelo site", origem)


def _vendedor(lado: Any) -> str:
    valor = (lado or {}).get("vendedor")
    return valor if isinstance(valor, str) else ""


def assumir(evento: Any, _: dict[str, Any]) -> Texto:
    """ "Assumiu a venda VEN-0178"."""
    return Texto(f"Assumiu a venda{_codigo(evento)}", "")


def trocar_vendedor(evento: Any, _: dict[str, Any]) -> Texto:
    """ "Trocou o vendedor da VEN-0178", "De Bruna Alves para Carlos Lima"."""
    antes, depois = _vendedor(evento.antes), _vendedor(evento.depois)
    detalhe = f"De {antes} para {depois}" if antes and depois else depois
    return Texto(f"Trocou o vendedor {_da(evento)}", detalhe)


def anonimizar_interessado(evento: Any, _: dict[str, Any]) -> Texto:
    """ "Apagou os dados do interessado da VEN-0005", com o motivo (`VEN-28`, `AUD-06`)."""
    return Texto(f"Apagou os dados do interessado {_da(evento)}", evento.motivo or "")


def gerar_locacao(evento: Any, _: dict[str, Any]) -> Texto:
    """ "Gerou a locação LOC-2871 da VEN-0017" (o motivo gravado, VEN-29, T-543)."""
    motivo = evento.motivo or ""
    return Texto(motivo if motivo.startswith("Gerou") else f"Gerou a locação {_da(evento)}")


def concluir_da_locacao(evento: Any, _: dict[str, Any]) -> Texto:
    """ "Venda VEN-0017 concluída na retirada" (VEN-29: sem contrato de compra e venda)."""
    return Texto(f"Venda{_codigo(evento)} concluída na retirada", "Locação com intenção de compra")


DO_FLUXO: dict[str, Callable[[Any, dict[str, Any]], Texto]] = {
    # VEN-29 (T-543; AUD-01, D4 da QA)
    "venda.gerar_locacao": gerar_locacao,
    "venda.concluir_da_locacao": concluir_da_locacao,
    "venda.criar": criar,
    "venda.editar": editar,
    "venda.enviar_proposta": enviar_proposta,
    "venda.reenviar_proposta": reenviar_proposta,
    "venda.registrar_resposta": registrar_resposta,
    "venda.pedir_desconto": pedir_desconto,
    "venda.aprovar_desconto": aprovar_desconto,
    "venda.recusar_desconto": recusar_desconto,
    "venda.cancelar_desconto": cancelar_desconto,
    "venda.perder": perder,
    "venda.vencer_proposta": vencer_proposta,
    "venda.perdida": perdida_pela_outra,
    "venda.preparar_assinatura": preparar_assinatura,
    "venda.cancelar_assinatura": cancelar_assinatura,
    "venda.registrar_assinatura": registrar_assinatura,
    "venda.registrar_entrada": registrar_entrada,
    "venda.concluir": concluir,
    "venda.criar_pelo_site": criar_pelo_site,
    "venda.assumir": assumir,
    "venda.trocar_vendedor": trocar_vendedor,
    "venda.anonimizar_interessado": anonimizar_interessado,
    # VEN-29 (T-523)
    "venda.criar_da_locacao": criar_da_locacao,
    "venda.quitacao_da_locacao": quitacao_da_locacao,
    "venda.cancelar_da_locacao": cancelar_da_locacao,
}


# --- Vitrine (VEN-22, T-418, ADR 0044, item 9) ---

ROTULOS_DA_CONFIGURACAO = {
    "etiqueta": "Etiqueta",
    "titulo": "Título",
    "texto_apoio": "Texto de apoio",
    "mostrar_km_revisoes": "Mostrar km e revisões",
    "whatsapp": "WhatsApp",
    "filial_exibida_id": "Filial exibida",
}


def whatsapp_texto(digitos: str) -> str:
    """ "(85) 99999-0000"; vazio fica vazio."""
    if len(digitos) != 11:
        return digitos
    return f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"


def _placa(evento: Any) -> str:
    return str(evento.objeto_codigo or "o veículo")


def _valor_da_configuracao(campo: str, valor: Any) -> str:
    if campo == "mostrar_km_revisoes":
        return "Sim" if valor else "Não"
    if campo == "whatsapp":
        return whatsapp_texto(str(valor or "")) or "vazio"
    if campo == "filial_exibida_id":
        from apps.filiais.models import Filial

        nome = Filial.objects.filter(pk=valor).values_list("nome", flat=True).first()
        return str(nome) if nome else "a matriz"
    return f"“{valor}”" if valor else "vazio"


def vitrine_ligar(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto("Ligou a vitrine")


def vitrine_desligar(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto("Desligou a vitrine")


def vitrine_colocar_no_site(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(f"Colocou {_placa(evento)} no site")


def vitrine_tirar_do_site(evento: Any, _: dict[str, Any]) -> Texto:
    tirou = bool((evento.depois or {}).get("tirou_destaque"))
    return Texto(f"Tirou {_placa(evento)} do site", "e tirou o destaque" if tirou else "")


def vitrine_destacar(evento: Any, _: dict[str, Any]) -> Texto:
    depois = evento.depois or {}
    anterior = depois.get("no_lugar_de")
    resumo = f"Destacou {_placa(evento)}" + (f" no lugar de {anterior}" if anterior else "")
    return Texto(resumo, "e colocou no site" if depois.get("ligou_no_site") else "")


def vitrine_configurar(evento: Any, _: dict[str, Any]) -> Texto:
    antes, depois = evento.antes or {}, evento.depois or {}
    linhas = [
        f"{rotulo}: {_valor_da_configuracao(campo, antes.get(campo))} → "
        f"{_valor_da_configuracao(campo, depois.get(campo))}"
        for campo, rotulo in ROTULOS_DA_CONFIGURACAO.items()
        if campo in depois
    ]
    return Texto("Mudou a configuração da vitrine", "; ".join(linhas))


def vitrine_saiu_do_site(evento: Any, _: dict[str, Any]) -> Texto:
    from apps.veiculos.models import StatusVeiculo

    status = (evento.depois or {}).get("status")
    rotulo = StatusVeiculo(status).label if status in StatusVeiculo.values else ""
    return Texto(f"{_placa(evento)} saiu do site", f"Status novo: {rotulo}" if rotulo else "")


DA_VITRINE: dict[str, Callable[[Any, dict[str, Any]], Texto]] = {
    "vitrine.ligar": vitrine_ligar,
    "vitrine.desligar": vitrine_desligar,
    "vitrine.colocar_no_site": vitrine_colocar_no_site,
    "vitrine.tirar_do_site": vitrine_tirar_do_site,
    "vitrine.destacar": vitrine_destacar,
    "vitrine.configurar": vitrine_configurar,
    "vitrine.saiu_do_site": vitrine_saiu_do_site,
}
