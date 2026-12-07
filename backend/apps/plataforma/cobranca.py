"""Cobrança das assinaturas no painel da plataforma (T-525 leva 2; `docs/api/plataforma.md`,
"Faturas e cobrança · leva 2"; `PLT-02`, `PLT-10`, `PLT-14`, `PLT-19`).

Lê só o `public`: `FaturaAssinatura`, `Empresa` e os eventos do `public`. A fatura se identifica
pelo `id` (o `FAT-` é sequencial por empresa, PR #822). Os marcos da régua vêm dos eventos
`fatura_assinatura.regua`, que já são a marca de cada envio; o Cobrar à mão grava
`fatura_assinatura.cobrar` e não muda o vencimento nem os marcos.

Todos os momentos comparados aqui saem do `comum.relogio` (o `ocorrido_em` dos eventos também),
para a data simulada (`GIRO_DATA_REFERENCIA`) não misturar relógios.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from django.db import transaction
from django.db.models import Count, Q, QuerySet, Sum
from django.utils import timezone
from django_tenants.utils import get_public_schema_name

from comum import relogio
from comum.auditoria import Categoria, registrar_evento
from comum.dinheiro import formatar_reais
from comum.erros import Conflito, NaoEncontrado
from integracoes.whatsapp import provedor_real

from . import selectors, services
from .calendario import dia_e_mes
from .models import (
    TENTATIVAS_DO_CARTAO,
    Empresa,
    FaturaAssinatura,
    FormaAssinatura,
    FormaPagaFatura,
    FormaPagamentoAssinatura,
    SituacaoNota,
    StatusFatura,
)

ABAS = ("todas", "atrasadas", "abertas", "pagas")
FORMAS = tuple(FormaAssinatura.values)
DIAS_ATE_SUSPENDER = services.DIAS_ATE_SUSPENDER  # PLT-02: D+15
REPETIDO_EM = timedelta(seconds=60)  # o clique repetido não manda de novo
MAXIMO_DO_LOTE = 200

SO_ABERTA_OU_ATRASADA = ("PLT-19", "Só a fatura aberta ou atrasada pode ser cobrada.")
FATURA_NAO_ENCONTRADA = ("nao_encontrado", "Fatura não encontrada.")
# Padrão (a) do ponto L2-4 (#824, #826), até o dono responder: sem link, a apagada não se cobra.
APAGADA_SEM_LINK = (
    "PLT-19",
    "Esta fatura não tem link de pagamento: a empresa foi apagada sem cobrança emitida.",
)

ACAO_DA_REGUA = "fatura_assinatura.regua"
ACAO_DO_COBRAR = "fatura_assinatura.cobrar"
# Os marcos da PLT-02, como a tela os mostra.
NOME_DO_MARCO = {
    "D-3": "Lembrete D-3",
    "D0": "Vence hoje",
    "D+3": "Lembrete D+3",
    "D+7": "Aviso de suspensão D+7",
}
FORMA_PAGA = {
    FormaPagaFatura.PIX: "Pix",
    FormaPagaFatura.BOLETO: "boleto",
    FormaPagaFatura.CARTAO: "cartão",
}
SEM_ACEITE = "Sem o aceite de mensagens pelo WhatsApp."
SEM_CELULAR = "Sem celular do responsável."
WHATSAPP_DESLIGADO = "O envio pelo WhatsApp ainda não está ligado."


# --- Base ---


def _faturas() -> QuerySet[FaturaAssinatura]:
    """As faturas das empresas prontas (a reserva é inalcançável, ADR 0040), sem o `public`."""
    return (
        FaturaAssinatura.objects.filter(empresa__schema_pronto_em__isnull=False)
        .exclude(empresa__schema_name=get_public_schema_name())
        .select_related("empresa", "plano", "empresa__forma_pagamento")
    )


def _seguinte(mes: date) -> date:
    return (mes + timedelta(days=32)).replace(day=1)


def _no_mes(mes: date) -> Q:
    return Q(vencimento__gte=mes, vencimento__lt=_seguinte(mes))


def _inicio_do_dia(dia: date) -> datetime:
    return timezone.make_aware(datetime.combine(dia, datetime.min.time()))


def _dias(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _canais_texto(canais: Iterable[str]) -> str:
    nomes = ["e-mail" if c == "email" else "WhatsApp" for c in canais]
    return " e ".join(nomes)


# --- Lista (GET faturas/) ---


def filtrar_faturas(
    *,
    aba: str,
    mes: date,
    empresa: int | None = None,
    busca: str | None = None,
    forma: str | None = None,
    nota: str | None = None,
    status: str | None = None,
) -> QuerySet[FaturaAssinatura]:
    """PLT-14 (ponto P14): as do mês são as que vencem no mês mais as atrasadas de qualquer mês;
    a aba `atrasadas` ignora o mês; `abertas` e `pagas` ficam só no mês. A cancelada só com
    `?status=cancelada`."""
    qs = _faturas()
    if status == StatusFatura.CANCELADA:
        qs = qs.filter(status=StatusFatura.CANCELADA)
    else:
        qs = qs.exclude(status=StatusFatura.CANCELADA)
    if empresa is not None:
        qs = qs.filter(empresa_id=empresa)
    if busca and busca.strip():
        termo = busca.strip()
        condicao = (
            Q(codigo__icontains=termo)
            | Q(empresa__razao_social__icontains=termo)
            | Q(empresa__nome_exibicao__icontains=termo)
            | Q(tomador_razao_social__icontains=termo)
        )
        digitos = "".join(c for c in termo if c.isdigit())
        if len(digitos) >= 3:
            condicao |= Q(empresa__cnpj__contains=digitos) | Q(tomador_cnpj__contains=digitos)
        qs = qs.filter(condicao)
    if forma:
        qs = qs.filter(empresa__forma_pagamento__forma=forma)
    if nota == "pendente":
        qs = qs.filter(status=StatusFatura.PAGA).exclude(nota_situacao=SituacaoNota.EMITIDA)
    if status == StatusFatura.CANCELADA:
        return qs.filter(_no_mes(mes))
    if aba == "atrasadas":
        return qs.filter(status=StatusFatura.ATRASADA)
    if aba == "abertas":
        return qs.filter(_no_mes(mes), status=StatusFatura.ABERTA)
    if aba == "pagas":
        return qs.filter(_no_mes(mes), status=StatusFatura.PAGA)
    return qs.filter(_no_mes(mes) | Q(status=StatusFatura.ATRASADA))


def contagens(mes: date) -> dict[str, int]:
    """As abas do mês, sem os outros filtros (como as de Empresas)."""
    do_mes = _no_mes(mes)
    atrasada = Q(status=StatusFatura.ATRASADA)
    total: dict[str, int] = (
        _faturas()
        .exclude(status=StatusFatura.CANCELADA)
        .aggregate(
            todas=Count("id", filter=do_mes | atrasada),
            atrasadas=Count("id", filter=atrasada),
            abertas=Count("id", filter=do_mes & Q(status=StatusFatura.ABERTA)),
            pagas=Count("id", filter=do_mes & Q(status=StatusFatura.PAGA)),
        )
    )
    return total


def quantas_atrasadas() -> int:
    """O contador `cobranca` do menu: as faturas `atrasada`, de qualquer mês."""
    return int(_faturas().filter(status=StatusFatura.ATRASADA).count())


def resumo(mes: date) -> dict[str, int]:
    hoje = relogio.hoje()
    faturas = _faturas()
    vivas = faturas.exclude(status=StatusFatura.CANCELADA)
    recebido = faturas.filter(
        status=StatusFatura.PAGA,
        pago_em__gte=_inicio_do_dia(mes),
        pago_em__lt=_inicio_do_dia(_seguinte(mes)),
    ).aggregate(soma=Sum("valor_centavos"))["soma"]
    recusado = vivas.filter(status__in=services.EM_ABERTO, cartao_recusado_em__isnull=False)
    inadimplentes = selectors._da_visao_geral().filter(status=Empresa.Status.INADIMPLENTE)
    return {
        "recebido_centavos": int(recebido or 0),
        "faturas_pagas": vivas.filter(_no_mes(mes), status=StatusFatura.PAGA).count(),
        "faturas_do_mes": vivas.filter(_no_mes(mes)).count(),
        "em_aberto": vivas.filter(status=StatusFatura.ABERTA).count(),
        "atrasadas": vivas.filter(status=StatusFatura.ATRASADA).count(),
        "suspendem_em_3_dias": selectors._suspendem_em_3_dias(inadimplentes, hoje),
        "cartao_recusado": recusado.count(),
        # PLT-02: com uma recusa só, o parceiro tenta de novo no dia seguinte.
        "nova_tentativa_amanha": recusado.filter(
            tentativas_cartao__lt=TENTATIVAS_DO_CARTAO
        ).count(),
    }


# --- Marcos da régua e envios ---


@dataclass(frozen=True)
class Envio:
    """Um envio já feito: um marco da régua ou uma cobrança à mão."""

    em: datetime
    marco: str | None  # None no Cobrar
    canais: tuple[str, ...]
    por: str = ""


def _envios(ids: Iterable[int]) -> dict[int, list[Envio]]:
    from apps.auditoria.models import EventoAuditoria

    por_fatura: dict[int, list[Envio]] = defaultdict(list)
    eventos = EventoAuditoria.objects.filter(
        objeto_tipo=FaturaAssinatura._meta.model_name,
        objeto_id__in=list(ids),
        acao__in=(ACAO_DA_REGUA, ACAO_DO_COBRAR),
    ).order_by("ocorrido_em", "id")
    for evento in eventos:
        depois = evento.depois or {}
        canais: tuple[str, ...]
        if evento.acao == ACAO_DA_REGUA:
            canais = ("email", "whatsapp") if depois.get("whatsapp") else ("email",)
            envio = Envio(evento.ocorrido_em, str(depois.get("marco", "")), canais)
        else:
            canais = tuple(str(c) for c in depois.get("canais", ["email"]))
            envio = Envio(evento.ocorrido_em, None, canais, evento.ator_nome)
        por_fatura[int(evento.objeto_id or 0)].append(envio)
    return por_fatura


def _rotulo_do_envio(envio: Envio, separador: str = " · ") -> str:
    canais = _canais_texto(envio.canais)
    if envio.marco is None:
        return f"Cobrança enviada por {envio.por}{separador}{canais}"
    nome = NOME_DO_MARCO.get(envio.marco, envio.marco)
    return f"{nome}{separador}{canais}"


def _ultimo_marco(envios: list[Envio], hoje: date) -> str | None:
    marcos = [e for e in envios if e.marco]
    if not marcos:
        return None
    ultimo = marcos[-1]
    quando = "hoje" if timezone.localtime(ultimo.em).date() == hoje else "enviado"
    return f"Lembrete {ultimo.marco} {quando}"


def _d15(empresas: Iterable[int]) -> dict[int, date]:
    """O D+15 da fatura atrasada mais antiga de cada empresa (PLT-02)."""
    mais_antiga: dict[int, date] = {}
    for empresa_id, vencimento in (
        FaturaAssinatura.objects.filter(empresa_id__in=list(empresas), status=StatusFatura.ATRASADA)
        .order_by("vencimento")
        .values_list("empresa_id", "vencimento")
    ):
        mais_antiga.setdefault(empresa_id, vencimento)
    return {e: v + timedelta(days=DIAS_ATE_SUSPENDER) for e, v in mais_antiga.items()}


def suspensao_automatica_em(fatura: FaturaAssinatura) -> date | None:
    """O D+15 da fatura atrasada mais antiga, só com a empresa `inadimplente`."""
    if fatura.empresa.status != Empresa.Status.INADIMPLENTE:
        return None
    return _d15([fatura.empresa_id]).get(fatura.empresa_id)


# --- Linhas ---


@dataclass(frozen=True)
class Contexto:
    hoje: date
    envios: dict[int, list[Envio]]
    d15: dict[int, date]


def contexto(faturas: list[FaturaAssinatura]) -> Contexto:
    inadimplentes = {
        f.empresa_id for f in faturas if f.empresa.status == Empresa.Status.INADIMPLENTE
    }
    return Contexto(relogio.hoje(), _envios(f.pk for f in faturas), _d15(inadimplentes))


def empresa_da_fatura(fatura: FaturaAssinatura) -> dict[str, Any]:
    """Empresa apagada (AUD-08): o tomador gravado na fatura, ou "Dados apagados" com o CNPJ."""
    empresa = fatura.empresa
    if empresa.apagada_em is not None:
        return {
            "id": empresa.pk,
            "nome_exibicao": fatura.tomador_razao_social or "Dados apagados",
            "cnpj": fatura.tomador_cnpj or empresa.cnpj or "",
            "apagada": True,
        }
    return {
        "id": empresa.pk,
        "nome_exibicao": empresa.nome_exibicao,
        "cnpj": empresa.cnpj or "",
        "apagada": False,
    }


def _situacao(fatura: FaturaAssinatura, ctx: Contexto) -> dict[str, Any]:
    hoje = ctx.hoje
    envios = ctx.envios.get(fatura.pk, [])
    if fatura.status == StatusFatura.PAGA:
        pago = timezone.localtime(fatura.pago_em).date() if fatura.pago_em else hoje
        return {"rotulo": "Paga", "detalhe": f"Paga em {dia_e_mes(pago)}", "tom": "sucesso"}
    if fatura.status == StatusFatura.CANCELADA:
        return {"rotulo": "Cancelada", "detalhe": None, "tom": "neutro"}
    if fatura.status == StatusFatura.ATRASADA:
        dias = max(1, (hoje - fatura.vencimento).days)
        detalhe = _ultimo_marco(envios, hoje)
        d15 = ctx.d15.get(fatura.empresa_id)
        if fatura.empresa.status == Empresa.Status.INADIMPLENTE and d15 is not None:
            faltam = (d15 - hoje).days
            if 1 <= faltam <= 3:  # como "Serão suspensas em 3 dias" (PLT-10)
                detalhe = f"Suspende em {_dias(faltam, 'dia', 'dias')}"
        return {
            "rotulo": f"{_dias(dias, 'dia', 'dias')} atrasada",
            "detalhe": detalhe,
            "tom": "perigo",
        }
    faltam = (fatura.vencimento - hoje).days
    rotulo = "Vence hoje" if faltam <= 0 else f"Vence em {_dias(faltam, 'dia', 'dias')}"
    return {"rotulo": rotulo, "detalhe": _ultimo_marco(envios, hoje), "tom": "info"}


def _forma(fatura: FaturaAssinatura) -> tuple[str | None, str | None]:
    """A forma cadastrada da empresa (`?forma=`)."""
    try:
        forma = fatura.empresa.forma_pagamento
    except FormaPagamentoAssinatura.DoesNotExist:
        return None, None
    if not forma.forma:
        return None, None
    return str(forma.forma), str(FormaAssinatura(forma.forma).label)


def apagada_sem_link(fatura: FaturaAssinatura) -> bool:
    """AUD-08: da empresa apagada, o link é só o da cobrança viva no parceiro; nunca a página
    Assinatura (o schema saiu) nem uma cobrança nova (a forma e o cliente no parceiro saíram)."""
    return fatura.empresa.apagada_em is not None and not (
        fatura.cobranca_url_pagina or fatura.cobranca_boleto_url
    )


def _acoes(fatura: FaturaAssinatura) -> dict[str, bool]:
    return {
        "cobrar": fatura.status in services.EM_ABERTO and not apagada_sem_link(fatura),
        "recibo": fatura.status == StatusFatura.PAGA and bool(fatura.recibo_url),
    }


def item_da_lista(fatura: FaturaAssinatura, ctx: Contexto) -> dict[str, Any]:
    forma, rotulo = _forma(fatura)
    return {
        "id": fatura.pk,
        "codigo": fatura.codigo,
        "empresa": empresa_da_fatura(fatura),
        "plano": {"id": fatura.plano_id, "nome": fatura.plano.nome},
        "tipo": fatura.tipo,
        "descricao": fatura.descricao,
        "vencimento": fatura.vencimento,
        "valor_centavos": int(fatura.valor_centavos),
        "status": fatura.status,
        "forma": forma,
        "forma_rotulo": rotulo,
        "cartao_recusado": fatura.cartao_recusado_em is not None,
        "situacao": _situacao(fatura, ctx),
        "pago_em": fatura.pago_em,
        "acoes": _acoes(fatura),
    }


# --- Detalhe (GET faturas/{id}/) ---


def fatura_do_painel(fatura_id: int) -> FaturaAssinatura:
    fatura = _faturas().filter(pk=fatura_id).first()
    if fatura is None:
        raise NaoEncontrado(*FATURA_NAO_ENCONTRADA)
    return fatura


def _historico(fatura: FaturaAssinatura) -> list[dict[str, Any]]:
    """Os eventos do `public` da fatura: criação, marcos da régua, cobranças à mão, baixa e
    cancelamento."""
    from apps.auditoria.models import EventoAuditoria

    linhas: list[dict[str, Any]] = []
    eventos = EventoAuditoria.objects.filter(
        objeto_tipo=FaturaAssinatura._meta.model_name, objeto_id=fatura.pk
    ).order_by("ocorrido_em", "id")
    envios = iter(_envios([fatura.pk]).get(fatura.pk, []))
    for evento in eventos:
        rotulo: str | None = None
        if evento.acao == "fatura_assinatura.criar":
            rotulo = "Fatura criada"
        elif evento.acao in (ACAO_DA_REGUA, ACAO_DO_COBRAR):
            separador = " por " if evento.acao == ACAO_DA_REGUA else " · "
            rotulo = _rotulo_do_envio(next(envios), separador)
        elif evento.acao == "fatura_assinatura.pagar":
            forma = FORMA_PAGA.get(FormaPagaFatura(fatura.forma)) if fatura.forma else None
            rotulo = f"Paga pelo {forma}" if forma else "Paga"
        elif evento.acao == "fatura_assinatura.cancelar":
            rotulo = "Cancelada"
        if rotulo:
            linhas.append({"em": evento.ocorrido_em, "rotulo": rotulo})
    return linhas


def detalhe(fatura: FaturaAssinatura) -> dict[str, Any]:
    paga = fatura.status == StatusFatura.PAGA
    pagamento = None
    if paga:
        pagamento = {
            "forma": fatura.forma or None,
            "forma_rotulo": FormaPagaFatura(fatura.forma).label if fatura.forma else None,
            "pago_em": fatura.pago_em,
            "recibo_url": fatura.recibo_url or None,
        }
    nota = None
    if fatura.nota_situacao:
        nota = {
            "situacao": fatura.nota_situacao,
            "rotulo": SituacaoNota(fatura.nota_situacao).label,
            "numero": fatura.nota_numero,
            "url": fatura.nota_url,
        }
    return {
        "id": fatura.pk,
        "codigo": fatura.codigo,
        "empresa": empresa_da_fatura(fatura),
        "plano": {"id": fatura.plano_id, "nome": fatura.plano.nome},
        "descricao": fatura.descricao,
        "vencimento": fatura.vencimento,
        "valor_centavos": int(fatura.valor_centavos),
        "status": fatura.status,
        "situacao": _situacao(fatura, contexto([fatura])),
        "pagamento": pagamento,
        "nota": nota,
        "historico": _historico(fatura),
        "acoes": _acoes(fatura),
    }


# --- Cobrar (PLT-19) ---


def _celular(digitos: str) -> str:
    """(81) 99801-4477."""
    if len(digitos) < 10:
        return digitos
    ddd, numero = digitos[:2], digitos[2:]
    return f"({ddd}) {numero[:-4]}-{numero[-4:]}"


def _destinatarios(fatura: FaturaAssinatura) -> list[str]:
    """PLT-19: o e-mail de cobrança e os administradores ativos, sem repetir. Da empresa apagada
    (AUD-08), só o e-mail de cobrança guardado na fatura."""
    empresa = fatura.empresa
    if empresa.apagada_em is not None:
        return [fatura.email_cobranca] if fatura.email_cobranca else []
    return services.destinatarios_da_cobranca(empresa)


def _whatsapp(fatura: FaturaAssinatura) -> dict[str, Any]:
    """PLT-02: só com o aceite e com celular. Sem ir, sem o número (L2-5, minimização)."""
    empresa = fatura.empresa
    motivo = None
    if empresa.apagada_em is not None or not empresa.aceita_whatsapp:
        motivo = SEM_ACEITE
    elif not empresa.responsavel_telefone:
        motivo = SEM_CELULAR
    elif not provedor_real():
        motivo = WHATSAPP_DESLIGADO
    if motivo is not None:
        return {"canal": "whatsapp", "destino": None, "vai": False, "motivo": motivo}
    nome = empresa.responsavel_nome.split()[0] if empresa.responsavel_nome.strip() else ""
    destino = _celular(empresa.responsavel_telefone) + (f" · {nome}" if nome else "")
    return {"canal": "whatsapp", "destino": destino, "vai": True, "motivo": None}


def _link(fatura: FaturaAssinatura) -> str:
    """O link de pagamento atual: a página do cartão ou o boleto da cobrança viva; sem eles, a
    página Assinatura da empresa, onde fica o "Pagar" (PLT-13)."""
    if fatura.cobranca_url_pagina:
        return fatura.cobranca_url_pagina
    if fatura.cobranca_boleto_url:
        return fatura.cobranca_boleto_url
    return services.endereco_da_assinatura(fatura.empresa)


def mensagem(fatura: FaturaAssinatura, link: str | None = None) -> str:
    """PLT-19 (pontos P7 e L2-3): o texto fixo, sem multa."""
    nome = empresa_da_fatura(fatura)["nome_exibicao"]
    valor = formatar_reais(int(fatura.valor_centavos))
    data = dia_e_mes(fatura.vencimento)
    link = link or _link(fatura)
    inicio = f"A fatura {fatura.codigo} da empresa {nome}, de {valor}"
    if fatura.status == StatusFatura.ATRASADA:
        return f"{inicio}, venceu em {data} e ainda não foi paga. Para pagar: {link}."
    return f"{inicio}, vence em {data}. Para pagar: {link}."


def assunto(fatura: FaturaAssinatura) -> str:
    return f"Fatura {fatura.codigo} da assinatura do Giro"


def _ja_enviado(fatura: FaturaAssinatura) -> list[dict[str, Any]]:
    return [
        {"em": e.em, "rotulo": _rotulo_do_envio(e)} for e in _envios([fatura.pk]).get(fatura.pk, [])
    ]


def _recusar_se_nao_cobravel(fatura: FaturaAssinatura) -> None:
    if fatura.status not in services.EM_ABERTO:
        raise Conflito(*SO_ABERTA_OU_ATRASADA)
    if apagada_sem_link(fatura):
        raise Conflito(*APAGADA_SEM_LINK)


def tela_do_cobrar(fatura: FaturaAssinatura) -> dict[str, Any]:
    """GET da `Plat-Cobrar`. Os canais não se escolhem: a lista é só para ler."""
    _recusar_se_nao_cobravel(fatura)
    hoje = relogio.hoje()
    atrasada = fatura.status == StatusFatura.ATRASADA
    return {
        "id": fatura.pk,
        "codigo": fatura.codigo,
        "empresa": {
            "id": fatura.empresa_id,
            "nome_exibicao": empresa_da_fatura(fatura)["nome_exibicao"],
        },
        "plano": {"nome": fatura.plano.nome},
        "valor_centavos": int(fatura.valor_centavos),
        "vencimento": fatura.vencimento,
        "dias_atraso": max(1, (hoje - fatura.vencimento).days) if atrasada else 0,
        "suspensao_automatica_em": suspensao_automatica_em(fatura),
        "canais": [
            {"canal": "email", "destinatarios": _destinatarios(fatura)},
            _whatsapp(fatura),
        ],
        "mensagem": mensagem(fatura),
        "ja_enviado": _ja_enviado(fatura),
    }


def _envio_recente(fatura: FaturaAssinatura) -> Any:
    from apps.auditoria.models import EventoAuditoria

    return (
        EventoAuditoria.objects.filter(
            objeto_tipo=FaturaAssinatura._meta.model_name,
            objeto_id=fatura.pk,
            acao=ACAO_DO_COBRAR,
            ocorrido_em__gt=relogio.agora() - REPETIDO_EM,
        )
        .order_by("-id")
        .first()
    )


def _emitir_se_preciso(fatura: FaturaAssinatura) -> FaturaAssinatura:
    """O link sai do mesmo serviço do "Pagar" da empresa, que cria a cobrança no parceiro se a
    fatura ainda não foi emitida. Sem forma cadastrada, o link é a página Assinatura; da empresa
    apagada, só o da cobrança viva (`apagada_sem_link`). Parceiro fora do ar: 503, e nada é
    enviado."""
    empresa = fatura.empresa
    if fatura.cobranca_externa_id or empresa.apagada_em is not None:
        return fatura
    forma = FormaPagamentoAssinatura.objects.filter(empresa_id=empresa.pk).first()
    if forma is None or not forma.forma:
        return fatura
    return services.pagar_fatura(empresa, fatura.codigo)


@dataclass(frozen=True)
class Cobranca:
    enviado_em: datetime
    canais: list[str]
    repetida: bool = False


def cobrar_fatura(fatura_id: int, *, so_atrasada: bool = False) -> Cobranca:
    """PLT-19: manda de novo a cobrança da fatura `aberta` ou `atrasada`, com o link de pagamento
    atual, ao e-mail de cobrança e aos administradores, e ao WhatsApp do responsável com o
    aceite. Não muda o vencimento nem os marcos da régua. Grava `fatura_assinatura.cobrar` (só
    no `public`) e as mensagens saem depois do commit, por tarefa. Um segundo pedido em até 60
    segundos devolve o mesmo envio, sem mandar de novo."""
    from .tasks import plataforma_enviar_cobranca

    with services.no_publico(), transaction.atomic():
        fatura = _faturas().select_for_update(of=("self",)).filter(pk=fatura_id).first()
        if fatura is None:
            raise NaoEncontrado(*FATURA_NAO_ENCONTRADA)
        _recusar_se_nao_cobravel(fatura)
        if so_atrasada and fatura.status != StatusFatura.ATRASADA:
            raise Conflito(*SO_ABERTA_OU_ATRASADA)
        recente = _envio_recente(fatura)
        if recente is not None:
            canais = [str(c) for c in (recente.depois or {}).get("canais", ["email"])]
            return Cobranca(recente.ocorrido_em, canais, repetida=True)
        fatura = _emitir_se_preciso(fatura)
        canais = ["email"]
        if _whatsapp(fatura)["vai"]:
            canais.append("whatsapp")
        evento = registrar_evento(
            ACAO_DO_COBRAR,
            Categoria.FINANCEIRO,
            objeto=fatura,
            depois={"canais": canais},
            regra="PLT-19",
            contexto={"canal": "painel"},
        )
        evento_id = evento.pk
        transaction.on_commit(lambda: plataforma_enviar_cobranca.delay(evento_id))
    return Cobranca(evento.ocorrido_em, canais)


def enviar_cobranca(evento_id: int) -> int:
    """A tarefa do envio: refaz o texto pela fatura de agora (o link vivo) e manda pelos canais
    gravados no evento. Fatura que deixou de estar em aberto não recebe nada. Devolve quantos
    e-mails saíram."""
    from apps.auditoria.models import EventoAuditoria
    from integracoes.whatsapp import enviar_whatsapp

    with services.no_publico():
        evento = EventoAuditoria.objects.get(pk=evento_id, acao=ACAO_DO_COBRAR)
        fatura = _faturas().get(pk=int(evento.objeto_id or 0))
        if fatura.status not in services.EM_ABERTO:
            return 0
        texto = mensagem(fatura)
        canais = (evento.depois or {}).get("canais", ["email"])
        destinatarios = _destinatarios(fatura)
        celular = fatura.empresa.responsavel_telefone if "whatsapp" in canais else ""
        if celular and not _whatsapp(fatura)["vai"]:  # o aceite caiu entre o pedido e o envio
            celular = ""
    enviados = services.enviar_a_cada_um(destinatarios, assunto(fatura), texto)
    if celular:
        services._enviar_sem_parar(fatura.pk, "WhatsApp", lambda: enviar_whatsapp(celular, texto))
    return enviados


# --- Cobrar todas atrasadas ---


def tela_do_lote() -> dict[str, Any]:
    hoje = relogio.hoje()
    faturas = list(_faturas().filter(status=StatusFatura.ATRASADA).order_by("vencimento", "id"))
    return {
        "faturas": [
            {
                "id": f.pk,
                "codigo": f.codigo,
                "empresa": {
                    "id": f.empresa_id,
                    "nome_exibicao": empresa_da_fatura(f)["nome_exibicao"],
                },
                "dias_atraso": max(1, (hoje - f.vencimento).days),
                "valor_centavos": int(f.valor_centavos),
            }
            for f in faturas
        ],
        "total_centavos": sum(int(f.valor_centavos) for f in faturas),
    }


def cobrar_lote(ids: list[int], ator: dict[str, Any]) -> dict[str, Any]:
    """Uma cobrança por fatura ainda `atrasada`, cada uma numa tarefa com o seu evento. A
    `aberta` nunca entra (CA-525-10)."""
    from .tasks import plataforma_cobrar_fatura

    unicos = list(dict.fromkeys(ids))
    faturas = {f.pk: f for f in _faturas().filter(pk__in=unicos)}
    ignoradas: list[dict[str, Any]] = []
    enviar: list[int] = []
    for fatura_id in unicos:
        fatura = faturas.get(fatura_id)
        if fatura is None or fatura.status == StatusFatura.ABERTA:
            # O lote só procura entre as atrasadas: a aberta (só pela API) não é encontrada.
            ignoradas.append({"id": fatura_id, "codigo": None, "motivo": "nao_encontrada"})
        elif fatura.status != StatusFatura.ATRASADA:
            ignoradas.append({"id": fatura_id, "codigo": fatura.codigo, "motivo": fatura.status})
        elif apagada_sem_link(fatura):
            ignoradas.append(
                {"id": fatura_id, "codigo": fatura.codigo, "motivo": "apagada_sem_link"}
            )
        elif _envio_recente(fatura) is not None:
            ignoradas.append({"id": fatura_id, "codigo": fatura.codigo, "motivo": "enviada_agora"})
        else:
            enviar.append(fatura_id)
    for fatura_id in enviar:
        transaction.on_commit(
            lambda fatura_id=fatura_id: plataforma_cobrar_fatura.delay(fatura_id, ator)  # type: ignore[misc]
        )
    return {"enviadas": len(enviar), "ignoradas": ignoradas}
