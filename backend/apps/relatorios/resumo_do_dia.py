"""Os números do resumo do dia (AUT-20, decisão do dono T-538 · 5, opção A), dos selectors dos
apps donos, no escopo de filiais da pessoa (USR-07). Registrado em `comum.resumo_do_dia` pelo
`ready()`; quem manda o e-mail é `notificacoes`.

Leitura do Produto no #861: "abertas" são as locações retiradas no dia e "devoluções" as
concluídas no dia; o e-mail só sai com algum número do dia diferente de zero (abertas,
devoluções e recebido; para o financeiro, o recebido). Os saldos entram quando ele sai.
"""

from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings

from apps.aprovacoes import selectors as aprovacoes_selectors
from apps.filiais.models import Filial
from apps.filiais.selectors import filiais_do_usuario
from apps.financeiro import selectors as financeiro_selectors
from apps.locacoes import selectors as locacoes_selectors
from comum.dinheiro import formatar_reais
from comum.resumo_do_dia import Resumo

GESTAO = frozenset({"administrador", "gerente"})
RECEBEM = GESTAO | {"financeiro"}  # USR-17: administrador, gerente e financeiro


def _dia_local(dia: date) -> tuple[datetime, datetime]:
    comeco = datetime.combine(dia, time.min, tzinfo=ZoneInfo(settings.TIME_ZONE))
    return comeco, comeco + timedelta(days=1)


def _plural(quantos: int, singular: str, plural: str) -> str:
    return f"{quantos} {singular if quantos == 1 else plural}"


def _onde(usuario: Any, filiais: set[int]) -> str:
    if getattr(usuario, "perfil", "") in {"administrador", "financeiro"}:
        return "todas as filiais"
    if len(filiais) == 1:
        return str(Filial.objects.get(pk=next(iter(filiais))).nome)
    return f"{len(filiais)} filiais"


def _aprovacoes_esperando(usuario: Any, filiais: set[int]) -> int:
    quem = aprovacoes_selectors.decisor(usuario)
    return (
        aprovacoes_selectors.que_decide(quem)
        .filter(status="pendente", filial_id__in=filiais)
        .count()
    )


def montar(usuario: Any, dia: date) -> Resumo | None:
    perfil = getattr(usuario, "perfil", "")
    if perfil not in RECEBEM:
        return None
    filiais = filiais_do_usuario(usuario)
    de, ate = _dia_local(dia)
    recebido = financeiro_selectors.recebido_entre(filiais, de, ate)
    atraso = financeiro_selectors.atrasadas(filiais, dia)
    assunto = f"Resumo do dia {dia:%d/%m} · {_onde(usuario, filiais)}"
    if perfil == "financeiro":
        amanha = dia + timedelta(days=1)
        a_receber = financeiro_selectors.vencem_entre(filiais, amanha, amanha)
        linhas = [
            f"Recebido hoje: {formatar_reais(recebido)}",
            f"A receber amanhã: {formatar_reais(a_receber.centavos)} "
            f"({_plural(a_receber.quantidade, 'parcela', 'parcelas')})",
            f"Em atraso: {formatar_reais(atraso.centavos)} "
            f"({_plural(atraso.quantidade, 'parcela', 'parcelas')})",
        ]
        return Resumo(assunto, linhas, tem_movimento=recebido > 0)
    movimento = locacoes_selectors.movimento_do_dia(filiais, dia)
    linhas = [
        f"Locações abertas hoje: {movimento['abertas']}",
        f"Devoluções concluídas hoje: {movimento['devolvidas']}",
        f"Devoluções atrasadas: {locacoes_selectors.devolucoes_atrasadas(filiais)}",
        f"Recebido hoje: {formatar_reais(recebido)}",
        f"Parcelas em atraso: {atraso.quantidade} ({formatar_reais(atraso.centavos)})",
        f"Aprovações esperando: {_aprovacoes_esperando(usuario, filiais)}",
    ]
    tem_movimento = bool(movimento["abertas"] or movimento["devolvidas"] or recebido)
    return Resumo(assunto, linhas, tem_movimento=tem_movimento)
