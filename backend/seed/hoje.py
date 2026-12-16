"""Seed da Moto Rápida deslocado para hoje (T-539): `seed_moto_rapida --hoje`.

Para conferir à mão com a data real (`GIRO_DATA_REFERENCIA` vazia). O seed de sempre fixa
07 out 2026; com a data real, os dados ficam velhos e a virada do dia (Beat) suspende as empresas.

Como a demonstração de produção (`seed/demo.py`, T-476): a história é montada no relógio do seed,
em 07 out 2026, e os números saem os de `docs/regras/dados-de-teste.md`. Depois, toda data e data
e hora que o seed gravou anda o mesmo número de dias, de 07 out 2026 até o dia do relógio
(`comum.relogio.hoje()`): nos schemas das cinco empresas e no `public` (empresas, faturas da
assinatura, pedidos de compra, convites, avisos do sino). Atrasos, vencimentos, testes e
reservas ficam na mesma distância de hoje que têm na referência. O evento de auditoria, imutável
(AUD-01), já nasce no dia deslocado.

O que não anda: textos já gravados (o PDF do contrato, `antes`/`depois` e o motivo da auditoria,
a descrição da fatura) mantêm as datas de 2026. Duas datas presas ao calendário são acertadas no
fim: o dia de vencimento da assinatura (`PLT-01`: o dia de `teste_fim + 1`) e a foto do início
do mês da `PLT-10`, que vira a do mês de hoje.

Só numa base sem a Moto Rápida: o deslocamento anda todas as linhas novas de uma vez.
"""

from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django_tenants.utils import get_public_schema_name, schema_context

from apps.aprovacoes.models import PedidoAprovacao
from apps.notificacoes.models import Notificacao
from apps.plataforma.models import AvisoEquipe, Empresa, FotoMensalPlataforma
from comum.erros import ErroDeNegocio

from . import moto_rapida
from .demo import REFERENCIA, deslocar_datas, retrato_antes
from .relogio import eventos_deslocados

# Os `auto_now_add` que o relógio do seed carimba com a data da história (`relogio.CARIMBADOS`,
# fora o evento de auditoria, que já nasce deslocado).
DA_HISTORIA: frozenset[tuple[Any, str]] = frozenset(
    {(PedidoAprovacao, "criado_em"), (AvisoEquipe, "criado_em"), (Notificacao, "criado_em")}
)

BASE_USADA = (
    "O seed para hoje só roda numa base sem a Moto Rápida. Recrie o banco "
    "(docker compose down -v e up) e rode de novo."
)


def _subdominios() -> list[str]:
    return [moto_rapida.SUBDOMINIO, *moto_rapida.OUTRAS_EMPRESAS]


def semear(hoje: date) -> tuple[moto_rapida.Resultado, int]:
    """O seed de sempre, deslocado de 07 out 2026 até `hoje`. Devolve o resultado e os dias."""
    dias = (hoje - REFERENCIA).days
    if dias == 0:
        return moto_rapida.semear(), 0
    publico = get_public_schema_name()
    with schema_context(publico):
        if Empresa.objects.filter(subdominio=moto_rapida.SUBDOMINIO).exists():
            raise ErroDeNegocio("seed_hoje_base_usada", BASE_USADA)
        antes = retrato_antes()
    with eventos_deslocados(dias):
        resultado = moto_rapida.semear()
    with transaction.atomic():
        with schema_context(publico):
            empresas = list(Empresa.objects.filter(subdominio__in=_subdominios()))
            deslocar_datas(dias, antes, DA_HISTORIA)
            _acertar_calendario(empresas, hoje)
        for empresa in empresas:
            with schema_context(empresa.schema_name):
                deslocar_datas(dias, {}, DA_HISTORIA)
    resultado.criado.append(f"datas deslocadas {dias} dias, até {hoje:%d/%m/%Y}")
    return resultado, dias


def _acertar_calendario(empresas: list[Empresa], hoje: date) -> None:
    """As duas datas presas ao calendário, no `public`, depois do deslocamento."""
    for empresa in Empresa.objects.filter(pk__in=[e.pk for e in empresas]):
        if empresa.teste_fim is not None:
            dia = (empresa.teste_fim + timedelta(days=1)).day  # PLT-01
            Empresa.objects.filter(pk=empresa.pk).update(dia_vencimento=dia)
    # A foto do início do mês (PLT-10): a de 01 out vira a de 01 do mês de hoje.
    fotos = list(FotoMensalPlataforma.objects.order_by("-mes"))
    if fotos:
        mais_recente = fotos[0]
        FotoMensalPlataforma.objects.filter(pk=mais_recente.pk).update(mes=hoje.replace(day=1))
