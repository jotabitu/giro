"""Cancelamentos no painel da plataforma (T-525 leva 2; `docs/api/plataforma.md`, "Cancelamentos ·
leva 2"; `PLT-06`, `PLT-10`, "Tela Cancelamentos"). Só leitura, só o `public`.

Todas as datas comparadas saem do relógio do domínio (ADR 0021): o tempo de casa conta do
início do teste (ou do 1º período pago, para quem voltou sem teste, `PLT-16`), e não do
`criado_em`, que é o relógio real e não se compara com a data simulada.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.db.models import DateField, Exists, Min, OuterRef, QuerySet, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone
from django_tenants.utils import get_public_schema_name

from comum import relogio

from . import selectors
from .models import (
    Empresa,
    FaturaAssinatura,
    FotoMensalPlataforma,
    MotivoCancelamento,
    StatusFatura,
)

MESES_DO_SELETOR = 12  # o mês de hoje e os 11 anteriores
FAIXAS = (
    ("ate_3_meses", "Até 3 meses"),
    ("3_a_12_meses", "3 a 12 meses"),
    ("mais_de_12_meses", "Mais de 12 meses"),
)


def _somar_meses(mes: date, n: int) -> date:
    total = mes.year * 12 + (mes.month - 1) + n
    return date(total // 12, total % 12 + 1, 1)


def meses_completos(inicio: date, fim: date) -> int:
    """Meses completos de `inicio` a `fim`: 02 ago a 17 out = 2; 17 jul a 07 out = 2."""
    meses = (fim.year - inicio.year) * 12 + fim.month - inicio.month
    if fim.day < inicio.day:
        meses -= 1
    return max(0, meses)


def _percentual(parte: int, todo: int) -> str | None:
    if not todo:
        return None
    valor = Decimal(parte * 100) / Decimal(todo)
    return str(valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def meses_do_seletor(hoje: date | None = None) -> list[date]:
    atual = (hoje or relogio.hoje()).replace(day=1)
    return [_somar_meses(atual, -n) for n in range(MESES_DO_SELETOR)]


def _com_cliente_desde(qs: QuerySet[Empresa]) -> QuerySet[Empresa]:
    primeira = (
        FaturaAssinatura.objects.filter(empresa=OuterRef("pk"))
        .values("empresa")
        .annotate(inicio=Min("periodo_inicio"))
        .values("inicio")[:1]
    )
    return qs.annotate(
        _cliente_desde=Coalesce("teste_inicio", Subquery(primeira), output_field=DateField())
    )


def cliente_desde(empresa: Any) -> date:
    """Precisa de `_com_cliente_desde`. Sem teste nem fatura, o dia de hoje (0 meses)."""
    return getattr(empresa, "_cliente_desde", None) or relogio.hoje()


def _valor_mensal(empresa: Empresa) -> Decimal:
    """O da receita recorrente (`PLT-10`): no anual, a fatura anual ÷ 12."""
    preco = Decimal(empresa.preco_contratado_centavos)
    return preco / 12 if empresa.ciclo == Empresa.Ciclo.ANUAL else preco


def _arredondar(valor: Decimal) -> int:
    return int(valor.quantize(Decimal(1), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Saindo:
    linhas: list[dict[str, Any]]
    receita_centavos: int
    pagantes: int


def saindo() -> Saindo:
    """`PLT-06`: cancelamento marcado (`acesso_ate`) e ainda não `cancelada`, hoje, sem as
    apagadas; as mesmas de `contagens.saindo` de Empresas e do contador do menu."""
    hoje = relogio.hoje()
    empresas = _com_cliente_desde(
        selectors.com_situacao(selectors._da_visao_geral())
        .filter(acesso_ate__isnull=False)
        .exclude(status=Empresa.Status.CANCELADA)
        .order_by("acesso_ate", "id")
    )
    linhas = []
    soma = Decimal(0)
    pagantes = 0
    for empresa in empresas:
        paga = empresa.status in selectors.STATUS_PAGANTES
        valor = _valor_mensal(empresa)
        if paga:
            soma += valor
            pagantes += 1
        motivo = empresa.motivo_cancelamento
        linhas.append(
            {
                "empresa": {"id": empresa.pk, "nome_exibicao": empresa.nome_exibicao},
                "plano": {"id": empresa.plano_id, "nome": empresa.plano.nome}
                if empresa.plano
                else None,
                "meses_de_casa": meses_completos(cliente_desde(empresa), hoje),
                "cancela_em": empresa.acesso_ate + timedelta(days=1),  # type: ignore[operator]
                "rotulo": selectors.situacao(empresa)["rotulo"],
                # "Em teste" na `em_teste`: ela não paga e não soma (`PLT-10`).
                "valor_mensal_centavos": _arredondar(valor) if paga else None,
                "motivo": {"codigo": motivo, "rotulo": MotivoCancelamento(motivo).label}
                if motivo
                else None,
            }
        )
    return Saindo(linhas, _arredondar(soma), pagantes)


def _canceladas_nos_12_meses(mes: date) -> list[Any]:
    """Os cancelamentos dos 12 meses que terminam em `mes`, como os `cancelamentos.no_mes` da
    `PLT-10` (sem quem nunca pagou), com as apagadas (o motivo e as datas ficam na linha)."""
    inicio = _somar_meses(mes, -(MESES_DO_SELETOR - 1))
    fim = _somar_meses(mes, 1)
    pagou = FaturaAssinatura.objects.filter(empresa=OuterRef("pk"), status=StatusFatura.PAGA)
    qs = (
        Empresa.objects.prontas()
        .exclude(schema_name=get_public_schema_name())
        .filter(
            status=Empresa.Status.CANCELADA,
            cancelada_em__gte=selectors._inicio_do_dia(inicio),
            cancelada_em__lt=selectors._inicio_do_dia(fim),
        )
        .filter(Exists(pagou))
    )
    return list(_com_cliente_desde(qs))


def tela(mes: date) -> dict[str, Any]:
    """`GET /api/plataforma/cancelamentos/` (`PLT-10`, "Tela Cancelamentos")."""
    no_mes = selectors._cancelamentos_do_mes(mes)
    foto = FotoMensalPlataforma.objects.filter(mes=mes).first()
    pagantes = foto.empresas_pagantes if foto is not None and foto.empresas_pagantes else None
    agora = saindo()
    canceladas = _canceladas_nos_12_meses(mes)
    total = len(canceladas)
    por_motivo = {codigo: 0 for codigo in MotivoCancelamento.values}
    por_faixa = {faixa: 0 for faixa, _ in FAIXAS}
    for empresa in canceladas:
        if empresa.motivo_cancelamento in por_motivo:
            por_motivo[empresa.motivo_cancelamento] += 1
        saiu = timezone.localdate(empresa.cancelada_em)  # o filtro garante o momento
        meses = meses_completos(cliente_desde(empresa), saiu)
        faixa = "ate_3_meses" if meses < 3 else "3_a_12_meses" if meses < 12 else "mais_de_12_meses"
        por_faixa[faixa] += 1
    return {
        "mes": mes,
        "taxa": {
            "taxa_percentual": selectors._taxa(no_mes, mes),
            "cancelamentos": no_mes,
            "empresas_pagantes": pagantes,
        },
        "receita_que_sai": {"valor_centavos": agora.receita_centavos, "empresas": agora.pagantes},
        "saindo": agora.linhas,
        "por_que_cancelam": {
            "cancelamentos": total,
            "motivos": [
                {
                    "codigo": codigo,
                    "rotulo": rotulo,
                    "empresas": por_motivo[codigo],
                    "percentual": _percentual(por_motivo[codigo], total),
                }
                for codigo, rotulo in MotivoCancelamento.choices
            ],
        },
        "quando_saem": {
            "cancelamentos": total,
            "faixas": [
                {
                    "faixa": faixa,
                    "rotulo": rotulo,
                    "empresas": por_faixa[faixa],
                    "percentual": _percentual(por_faixa[faixa], total),
                }
                for faixa, rotulo in FAIXAS
            ],
        },
    }
