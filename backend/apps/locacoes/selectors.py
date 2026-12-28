"""Leituras das locações: simulação, lista com sinais e indicadores, detalhe e histórico
(`docs/api/locacoes.md`; LOC-05, LOC-06, LOC-07, LOC-10), e as simulações da renovação e do
cancelamento (LOC-08, LOC-12, LOC-13).

Os sinais (`pagamento_atrasado`, `devolve_hoje`, `cancelamento_pendente`) são calculados aqui,
nunca guardados. As parcelas vêm de `financeiro.selectors` (ADR 0011).
"""

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Count, Q, QuerySet

from apps.auditoria.models import EventoAuditoria
from apps.clientes import selectors as clientes_selectors
from apps.contratos import selectors as contratos_selectors
from apps.contratos.models import Contrato, StatusContrato
from apps.filiais.models import Filial
from apps.financeiro import selectors as financeiro_selectors
from apps.veiculos import selectors as veiculos_selectors
from apps.veiculos import services as veiculos_services
from comum import leituras, relogio
from comum.aprovacoes import dia_curto
from comum.dinheiro import aplicar_percentual, formatar_reais
from comum.permissoes import pode

from . import calculo, services
from .contrato import contrato_na_hora
from .models import (
    ABERTAS,
    PARTES_DO_MES,
    FormaPagamento,
    Locacao,
    Periodicidade,
    StatusDesconto,
    StatusLocacao,
    StatusTroca,
    TipoLocacao,
    TrocaVeiculo,
)

S = StatusLocacao
TROCA = "locacoes.TrocaVeiculo"
LOCACAO = "locacoes.Locacao"
ORIGEM = services.ORIGEM
ABAS = ("abertas", "precisam_acao", "devolvem_hoje", "encerradas", "canceladas", "rascunhos")
ORDENS = {"fim_previsto": "fim_previsto", "-inicio": "-inicio"}
CRIAM = frozenset({"administrador", "gerente", "vendedor"})
VISTORIAM = frozenset({"administrador", "gerente", "vendedor", "vistoriador"})
REGISTRAM_RETIRADA = frozenset({"administrador", "gerente"})  # LOC-17, retirada à mão
ENCERRAM_POR_ATRASO = frozenset({"administrador", "gerente"})  # LOC-16
REGISTRAM_TRANSFERENCIA = frozenset({"administrador", "gerente"})  # LOC-16, VEN-11
COMPRA = TipoLocacao.INTENCAO_COMPRA


def _fuso() -> ZoneInfo:
    return ZoneInfo(settings.TIME_ZONE)


def _local(momento: datetime) -> datetime:
    return momento.astimezone(_fuso())


def _intervalo_do_dia(dia: date) -> tuple[datetime, datetime]:
    comeco = datetime.combine(dia, time.min, tzinfo=_fuso())
    return comeco, comeco + timedelta(days=1)


def primeiro_nome(nome: str) -> str:
    return nome.split()[0] if nome else ""


# --- Simulação (não grava nada, ADR 0005) ---


def simular(dados: dict[str, Any], filial: Filial, usuario: Any) -> dict[str, Any]:
    services.exigir_compra_ligada(dados.get("tipo"))  # LOC-16 (T-543): só a comum
    montagem = services.montar(dados, filial, exceto=dados.get("locacao_id"))
    conta = montagem.calculo
    desconto = Decimal(dados.get("desconto_pct") or 0)
    return {
        "fim_previsto": conta.fim_previsto,
        "periodos": conta.periodos,
        "linhas": conta.linhas,
        "valor_periodo_centavos": conta.valor_periodo_centavos,
        "proximos_periodos_centavos": conta.proximos_periodos_centavos,
        "hoje_na_retirada_centavos": conta.hoje_na_retirada_centavos,
        "texto_retirada": conta.texto_retirada,
        "parcelas_previstas": [
            {"numero": p.numero, "vencimento": p.vencimento, "valor_centavos": p.valor_centavos}
            for p in conta.parcelas
        ],
        "caucao_centavos": conta.caucao_centavos,
        "caucoes_previstas": [
            {"numero": c.numero, "vencimento": c.vencimento, "valor_centavos": c.valor_centavos}
            for c in conta.caucoes
        ],
        "diaria_centavos": montagem.diaria_centavos,
        "plano": _plano_da_simulacao(montagem),
        "compra": _compra_da_simulacao(montagem),
        "precisa_aprovacao_desconto": services.precisa_aprovacao_desconto(
            desconto,
            usuario,
            montagem.preco_plano.desconto_sem_aprovacao_pct if montagem.preco_plano else None,
        ),
        "impedimentos": montagem.impedimentos,
        "avisos": montagem.avisos,
    }


def _plano_da_simulacao(montagem: services.Montagem) -> dict[str, Any] | None:
    """LOC-01 (ADR 0041): o plano do veículo escolhido e as regras que a confirmação congela."""
    plano = montagem.preco_plano
    if plano is None:
        return None
    return {
        "id": plano.plano_id,
        "tipo": plano.tipo,
        "rotulo": plano.rotulo,
        "periodo": plano.periodo,
        "como_paga": plano.como_paga,
        "formas_aceitas": list(plano.formas_aceitas),
        "caucao_parcelas": plano.caucao_parcelas,
        "franquia_km": plano.franquia_km,
        "prazo_minimo_periodos": plano.prazo_minimo_periodos,
        "multa_minima_centavos": plano.multa_minima_centavos,
        "desconto_sem_aprovacao_pct": plano.desconto_sem_aprovacao_pct,
    }


def _compra_da_simulacao(montagem: services.Montagem) -> dict[str, Any] | None:
    """LOC-16: o resumo do plano de compra do veículo (VEI-16), para a tela mostrar sem conta."""
    plano = montagem.preco_compra
    if plano is None:
        return None
    caucao = montagem.calculo.caucao_centavos
    valor = plano.parcela_cliente_centavos
    return {
        "periodicidade": plano.periodicidade,
        "parcelas_total": plano.parcelas,
        "valor_parcela_centavos": valor,
        "parcela_moto_centavos": plano.parcela_moto_centavos,
        "adicional_centavos": plano.adicional_centavos,
        "entrada_centavos": plano.entrada_centavos,
        "ultima_parcela_centavos": montagem.calculo.ultima_parcela_centavos,
        "sobra_caucao_centavos": calculo.sobra_da_caucao(valor, caucao),
    }


# --- Lista ---


def base() -> QuerySet[Any]:
    qs = Locacao.objects.select_related(
        "cliente",
        "veiculo",
        "plano_especial",
        "plano_compra",
        "plano_veiculo",
        "filial",
    )
    return financeiro_selectors.anotar_resumo_da_origem(qs, ORIGEM, relogio.hoje())


def _devolvem_hoje(qs: QuerySet[Any]) -> QuerySet[Any]:
    comeco, fim = _intervalo_do_dia(relogio.hoje())
    # LOC-16: a locação com intenção de compra não devolve no fim previsto.
    return qs.filter(
        status=S.ATIVA, tipo=TipoLocacao.COMUM, fim_previsto__gte=comeco, fim_previsto__lt=fim
    )


def q_pendencia_da_retirada() -> Q:
    """LOC-17: retirada à mão com a assinatura ou o 1º pagamento ainda faltando."""
    return Q(retirada_a_mao=True, status__in=(S.ATIVA, S.DEVOLUCAO_ATRASADA)) & (
        Q(contrato_assinado_em__isnull=True) | Q(primeiro_pagamento_em__isnull=True)
    )


def _precisam_acao(qs: QuerySet[Any]) -> QuerySet[Any]:
    """Devolução atrasada, parcela atrasada, aguardando assinatura, cancelamento pendente ou
    pendência da retirada à mão (LOC-17)."""
    return qs.filter(status__in=ABERTAS).filter(
        Q(status=S.DEVOLUCAO_ATRASADA)
        | Q(fin_atrasado_centavos__gt=0)
        | Q(status=S.AGUARDANDO_RETIRADA, contrato_assinado_em__isnull=True)
        | Q(cancelamento_status=StatusDesconto.PENDENTE)
        | q_pendencia_da_retirada()
    )


def tem_pendencia_da_retirada(locacao: Locacao) -> bool:
    return (
        locacao.retirada_a_mao
        and locacao.status in (S.ATIVA, S.DEVOLUCAO_ATRASADA)
        and (locacao.contrato_assinado_em is None or locacao.primeiro_pagamento_em is None)
    )


def rotulo_da_pendencia_da_retirada(locacao: Locacao) -> str:
    """LOC-17 (PR #541): a situação diz o que falta, e não só que há pendência."""
    sem_assinatura = locacao.contrato_assinado_em is None
    sem_pagamento = locacao.primeiro_pagamento_em is None
    if sem_assinatura and sem_pagamento:
        return "Faltam assinatura e pagamento"
    return "Falta a assinatura" if sem_assinatura else "Falta o 1º pagamento"


def por_aba(qs: QuerySet[Any], aba: str | None) -> QuerySet[Any]:
    if aba == "precisam_acao":
        return _precisam_acao(qs)
    if aba == "devolvem_hoje":
        return _devolvem_hoje(qs)
    if aba == "encerradas":
        return qs.filter(status=S.ENCERRADA)
    if aba == "canceladas":
        # Rascunho cancelado por falta de uso nunca foi locação: não aparece.
        return qs.filter(status=S.CANCELADA, precos_de__isnull=False)
    if aba == "rascunhos":
        return qs.filter(status=S.RASCUNHO)
    return qs.filter(status__in=ABERTAS)


def filtrar(qs: QuerySet[Any], parametros: Any) -> QuerySet[Any]:
    """`?veiculo=` e `?cliente=` sem aba mostram o histórico todo (fichas do veículo e do
    cliente), menos os rascunhos."""
    historico = not parametros.get("aba") and (
        parametros.get("veiculo") or parametros.get("cliente")
    )
    if historico:
        qs = qs.exclude(status=S.RASCUNHO).exclude(status=S.CANCELADA, precos_de__isnull=True)
    else:
        qs = por_aba(qs, parametros.get("aba"))
    if parametros.get("periodicidade"):
        qs = qs.filter(periodicidade=parametros["periodicidade"])
    if parametros.get("tipo") in TipoLocacao.values:  # LOC-16
        qs = qs.filter(tipo=parametros["tipo"])
    for campo in ("plano_especial", "veiculo", "cliente"):
        valor = str(parametros.get(campo) or "")
        if valor.isdigit():
            qs = qs.filter(**{f"{campo}_id": int(valor)})
    busca = str(parametros.get("busca") or "").strip()
    if busca:
        placa = busca.replace("-", "").upper()
        qs = qs.filter(
            Q(codigo__icontains=busca)
            | Q(cliente__nome__icontains=busca)
            | Q(veiculo__placa__icontains=placa)
        )
    return qs


def contagens(qs: QuerySet[Any]) -> dict[str, int]:
    return {aba: por_aba(qs, aba).count() for aba in ABAS}


def dias_de_atraso(locacao: Locacao) -> int:
    referencia = services.fim_da_devolucao(locacao)  # LOC-16: o dia do encerramento na compra
    if referencia is None:
        return 0
    return max(0, (relogio.hoje() - _local(referencia).date()).days)


def indicadores(qs: QuerySet[Any], filial_id: int | None) -> dict[str, Any]:
    hoje = _devolvem_hoje(qs)
    meio_dia = datetime.combine(relogio.hoje(), time(12), tzinfo=_fuso())
    atrasadas = list(qs.filter(status=S.DEVOLUCAO_ATRASADA).order_by("fim_previsto"))
    destaque = None
    if atrasadas:
        mais = atrasadas[0]
        destaque = f"{primeiro_nome(mais.cliente.nome)} · {dias_de_atraso(mais)} dias"
    com_atraso = qs.filter(status__in=ABERTAS, fin_atrasado_centavos__gt=0)
    return {
        "ativas": qs.filter(status__in=(S.ATIVA, S.DEVOLUCAO_ATRASADA)).count(),
        "frota_alugada_pct": (
            veiculos_selectors.ocupacao_da_frota(filial_id) if filial_id is not None else None
        ),
        "devolvem_hoje": hoje.count(),
        "devolvem_hoje_ate_12h": hoje.filter(fim_previsto__lte=meio_dia).count(),
        "devolucao_atrasada": len(atrasadas),
        "devolucao_atrasada_destaque": destaque,
        "pagamentos_atrasados": com_atraso.count(),
        "pagamentos_atrasados_centavos": sum(int(x.fin_atrasado_centavos) for x in com_atraso),
    }


# --- Linha ---


def sinais(locacao: Locacao) -> dict[str, bool]:
    devolve_hoje = (
        locacao.status == S.ATIVA
        and not services.e_compra(locacao)  # LOC-16: nunca acende na compra
        and _local(locacao.fim_previsto).date() == relogio.hoje()
    )
    return {
        "pagamento_atrasado": int(getattr(locacao, "fin_atrasado_centavos", 0) or 0) > 0,
        "devolve_hoje": devolve_hoje,
        "cancelamento_pendente": locacao.cancelamento_status == StatusDesconto.PENDENTE,
    }


def situacao(locacao: Locacao, sinal: dict[str, bool]) -> dict[str, str]:
    """A primeira que valer, na ordem do contrato."""
    status = locacao.status
    if status == S.DEVOLUCAO_ATRASADA:
        dias = dias_de_atraso(locacao)
        rotulo = f"Devolução atrasada {dias} dia{'s' if dias != 1 else ''}"
        return {"codigo": "devolucao_atrasada", "rotulo": rotulo, "tom": "perigo"}
    if sinal["cancelamento_pendente"]:
        return {
            "codigo": "cancelamento_pendente",
            "rotulo": "Pedido de cancelamento",
            "tom": "alerta",
        }
    if sinal["pagamento_atrasado"]:
        numero = getattr(locacao, "fin_parcela_atrasada", None)
        rotulo = f"Parcela {numero} atrasada" if numero else "Pagamento atrasado"
        return {"codigo": "pagamento_atrasado", "rotulo": rotulo, "tom": "perigo"}
    if status == S.AGUARDANDO_RETIRADA:
        # LOC-17: o primeiro passo que falta, na ordem vistoria, assinatura, pagamento.
        if locacao.vistoria_saida_ok_em is None:
            return {
                "codigo": "aguardando_vistoria",
                "rotulo": "Aguardando vistoria",
                "tom": "alerta",
            }
        if locacao.contrato_assinado_em is None:
            return {
                "codigo": "aguardando_assinatura",
                "rotulo": "Aguardando assinatura",
                "tom": "alerta",
            }
        return {
            "codigo": "aguardando_pagamento",
            "rotulo": "Aguardando pagamento",
            "tom": "alerta",
        }
    if tem_pendencia_da_retirada(locacao):  # LOC-17: retirada à mão com o que faltava
        return {
            "codigo": "pendencia_retirada",
            "rotulo": rotulo_da_pendencia_da_retirada(locacao),
            "tom": "alerta",
        }
    if sinal["devolve_hoje"]:
        return {"codigo": "devolve_hoje", "rotulo": "Devolve hoje", "tom": "info"}
    if status == S.ENCERRADA and locacao.quitada_em is not None:  # LOC-16
        return {"codigo": "quitada", "rotulo": "Quitada", "tom": "sucesso"}
    tons = {S.ATIVA: "sucesso", S.ENCERRADA: "neutro", S.CANCELADA: "neutro", S.RASCUNHO: "neutro"}
    return {"codigo": status, "rotulo": S(status).label, "tom": tons.get(S(status), "neutro")}


def _nome_na_linha(locacao: Locacao) -> str:
    """LOC-17: o nome da 1ª parcela na linha ("1ª semana", "1º mês", "as 5 diárias")."""
    if locacao.periodicidade == Periodicidade.DIARIA and not services.e_compra(locacao):
        return "a diária" if locacao.periodos == 1 else f"as {locacao.periodos} diárias"
    return _nome_da_primeira(locacao)


ORDEM_DO_PRIMEIRO_PAGAMENTO = {"parcela": 0, "entrada": 1, "caucao": 2}


def do_primeiro_pagamento(conta: Any) -> bool:
    """As contas do 1º pagamento (LOC-17), como `financeiro_selectors.q_primeiro_pagamento`: a 1ª
    parcela, a 1ª parcela da caução (LOC-04) e a entrada da compra (LOC-16)."""
    if conta.tipo == "parcela":
        return bool(conta.numero_parcela == 1)
    if conta.tipo == "caucao":
        return conta.numero_parcela in (None, 1)
    return bool(conta.tipo == "entrada")


def _nome_da_conta_do_primeiro(locacao: Locacao, conta: Any) -> str:
    return {"caucao": "caução", "entrada": "entrada"}.get(conta.tipo) or _nome_na_linha(locacao)


def _falta_do_primeiro_pagamento(locacao: Locacao) -> tuple[str, str]:
    """LOC-17 (T-456): o que falta do 1º pagamento (1ª parcela e caução), pelo valor de hoje das
    contas (com multa e juros se já atrasadas, FIN-03); com os dois pagos, "1º pagamento feito"."""
    primeiras = [
        c
        for c in financeiro_selectors.contas_da_origem(ORIGEM, locacao.pk)
        if do_primeiro_pagamento(c)
    ]
    # A parcela, a entrada e a caução, nessa ordem.
    primeiras.sort(key=lambda c: ORDEM_DO_PRIMEIRO_PAGAMENTO.get(c.tipo, 3))
    abertas = [c for c in primeiras if c.status == "aberta"]
    if primeiras and not abertas:
        feito = sum(c.valor_centavos for c in primeiras if c.status == "paga")
        return f"1º pagamento feito · {formatar_reais(feito)}", "info"
    if not abertas:
        return "Aguardando pagamento", "alerta"
    hoje = relogio.hoje()
    juros = financeiro_selectors.JurosDaPagina()
    total = sum(financeiro_selectors.valor_hoje(c, hoje, juros)["total_centavos"] for c in abertas)
    nomes = list(dict.fromkeys(_nome_da_conta_do_primeiro(locacao, c) for c in abertas))
    return f"Falta {formatar_reais(total)} · {' e '.join(nomes)}", "alerta"


def _caucao_na_linha(locacao: Locacao) -> dict[str, Any] | None:
    """LOC-17 (T-456): a caução com o valor e a situação; sai da linha depois do acerto."""
    valor = int(getattr(locacao, "fin_caucao_centavos", 0) or 0)
    if valor == 0 or locacao.status not in ABERTAS:
        return None
    paga = int(getattr(locacao, "fin_caucao_aberta_centavos", 0) or 0) == 0
    return {
        "rotulo": f"Caução {formatar_reais(valor)} · {'paga' if paga else 'em aberto'}",
        "tom": "sucesso" if paga else "alerta",
        "valor_centavos": valor,
        "paga": paga,
    }


def pagamento(locacao: Locacao) -> dict[str, Any]:
    """LOC-17 (T-456): o texto pronto da coluna Pagamento. A caução nunca entra em valor pago: ela
    tem o texto dela, em `caucao`. Antes da retirada, e na retirada à mão com o 1º pagamento
    pendente, o que falta dele; da retirada em diante, o primeiro caso que servir, pelos estados
    das contas (FIN-01, sem a caução): multa do cancelamento pendente, atrasada, vence hoje,
    parcela por vencer (a forma de pagamento) e, com tudo pago, "Pago"."""
    em_aberto = int(getattr(locacao, "fin_atrasado_centavos", 0) or 0)
    vence_hoje = int(getattr(locacao, "fin_vence_hoje_centavos", 0) or 0)
    abertas = int(getattr(locacao, "fin_abertas_sem_caucao", 0) or 0)
    multa = locacao.multa_encerramento_centavos or 0
    forma = FormaPagamento(locacao.forma_pagamento).label
    if locacao.status == S.AGUARDANDO_RETIRADA or (
        tem_pendencia_da_retirada(locacao) and locacao.primeiro_pagamento_em is None
    ):
        rotulo, tom = _falta_do_primeiro_pagamento(locacao)
    elif locacao.cancelamento_status == StatusDesconto.PENDENTE and multa > 0:
        rotulo, tom = f"Multa {formatar_reais(multa)}", "alerta"
    elif em_aberto > 0:
        rotulo, tom = f"{formatar_reais(em_aberto)} em aberto", "perigo"
    elif vence_hoje > 0:
        rotulo, tom = f"{formatar_reais(vence_hoje)} vence hoje", "alerta"
    elif abertas > 0:
        rotulo, tom = forma, "info"
    elif locacao.status in (S.ATIVA, S.DEVOLUCAO_ATRASADA, S.ENCERRADA):
        rotulo, tom = "Pago", "sucesso"
    else:
        rotulo, tom = forma, "neutro"
    return {
        "rotulo": rotulo,
        "tom": tom,
        "em_aberto_centavos": em_aberto,
        # Contas pagas sem a caução, como o `total_pago_centavos` do cliente (T-128, FIN-13).
        "pago_centavos": int(getattr(locacao, "fin_pago_sem_caucao_centavos", 0) or 0),
        "caucao": _caucao_na_linha(locacao),
    }


def acao_principal(locacao: Locacao, sinal: dict[str, bool]) -> dict[str, str]:
    if sinal["pagamento_atrasado"]:
        return {"codigo": "cobrar", "rotulo": "Cobrar"}
    if sinal["devolve_hoje"] or locacao.status == S.DEVOLUCAO_ATRASADA:
        return {"codigo": "receber_devolucao", "rotulo": "Receber devolução"}
    return {"codigo": "abrir", "rotulo": "Abrir"}


def linha(locacao: Locacao) -> dict[str, Any]:
    sinal = sinais(locacao)
    plano = locacao.plano_especial
    return {
        "id": locacao.pk,
        "codigo": locacao.codigo,
        "status": locacao.status,
        "cliente": {"id": locacao.cliente_id, "nome": locacao.cliente.nome},
        "veiculo": {
            "id": locacao.veiculo_id,
            "modelo": f"{locacao.veiculo.marca} {locacao.veiculo.modelo}",
            "placa": locacao.veiculo.placa,
            "tipo": locacao.veiculo.tipo_veiculo,
        },
        "periodicidade": locacao.periodicidade,
        "plano_especial": {"id": plano.pk, "nome": plano.nome} if plano else None,
        "tipo": locacao.tipo,
        "tipo_rotulo": TipoLocacao(locacao.tipo).label if services.e_compra(locacao) else None,
        "inicio": locacao.inicio,
        "fim_previsto": locacao.fim_previsto,
        "sinais": sinal,
        "situacao": situacao(locacao, sinal),
        "pagamento": pagamento(locacao),
        "acao_principal": acao_principal(locacao, sinal),
    }


# --- Painel (`relatorios`, docs/api/painel.md) ---


def das_filiais(filiais: Iterable[int], vendedor_id: int | None = None) -> QuerySet[Any]:
    """A base da lista nas filiais do escopo; com `vendedor_id`, só as que ele criou (USR-08)."""
    qs = base().filter(filial_id__in=list(filiais))
    return qs.filter(vendedor_id=vendedor_id) if vendedor_id is not None else qs


def movimento_do_dia(filiais: Iterable[int], dia: date) -> dict[str, int]:
    """AUT-20 (leitura do Produto no #861): locações retiradas no dia (`retirada_em`) e
    devoluções concluídas no dia (`devolvida_em`), no dia local (`America/Sao_Paulo`)."""
    de, ate = _intervalo_do_dia(dia)
    qs = Locacao.objects.filter(filial_id__in=list(filiais))
    return {
        "abertas": qs.filter(retirada_em__gte=de, retirada_em__lt=ate).count(),
        "devolvidas": qs.filter(devolvida_em__gte=de, devolvida_em__lt=ate).count(),
    }


def devolucoes_atrasadas(filiais: Iterable[int]) -> int:
    return Locacao.objects.filter(filial_id__in=list(filiais), status=S.DEVOLUCAO_ATRASADA).count()


def devolucoes_da_semana(qs: QuerySet[Any]) -> list[Locacao]:
    """Fim previsto de hoje até 6 dias à frente, mais as `devolucao_atrasada`, por data."""
    comeco, _ = _intervalo_do_dia(relogio.hoje())
    _, fim = _intervalo_do_dia(relogio.hoje() + timedelta(days=6))
    return list(
        qs.filter(
            Q(
                status=S.ATIVA,
                tipo=TipoLocacao.COMUM,  # LOC-16
                fim_previsto__gte=comeco,
                fim_previsto__lt=fim,
            )
            | Q(status=S.DEVOLUCAO_ATRASADA)
        ).order_by("fim_previsto", "id")
    )


def linha_do_painel(locacao: Locacao) -> dict[str, Any]:
    """Linha curta das devoluções da semana e de "precisam de ação" do vendedor."""
    rotulo = situacao(locacao, sinais(locacao))
    return {
        "locacao_id": locacao.pk,
        "codigo": locacao.codigo,
        "placa": locacao.veiculo.placa,
        "veiculo": f"{locacao.veiculo.marca} {locacao.veiculo.modelo}",
        "cliente": locacao.cliente.nome,
        "data": _local(locacao.fim_previsto).date(),
        "situacao": {"rotulo": rotulo["rotulo"], "tom": rotulo["tom"]},
    }


def criadas_hoje_por_vendedor(filiais: Iterable[int]) -> dict[int, int]:
    """Locações (fora dos rascunhos) criadas hoje, por vendedor: o resumo da equipe do gerente."""
    comeco, fim = _intervalo_do_dia(relogio.hoje())
    return dict(
        Locacao.objects.filter(
            filial_id__in=list(filiais), criado_em__gte=comeco, criado_em__lt=fim
        )
        .exclude(status=S.RASCUNHO)
        .order_by()
        .values_list("vendedor_id")
        .annotate(total=Count("id"))
        .values_list("vendedor_id", "total")
    )


# --- Detalhe ---


def _cancelamento_em_curso(locacao: Locacao) -> bool:
    return locacao.cancelamento_status in (StatusDesconto.PENDENTE, StatusDesconto.APROVADO)


def _cancelar(usuario: Any, locacao: Locacao) -> str | bool:
    """O pedido pendente se decide em Aprovações; o aprovado segue para a devolução."""
    if locacao.status in (S.ENCERRADA, S.CANCELADA) or _cancelamento_em_curso(locacao):
        return False
    valor = pode(usuario, "locacoes_cancelar")
    if valor in ("sim", "aprova"):
        return "direto"
    return "pedir" if valor == "pede" else False


def _vistorias_da_troca(troca: TrocaVeiculo) -> dict[str, Any]:
    """As duas vistorias da troca (`{id, status}`), que `vistorias` fornece (ADR 0015)."""
    vistorias = leituras.blocos(TROCA, troca).get("vistorias", {})
    return {
        "devolucao_vistoria": vistorias.get("devolucao_vistoria"),
        "saida_vistoria": vistorias.get("saida_vistoria"),
    }


def _pode_cancelar_troca(troca: TrocaVeiculo) -> bool:
    """T-122: com a saída do veículo novo concluída, a troca não se cancela."""
    saida = _vistorias_da_troca(troca)["saida_vistoria"]
    return saida is None or saida["status"] != "concluida"


def acoes(locacao: Locacao, usuario: Any, contrato: Contrato | None = None) -> dict[str, Any]:
    perfil = getattr(usuario, "perfil", "")
    cria = perfil in CRIAM
    em_curso = locacao.status in (S.ATIVA, S.DEVOLUCAO_ATRASADA)
    troca = services.troca_pendente(locacao)
    compra = services.e_compra(locacao)
    # LOC-16: a compra só devolve com o encerramento aprovado (a pedido ou por atraso).
    devolve = not compra or locacao.encerramento_antecipado_aprovado_em is not None
    return {
        "editar": cria and locacao.status == S.RASCUNHO,
        # LOC-18: o rascunho com compra de antes da chave desligada não confirma (409 `LOC-18`).
        "confirmar": cria
        and locacao.status == S.RASCUNHO
        and not services.compra_desligada_no_rascunho(locacao),
        "renovar": cria and not compra and em_curso and not _cancelamento_em_curso(locacao),
        "registrar_devolucao": perfil in VISTORIAM and em_curso and devolve,
        "trocar_veiculo": cria
        and not compra
        and locacao.status == S.ATIVA
        and not _cancelamento_em_curso(locacao)
        and troca is None,
        "cancelar_troca": cria and em_curso and troca is not None and _pode_cancelar_troca(troca),
        # LOC-12: com a troca pendente, o cancelamento responde 409 `troca_pendente`.
        "cancelar": _cancelar(usuario, locacao) if troca is None else False,
        # T-263: as mesmas condições de `contrato.gerar` (o `POST .../contrato/`), menos o modelo
        # publicado: sem ele o botão aparece e o 422 `IMP-04` mostra o atalho. `contrato` é o
        # vigente: `None` também com o anterior cancelado.
        "gerar_contrato": cria
        and contrato_na_hora(locacao)
        and locacao.desconto_status != StatusDesconto.PENDENTE
        and not _cancelamento_em_curso(locacao)
        and contrato is None,
        "imprimir_contrato": perfil != "vistoriador"
        and contrato is not None
        and bool(contrato.pdf_assinado or contrato.pdf),
        "reenviar_contrato": cria
        and contrato is not None
        and contrato.status in (StatusContrato.ENVIADO, StatusContrato.ASSINADO),
        # T-411: as condições de `contrato.copiar_link`, sem o limite por hora; nunca o suporte.
        "copiar_link_contrato": cria
        and not getattr(usuario, "e_suporte", False)
        and contratos_selectors.pode_copiar_link(contrato),
        "continuar_vistoria": perfil in VISTORIAM
        and locacao.status == S.AGUARDANDO_RETIRADA
        and locacao.vistoria_saida_ok_em is None,
        "receber": bool(pode(usuario, "caixa_receber"))
        and int(getattr(locacao, "fin_abertas", 0) or 0) > 0,
        # LOC-17: o botão aparece mesmo sem a vistoria (com o aviso); a API recusa com 409.
        "registrar_retirada": perfil in REGISTRAM_RETIRADA
        and locacao.status == S.AGUARDANDO_RETIRADA,
        # LOC-16 (CA-420-08, CA-420-19): as mesmas condições do POST .../encerrar-por-atraso/.
        "encerrar_por_atraso": perfil in ENCERRAM_POR_ATRASO
        and compra
        and locacao.status == S.ATIVA
        and not _cancelamento_em_curso(locacao)
        and services.tem_parcela_atrasada(locacao),
    }


def _extras(locacao: Locacao) -> list[dict[str, Any]]:
    if locacao.status != S.RASCUNHO:
        return [
            {
                "id": e.extra_id,
                "nome": e.nome,
                "quantidade": e.quantidade,
                "valor_centavos": e.valor_centavos,
                "cobranca": e.cobranca,
            }
            for e in locacao.extras.all()
        ]
    from apps.veiculos.models import Extra

    cadastro = {
        e.pk: e
        for e in Extra.objects.filter(pk__in=[x["extra_id"] for x in locacao.extras_rascunho])
    }
    return [
        {
            "id": item["extra_id"],
            "nome": cadastro[item["extra_id"]].nome,
            "quantidade": item["quantidade"],
            "valor_centavos": cadastro[item["extra_id"]].valor_centavos,
            "cobranca": cadastro[item["extra_id"]].cobranca,
        }
        for item in locacao.extras_rascunho
        if item["extra_id"] in cadastro
    ]


def _desconto(locacao: Locacao) -> dict[str, Any] | None:
    if not locacao.desconto_status:
        return None
    return {
        "status": locacao.desconto_status,
        "pedido_aprovacao_id": locacao.pedido_desconto_id,
        "pct": locacao.desconto_pedido_pct,
    }


def _devolucao(locacao: Locacao) -> dict[str, Any]:
    # LOC-16: na compra, sem devolução no fim previsto; só a do dia do encerramento aprovado.
    prevista = services.fim_da_devolucao(locacao)
    faltam = None
    if prevista is not None and locacao.status in (S.ATIVA, S.AGUARDANDO_RETIRADA):
        faltam = max(0, int((prevista - relogio.agora()).total_seconds() // 60))
    aviso = (
        f"Se atrasar, cobra {formatar_reais(locacao.diaria_centavos)} por dia a mais (diária)"
        if prevista is not None
        else None
    )
    return {
        "prevista_para": prevista,
        "faltam_minutos": faltam,
        "aviso_atraso": aviso,
        # A devolução com chegada, que `vistorias` fornece (ADR 0015); `null` sem chegada.
        "devolucao_id": leituras.blocos(LOCACAO, locacao).get("devolucao", {}).get("devolucao_id"),
    }


def _veiculo_da_troca(veiculo: Any) -> dict[str, Any]:
    return {"id": veiculo.pk, "placa": veiculo.placa, "modelo": veiculo.modelo}


def _troca(locacao: Locacao) -> dict[str, Any] | None:
    """A troca pendente (LOC-09, T-122): as concluídas ficam em `trechos` e no histórico."""
    troca = services.troca_pendente(locacao)
    if troca is None:
        return None
    caucao = None
    if troca.conta_caucao_id is not None:
        conta = (
            financeiro_selectors.contas_da_origem(ORIGEM, locacao.pk)
            .filter(pk=troca.conta_caucao_id)
            .first()
        )
        if conta is not None:
            caucao = {
                "conta_id": conta.pk,
                "valor_centavos": conta.valor_centavos,
                "status": conta.status,
            }
    return {
        "id": troca.pk,
        "status": troca.status,
        "motivo": troca.motivo,
        "pedida_em": troca.criado_em,
        "veiculo_antigo": _veiculo_da_troca(troca.veiculo_antigo),
        "veiculo_novo": _veiculo_da_troca(troca.veiculo_novo),
        **_vistorias_da_troca(troca),
        "preco": {
            "valor_periodo_centavos": troca.valor_periodo_centavos,
            "diaria_centavos": troca.diaria_centavos,
            "caucao_centavos": troca.caucao_centavos,
            "preco_do_dia": troca.preco_do_dia,
        },
        "caucao": caucao,
    }


def trocas_concluidas(locacao: Locacao | int) -> QuerySet[TrocaVeiculo]:
    """As trocas concluídas, com a diferença do período guardada, para o acerto (`vistorias`)."""
    locacao_id = locacao.pk if isinstance(locacao, Locacao) else locacao
    return (
        TrocaVeiculo.objects.select_related("veiculo_antigo", "veiculo_novo")
        .filter(locacao_id=locacao_id, status=StatusTroca.CONCLUIDA)
        .order_by("concluida_em", "id")
    )


def _cancelamento(locacao: Locacao) -> dict[str, Any] | None:
    """O pedido `APR-02` pendente ou o cancelamento aprovado (com o encerramento antecipado).
    Depois da retirada, a multa e o crédito são a estimativa para `data`: o acerto da devolução
    os recalcula pelo dia em que o veículo volta (T-116)."""
    if not _cancelamento_em_curso(locacao):
        return None
    credito = locacao.credito_encerramento_centavos or 0
    multa = locacao.multa_encerramento_centavos or 0
    # O encerramento antecipado (depois da retirada) grava quando foi aprovado.
    antes = locacao.encerramento_antecipado_aprovado_em is None and locacao.status in (
        *services.ANTES_DA_RETIRADA,
        S.CANCELADA,
    )
    automatico = EventoAuditoria.objects.filter(
        objeto_tipo="locacao", objeto_id=locacao.pk, acao="locacao.cancelar_nao_retirada"
    ).exists()
    return {
        "status": locacao.cancelamento_status,
        "pedido_aprovacao_id": locacao.pedido_cancelamento_id,
        "antes_da_retirada": antes,
        "automatico": automatico,
        "por_atraso": locacao.encerrada_por_atraso,  # LOC-16, sem APR-02
        "data": locacao.cancelamento_data,
        "multa_centavos": multa,
        "credito_centavos": credito,
        "devolver_centavos": max(0, credito - multa),
        "cobrar_centavos": max(0, multa - credito),
        "motivo": locacao.motivo_cancelamento,
    }


def _cliente_do_detalhe(locacao: Locacao, usuario: Any) -> dict[str, Any]:
    """USR-09: o celular e a CNH vêm com a locação, e `ficha_liberada` diz se o perfil abre a
    ficha do cliente; o vistoriador não abre (`GET /api/clientes/{id}/` responde 403)."""
    cliente = locacao.cliente
    return {
        "id": cliente.pk,
        "nome": cliente.nome,
        "celular": cliente.celular or None,
        "cnh_categoria": cliente.cnh_categoria or None,
        "ficha_liberada": getattr(usuario, "perfil", "") in clientes_selectors.PERFIS_QUE_VEEM,
    }


def _rotulo_da_conta(conta: Any) -> str:
    """Só a parcela sai como "Parcela N"; nos outros tipos, o rótulo do TipoConta ("Caução",
    "Entrada" da LOC-16, "Multa" etc.), como em `leituras._rotulo_da_conta` (T-524)."""
    if conta.tipo == "parcela":
        return f"Parcela {conta.numero_parcela}"
    return str(conta.get_tipo_display())


CAUCAO_ABATIDA = "caução abatida"
PAGA_COM_A_CAUCAO = "paga com a caução"
SERA_PAGA_COM_A_CAUCAO = "será paga com a caução"


def _ultima_da_compra(locacao: Locacao, conta: Any) -> bool:
    """D2 da revisão do Design System da T-420: a última parcela da compra, com valor, nasceu
    com a caução abatida (LOC-16)."""
    return (
        services.e_compra(locacao)
        and locacao.caucao_centavos > 0
        and conta.tipo == "parcela"
        and conta.nasceu_de_id is None
        and conta.numero_parcela == locacao.compra_parcelas
    )


def _mostra_a_paga_com_caucao(locacao: Locacao, contas: list[Any]) -> bool:
    """Se a ficha lista a última parcela de R$ 0,00 (e o aviso dela, T-543 · 16). Não no
    rascunho (sem contas), na cancelada nem depois do encerramento antes do fim, em que a
    caução volta a ser a da comum."""
    if not services.ultima_paga_com_caucao(locacao):
        return False
    if locacao.status == S.CANCELADA or (
        locacao.encerramento_antecipado_aprovado_em is not None or locacao.encerrada_por_atraso
    ):
        return False
    return any(c.tipo == "parcela" for c in contas)


def aviso_da_paga_com_caucao(locacao: Locacao, contas: list[Any]) -> str | None:
    """LOC-16 (T-543 · 16, opção A): o aviso no fim da seção Pagamentos quando a última parcela
    é de R$ 0,00. A numeração, o contrato e a proposta seguem com todas as parcelas."""
    if not _mostra_a_paga_com_caucao(locacao, contas):
        return None
    total = locacao.compra_parcelas or 0
    return (
        f"A parcela {total} é de R$ 0,00 e não gera cobrança: a caução paga essa parcela, "
        "e a sobra volta para o cliente na quitação."
    )


def _linha_paga_com_caucao(locacao: Locacao, contas: list[Any]) -> dict[str, Any] | None:
    """LOC-16 (CA-420-14, #575): a última parcela de R$ 0,00 não é conta a receber, mas a ficha
    mostra a linha dela, para a lista bater com o plano: "paga com a caução" com a caução paga,
    "será paga com a caução" antes, sem conta e sem botão. O rótulo é "Parcela 104 de 104"
    (T-543 · 16)."""
    if not _mostra_a_paga_com_caucao(locacao, contas):
        return None
    total = locacao.compra_parcelas or 0
    paga = services.caucao_paga(locacao, contas)
    caucao = next((c for c in contas if c.tipo == "caucao" and c.status == "paga"), None)
    return {
        "id": None,
        "tipo": "parcela",
        "numero": total,
        "total_parcelas": total,
        "vencimento": services.vencimento_da_parcela(locacao, total),
        "valor_centavos": 0,
        "status": "paga" if paga else "aberta",
        "forma": None,
        "pago_em": caucao.pago_em if paga and caucao is not None else None,
        "observacao": PAGA_COM_A_CAUCAO if paga else SERA_PAGA_COM_A_CAUCAO,
        "paga_com_caucao": True,
        "conta_id": None,
        "rotulo": f"Parcela {total} de {total}",
        "valor_hoje_centavos": 0,
        "acoes": {"receber": False},
    }


def _parcelas(
    locacao: Locacao, contas: list[Any], hoje: date, usuario: Any
) -> list[dict[str, Any]]:
    """Seção Pagamentos (FIN-18, LOC-17): cada conta com o rótulo, o valor de hoje e
    `acoes.receber`, que abre a mesma baixa de `Receber` (`conta_id`). Na compra, a última
    parcela leva "caução abatida" e, a de R$ 0,00, uma linha sem conta (LOC-16)."""
    perfil = getattr(usuario, "perfil", "")
    suporte = bool(getattr(usuario, "e_suporte", False))
    juros = financeiro_selectors.JurosDaPagina()
    linhas = []
    ordem = {"parcela": 0, "caucao": 1}  # as parcelas pelo número, a caução e depois o acerto
    contas = sorted(
        contas, key=lambda c: (ordem.get(c.tipo, 2), c.numero_parcela or 0, c.vencimento, c.pk)
    )
    for conta in contas:
        acoes_da_conta = financeiro_selectors.acoes_da_conta(conta, perfil, suporte, hoje)
        representacao = financeiro_selectors.representacao_conta(conta, hoje)
        if _ultima_da_compra(locacao, conta) and not representacao["observacao"]:
            representacao["observacao"] = CAUCAO_ABATIDA
        linhas.append(
            {
                **representacao,
                "paga_com_caucao": False,
                "conta_id": conta.pk,
                "rotulo": _rotulo_da_conta(conta),
                "valor_hoje_centavos": financeiro_selectors.valor_hoje(conta, hoje, juros)[
                    "total_centavos"
                ],
                "acoes": {"receber": acoes_da_conta["receber"]},
            }
        )
    zerada = _linha_paga_com_caucao(locacao, contas)
    if zerada is not None:
        depois_das_parcelas = sum(1 for linha in linhas if linha["tipo"] == "parcela")
        linhas.insert(depois_das_parcelas, zerada)
    return linhas


# --- Para retirar (LOC-17) ---


def _quando(momento: datetime) -> str:
    """ "07 out, 09:20", no fuso da empresa."""
    local = _local(momento)
    return f"{dia_curto(local.date())}, {local:%H:%M}"


def _acao(codigo: str, rotulo: str) -> dict[str, str]:
    return {"codigo": codigo, "rotulo": rotulo}


def _impedimentos_da_retirada(locacao: Locacao) -> list[str]:
    """As frases que impedem concluir a vistoria de saída: o cliente (CLI-02, CLI-03, CLI-05) e
    o CRLV e o seguro do veículo (VEI-03). As mesmas de `vistorias.services.concluir`."""
    hoje = services.data_local(relogio.agora(), locacao.filial)
    veiculo = locacao.veiculo
    frases = [
        i["mensagem"]
        for i in clientes_selectors.impedimentos_para_retirada(
            locacao.cliente, veiculo.tipo_veiculo, hoje
        )
    ]
    vencidos = veiculos_services.documentos_vencidos_que_bloqueiam(veiculo, hoje)
    if vencidos:
        frases.append(veiculos_services.documento_vencido(vencidos, antes="da retirada").mensagem)
    return frases


def _passo_da_vistoria(locacao: Locacao, acoes_da_locacao: dict[str, Any]) -> dict[str, Any]:
    if locacao.vistoria_saida_ok_em is not None:
        texto = f"Feita em {_quando(locacao.vistoria_saida_ok_em)}"
        return {"codigo": "vistoria_saida", "feito": True, "texto": texto, "acoes": []}
    impedimentos = _impedimentos_da_retirada(locacao)
    acoes_do_passo = []
    if acoes_da_locacao["continuar_vistoria"]:
        acoes_do_passo.append(_acao("continuar_vistoria", "Fazer vistoria de saída"))
    return {
        "codigo": "vistoria_saida",
        "feito": False,
        "texto": impedimentos[0] if impedimentos else "Falta a vistoria de saída",
        "acoes": acoes_do_passo,
    }


def _passo_do_contrato(
    locacao: Locacao, contrato: Contrato | None, acoes_da_locacao: dict[str, Any]
) -> dict[str, Any]:
    if locacao.contrato_assinado_em is not None:
        texto = f"Assinado em {_quando(locacao.contrato_assinado_em)}"
        return {"codigo": "contrato", "feito": True, "texto": texto, "acoes": []}
    acoes_do_passo = []
    if contrato is not None and contrato.status == StatusContrato.ENVIADO:
        if acoes_da_locacao["reenviar_contrato"]:
            acoes_do_passo.append(_acao("reenviar_contrato", "Reenviar"))
        if acoes_da_locacao["copiar_link_contrato"]:
            acoes_do_passo.append(_acao("copiar_link_contrato", "Copiar link para assinar"))
        texto = "Falta a assinatura do cliente"
        return {"codigo": "contrato", "feito": False, "texto": texto, "acoes": acoes_do_passo}
    if acoes_da_locacao["gerar_contrato"]:
        acoes_do_passo.append(_acao("gerar_contrato", "Enviar contrato"))
    texto = "Falta enviar o contrato"
    return {"codigo": "contrato", "feito": False, "texto": texto, "acoes": acoes_do_passo}


def _nome_da_primeira(locacao: Locacao) -> str:
    """Como o 1º pagamento chama a 1ª parcela ("1ª semana R$ 329,00")."""
    compra = services.e_compra(locacao)
    if locacao.periodicidade == Periodicidade.DIARIA:
        return "1ª diária" if compra else "diárias"  # na compra, uma parcela por dia (LOC-16)
    if locacao.periodicidade == Periodicidade.QUINZENAL:
        return "1ª quinzena"
    if locacao.periodicidade == Periodicidade.MENSAL:
        if locacao.parcelamento_mensal in PARTES_DO_MES:  # 4 semanais ou 2 quinzenais
            return "1ª parcela"
        return "1º mês"
    return "1ª semana"


def _passo_do_pagamento(
    locacao: Locacao, contas: list[Any], hoje: date, ve_valores: bool
) -> dict[str, Any]:
    """1ª parcela **e** caução (LOC-17, FIN-18), pelo valor de hoje de cada uma (sem multa nem
    juros antes da retirada, FIN-03). Cada conta se recebe na seção Pagamentos."""
    primeiras = [c for c in contas if do_primeiro_pagamento(c)]
    # A parcela, a entrada e a caução, nessa ordem.
    primeiras.sort(key=lambda c: ORDEM_DO_PRIMEIRO_PAGAMENTO.get(c.tipo, 3))
    if locacao.primeiro_pagamento_em is not None:
        quando = dia_curto(_local(locacao.primeiro_pagamento_em).date())
        pago = sum(c.valor_centavos for c in primeiras if c.status == "paga")
        texto = f"Pago em {quando} · {formatar_reais(pago)}" if ve_valores else f"Pago em {quando}"
        return {"codigo": "pagamento", "feito": True, "texto": texto, "acoes": []}
    if not ve_valores:  # o vistoriador não vê valores (`sem_valores`)
        return {"codigo": "pagamento", "feito": False, "texto": "Falta o 1º pagamento", "acoes": []}
    juros = financeiro_selectors.JurosDaPagina()
    faltam = [
        (c, financeiro_selectors.valor_hoje(c, hoje, juros)["total_centavos"])
        for c in primeiras
        if c.status == "aberta"
    ]
    nomes = [
        f"{ {'caucao': 'caução', 'entrada': 'entrada'}.get(c.tipo) or _nome_da_primeira(locacao) } "
        f"{formatar_reais(v)}"
        for c, v in faltam
    ]
    total = sum(v for _, v in faltam)
    texto = f"Falta receber {formatar_reais(total)}: {' e '.join(nomes)}"
    return {"codigo": "pagamento", "feito": False, "texto": texto, "acoes": []}


def para_retirar(
    locacao: Locacao,
    usuario: Any,
    contrato: Contrato | None,
    contas: list[Any],
    acoes_da_locacao: dict[str, Any],
) -> dict[str, Any] | None:
    """LOC-17: os três passos da retirada, cada um feito ou o que falta, com as ações de quem
    pode fazê-las, e o prazo da LOC-12. Só na `aguardando_retirada`; a tela não decide nada."""
    if locacao.status != S.AGUARDANDO_RETIRADA:
        return None
    ultimo = ultimo_dia_retirada(locacao)
    cancela = ultimo + timedelta(days=1)
    ve_valores = getattr(usuario, "perfil", "") != "vistoriador"
    passos = [
        _passo_da_vistoria(locacao, acoes_da_locacao),
        _passo_do_contrato(locacao, contrato, acoes_da_locacao),
        _passo_do_pagamento(locacao, contas, relogio.hoje(), ve_valores),
    ]
    return {
        "passos": passos,
        "prazo": (
            f"Retire até {dia_curto(ultimo)}. "
            f"Sem retirada, a locação é cancelada em {dia_curto(cancela)}."
        ),
        "registrar_retirada": _registrar_retirada(locacao, passos, acoes_da_locacao),
    }


def _registrar_retirada(
    locacao: Locacao, passos: list[dict[str, Any]], acoes_da_locacao: dict[str, Any]
) -> dict[str, Any] | None:
    """O botão "Registrar retirada" (LOC-17), só para quem pode (`acoes.registrar_retirada`).
    Sem a vistoria de saída, `disponivel` é false e `aviso` diz por quê (a API recusa com 409).
    `faltas` são os textos dos passos que faltam, para a confirmação."""
    if not acoes_da_locacao["registrar_retirada"]:
        return None
    disponivel = locacao.vistoria_saida_ok_em is not None
    return {
        "rotulo": "Registrar retirada",
        "disponivel": disponivel,
        "aviso": None if disponivel else "Faça a vistoria de saída antes da retirada.",
        "titulo": "Registrar retirada?",
        "faltas": [p["texto"] for p in passos if not p["feito"]],
        "motivo_obrigatorio": "Informe o motivo.",
    }


def pendencias_da_retirada(
    locacao: Locacao,
    usuario: Any,
    contrato: Contrato | None,
    contas: list[Any],
    acoes_da_locacao: dict[str, Any],
) -> dict[str, Any] | None:
    """LOC-17: depois da retirada à mão, o que faltava, com a mesma ação de cada passo. Some
    quando tudo está feito, e não existe na retirada sozinha."""
    if not tem_pendencia_da_retirada(locacao):
        return None
    ve_valores = getattr(usuario, "perfil", "") != "vistoriador"
    passos = [
        _passo_do_contrato(locacao, contrato, acoes_da_locacao),
        _passo_do_pagamento(locacao, contas, relogio.hoje(), ve_valores),
    ]
    return {"passos": [p for p in passos if not p["feito"]]}


def detalhe(locacao: Locacao, usuario: Any) -> dict[str, Any]:
    hoje = relogio.hoje()
    contrato = contratos_selectors.contrato_vigente(ORIGEM, locacao.pk)
    contas = list(financeiro_selectors.contas_da_origem(ORIGEM, locacao.pk))
    parcelas = _parcelas(locacao, contas, hoje, usuario)
    acoes_da_locacao = acoes(locacao, usuario, contrato)
    efetivo = locacao.valor_periodo_centavos - aplicar_percentual(
        locacao.valor_periodo_centavos, locacao.desconto_pct
    )
    vendedor = locacao.vendedor
    return {
        **linha(locacao),
        "cliente": _cliente_do_detalhe(locacao, usuario),
        "filial": {"id": locacao.filial_id, "nome": locacao.filial.nome},
        "vendedor": {"id": vendedor.pk, "nome": vendedor.nome},
        "periodos": locacao.periodos,
        "precos": {
            "valor_periodo_centavos": efetivo,
            "diaria_centavos": locacao.diaria_centavos,
            "caucao_centavos": locacao.caucao_centavos,
            "desconto_pct": locacao.desconto_pct,
            "assinado_em_preco_de": locacao.precos_de,
            # ADR 0041, item 5: o que a confirmação congelou do plano e das regras do veículo.
            "caucao_parcelas": locacao.caucao_parcelas,
            "multa_minima_centavos": services.multa_minima(locacao),
            "franquia_km": locacao.franquia_km,
            "km_excedente_centavos": locacao.km_excedente_centavos,
        },
        "plano_veiculo": (
            {"id": locacao.plano_veiculo_id, "nome": locacao.plano_veiculo.rotulo}
            if locacao.plano_veiculo
            else None
        ),
        "desconto": _desconto(locacao),
        "extras": _extras(locacao),
        "km_saida": locacao.km_saida,
        "km_livre": locacao.franquia_km is None,  # VEI-12: sem franquia, km livre
        "forma_pagamento": locacao.forma_pagamento,
        "parcelamento_mensal": locacao.parcelamento_mensal or None,
        "primeiro_vencimento": locacao.primeiro_vencimento,
        "condicoes": {
            "vistoria_saida_ok_em": locacao.vistoria_saida_ok_em,
            "contrato_assinado_em": locacao.contrato_assinado_em,
            "primeiro_pagamento_em": locacao.primeiro_pagamento_em,
        },
        "parcelas": parcelas,
        "total_pago_centavos": sum(p["valor_centavos"] for p in parcelas if p["status"] == "paga"),
        "contrato": contratos_selectors.resumo(contrato),
        "devolucao": _devolucao(locacao),
        "trechos": [
            {"veiculo": t.veiculo.placa, "inicio": t.inicio, "fim": t.fim}
            for t in locacao.trechos.select_related("veiculo")
        ],
        "cancelamento": _cancelamento(locacao),
        "prazo_retirada": prazo_retirada(locacao),
        "para_retirar": para_retirar(locacao, usuario, contrato, contas, acoes_da_locacao),
        "pendencias_retirada": pendencias_da_retirada(
            locacao, usuario, contrato, contas, acoes_da_locacao
        ),
        "troca": _troca(locacao),
        "compra": compra(locacao, usuario, contas),
        "compra_desligada": compra_desligada(locacao, acoes_da_locacao),
        "acoes": acoes_da_locacao,
    }


def compra_desligada(locacao: Locacao, acoes_da_locacao: dict[str, Any]) -> dict[str, Any] | None:
    """LOC-18 (ponto T-523 · 7, CA-523-18): o rascunho com intenção de compra de antes da chave
    desligada abre com o tipo travado, o aviso no topo e o Confirmar travado. `mudar_para` é o
    tipo que a tela oferece no lugar (a comum, para quem edita o rascunho); mudar limpa o veículo
    e o plano de compra na tela, e o cliente fica. Fora desse caso, `null`: ligada de novo, o
    rascunho volta como estava."""
    if not services.compra_desligada_no_rascunho(locacao):
        return None
    comum = TipoLocacao.COMUM
    return {
        "aviso": services.RASCUNHO_DA_COMPRA_DESLIGADA,
        "mudar_para": (
            {"valor": comum.value, "rotulo": comum.label} if acoes_da_locacao["editar"] else None
        ),
    }


# --- Locação com intenção de compra (LOC-16, T-420, ADR 0037) ---


def _data_curta(momento: datetime) -> str:
    return _local(momento).strftime("%d/%m/%Y")


def _venda(locacao: Locacao, usuario: Any) -> dict[str, Any] | None:
    """A venda da locação (VEN-29), que nasce na retirada e `vendas` fornece pelo bloco
    `compra_venda` (ADR 0015). Sem o fornecedor, ou sem venda (antes da retirada), `None`. O
    botão "Transferência feita" é daqui, e só depois da quitação (`transferencia.pendente`)."""
    bloco = leituras.bloco(LOCACAO, "compra_venda", locacao)
    if not bloco:  # o fornecedor devolve None: `bloco` vem `{}`
        return None
    pendente = bool((bloco.get("transferencia") or {}).get("pendente"))
    return {
        **bloco,
        "acoes": {
            "registrar_transferencia": pendente
            and getattr(usuario, "perfil", "") in REGISTRAM_TRANSFERENCIA
            and not getattr(usuario, "e_suporte", False)
        },
    }


def _falta_para_quitar(contas: list[Any], hoje: date) -> list[dict[str, Any]]:
    """As outras contas da locação em aberto (avaria, multa), com o valor do dia (FIN-03)."""
    juros = financeiro_selectors.JurosDaPagina()
    falta = []
    for conta in contas:
        if conta.status != "aberta" or conta.tipo == "parcela":
            continue
        rotulo = conta.get_tipo_display()
        if conta.observacao:
            rotulo = f"{rotulo} · {conta.observacao}"
        falta.append(
            {
                "conta_id": conta.pk,
                "rotulo": rotulo,
                "valor_centavos": financeiro_selectors.valor_hoje(conta, hoje, juros)[
                    "total_centavos"
                ],
            }
        )
    return falta


def _andamento(
    locacao: Locacao, pagas: int, total: int, venda: dict[str, Any] | None
) -> str | None:
    """Os textos fixados pelo produto em 05 nov 2026 (LOC-16 "Na tela", CA-420-18)."""
    if locacao.quitada_em is not None:
        quitada = f"Quitada em {_data_curta(locacao.quitada_em)}"
        feita_em = ((venda or {}).get("transferencia") or {}).get("feita_em")
        if feita_em:
            dia = feita_em if isinstance(feita_em, date) else date.fromisoformat(str(feita_em))
            return f"{quitada} · transferência feita em {dia:%d/%m/%Y}"
        return f"{quitada} · falta a transferência no Detran"
    if locacao.status not in (S.ATIVA, S.DEVOLUCAO_ATRASADA) or pagas == 0:
        return None
    if pagas >= total:
        return f"{total} de {total} parcelas pagas · faltam as contas abaixo para a transferência"
    faltam = total - pagas
    if faltam == 1:
        return f"Parcela {pagas} de {total} · falta 1 para a transferência"
    return f"Parcela {pagas} de {total} · faltam {faltam} para a transferência"


NOME_DA_COMPRA = "Locação com compra"  # o plano de compra do veículo (VEI-16)


def compra(locacao: Locacao, usuario: Any, contas: list[Any]) -> dict[str, Any] | None:
    """O bloco `compra` do detalhe; `None` na comum. No rascunho, os valores do plano escolhido;
    depois, os congelados na confirmação (LOC-15). A tela não conta parcelas (LOC-16)."""
    if not services.e_compra(locacao):
        return None
    plano = locacao.plano_compra  # as locações de antes, pelo plano da categoria
    total = locacao.compra_parcelas or (plano.parcelas if plano else 0)
    valor = locacao.compra_valor_parcela_centavos or (plano.valor_parcela_centavos if plano else 0)
    nome_do_plano = (
        {"id": plano.pk, "nome": plano.nome}
        if plano
        else {"id": locacao.plano_compra_veiculo_id, "nome": NOME_DA_COMPRA}
        if locacao.plano_compra_veiculo_id
        else None
    )
    caucao = locacao.caucao_centavos
    pagas = services.parcelas_pagas(locacao, contas)
    # VEN-29 (CA-523-05): a venda aparece desde a retirada, não só na quitação.
    venda = _venda(locacao, usuario)
    caucao_paga = services.caucao_paga(locacao, contas)
    # As contas de parcela todas pagas: a de R$ 0,00 só espera a caução (LOC-16, #575).
    contas_pagas = pagas + int(services.ultima_paga_com_caucao(locacao) and not caucao_paga)
    falta = (
        _falta_para_quitar(contas, relogio.hoje())
        if contas_pagas >= total and locacao.quitada_em is None
        else []
    )
    if (
        contas_pagas >= total
        and locacao.quitada_em is None
        and not any(f["rotulo"].startswith("Caução") for f in falta)
        and not caucao_paga
    ):
        # M-01: sem a caução paga, a compra não quita; a ficha diz o que falta.
        falta.append({"conta_id": None, "rotulo": "Caução não paga", "valor_centavos": caucao})
    return {
        "plano": nome_do_plano,
        "periodicidade": locacao.periodicidade,
        "entrada_centavos": locacao.compra_entrada_centavos or 0,
        "parcelas_total": total,
        "parcelas_pagas": pagas,
        "valor_parcela_centavos": valor,
        "ultima_parcela_centavos": calculo.ultima_parcela_da_compra(valor, caucao),
        "sobra_caucao_centavos": calculo.sobra_da_caucao(valor, caucao),
        "andamento": _andamento(locacao, pagas, total, venda),
        "falta_para_quitar": falta,
        "aviso_ultima_parcela": aviso_da_paga_com_caucao(locacao, contas),
        "quitada_em": locacao.quitada_em,
        "venda": venda,
    }


# LOC-12 (T-410): a função única do prazo mora em `services`; este é o nome do contrato.
ultimo_dia_retirada = services.ultimo_dia_retirada


def prazo_retirada(locacao: Locacao) -> dict[str, date] | None:
    """LOC-12, AUT-17: o último dia para retirar e o dia em que a tarefa cancela, só na locação
    `aguardando_retirada`."""
    if locacao.status != S.AGUARDANDO_RETIRADA:
        return None
    ultimo = ultimo_dia_retirada(locacao)
    return {"ultimo_dia": ultimo, "cancela_em": ultimo + timedelta(days=1)}


def sem_valores(dados: Any) -> Any:
    """Vistoriador: nenhum campo `_centavos`, nem pagamento, preços ou parcelas (`Vistoriador`:
    "Valores e dados de pagamento ficam ocultos")."""
    if isinstance(dados, dict):
        return {
            chave: sem_valores(valor)
            for chave, valor in dados.items()
            if not chave.endswith("_centavos")
            and chave
            not in ("pagamento", "precos", "parcelas", "desconto", "extras", "preco", "caucao")
        }
    if isinstance(dados, list):
        return [sem_valores(item) for item in dados]
    return dados


# --- Histórico (linha do tempo de Locacao-Detalhe) ---

ROTULOS_DO_HISTORICO = {
    "locacao.criar": ("Rascunho criado", "status"),
    "locacao.confirmar": ("Locação confirmada", "status"),
    "locacao.vistoria_saida": ("Vistoria de saída", "vistoria"),
    "locacao.contrato_assinado": ("Contrato assinado", "contrato"),
    "locacao.primeiro_pagamento": ("1º pagamento recebido", "pagamento"),
    "locacao.ativar": ("Retirada", "status"),  # eventos de antes da T-451
    "locacao.retirada": ("Retirada", "status"),  # LOC-17
    "locacao.aprovar_desconto": ("Desconto aprovado", "status"),
    "locacao.recusar_desconto": ("Desconto recusado", "status"),
    "locacao.cancelar_rascunho": ("Rascunho cancelado", "status"),
    "locacao.renovar": ("Locação renovada", "status"),
    "locacao.marcar_atraso": ("Devolução atrasada", "status"),
    "locacao.pedir_cancelamento": ("Cancelamento pedido", "status"),
    "locacao.recusar_cancelamento": ("Cancelamento recusado", "status"),
    "locacao.cancelar_pedido_cancelamento": ("Pedido de cancelamento cancelado", "status"),
    "locacao.cancelar": ("Locação cancelada", "status"),
    "locacao.cancelar_nao_retirada": ("Cancelada: não retirada em 3 dias", "status"),
    "locacao.aprovar_encerramento": ("Encerramento antecipado aprovado", "status"),
    "locacao.encerrar": ("Locação encerrada", "status"),
    "locacao.encerrar_por_atraso": ("Encerrada por atraso", "status"),  # LOC-16
    "locacao.quitar": ("Locação quitada", "status"),  # LOC-16
}


def historico(locacao: Locacao, usuario: Any) -> list[dict[str, Any]]:
    """Eventos de auditoria da locação e pagamentos das contas dela (o vistoriador não vê os
    pagamentos). As vistorias entram com a T-016."""
    itens: list[dict[str, Any]] = []
    for evento in EventoAuditoria.objects.filter(objeto_tipo="locacao", objeto_id=locacao.pk):
        rotulo, tipo = ROTULOS_DO_HISTORICO.get(evento.acao, (evento.acao, "status"))
        itens.append(
            {"em": evento.ocorrido_em, "rotulo": rotulo, "detalhe": evento.ator_nome, "tipo": tipo}
        )
    if getattr(usuario, "perfil", "") != "vistoriador":
        for conta in financeiro_selectors.contas_da_origem(ORIGEM, locacao.pk).filter(
            status="paga"
        ):
            valor = formatar_reais(conta.valor_centavos)
            itens.append(
                {
                    "em": conta.pago_em,
                    "rotulo": f"{_rotulo_da_conta(conta)} paga · {valor}",
                    "detalhe": conta.get_forma_display() if conta.forma else "",
                    "tipo": "pagamento",
                }
            )
    if getattr(usuario, "perfil", "") == "vistoriador":
        itens = [item for item in itens if item["tipo"] != "pagamento"]
    return sorted(itens, key=lambda item: item["em"], reverse=True)


# --- Renovação, atraso e cancelamento (LOC-08, LOC-10 a LOC-13) ---


def calcular_atraso(locacao: Locacao, momento: datetime | None = None) -> dict[str, Any]:
    """`{dias, valor_centavos}` para o acerto da devolução (T-016; LOC-10, LOC-11, FIL-03)."""
    return services.calcular_atraso(locacao, momento)


def calcular_encerramento_antecipado(locacao: Locacao, dia: date | None = None) -> dict[str, Any]:
    """LOC-12 e LOC-13; o mesmo cálculo de `cancelamento/simular`."""
    return services.calcular_encerramento(locacao, dia).como_dict()


def simular_renovacao(locacao: Locacao, dados: dict[str, Any]) -> dict[str, Any]:
    renovacao = services.montar_renovacao(locacao, dados)
    conta = renovacao.calculo
    return {
        "fim_previsto_atual": locacao.fim_previsto,
        "fim_previsto": conta.fim_previsto,
        "periodos": conta.periodos,
        "valor_periodo_centavos": conta.valor_periodo_centavos,
        "parcelas_novas": [
            {"numero": p.numero, "vencimento": p.vencimento, "valor_centavos": p.valor_centavos}
            for p in conta.parcelas
        ],
        "total_centavos": sum(p.valor_centavos for p in conta.parcelas),
    }


def locacao_aberta(veiculo: Any) -> Locacao | None:
    """A locação `aguardando_retirada`, `ativa` ou `devolucao_atrasada` do veículo (no máximo
    uma, LOC-03). Lida pela movimentação ao criar e ao iniciar (MOV-03, ADR 0028)."""
    return Locacao.objects.filter(veiculo=veiculo, status__in=ABERTAS).order_by("-id").first()


def tipos_da_nova_locacao() -> dict[str, Any]:
    """`GET /api/locacoes/tipos/` (LOC-18): os tipos que a Nova locação oferece. Com a locação
    com intenção de compra desligada, só a comum; a tela também esconde o plano de compra e o
    veículo que só tem ele."""
    ligada = services.compra_ligada()
    # LOC-16 (T-543): a locação com intenção de compra nasce só pela venda (VEN-29).
    tipos = [TipoLocacao.COMUM]
    return {
        "compra_ligada": ligada,
        "tipos": [{"valor": t.value, "rotulo": t.label} for t in tipos],
    }
