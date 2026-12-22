"""Leituras da plataforma: situação da empresa, uso do plano e assinatura (PLT-01, PLT-03, IMP-05).

A `situacao` sai de uma anotação SQL só (`com_situacao`), usada pela lista (filtro e
contagens) e pelo detalhe: a ordem da tabela do contrato fica num lugar.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.db.models import (
    Case,
    CharField,
    Count,
    Exists,
    F,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
    Value,
    When,
)
from django.utils import timezone
from django_tenants.utils import get_public_schema_name

from comum import empresa as comum_empresa
from comum import relogio
from comum.conexao import conexao
from comum.dinheiro import formatar_reais
from comum.erros import Conflito, SemPermissao

from . import catalogo
from .calendario import MESES_DE_PAUSA, dia_e_mes, dia_mes_e_ano, periodo_da_pausa
from .fipe import anos_fipe as anos_fipe  # T-422 (ADR 0038, item 2)
from .fipe import preco_fipe as preco_fipe
from .fipe import rodada_fipe as rodada_fipe
from .models import (
    TENTATIVAS_DO_CARTAO,
    AcessoSuporte,
    Empresa,
    FaturaAssinatura,
    FormaAssinatura,
    FormaPagamentoAssinatura,
    FotoMensalPlataforma,
    Item,
    MotivoCancelamento,
    MotivoSuspensao,
    PermissaoSuporte,
    Plano,
    Recurso,
    SituacaoNota,
    StatusAcessoSuporte,
    StatusFatura,
    StatusFormaPagamento,
    TipoFatura,
    UsoEmpresa,
)
from .permissoes import pode
from .services import (
    PASSOS_IMPLANTACAO,
    STATUS_QUE_CANCELAM,
    STATUS_QUE_MUDAM_DE_PLANO,
    ProximaMensalidade,
    cancelamento_marcado,
    chegou_a_90,
    ciclo_agendado,
    datas_de_cancelar,
    dia_do_acesso,
    endereco_de_acesso,
    etapa_do_funil,
    excede_no_plano,
    fim_do_periodo_pago,
    no_publico,
    pausa_marcada,
    plano_acima,
    proxima_mensalidade,
)
from .situacao_cnpj import situacao_do_cnpj  # noqa: F401  (contrato compra.md)

DIAS_PARA_IMPLANTACAO_PARADA = 3  # IMP-05
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

TOM = {
    "cancelando": "alerta",
    "suspensa": "perigo",
    "fatura_atrasada": "perigo",
    "implantacao_parada": "alerta",
    "perto_do_limite": "alerta",
    "em_teste": "info",
    "pausada": "neutro",
    "ativa": "sucesso",
    "cancelada": "neutro",
}
ABA = {
    "cancelando": "saindo",
    "suspensa": "com_problema",
    "fatura_atrasada": "com_problema",
    "implantacao_parada": "com_problema",
    "perto_do_limite": "com_problema",
}
SITUACOES_FILTRAVEIS = ("em_teste", "com_problema", "saindo", "ativa")

FAIXA_AVISO = {
    "inadimplente": "Há uma fatura da assinatura em atraso. Pague para evitar a suspensão.",
    "suspensa": (
        "Sua empresa está suspensa. Você pode ver e exportar os dados, mas não criar locações, "
        "vendas nem cobranças. Ao pagar, o acesso volta na hora."
    ),
}
# Provisório até a tela existir (T-214 ou T-200): o frontend mostra o que vier.
FAIXA_DA_PAUSADA = "Assinatura pausada até {}. Você só consulta os dados."
STATUS_SOMENTE_LEITURA = frozenset({"suspensa", "pausada", "cancelada"})
# Forma de pagamento, pagar e dados fiscais: a `suspensa` também, para voltar a `ativa` (PLT-13).
STATUS_QUE_PAGAM = frozenset({"em_teste", "ativa", "inadimplente", "suspensa"})
# Empresas pagantes da `PLT-10` (ponto P1 da T-525, decidido pelo dono em 06 dez 2026).
STATUS_PAGANTES = ("ativa", "inadimplente")
PERFIL_ADMINISTRADOR = "administrador"


def empresa_atual() -> Empresa:
    """A `Empresa` do schema corrente (contrato da plataforma, interface interna)."""
    empresa = getattr(conexao(), "tenant", None)
    if not isinstance(empresa, Empresa) or empresa.schema_name == get_public_schema_name():
        raise RuntimeError("Sem empresa na conexão.")
    return empresa


def _dia_mes(dia: date | None) -> str:
    return f"{dia.day:02d} {MESES[dia.month - 1]}" if dia else ""


# --- Situação ---


def _perto_do_limite() -> Q:
    condicao = Q()
    for item in Item.values:
        condicao |= Q(**{f"_folga_90_{item}__lte": 0})
    return condicao


def com_situacao(queryset: QuerySet[Empresa] | None = None) -> QuerySet[Empresa]:
    """Anota `situacao_codigo` e `aba` na ordem da tabela do contrato (a primeira que vale)."""
    parada_desde = relogio.agora() - timedelta(days=DIAS_PARA_IMPLANTACAO_PARADA)
    qs = queryset if queryset is not None else Empresa.objects.prontas()
    # 9 × limite − 10 × uso ≤ 0  ⇔  uso ≥ 90% do limite. Limite nulo dá nulo, que não passa.
    folgas = {
        f"_folga_90_{item}": F(f"plano__limite_{item}") * 9 - F(f"uso__{item}") * 10
        for item in Item.values
    }
    codigo = Case(
        # Cancelamento marcado (`cancelamento.md`): acesso até `acesso_ate`, ainda não cancelada.
        When(Q(acesso_ate__isnull=False) & ~Q(status="cancelada"), then=Value("cancelando")),
        When(status="suspensa", then=Value("suspensa")),
        When(status="inadimplente", then=Value("fatura_atrasada")),
        When(
            Q(status="em_teste", etapa_implantacao_desde__lte=parada_desde)
            & ~Q(etapa_implantacao="concluida"),
            then=Value("implantacao_parada"),
        ),
        When(_perto_do_limite(), then=Value("perto_do_limite")),
        When(status="em_teste", then=Value("em_teste")),
        When(status="pausada", then=Value("pausada")),
        When(status="ativa", then=Value("ativa")),
        default=Value("cancelada"),
        output_field=CharField(),
    )
    aba = Case(
        *[When(situacao_codigo=c, then=Value(a)) for c, a in ABA.items()],
        default=Value(""),
        output_field=CharField(),
    )
    return (
        qs.exclude(schema_name=get_public_schema_name())
        .select_related("plano", "uso")
        .annotate(**folgas)
        .annotate(situacao_codigo=codigo)
        .annotate(aba=aba)
    )


def _primeiro_passo_aberto(passos: dict[str, Any]) -> int:
    for numero, (passo, _rotulo) in enumerate(PASSOS_IMPLANTACAO, start=1):
        if passo not in passos:
            return numero
    return len(PASSOS_IMPLANTACAO)


def _uso(empresa: Empresa) -> UsoEmpresa:
    try:
        return empresa.uso
    except UsoEmpresa.DoesNotExist:
        return UsoEmpresa(empresa=empresa)


def _rotulo_da_fatura_atrasada(empresa: Empresa) -> str:
    """ "Fatura 12 dias atrasada", pela fatura atrasada mais antiga (T-184)."""
    vencimento = (
        FaturaAssinatura.objects.filter(empresa=empresa, status=StatusFatura.ATRASADA)
        .order_by("vencimento")
        .values_list("vencimento", flat=True)
        .first()
    )
    if vencimento is None:
        return "Fatura atrasada"
    dias = (relogio.hoje() - vencimento).days
    return f"Fatura {dias} {'dia' if dias == 1 else 'dias'} atrasada"


def faturas_recentes(empresa: Empresa) -> list[dict[str, Any]]:
    """As 5 faturas mais novas da empresa, da mais nova para a mais antiga (painel da
    plataforma). A 1ª de quem passou pelo teste leva "1ª cobrança após o teste"."""
    faturas = FaturaAssinatura.objects.filter(empresa=empresa).order_by("-vencimento", "-numero")
    return [
        {
            "id": fatura.pk,
            "codigo": fatura.codigo,
            "vencimento": fatura.vencimento,
            "valor_centavos": fatura.valor_centavos,
            "status": fatura.status,
            "observacao": (
                "1ª cobrança após o teste"
                if fatura.numero == 1 and empresa.teste_fim is not None
                else None
            ),
        }
        for fatura in faturas[:5]
    ]


def situacao(empresa: Empresa) -> dict[str, str]:
    """`{codigo, rotulo, tom}`. A empresa precisa vir de `com_situacao`."""
    codigo: str = empresa.situacao_codigo
    if codigo == "cancelando":
        # O dia em que vira `cancelada`: o seguinte a `acesso_ate` (plataforma.md).
        cancela = empresa.acesso_ate + timedelta(days=1) if empresa.acesso_ate else None
        rotulo = f"Cancela em {_dia_mes(cancela)}"
    elif codigo == "suspensa":
        rotulo = "Suspensa"
    elif codigo == "fatura_atrasada":
        rotulo = _rotulo_da_fatura_atrasada(empresa)
    elif codigo == "implantacao_parada":
        passo = _primeiro_passo_aberto(_uso(empresa).passos_implantacao)
        rotulo = f"Parada no passo {passo}"
    elif codigo == "perto_do_limite":
        rotulo = "Perto do limite"
    elif codigo == "em_teste":
        dia = (relogio.hoje() - empresa.teste_inicio).days + 1 if empresa.teste_inicio else 1
        rotulo = f"Teste · dia {dia}"
    elif codigo == "pausada":
        rotulo = (
            f"Pausada até {_dia_mes(empresa.pausada_ate)}" if empresa.pausada_ate else "Pausada"
        )
    elif codigo == "ativa":
        rotulo = "Ativa"
    else:
        rotulo = "Dados apagados" if empresa.apagada_em else "Cancelada"  # AUD-08
    return {"codigo": codigo, "rotulo": rotulo, "tom": TOM[codigo]}


# --- Lista ---


def filtrar_empresas(
    *,
    situacao_aba: str | None = None,
    plano: str | None = None,
    status: str | None = None,
    busca: str | None = None,
    codigo: str | None = None,
) -> QuerySet[Empresa]:
    qs = com_situacao()
    if codigo:  # os cartões da Visão geral (T-525): a primeira situação que vale
        qs = qs.filter(situacao_codigo=codigo)  # type: ignore[misc]
    if situacao_aba in ("em_teste", "ativa"):
        qs = qs.filter(status=situacao_aba)
    elif situacao_aba in ("com_problema", "saindo"):
        qs = qs.filter(aba=situacao_aba)  # type: ignore[misc]
    if plano:
        qs = qs.filter(plano_id=plano)
    if status:
        qs = qs.filter(status=status)
    if busca and busca.strip():
        termo = busca.strip()
        condicao = Q(nome_exibicao__icontains=termo) | Q(subdominio__icontains=termo.lower())
        digitos = "".join(c for c in termo if c.isdigit())
        if len(digitos) >= 3:
            condicao |= Q(cnpj__contains=digitos)
        qs = qs.filter(condicao)
    return qs


def contagens_das_empresas() -> dict[str, int]:
    """Abas da lista. `em_teste` e `ativa` contam o status; as outras, a situação. `pagantes`
    são as `ativa` e `inadimplente`, como na Visão geral (`PLT-10`, ponto P1 da T-525)."""
    total: dict[str, int] = com_situacao().aggregate(
        todas=Count("id"),
        pagantes=Count("id", filter=Q(status__in=STATUS_PAGANTES)),
        em_teste=Count("id", filter=Q(status="em_teste")),
        ativa=Count("id", filter=Q(status="ativa")),
        com_problema=Count("id", filter=Q(aba="com_problema")),
        saindo=Count("id", filter=Q(aba="saindo")),
    )
    return total


# --- Uso e assinatura ---


def uso_do_plano(empresa: Empresa | None = None) -> dict[str, dict[str, Any]]:
    """O dicionário `uso` de `GET /api/assinatura/` (PLT-03)."""
    empresa = empresa or empresa_atual()
    uso = UsoEmpresa.objects.filter(empresa_id=empresa.pk).first() or UsoEmpresa()
    plano = empresa.plano
    resultado: dict[str, dict[str, Any]] = {}
    for item in Item.values:
        usado = int(getattr(uso, item))
        limite = plano.limite(item) if plano else None
        resultado[item] = {
            "usado": usado,
            "limite": limite,
            "aviso": chegou_a_90(usado, limite),
            "bloqueado": limite is not None and usado >= limite,
        }
    return resultado


def dias_restantes(empresa: Empresa) -> int | None:
    if empresa.teste_fim is None:
        return None
    return max(0, (empresa.teste_fim - relogio.hoje()).days)


def empresa_carregada(empresa: Empresa | None = None) -> Empresa:
    """A empresa relida do banco com o plano atual e o agendado, numa consulta só."""
    empresa = empresa or empresa_atual()
    carregada: Empresa = (
        Empresa.objects.prontas().select_related("plano", "plano_proximo").get(pk=empresa.pk)
    )
    return carregada


def assinatura(
    empresa: Empresa | None = None, usuario: Any = None, *, carregada: bool = False
) -> dict[str, Any]:
    """`GET /api/assinatura/` (PLT-01, PLT-03, PLT-11, PLT-13, PLT-15; assinatura.md). Os blocos
    `forma_pagamento`, `dados_fiscais`, `oferta` e `acoes` só para o administrador (e para o
    suporte, que lê com as ações desligadas). `carregada`: quem chama já leu a empresa por
    `empresa_carregada` no mesmo pedido (Configurações), e ela não é lida de novo."""
    if not carregada or empresa is None:
        empresa = empresa_carregada(empresa)
    plano = empresa.plano
    proxima = proxima_mensalidade(empresa)
    dados: dict[str, Any] = {
        "plano": {
            "id": plano.pk if plano else None,
            "nome": plano.nome if plano else "",
            "preco_contratado_centavos": empresa.preco_contratado_centavos,
            "ciclo": empresa.ciclo,
        },
        "status": empresa.status,
        "teste": (
            {
                "inicio": empresa.teste_inicio,
                "fim": empresa.teste_fim,
                "dias_restantes": dias_restantes(empresa),
            }
            if empresa.status == Empresa.Status.EM_TESTE
            else None
        ),
        "proxima_fatura": _proxima_fatura(empresa, proxima),
        "plano_proximo": _plano_proximo(empresa, proxima),
        "faixa_aviso": _faixa_aviso(empresa),
        "uso": uso_do_plano(empresa),
        "somente_leitura": empresa.status in STATUS_SOMENTE_LEITURA,
        "cancelamento": _cancelamento(empresa),
        "pausa": _pausa(empresa),
    }
    if getattr(usuario, "perfil", None) != PERFIL_ADMINISTRADOR:
        return dados
    return {
        **dados,
        "forma_pagamento": forma_de_pagamento(empresa),
        "dados_fiscais": dados_fiscais(empresa),
        "oferta": oferta(empresa),
        "acoes": acoes_da_assinatura(empresa, usuario),
    }


def _faixa_aviso(empresa: Empresa) -> str | None:
    """A faixa no topo (`plataforma.md`). O cancelamento marcado não tem faixa: o aviso fica na
    `Admin-Assinatura` (`cancelamento.md`)."""
    if empresa.status == Empresa.Status.PAUSADA and empresa.pausada_ate:
        return FAIXA_DA_PAUSADA.format(dia_e_mes(empresa.pausada_ate))
    return FAIXA_AVISO.get(empresa.status)


def _cancelamento(empresa: Empresa) -> dict[str, Any] | None:
    """Só com cancelamento marcado (PLT-06): o texto pronto do estado da `Admin-Assinatura`."""
    if not cancelamento_marcado(empresa) or empresa.acesso_ate is None:
        return None
    acesso = dia_do_acesso(empresa, empresa.acesso_ate)
    return {
        "pedido_em": empresa.cancelamento_pedido_em,
        "motivo": empresa.motivo_cancelamento or None,
        "acesso_ate": empresa.acesso_ate,
        "rotulo": f"Assinatura cancelada. Você tem acesso até {acesso}.",
    }


def _pausa(empresa: Empresa) -> dict[str, Any] | None:
    """Só com pausa marcada (PLT-06): agendada enquanto `ativa`, em andamento na `pausada`.
    Textos provisórios até a tela existir (T-214 ou T-200)."""
    inicio, ate = empresa.pausa_inicio, empresa.pausada_ate
    if inicio is None or ate is None:
        return None
    volta = ate + timedelta(days=1)
    meses = (volta.year * 12 + volta.month) - (inicio.year * 12 + inicio.month)
    if empresa.status == Empresa.Status.PAUSADA:
        situacao = "em_andamento"
        rotulo = f"Assinatura pausada até {dia_e_mes(ate)}. Volta sozinha em {dia_e_mes(volta)}."
    else:
        situacao = "agendada"
        rotulo = f"Pausa marcada de {dia_e_mes(inicio)} a {dia_e_mes(ate)}. Até lá, tudo continua."
    return {
        "situacao": situacao,
        "meses": meses,
        "inicio": inicio,
        "ate": ate,
        "volta_em": volta,
        "rotulo": rotulo,
    }


def _proxima_fatura(empresa: Empresa, proxima: ProximaMensalidade | None) -> dict[str, Any] | None:
    """O "R$ 160,00 por mês, a partir de 22 out" (PLT-01). Nula na `pausada` e na `cancelada`,
    e com o cancelamento ou a pausa marcados: nada vai ser cobrado (`cancelamento.md`)."""
    sem_proxima = empresa.status in (Empresa.Status.PAUSADA, Empresa.Status.CANCELADA)
    if proxima is None or sem_proxima or cancelamento_marcado(empresa) or pausa_marcada(empresa):
        return None
    return {
        "vencimento": proxima.vencimento,
        "valor_centavos": proxima.valor_centavos,
        "descricao": proxima.descricao,
    }


def _plano_proximo(empresa: Empresa, proxima: ProximaMensalidade | None) -> dict[str, Any] | None:
    """O downgrade (PLT-04) ou a mudança de ciclo da equipe agendados."""
    if empresa.plano_proximo is None:
        return None
    # O ciclo vale na próxima fatura ainda não gerada (no teste, a 2ª), não na que já saiu.
    agendado = ciclo_agendado(empresa)
    vale_em = agendado.vale_em if agendado else (proxima.vencimento if proxima else None)
    return {
        "id": empresa.plano_proximo.pk,
        "nome": empresa.plano_proximo.nome,
        "ciclo": empresa.ciclo_proximo or empresa.ciclo,
        "vale_em": vale_em,
    }


def _situacao_do_cartao(empresa: Empresa, forma: FormaPagamentoAssinatura) -> dict[str, str]:
    recusada = (
        FaturaAssinatura.objects.filter(
            empresa_id=empresa.pk,
            status__in=[StatusFatura.ABERTA, StatusFatura.ATRASADA],
            cartao_recusado_em__isnull=False,
        )
        .order_by("-cartao_recusado_em")
        .first()
    )
    if recusada is not None:
        rotulo = (
            "O cartão foi recusado de novo. Pague a fatura por Pix ou boleto."
            if recusada.tentativas_cartao >= TENTATIVAS_DO_CARTAO
            else "O cartão foi recusado. Tentamos de novo amanhã."
        )
        return {"codigo": "cartao_recusado", "rotulo": rotulo, "tom": "perigo"}
    if not forma.cartao_final:
        return {
            "codigo": "cartao_na_primeira_fatura",
            "rotulo": "Você cadastra o cartão ao pagar a primeira fatura.",
            "tom": "info",
        }
    periodo = "todo ano" if empresa.ciclo == Empresa.Ciclo.ANUAL else "todo mês"
    bandeira = forma.cartao_bandeira.capitalize() or "Cartão"
    return {
        "codigo": "ativa",
        "rotulo": f"Cartão {bandeira} final {forma.cartao_final} · cobrança automática {periodo}",
        "tom": "sucesso",
    }


def _situacao_da_forma(empresa: Empresa, forma: FormaPagamentoAssinatura | None) -> dict[str, str]:
    """A primeira que valer, na ordem do contrato (PLT-02, PLT-13)."""
    if forma is None or not forma.forma:
        rotulo = "Nenhuma cadastrada."
        if empresa.status == Empresa.Status.EM_TESTE and empresa.teste_fim:
            rotulo += f" Escolha até {dia_e_mes(empresa.teste_fim)} para não perder o acesso."
        return {"codigo": "sem_forma", "rotulo": rotulo, "tom": "alerta"}
    if forma.forma == FormaAssinatura.CARTAO:
        return _situacao_do_cartao(empresa, forma)
    if forma.forma == FormaAssinatura.PIX_AUTOMATICO:
        if forma.status == StatusFormaPagamento.PENDENTE:
            return {
                "codigo": "aguardando_autorizacao",
                "rotulo": "Autorize o Pix automático no app do seu banco.",
                "tom": "alerta",
            }
        return {"codigo": "ativa", "rotulo": "Pix automático autorizado", "tom": "sucesso"}
    return {"codigo": "ativa", "rotulo": "Boleto enviado por e-mail 5 dias antes", "tom": "sucesso"}


def forma_de_pagamento(empresa: Empresa) -> dict[str, Any]:
    """PLT-13. O token do cartão nunca sai daqui: só a bandeira e o final (ADR 0023)."""
    forma = FormaPagamentoAssinatura.objects.filter(empresa_id=empresa.pk).first()
    codigo = (forma.forma if forma else "") or None
    return {
        "forma": codigo,
        "situacao": _situacao_da_forma(empresa, forma),
        "cartao": (
            {"bandeira": forma.cartao_bandeira, "final": forma.cartao_final}
            if forma and forma.cartao_final
            else None
        ),
        # Último dia para escolher sem ir a `suspensa` no dia seguinte (PLT-01, PLT-13).
        "prazo": (
            empresa.teste_fim
            if empresa.status == Empresa.Status.EM_TESTE and codigo is None
            else None
        ),
    }


def dados_fiscais(empresa: Empresa) -> dict[str, Any]:
    """PLT-15: CNPJ só com dígitos; `endereco` nulo antes da matriz (passo 6)."""
    return {
        "razao_social": empresa.razao_social,
        "cnpj": empresa.cnpj,
        "endereco": empresa.endereco,
        "email_cobranca": empresa.email_cobranca,
    }


def oferta(empresa: Empresa) -> dict[str, Any] | None:
    """O cartão do plano acima (PLT-11): o primeiro plano ativo acima do atual pela `ordem`, com
    o que ele inclui e o atual não. Nulo no Completo."""
    plano = empresa.plano
    if plano is None:
        return None
    # Só planos à venda (PLT-11, catálogo da fase 1): o Profissional não tem cartão.
    ativos = Plano.objects.filter(ativo=True, a_venda=True).order_by("ordem", "id")
    acima = next((p for p in ativos if plano_acima(p, plano)), None)
    if acima is None:
        return None
    return {
        "titulo": catalogo.TITULO_DA_OFERTA,
        "plano": {
            "id": acima.pk,
            "nome": acima.nome,
            "preco_mensal_centavos": acima.preco_mensal_centavos,
        },
        "itens": list(catalogo.textos(acima).a_mais),
    }


def acoes_da_assinatura(empresa: Empresa, usuario: Any) -> dict[str, bool]:
    """Perfil, estado da empresa e as tabelas do início de assinatura.md e de cancelamento.md. O
    suporte lê, nunca escreve (PLT-07, CA-ASS-19): tudo `false` para ele."""
    escreve = getattr(usuario, "perfil", None) == PERFIL_ADMINISTRADOR and not getattr(
        usuario, "e_suporte", False
    )
    marcado = cancelamento_marcado(empresa)
    muda = escreve and empresa.status in STATUS_QUE_MUDAM_DE_PLANO and not marcado
    paga = escreve and empresa.status in STATUS_QUE_PAGAM
    hoje = relogio.hoje()
    ativa = empresa.status == Empresa.Status.ATIVA
    inicio = empresa.pausa_inicio
    return {
        "mudar_plano": muda,
        "desfazer_mudanca_plano": (
            muda and empresa.plano_proximo_id is not None and not empresa.ciclo_proximo
        ),
        "escolher_forma_pagamento": paga,
        "editar_dados_fiscais": paga,
        "cancelar": escreve and not marcado and empresa.status in STATUS_QUE_CANCELAM,
        "desfazer_cancelamento": (
            escreve and marcado and empresa.acesso_ate is not None and hoje <= empresa.acesso_ate
        ),
        "pausar": escreve and ativa and not marcado and inicio is None,
        "voltar_pausa": escreve and empresa.status == Empresa.Status.PAUSADA,
        "desistir_pausa": escreve and ativa and inicio is not None and hoje < inicio,
    }


# --- Admin-Cancelar (PLT-06, AUD-08; cancelamento.md) ---

TEXTO_DO_EXPORTAR = (
    "Exportar baixa a auditoria em CSV. O resto dos seus dados você pede à equipe Giro."
)
PLANO_DA_ALTERNATIVA = "Essencial"
ESTADOS_QUE_TERMINAM_COM_DIVIDA = frozenset({Empresa.Status.INADIMPLENTE, Empresa.Status.SUSPENSA})


def _plano_resumo(empresa: Empresa, fim_pago: date | None) -> str:
    """ "Plano Profissional · em teste até 21 out", "· mensal" ou "· anual até 21 out 2027"."""
    nome = f"Plano {empresa.plano.nome}" if empresa.plano else "Plano"
    if empresa.status == Empresa.Status.EM_TESTE and empresa.teste_fim:
        return f"{nome} · em teste até {dia_e_mes(empresa.teste_fim)}"
    if empresa.ciclo == Empresa.Ciclo.ANUAL:
        return f"{nome} · anual até {dia_mes_e_ano(fim_pago)}" if fim_pago else f"{nome} · anual"
    return f"{nome} · mensal"


def _resumo_dos_limites(plano: Plano) -> str:
    """ "Até 30 veículos, 1 filial e 3 usuários." (só os itens com limite)."""
    partes = []
    for item, singular in (("veiculos", "veículo"), ("filiais", "filial"), ("usuarios", "usuário")):
        limite = plano.limite(item)
        if limite is not None:
            partes.append(f"{limite} {singular if limite == 1 else Item(item).label}")
    if not partes:
        return "Sem limite de veículos, filiais e usuários."
    texto = partes[0] if len(partes) == 1 else f"{', '.join(partes[:-1])} e {partes[-1]}"
    return f"Até {texto}."


def _alternativa_essencial(empresa: Empresa) -> dict[str, Any] | None:
    """Só quando a empresa pode mudar de plano (`em_teste` ou `ativa`, PLT-04) e não está no
    Essencial. `cabe` e `excede` são os da linha do Essencial em `GET planos/`."""
    if empresa.status not in STATUS_QUE_MUDAM_DE_PLANO or cancelamento_marcado(empresa):
        return None
    essencial = Plano.objects.filter(nome=PLANO_DA_ALTERNATIVA, ativo=True).first()
    if essencial is None or essencial.pk == empresa.plano_id:
        return None
    uso = UsoEmpresa.objects.filter(empresa_id=empresa.pk).first() or UsoEmpresa()
    excede = excede_no_plano(empresa, essencial, uso)
    return {
        "plano": {
            "id": essencial.pk,
            "nome": essencial.nome,
            "preco_mensal_centavos": essencial.preco_mensal_centavos,
        },
        "resumo": _resumo_dos_limites(essencial),
        "cabe": not excede,
        "excede": excede,
    }


def _alternativa_pausar(empresa: Empresa, fim_pago: date | None) -> dict[str, Any] | None:
    """Só quando `acoes.pausar` seria `true` (CA-ASS-37): `ativa`, sem cancelamento nem pausa."""
    pode = (
        empresa.status == Empresa.Status.ATIVA
        and not cancelamento_marcado(empresa)
        and not pausa_marcada(empresa)
    )
    if not pode or fim_pago is None:
        return None
    inicio = periodo_da_pausa(fim_pago + timedelta(days=1), MESES_DE_PAUSA[0]).inicio
    return {
        "meses": list(MESES_DE_PAUSA),
        "inicio": inicio,
        "texto": f"A pausa começa em {dia_e_mes(inicio)}, no fim do período pago.",
    }


def _cobrancas_futuras(empresa: Empresa, anual_pago: bool) -> str:
    """A linha "Cobranças futuras" pelo estado (`cancelamento.md`, tabela do `o_que_acontece`)."""
    if empresa.status in ESTADOS_QUE_TERMINAM_COM_DIVIDA:
        return "nenhuma nova. A fatura em atraso continua devida."
    if empresa.status == Empresa.Status.PAUSADA:
        return "nenhuma"
    diferencas = list(
        FaturaAssinatura.objects.filter(
            empresa_id=empresa.pk,
            tipo=TipoFatura.DIFERENCA_PLANO,
            status__in=[StatusFatura.ABERTA, StatusFatura.ATRASADA],
        ).order_by("vencimento", "numero")
    )
    if len(diferencas) == 1:
        fatura = diferencas[0]
        valor = formatar_reais(int(fatura.valor_centavos))
        return f"nenhuma nova. A fatura {fatura.codigo}, de {valor}, continua devida."
    if diferencas:
        codigos = [f.codigo for f in diferencas]
        lista = f"{', '.join(codigos[:-1])} e {codigos[-1]}"
        return f"nenhuma nova. As faturas {lista} continuam devidas."
    if anual_pago:
        return "nenhuma. Os meses que faltam não são devolvidos."
    return "nenhuma"


def tela_do_cancelamento(empresa: Empresa) -> dict[str, Any]:
    """`GET /api/assinatura/cancelamento/`: o que a `Admin-Cancelar` mostra, montado para hoje
    pela mesma conta do `POST` (`datas_de_cancelar`). Não grava nada. O cancelamento marcado é
    recusado antes, na view (409)."""
    empresa = Empresa.objects.prontas().select_related("plano").get(pk=empresa.pk)
    hoje = relogio.hoje()
    fim_pago = fim_do_periodo_pago(empresa)
    datas = datas_de_cancelar(empresa, hoje)
    anual_pago = (
        empresa.ciclo == Empresa.Ciclo.ANUAL
        and datas.acesso_ate is not None
        and datas.acesso_ate == fim_pago
    )
    if datas.acesso_ate is None:
        acesso = "termina agora"
    elif anual_pago:
        acesso = f"continua até {dia_mes_e_ano(datas.acesso_ate)}, sem devolução"
    else:
        acesso = f"continua até {dia_e_mes(datas.acesso_ate)}"
    return {
        "empresa": empresa.nome_exibicao,
        "plano_resumo": _plano_resumo(empresa, fim_pago),
        "motivos": [
            {"codigo": codigo, "rotulo": rotulo} for codigo, rotulo in MotivoCancelamento.choices
        ],
        "alternativas": {
            "pausar": _alternativa_pausar(empresa, fim_pago),
            "mudar_para_essencial": _alternativa_essencial(empresa),
        },
        "o_que_acontece": [
            {"codigo": "acesso", "rotulo": "Acesso", "valor": acesso},
            {
                "codigo": "cobrancas",
                "rotulo": "Cobranças futuras",
                "valor": _cobrancas_futuras(empresa, anual_pago),
            },
            {"codigo": "dados", "rotulo": "Seus dados", "valor": "guardados por 90 dias"},
            {"codigo": "apagamento", "rotulo": "Depois de 90 dias", "valor": "apagados de vez"},
            {
                "codigo": "contratos",
                "rotulo": "Contratos dos seus clientes",
                "valor": "continuam válidos",
            },
        ],
        "acesso_ate": datas.acesso_ate,
        "cancelada_em": datas.cancelada_em,
        "apagar_em": datas.apagar_em,
        "confirmacao": {"nome": empresa.nome_exibicao},
        "exportar": {"texto": TEXTO_DO_EXPORTAR},
    }


def planos_da_assinatura(empresa: Empresa | None = None) -> dict[str, Any]:
    """`GET /api/assinatura/planos/`: os planos ativos e o atual (PLT-05), com o preço de tabela,
    os textos da PLT-11 e se o uso cabe (PLT-04). A comparação é no ciclo atual (CA-ASS-18)."""
    empresa = empresa or empresa_atual()
    empresa = Empresa.objects.prontas().select_related("plano").get(pk=empresa.pk)
    atual = empresa.plano
    uso = UsoEmpresa.objects.filter(empresa_id=empresa.pk).first() or UsoEmpresa()
    # Fora da venda não aparece, menos o plano atual (PLT-11, T-378).
    planos = Plano.objects.filter(Q(ativo=True, a_venda=True) | Q(pk=empresa.plano_id)).order_by(
        "ordem", "id"
    )
    resultados = []
    for plano in planos:
        e_atual = atual is not None and plano.pk == atual.pk
        excede = {} if e_atual else excede_no_plano(empresa, plano, uso)
        mudanca = None
        if not e_atual and atual is not None:
            mudanca = "upgrade" if plano_acima(plano, atual) else "downgrade"
        item: dict[str, Any] = {
            "id": plano.pk,
            "nome": plano.nome,
            "ordem": plano.ordem,
            "atual": e_atual,
            "preco_mensal_centavos": plano.preco_mensal_centavos,
            "preco_anual_centavos": plano.preco_anual_centavos,
            "limite_veiculos": plano.limite_veiculos,
            "limite_filiais": plano.limite_filiais,
            "limite_usuarios": plano.limite_usuarios,
            "itens": list(catalogo.textos(plano).inclui),
            "mudanca": mudanca,
            "cabe": not excede,
            "excede": excede,
        }
        if e_atual:
            item["preco_contratado_centavos"] = empresa.preco_contratado_centavos
        resultados.append(item)
    return {"ciclo_atual": empresa.ciclo, "resultados": resultados}


# --- Detalhe (Plat-Empresa-Detalhe) ---


def implantacao(empresa: Empresa) -> dict[str, Any]:
    """Os passos da empresa: sem `recebimento_parceiro` (Essencial), sem `recebimentos`, e
    `concluidos` e `total` contam 8 (PLT-12, ADR 0024, item 5). O passo já marcado fica guardado
    e volta a contar ao subir de plano."""
    passos = _uso(empresa).passos_implantacao
    recebe = empresa_tem_recebimentos(empresa)
    da_empresa = [(p, r) for p, r in PASSOS_IMPLANTACAO if recebe or p != "recebimentos"]
    return {
        "etapa_funil": etapa_do_funil(passos),
        "concluidos": sum(1 for passo, _ in da_empresa if passo in passos),
        "total": len(da_empresa),
        "passos": [
            {"passo": passo, "rotulo": rotulo, "concluido_em": passos.get(passo)}
            for passo, rotulo in da_empresa
        ],
    }


def _ja_foi_cliente(empresa: Empresa) -> dict[str, Any] | None:
    """`PLT-16`: a empresa nasceu da compra de um CNPJ já apagado (`empresa_anterior`)."""
    anterior = empresa.empresa_anterior
    if anterior is None:
        return None
    apagada_em = anterior.apagada_em
    return {
        "empresa_id": anterior.pk,
        "apagada_em": timezone.localdate(apagada_em) if apagada_em else None,
    }


# A tela de cada ação e a função de quem pede (`plataforma.md`, "`acoes` do detalhe na leva 2").
PERMISSAO_DA_ACAO = {
    "estender_teste": "estender_teste_e_mudar_plano",
    "mudar_plano": "estender_teste_e_mudar_plano",
    "suspender": "suspender_empresa",
    "reativar": "suspender_empresa",
}
SO_A_EM_TESTE_ESTENDE = (
    "transicao_empresa",
    "Só a empresa em teste, com a 1ª fatura ainda não paga, tem o teste estendido.",
)
SO_SUSPENDE_EM_TESTE_ATIVA_OU_INADIMPLENTE = (
    "transicao_empresa",
    "Só a empresa em teste, ativa ou inadimplente pode ser suspensa.",
)
STATUS_QUE_SUSPENDEM = frozenset(
    {Empresa.Status.EM_TESTE, Empresa.Status.ATIVA, Empresa.Status.INADIMPLENTE}
)


def recusa_da_acao(empresa: Empresa, acao: str, hoje: date) -> tuple[str, str] | None:
    """Por que a empresa, no estado de agora, não aceita a ação (`codigo`, `mensagem`), ou
    `None`. A mesma conferência monta as `acoes` do detalhe e recusa nos serviços (PLT-04,
    PLT-06, PLT-17, PLT-18), para a tela e a API não discordarem."""
    from . import services

    if empresa.apagada_em is not None:
        return services.DADOS_JA_APAGADOS
    status = empresa.status
    if acao == "estender_teste":
        pagou = services._mensalidades(empresa).filter(status="paga").exists()
        if (
            status != Empresa.Status.EM_TESTE
            or empresa.teste_fim is None
            or pagou
            or services.cancelamento_marcado(empresa)
        ):
            return SO_A_EM_TESTE_ESTENDE
        return None
    if acao == "mudar_plano":
        try:
            services._conferir_estado(empresa)
        except Conflito as erro:
            return (erro.codigo, erro.mensagem)
        return None
    if acao == "suspender":
        if status in STATUS_QUE_SUSPENDEM:
            return None
        return SO_SUSPENDE_EM_TESTE_ATIVA_OU_INADIMPLENTE
    if acao == "reativar":
        if status == Empresa.Status.CANCELADA:
            if empresa.apagar_em is None or empresa.apagar_em <= hoje:
                return services.APAGAMENTO_COMECOU
        elif status != Empresa.Status.SUSPENSA:
            return services.SO_A_CANCELADA
        if services._atrasada_mais_antiga(empresa) is not None:
            return services.RECEBA_A_ATRASADA
        return None
    raise ValueError(f"Ação desconhecida: {acao}")


def acoes_da_empresa(empresa: Empresa, usuario: Any) -> dict[str, bool]:
    """O que a tela mostra no detalhe: a função de quem pede com o estado da empresa
    (`plataforma.md`, levas 1 e 2). A apagada tem tudo `false`."""
    funcao = getattr(usuario, "funcao_plataforma", "")
    permissoes = pode(funcao)
    apagada = empresa.apagada_em is not None
    entrar = (
        permissoes["entrar_como_suporte"]
        and not apagada
        and empresa.status != Empresa.Status.CANCELADA
        and not empresa.suporte_bloqueado
    )
    hoje = relogio.hoje()
    acoes = {"entrar_como_suporte": entrar}
    for acao, permissao in PERMISSAO_DA_ACAO.items():
        acoes[acao] = (
            permissoes[permissao] and not apagada and recusa_da_acao(empresa, acao, hoje) is None
        )
    return acoes


def _suspensao(empresa: Empresa) -> dict[str, Any] | None:
    """`suspensao` do detalhe (PLT-17): o motivo e desde quando, só na `suspensa`."""
    if empresa.status != Empresa.Status.SUSPENSA:
        return None
    motivo = empresa.suspensao_motivo or None
    return {
        "motivo": motivo,
        "rotulo": MotivoSuspensao(motivo).label if motivo else None,
        "desde": empresa.suspensa_em,
    }


def _reativar_recusa(empresa: Empresa) -> str | None:
    """A frase no lugar do botão "Reativar": a suspensa ou a cancelada com fatura atrasada."""
    if empresa.apagada_em is not None or empresa.status not in (
        Empresa.Status.SUSPENSA,
        Empresa.Status.CANCELADA,
    ):
        return None
    recusa = recusa_da_acao(empresa, "reativar", relogio.hoje())
    return recusa[1] if recusa is not None and recusa[0] == "fatura_em_atraso" else None


def detalhe_empresa(empresa: Empresa, usuario: Any = None) -> dict[str, Any]:
    """`GET empresas/{id}/`. Da empresa apagada (AUD-08, T-236): sem os dados que o apagamento
    limpou, sem uso e sem implantação; ficam CNPJ, plano, datas, cidade, UF e faturas."""
    apagada = empresa.apagada_em is not None
    uso = uso_do_plano(empresa)
    return {
        "id": empresa.pk,
        "razao_social": None if apagada else empresa.razao_social,
        "nome_exibicao": None if apagada else empresa.nome_exibicao,
        "cnpj": empresa.cnpj,
        "subdominio": empresa.subdominio,
        "endereco_acesso": endereco_de_acesso(empresa.subdominio or ""),
        "cidade": empresa.cidade,
        "uf": empresa.uf,
        "responsavel": None
        if apagada
        else {
            "nome": empresa.responsavel_nome,
            "email": empresa.responsavel_email,
            "telefone": empresa.responsavel_telefone,
        },
        # O dia em America/Sao_Paulo: a empresa criada às 22:00 não vira "cliente" no dia seguinte.
        "cliente_desde": timezone.localdate(empresa.criado_em) if empresa.criado_em else None,
        "apagada": apagada,
        "ja_foi_cliente": _ja_foi_cliente(empresa),
        "plano": {"id": empresa.plano.pk, "nome": empresa.plano.nome} if empresa.plano else None,
        "ciclo": empresa.ciclo,
        "preco_contratado_centavos": empresa.preco_contratado_centavos,
        "status": empresa.status,
        "situacao": situacao(empresa),
        # PLT-01: os dias de teste só correm na empresa `em_teste`; nas outras, `dias_restantes`
        # vem `null` e a tela não mostra o bloco (achado do QA, T-525). Início e fim ficam.
        "teste": {
            "inicio": empresa.teste_inicio,
            "fim": empresa.teste_fim,
            "dias_restantes": dias_restantes(empresa)
            if empresa.status == Empresa.Status.EM_TESTE
            else None,
        },
        "uso": None
        if apagada
        else {
            item: {k: v for k, v in valores.items() if k != "bloqueado"}
            for item, valores in uso.items()
        },
        "implantacao": None if apagada else implantacao(empresa),
        "locacoes_total": _uso(empresa).locacoes_total,
        # Sem `chamados_abertos`: não há chamados no Giro (PLT-07, CA-525-03).
        "suporte_bloqueado": empresa.suporte_bloqueado,
        "faturas_recentes": faturas_recentes(empresa),
        "acoes": acoes_da_empresa(empresa, usuario),
        "suspensao": _suspensao(empresa),
        "reativar_recusa": _reativar_recusa(empresa),
    }


def item_da_lista(empresa: Empresa) -> dict[str, Any]:
    """Uma linha de `GET empresas/`. A apagada (AUD-08, T-236) vem sem nome, uso e último acesso,
    e a tela mostra o CNPJ no lugar do nome."""
    apagada = empresa.apagada_em is not None
    uso = _uso(empresa)
    return {
        "id": empresa.pk,
        "nome_exibicao": None if apagada else empresa.nome_exibicao,
        "cnpj": empresa.cnpj,
        "subdominio": empresa.subdominio,
        "cidade": empresa.cidade,
        "uf": empresa.uf,
        "apagada": apagada,
        "ja_foi_cliente": empresa.empresa_anterior_id is not None,
        "plano": {"id": empresa.plano.pk, "nome": empresa.plano.nome} if empresa.plano else None,
        "status": empresa.status,
        "uso": None
        if apagada
        else {
            "veiculos": uso.veiculos,
            "limite_veiculos": empresa.plano.limite_veiculos if empresa.plano else None,
            "filiais": uso.filiais,
            "usuarios": uso.usuarios,
        },
        "situacao": situacao(empresa),
        "ultimo_acesso_em": None if apagada else uso.ultimo_acesso_em,
    }


def passos_implantacao(empresa: Empresa) -> dict[str, Any]:
    """`{passo: concluído em}` da implantação (IMP-05), lido do `public` (painel da empresa)."""
    return dict(_uso(empresa).passos_implantacao or {})


# --- Controle do suporte pelo administrador (PLT-07; T-358, T-379) ---

JANELA_DOS_ACESSOS = timedelta(days=90)
ROTULOS_DO_ACESSO = {
    StatusAcessoSuporte.ATIVO: "Ativo agora",
    StatusAcessoSuporte.ENCERRADO: "Encerrado",
    StatusAcessoSuporte.REVOGADO: "Revogado",
}


def _ativo_agora(agora: Any, prefixo: str = "") -> Q:
    """O `ativo` com o `fim` passado já não conta (AUT-15 o encerra na rodada seguinte)."""
    return Q(**{f"{prefixo}status": StatusAcessoSuporte.ATIVO, f"{prefixo}fim__gt": agora})


def situacao_do_suporte(empresa: Empresa | None = None) -> dict[str, Any]:
    """O cartão `suporte` de Configurações: o bloqueio e os acessos ativos agora, numa consulta
    só ao `public`."""
    empresa = empresa or empresa_atual()
    ativos = Count("acessos_suporte", filter=_ativo_agora(relogio.agora(), "acessos_suporte__"))
    with no_publico():
        linha = (
            Empresa.objects.prontas()
            .filter(pk=empresa.pk)
            .annotate(ativos=ativos)
            .values("suporte_bloqueado", "ativos")
            .get()
        )
    return {"bloqueado": linha["suporte_bloqueado"], "ativos": linha["ativos"]}


def item_do_acesso(acesso: AcessoSuporte, agora: Any) -> dict[str, Any]:
    """Um acesso na tela `Admin-Suporte`. Sem o e-mail do operador: não é dado da empresa."""
    situacao = StatusAcessoSuporte(acesso.status)
    if situacao == StatusAcessoSuporte.ATIVO and acesso.fim <= agora:
        situacao = StatusAcessoSuporte.ENCERRADO
    return {
        "id": acesso.pk,
        "nome": acesso.usuario.nome,
        "motivo": acesso.motivo,
        "permissao": acesso.permissao,
        "permissao_rotulo": PermissaoSuporte(acesso.permissao).label,
        "inicio": acesso.inicio,
        "fim": acesso.fim,
        "status": situacao.value,
        "status_rotulo": ROTULOS_DO_ACESSO[situacao],
        "acoes": {"revogar": situacao == StatusAcessoSuporte.ATIVO},
    }


def controle_do_suporte(empresa: Empresa, situacao: str | None = None) -> dict[str, Any]:
    """`GET /api/suporte/`: os acessos dos últimos 90 dias, filtrados por `situacao` (`ativos`
    ou `encerrados`; outro valor é `todos`). As contagens não dependem do filtro."""
    agora = relogio.agora()
    with no_publico():
        empresa.refresh_from_db(fields=["suporte_bloqueado"])
        da_janela = AcessoSuporte.objects.filter(
            empresa=empresa, inicio__gte=agora - JANELA_DOS_ACESSOS
        )
        contagens = da_janela.aggregate(
            todos=Count("pk"), ativos=Count("pk", filter=_ativo_agora(agora))
        )
        acessos = da_janela.select_related("usuario").order_by("-inicio")
        if situacao == "ativos":
            acessos = acessos.filter(_ativo_agora(agora))
        elif situacao == "encerrados":
            acessos = acessos.exclude(_ativo_agora(agora))
        itens = [item_do_acesso(a, agora) for a in acessos]
    bloqueado = empresa.suporte_bloqueado
    return {
        "bloqueado": bloqueado,
        "situacao_rotulo": (
            "Acesso do suporte bloqueado" if bloqueado else "Acesso do suporte liberado"
        ),
        "contagens": {**contagens, "encerrados": contagens["todos"] - contagens["ativos"]},
        "acessos": itens,
    }


# --- Faturas da assinatura (PLT-14; T-185 parte 2) ---


def faturas_da_empresa(empresa: Empresa, status: str | None = None) -> QuerySet[FaturaAssinatura]:
    """Sempre filtradas pela empresa da requisição: `FAT-0001` existe em todas (T-189, item 7)."""
    faturas = FaturaAssinatura.objects.filter(empresa_id=empresa.pk).select_related("plano")
    return faturas.filter(status=status) if status else faturas


def _situacao_da_fatura(fatura: FaturaAssinatura, sem_forma: bool, hoje: date) -> dict[str, str]:
    """A primeira que valer, na ordem do contrato (PLT-02, PLT-14)."""
    if fatura.status == StatusFatura.PAGA:
        pago = timezone.localtime(fatura.pago_em).date() if fatura.pago_em else hoje
        return {"codigo": "paga", "rotulo": f"Paga em {dia_e_mes(pago)}", "tom": "sucesso"}
    if fatura.status == StatusFatura.CANCELADA:
        return {"codigo": "cancelada", "rotulo": "Cancelada", "tom": "neutro"}
    if fatura.cartao_recusado_em is not None:
        rotulo = (
            "Cartão recusado · pague por Pix ou boleto"
            if fatura.tentativas_cartao >= TENTATIVAS_DO_CARTAO
            else "Cartão recusado · nova tentativa amanhã"
        )
        return {"codigo": "cartao_recusado", "rotulo": rotulo, "tom": "perigo"}
    if fatura.status == StatusFatura.ATRASADA:
        dias = max(1, (hoje - fatura.vencimento).days)
        rotulo = f"{dias} {'dia' if dias == 1 else 'dias'} atrasada"
        return {"codigo": "atrasada", "rotulo": rotulo, "tom": "perigo"}
    if sem_forma:
        return {"codigo": "sem_forma", "rotulo": "Sem forma de pagamento", "tom": "alerta"}
    rotulo = (
        "Vence hoje" if fatura.vencimento == hoje else f"Vence em {dia_e_mes(fatura.vencimento)}"
    )
    return {"codigo": "aguardando", "rotulo": rotulo, "tom": "info"}


@dataclass(frozen=True)
class ContextoDasFaturas:
    """O que vale para todas as linhas da página: lido uma vez."""

    empresa: Empresa
    sem_forma: bool
    escreve: bool
    hoje: date
    suporte: bool = False  # AUD-09: sem os links do boleto e da página (M-01 da T-411)


def contexto_das_faturas(empresa: Empresa, usuario: Any) -> ContextoDasFaturas:
    forma = FormaPagamentoAssinatura.objects.filter(empresa_id=empresa.pk).first()
    escreve = (
        getattr(usuario, "perfil", None) == PERFIL_ADMINISTRADOR
        and not getattr(usuario, "e_suporte", False)
        and empresa.status in STATUS_QUE_PAGAM
    )
    return ContextoDasFaturas(
        empresa,
        not (forma and forma.forma),
        escreve,
        relogio.hoje(),
        suporte=bool(getattr(usuario, "e_suporte", False)),
    )


def _pode_pagar(fatura: FaturaAssinatura, contexto: ContextoDasFaturas) -> bool:
    """`aberta` ou `atrasada` e o estado permite. Sem forma, a `aberta` que ainda não venceu não
    tem "Pagar"; a `atrasada` e qualquer fatura da `suspensa` têm (o corpo escolhe o meio)."""
    if not contexto.escreve or fatura.status not in (StatusFatura.ABERTA, StatusFatura.ATRASADA):
        return False
    if not contexto.sem_forma or contexto.empresa.status == Empresa.Status.SUSPENSA:
        return True
    return fatura.status == StatusFatura.ATRASADA or fatura.vencimento < contexto.hoje


def item_da_fatura(fatura: FaturaAssinatura, contexto: ContextoDasFaturas) -> dict[str, Any]:
    paga = fatura.status == StatusFatura.PAGA
    return {
        "tipo": "fatura",
        "codigo": fatura.codigo,
        "vencimento": fatura.vencimento,
        "descricao": fatura.descricao,
        "periodo": {"inicio": fatura.periodo_inicio, "fim": fatura.periodo_fim},
        "valor_centavos": fatura.valor_centavos,
        "status": fatura.status,
        "forma": fatura.forma or None,
        "pago_em": fatura.pago_em,
        "situacao": _situacao_da_fatura(fatura, contexto.sem_forma, contexto.hoje),
        "acoes": {
            "pagar": _pode_pagar(fatura, contexto),
            "recibo": paga,
            "nota_fiscal": paga and fatura.nota_situacao == SituacaoNota.EMITIDA,
        },
    }


def linha_do_teste(empresa: Empresa) -> dict[str, Any] | None:
    """A linha do teste grátis no fim da lista: não é uma fatura (PLT-01, PLT-14)."""
    if empresa.teste_inicio is None or empresa.teste_fim is None:
        return None
    dias = (empresa.teste_fim - empresa.teste_inicio).days
    ativo = empresa.status == Empresa.Status.EM_TESTE and relogio.hoje() <= empresa.teste_fim
    return {
        "tipo": "teste",
        "codigo": None,
        "vencimento": empresa.teste_inicio,
        "descricao": f"Teste grátis de {dias} dias",
        "periodo": {"inicio": empresa.teste_inicio, "fim": empresa.teste_fim},
        "valor_centavos": 0,
        "status": None,
        "forma": None,
        "pago_em": None,
        "situacao": (
            {"codigo": "teste_ativo", "rotulo": "Ativo", "tom": "info"}
            if ativo
            else {"codigo": "teste_concluido", "rotulo": "Concluído", "tom": "neutro"}
        ),
        "acoes": {"pagar": False, "recibo": False, "nota_fiscal": False},
    }


def cobranca_da_fatura(fatura: FaturaAssinatura, suporte: bool = False) -> dict[str, Any] | None:
    """A cobrança viva no parceiro, para pagar. Só na resposta ao administrador; nunca na
    auditoria (T-189, item 8)."""
    if not fatura.cobranca_externa_id:
        return None
    forma = {
        "cartao_link": "cartao",
        "cartao": "cartao",
        "pix": "pix",
        "pix_auto": "pix",
        "boleto": "boleto",
    }.get(fatura.cobranca_tipo)
    return {
        "forma": forma,
        "linha_digitavel": fatura.cobranca_linha_digitavel or None,
        "url_boleto": None if suporte else (fatura.cobranca_boleto_url or None),
        "pix_copia_e_cola": fatura.cobranca_pix_copia_e_cola or None,
        "url_pagina": None if suporte else (fatura.cobranca_url_pagina or None),
        "vencimento": fatura.vencimento,
    }


def nota_fiscal_da_fatura(fatura: FaturaAssinatura) -> dict[str, Any] | None:
    """PLT-15: nula antes do pedido e com a emissão desligada. O motivo do erro fica com a
    equipe (Django Admin)."""
    if not fatura.nota_situacao:
        return None
    return {
        "situacao": fatura.nota_situacao,
        "numero": fatura.nota_numero or None,
        "url": fatura.nota_url or None,
    }


def detalhe_da_fatura(fatura: FaturaAssinatura, contexto: ContextoDasFaturas) -> dict[str, Any]:
    return {
        **item_da_fatura(fatura, contexto),
        "cobranca": cobranca_da_fatura(fatura, suporte=contexto.suporte),
        "recibo_url": (fatura.recibo_url or None) if fatura.status == StatusFatura.PAGA else None,
        "nota_fiscal": nota_fiscal_da_fatura(fatura),
    }


# --- Módulos do plano e ramo (PLT-12, ADR 0024, itens 2 e 10) ---

ATIVIDADES = ("aluga", "vende", "ambos")
# O recurso de operação que cada lado do ramo liga.
RECURSO_DA_ATIVIDADE = {"aluga": Recurso.LOCACOES_VISTORIA, "vende": Recurso.VENDAS_COMISSOES}


def recursos_para(plano: Plano | None, atividade: str) -> frozenset[str]:
    """`Plano.recursos` menos o módulo de operação que a atividade não usa. Função pura."""
    recursos = set(plano.recursos if plano is not None else [])
    for lado, recurso in RECURSO_DA_ATIVIDADE.items():
        if atividade not in (lado, "ambos"):
            recursos.discard(recurso)
    if Recurso.VENDAS_COMISSOES not in recursos:
        recursos.discard(Recurso.VITRINE)  # a vitrine é do módulo de vendas (ADR 0044, item 2)
    return frozenset(recursos)


def atividades_aceitas(plano: Plano | None) -> tuple[str, ...]:
    """As atividades com pelo menos um módulo de operação no plano (Essencial: aluga e ambos)."""
    operacao = set(RECURSO_DA_ATIVIDADE.values())
    return tuple(a for a in ATIVIDADES if recursos_para(plano, a) & operacao)


def recursos_da_empresa(empresa: Empresa | None = None) -> frozenset[str]:
    """Os recursos ligados na empresa: os do plano atual com o ramo guardado. Nada é guardado."""
    empresa = empresa or empresa_atual()
    return recursos_para(empresa.plano, comum_empresa.atividade())


def recursos_ligados() -> frozenset[str] | None:
    """Registrada em `comum.empresa` (`tem_recurso`): `None` quando a conexão não tem empresa."""
    empresa = getattr(conexao(), "tenant", None)
    if not isinstance(empresa, Empresa) or empresa.schema_name == get_public_schema_name():
        return None
    return recursos_da_empresa(empresa)


DEIXAR_DE_LADO = {"aluga": "alugar", "vende": "vender"}


def recusa_do_modulo(recurso: str) -> SemPermissao:
    """403 `PLT-12` (`plataforma.md`, "Módulos por plano"): `motivo: "ramo"` quando o plano liga o
    recurso e o ramo não pede; senão `motivo: "plano"`, com o nome do módulo."""
    empresa = empresa_atual()
    if recurso in (getattr(empresa.plano, "recursos", None) or []):
        lado = next(a for a, r in RECURSO_DA_ATIVIDADE.items() if r == recurso)
        return SemPermissao(
            "PLT-12",
            f"Sua empresa não está configurada para {DEIXAR_DE_LADO[lado]}. Mude em Configurações.",
            {"recurso": recurso, "motivo": "ramo"},
        )
    nome = Recurso(recurso).label if recurso in Recurso.values else recurso
    return SemPermissao(
        "PLT-12",
        f"Seu plano não inclui {nome}. Para usar, mude de plano.",
        {"recurso": recurso, "motivo": "plano"},
    )


def primeiro_plano_com(recurso: str) -> Plano | None:
    """O plano ativo mais baixo do catálogo que liga `recurso` (o aviso de "vende")."""
    # Só os planos à venda: não indica um plano que ninguém pode contratar (T-525, planos).
    planos = Plano.objects.filter(ativo=True, a_venda=True)
    for plano in planos.order_by("ordem", "preco_mensal_centavos"):
        if recurso in (plano.recursos or []):
            return plano
    return None


# --- Andamento do assistente (`GET /api/implantacao/`, T-201, T-202) ---

# Os 9 passos da implantação menos `conta` (feito na compra) e `primeira_locacao` (feita fora do
# assistente), com os rótulos da tela.
PASSOS_DO_ASSISTENTE: list[tuple[str, str]] = [
    ("marca", "Empresa e marca"),
    ("filial", "Primeira filial"),
    ("ramo", "O que a empresa faz"),
    ("contrato", "Modelo de contrato"),
    ("recebimentos", "Recebimentos"),
    ("importar", "Importar dados"),
    ("equipe", "Convidar equipe"),
]
# PLT-12: sem este recurso (Essencial), `recebimentos` sai do assistente (ADR 0024, item 5).
RECURSO_DE_RECEBIMENTOS = Recurso.RECEBIMENTO_PARCEIRO


def assistente_tem_recebimentos(plano: Plano | None) -> bool:
    return RECURSO_DE_RECEBIMENTOS in (getattr(plano, "recursos", None) or [])


def empresa_tem_recebimentos(empresa: Empresa) -> bool:
    """`assistente_tem_recebimentos` pelo plano da empresa."""
    return assistente_tem_recebimentos(empresa.plano)


def passos_do_assistente(recebe: bool) -> list[tuple[str, str]]:
    """Os passos do assistente no plano: sem `recebimentos` quando não recebe (PLT-12)."""
    return [(p, r) for p, r in PASSOS_DO_ASSISTENTE if recebe or p != "recebimentos"]


def proximo_do_assistente(feitos: Iterable[str], recebe: bool) -> str | None:
    """O 1º passo do assistente ainda aberto, ou `None` com os passos dele feitos. Função pura:
    a Configurações passa os passos que já leu (`configuracoes.md`, T-340)."""
    marcados = set(feitos)
    return next((p for p, _ in passos_do_assistente(recebe) if p not in marcados), None)


def andamento_do_assistente(empresa: Empresa | None = None) -> dict[str, Any]:
    """`GET /api/implantacao/`: os passos do assistente com `numero`, `feito` e `proximo`, lidos
    do `public`. Pular e "Salvar e sair" não marcam passo (não há rota de pular)."""
    empresa = empresa or empresa_atual()
    empresa = Empresa.objects.prontas().select_related("plano").get(pk=empresa.pk)
    feitos = (
        UsoEmpresa.objects.filter(empresa_id=empresa.pk)
        .values_list("passos_implantacao", flat=True)
        .first()
        or {}
    )
    recebe = assistente_tem_recebimentos(empresa.plano)
    passos = [
        {
            "passo": passo,
            "numero": numero,
            "rotulo": rotulo,
            "feito": passo in feitos,
            "feito_em": feitos.get(passo),
        }
        for numero, (passo, rotulo) in enumerate(passos_do_assistente(recebe), start=1)
    ]
    return {
        "concluida": "primeira_locacao" in feitos,  # IMP-01
        "total": len(passos),
        "feitos": sum(1 for passo in passos if passo["feito"]),
        "proximo": proximo_do_assistente(feitos, recebe),
        "passos": passos,
    }


def reservas_presas(limite: timedelta = timedelta(hours=1)) -> list[dict[str, Any]]:
    """ADR 0040, item 3: empresas reservadas sem schema pronto há mais de `limite` (a
    compensação falhou ou a tarefa caiu). Lê a reserva de propósito (`Empresa.objects.all()`)."""
    desde = timezone.now() - limite
    linhas = (
        Empresa.objects.all()  # inclui-reserva
        .filter(schema_pronto_em__isnull=True, criado_em__lt=desde)
        .exclude(schema_name=get_public_schema_name())
        .order_by("pk")
        .values("pk", "schema_name", "criado_em")
    )
    return [
        {"empresa_id": linha["pk"], "schema": linha["schema_name"], "desde": linha["criado_em"]}
        for linha in linhas
    ]


# --- Visão geral do painel (PLT-10, IMP-05; T-525, leva 1) ---

ETAPAS_DO_FUNIL = [
    ("conta", "Conta"),
    ("marca", "Marca"),
    ("filial", "Filial"),
    ("dados", "Dados"),
    ("primeira_locacao", "1ª locação"),
]
ORDEM_DO_FUNIL = [*(etapa for etapa, _ in ETAPAS_DO_FUNIL), "concluida"]
CARTOES_PRECISAM_DE_VOCE = [
    ("implantacao_parada", "Implantações paradas", "Há 3 dias ou mais no mesmo passo"),
    ("fatura_atrasada", "Assinaturas atrasadas", None),
    ("perto_do_limite", "Perto do limite do plano", "Boas chances de upgrade"),
]
DIAS_ATE_SUSPENDER = 15  # PLT-02: D+15 da fatura atrasada mais antiga


def _da_visao_geral() -> QuerySet[Empresa]:
    """As empresas que a Visão geral conta: prontas e não apagadas, sem a linha do `public`."""
    return (
        Empresa.objects.prontas()
        .exclude(schema_name=get_public_schema_name())
        .filter(apagada_em__isnull=True)
    )


@dataclass(frozen=True)
class Indicadores:
    empresas_pagantes: int
    receita_recorrente_centavos: int


def indicadores() -> Indicadores:
    """Pagantes e receita recorrente da `PLT-10`: a Visão geral e a foto do mês contam por aqui.
    No anual, a fatura anual ÷ 12 (`preco_contratado_centavos` do anual é o valor do ano); soma
    exata e um arredondamento no total."""
    pagantes = _da_visao_geral().filter(status__in=STATUS_PAGANTES)
    soma = Decimal(0)
    quantas = 0
    for ciclo, preco in pagantes.values_list("ciclo", "preco_contratado_centavos"):
        quantas += 1
        soma += Decimal(preco) / 12 if ciclo == Empresa.Ciclo.ANUAL else Decimal(preco)
    return Indicadores(quantas, int(soma.quantize(Decimal(1), rounding=ROUND_HALF_UP)))


def _suspendem_em_3_dias(empresas: QuerySet[Empresa], hoje: date) -> int:
    """Das empresas, as que o D+15 da fatura atrasada mais antiga cai de amanhã a daqui a 3 dias
    (`PLT-10`, `PLT-02`)."""
    mais_antiga = (
        FaturaAssinatura.objects.filter(empresa=OuterRef("pk"), status=StatusFatura.ATRASADA)
        .order_by("vencimento")
        .values("vencimento")[:1]
    )
    return int(
        empresas.annotate(atrasada_desde=Subquery(mais_antiga))
        .filter(
            atrasada_desde__gte=hoje + timedelta(days=1 - DIAS_ATE_SUSPENDER),
            atrasada_desde__lte=hoje + timedelta(days=3 - DIAS_ATE_SUSPENDER),
        )
        .count()
    )


def _cancelamentos_do_mes(mes: date) -> int:
    """Viraram `cancelada` no mês (fuso de São Paulo), sem as que cancelaram no teste sem ter
    pago a 1ª fatura: conta quem tem alguma fatura paga (`PLT-10`)."""
    seguinte = (mes + timedelta(days=32)).replace(day=1)
    pagou = FaturaAssinatura.objects.filter(empresa=OuterRef("pk"), status=StatusFatura.PAGA)
    return int(
        _da_visao_geral()
        .filter(
            status=Empresa.Status.CANCELADA,
            cancelada_em__gte=_inicio_do_dia(mes),
            cancelada_em__lt=_inicio_do_dia(seguinte),
        )
        .filter(Exists(pagou))
        .count()
    )


def _inicio_do_dia(dia: date) -> datetime:
    return timezone.make_aware(datetime.combine(dia, time.min))  # America/Sao_Paulo


def _taxa(no_mes: int, mes: date) -> str | None:
    foto = FotoMensalPlataforma.objects.filter(mes=mes).first()
    if foto is None or not foto.empresas_pagantes:
        return None
    taxa = Decimal(no_mes * 100) / Decimal(foto.empresas_pagantes)
    return str(taxa.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _funil(em_teste: QuerySet[Empresa]) -> dict[str, Any]:
    """`IMP-05`: cada etapa conta as que já passaram dela; "Conta" conta todas."""
    por_etapa = dict(
        em_teste.values_list("etapa_implantacao")
        .annotate(n=Count("id"))
        .values_list("etapa_implantacao", "n")
    )
    total = sum(por_etapa.values())
    etapas = []
    for posicao, (etapa, rotulo) in enumerate(ETAPAS_DO_FUNIL):
        depois = ORDEM_DO_FUNIL[posicao + 1 :]
        quantas = total if etapa == "conta" else sum(por_etapa.get(e, 0) for e in depois)
        etapas.append({"etapa": etapa, "rotulo": rotulo, "empresas": quantas})
    return {"empresas": total, "etapas": etapas}


def visao_geral(usuario: Any) -> dict[str, Any]:
    """`GET /api/plataforma/visao-geral/` (`PLT-10`, `IMP-05`). Lê só o `public`."""
    hoje = relogio.hoje()
    mes = hoje.replace(day=1)
    base = _da_visao_geral()
    em_teste = base.filter(status=Empresa.Status.EM_TESTE)
    inadimplentes = base.filter(status=Empresa.Status.INADIMPLENTE)
    financeiro = pode(getattr(usuario, "funcao_plataforma", ""))["cobranca_e_faturas"]
    numeros = indicadores()
    no_mes = _cancelamentos_do_mes(mes)
    situacoes = com_situacao(base)
    cartoes = []
    for codigo, rotulo, detalhe in CARTOES_PRECISAM_DE_VOCE:
        if codigo == "fatura_atrasada" and not financeiro:
            continue
        do_cartao = situacoes.filter(situacao_codigo=codigo)  # type: ignore[misc]
        if codigo == "fatura_atrasada":
            vao = _suspendem_em_3_dias(base.filter(pk__in=do_cartao.values("pk")), hoje)
            detalhe = None
            if vao:
                detalhe = f"{vao} {'será suspensa' if vao == 1 else 'serão suspensas'} em 3 dias"
        cartoes.append(
            {"codigo": codigo, "rotulo": rotulo, "detalhe": detalhe, "empresas": do_cartao.count()}
        )
    return {
        "mes": mes,
        "atualizado_em": relogio.agora(),
        "receita_recorrente": {
            "valor_centavos": numeros.receita_recorrente_centavos,
            "empresas_pagantes": numeros.empresas_pagantes,
        }
        if financeiro
        else None,
        "em_teste": {
            "empresas": em_teste.count(),
            "com_primeira_locacao": em_teste.filter(
                etapa_implantacao=Empresa.EtapaImplantacao.CONCLUIDA
            ).count(),
        },
        "inadimplentes": {
            "empresas": inadimplentes.count(),
            "suspendem_em_3_dias": _suspendem_em_3_dias(inadimplentes, hoje),
        }
        if financeiro
        else None,
        "cancelamentos": {"no_mes": no_mes, "taxa_percentual": _taxa(no_mes, mes)}
        if financeiro
        else None,
        "funil": _funil(em_teste),
        "precisam_de_voce": cartoes,
    }
