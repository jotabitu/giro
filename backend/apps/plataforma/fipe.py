"""As tabelas da referência FIPE no `public` (ADR 0038, item 2; T-422).

Escrita só aqui (re-exportada por `plataforma.services`), leitura pelos selectors abaixo
(re-exportados por `plataforma.selectors`). Nada de empresa entra: só código, ano, mês e preço,
que são públicos e iguais para todas. Nenhuma rota de empresa lista estas tabelas (revisão de
segurança da T-422: pela presença no cache, uma empresa descobriria a frota de outra).
"""

from datetime import date, datetime, timedelta
from typing import Any

from django.db import transaction
from django.db.models import F, Sum
from django_tenants.utils import get_public_schema_name, schema_context

from comum import relogio
from integracoes.fipe import Ano, Preco, Referencia

from .models import AnosFipe, PrecoFipe, RodadaFipe

VALIDADE_DOS_ANOS = timedelta(days=183)  # renovados a cada 6 meses


def chave_do_modelo(marca_id: int, modelo_id: int) -> str:
    return f"{marca_id}/{modelo_id}"


# --- Escrita ---


def guardar_preco_fipe(
    tipo: str,
    referencia: Referencia,
    ano_codigo: str,
    preco: Preco | None,
    *,
    codigo_fipe: str = "",
    marca_id: int | None = None,
    modelo_id: int | None = None,
) -> PrecoFipe | None:
    """O preço do mês. `preco=None` (404) guarda a falta: pelo código, quando ele é conhecido;
    pedido pelo modelo, sem código, pelos ids da Parallelum (`codigo_fipe` vazio), para a chave
    não voltar à fila todo dia (revisão do Arquiteto no #934)."""
    codigo = preco.codigo_fipe if preco else codigo_fipe
    tem_ids = marca_id is not None and modelo_id is not None
    if not codigo and not tem_ids:
        return None
    defaults: dict[str, Any] = {
        "referencia_mes": referencia.mes,
        "valor_centavos": preco.valor_centavos if preco else None,
        "modelo_nome": preco.modelo_nome if preco else "",
        "ano_nome": preco.ano_nome if preco else "",
        "consultado_em": relogio.agora(),
    }
    if tem_ids:  # o pedido pelo código não apaga os ids de quem pediu pelo modelo
        defaults.update(marca_id=marca_id, modelo_id=modelo_id)
    chave: dict[str, Any] = {
        "tipo": tipo,
        "ano_codigo": ano_codigo,
        "referencia_codigo": referencia.codigo,
    }
    if codigo:
        chave["codigo_fipe"] = codigo
    else:
        chave.update(codigo_fipe="", marca_id=marca_id, modelo_id=modelo_id)
    with schema_context(get_public_schema_name()), transaction.atomic():
        if codigo and tem_ids:
            # O modelo achou o código: a falta guardada antes pelo modelo dá lugar ao preço.
            PrecoFipe.objects.filter(
                tipo=tipo,
                codigo_fipe="",
                marca_id=marca_id,
                modelo_id=modelo_id,
                ano_codigo=ano_codigo,
                referencia_codigo=referencia.codigo,
            ).delete()
        registro, _ = PrecoFipe.objects.update_or_create(**chave, defaults=defaults)
    return registro


def guardar_anos_fipe(tipo: str, chave: str, anos: list[Ano]) -> AnosFipe:
    with schema_context(get_public_schema_name()):
        registro, _ = AnosFipe.objects.update_or_create(
            tipo=tipo,
            chave=chave,
            defaults={
                "anos": [{"code": ano.codigo, "name": ano.nome} for ano in anos],
                "consultado_em": relogio.agora(),
            },
        )
    return registro


def abrir_rodada_fipe(referencia: Referencia) -> RodadaFipe:
    with schema_context(get_public_schema_name()):
        rodada, _ = RodadaFipe.objects.get_or_create(
            referencia_codigo=referencia.codigo,
            defaults={"referencia_mes": referencia.mes, "aberta_em": relogio.agora()},
        )
    return rodada


def registrar_pedidos_fipe(rodada: RodadaFipe, quantos: int = 1) -> None:
    """Conta no mês e no dia (o orçamento do dia sobrevive a duas execuções, B-02)."""
    hoje = relogio.hoje()
    with schema_context(get_public_schema_name()):
        if rodada.dia_dos_pedidos != hoje:
            RodadaFipe.objects.filter(pk=rodada.pk).update(dia_dos_pedidos=hoje, pedidos_no_dia=0)
        RodadaFipe.objects.filter(pk=rodada.pk).update(
            pedidos=F("pedidos") + quantos, pedidos_no_dia=F("pedidos_no_dia") + quantos
        )
        rodada.refresh_from_db()


def parar_rodada_fipe(rodada: RodadaFipe, ate: datetime | None, erro: str) -> None:
    """`erro` é só o tipo e o status (`"HTTPError 429"`), sem URL nem corpo."""
    with schema_context(get_public_schema_name()):
        rodada.parada_ate = ate
        rodada.ultimo_erro = erro[:200]
        rodada.save(update_fields=["parada_ate", "ultimo_erro", "atualizado_em"])


def concluir_rodada_fipe(rodada: RodadaFipe) -> None:
    with schema_context(get_public_schema_name()):
        rodada.concluida_em = relogio.agora()
        rodada.save(update_fields=["concluida_em", "atualizado_em"])


def marcar_aviso_da_rodada(rodada: RodadaFipe) -> bool:
    """O aviso ao Sentry da rodada atrasada, uma vez por dia: `True` se ainda não avisou hoje."""
    hoje = relogio.hoje()
    with schema_context(get_public_schema_name()):
        mudou = RodadaFipe.objects.filter(pk=rodada.pk).exclude(avisado_em=hoje)
        return bool(mudou.update(avisado_em=hoje))


# --- Leitura ---


def rodada_fipe(referencia_codigo: str) -> RodadaFipe | None:
    with schema_context(get_public_schema_name()):
        return RodadaFipe.objects.filter(referencia_codigo=referencia_codigo).first()


def pedidos_de_hoje(rodada: RodadaFipe) -> int:
    """Os pedidos do dia somando as rodadas: na virada do mês, a rodada nova começa do zero,
    mas o orçamento é do dia (revisão do Arquiteto no #934)."""
    hoje = relogio.hoje()
    with schema_context(get_public_schema_name()):
        total = RodadaFipe.objects.filter(dia_dos_pedidos=hoje).aggregate(
            total=Sum("pedidos_no_dia")
        )["total"]
    return int(total or 0)


def anos_fipe(tipo: str, chave: str) -> list[dict[str, str]] | None:
    """Os anos guardados e ainda válidos; `None` quando é preciso pedir."""
    limite = relogio.agora() - VALIDADE_DOS_ANOS
    with schema_context(get_public_schema_name()):
        registro = AnosFipe.objects.filter(
            tipo=tipo, chave=chave, consultado_em__gte=limite
        ).first()
    return list(registro.anos) if registro else None


def anos_guardados(chaves: set[tuple[str, str]]) -> dict[tuple[str, str], list[dict[str, str]]]:
    limite = relogio.agora() - VALIDADE_DOS_ANOS
    tipos = {tipo for tipo, _ in chaves}
    nomes = {chave for _, chave in chaves}
    with schema_context(get_public_schema_name()):
        registros = AnosFipe.objects.filter(
            tipo__in=tipos, chave__in=nomes, consultado_em__gte=limite
        ).values_list("tipo", "chave", "anos")
        return {(t, c): list(a) for t, c, a in registros if (t, c) in chaves}


def precos_do_mes(referencia_mes: date) -> list[PrecoFipe]:
    with schema_context(get_public_schema_name()):
        return list(PrecoFipe.objects.filter(referencia_mes=referencia_mes))


def preco_fipe(
    tipo: str, codigo_fipe: str, ano_codigo: str, referencia_mes: date
) -> PrecoFipe | None:
    with schema_context(get_public_schema_name()):
        return PrecoFipe.objects.filter(
            tipo=tipo, codigo_fipe=codigo_fipe, ano_codigo=ano_codigo, referencia_mes=referencia_mes
        ).first()


def preco_anterior(
    tipo: str, codigo_fipe: str, ano_codigo: str, referencia_mes: date
) -> int | None:
    """O valor do mês anterior mais novo, para a conferência de variação (B-06)."""
    with schema_context(get_public_schema_name()):
        anterior = (
            PrecoFipe.objects.filter(
                tipo=tipo,
                codigo_fipe=codigo_fipe,
                ano_codigo=ano_codigo,
                referencia_mes__lt=referencia_mes,
                valor_centavos__isnull=False,
            )
            .order_by("-referencia_mes")
            .values_list("valor_centavos", flat=True)
            .first()
        )
    return anterior
