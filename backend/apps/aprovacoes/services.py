"""Abrir, decidir e cancelar pedidos de aprovação (ADR 0019). Único lugar que grava
`PedidoAprovacao`.

Os outros apps abrem pedidos só por `comum.aprovacoes` (registrado no `ready()`). Toda decisão
publica `aprovacoes.pedido_decidido` na mesma transação, e o app da origem aplica o efeito pelo
próprio serviço (ADR 0011); se o efeito falha, a decisão volta.
"""

from decimal import Decimal
from typing import Any

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q

from apps.notificacoes.models import GrupoAviso
from apps.notificacoes.services import avisar
from comum import estados, relogio
from comum.aprovacoes import PedidoPendente, PedidoRef, Resumo
from comum.auditoria import Categoria, registrar_evento, retrato
from comum.erros import SemPermissao, TransicaoInvalida
from comum.eventos import publicar
from comum.permissoes import filiais_permitidas

from .models import PedidoAprovacao

S = PedidoAprovacao.Status


def ref(pedido: PedidoAprovacao) -> PedidoRef:
    return PedidoRef(id=pedido.pk, tipo=pedido.tipo, status=pedido.status)


def _pendente_igual(tipo: str, origem_tipo: str, origem_id: int) -> PedidoAprovacao | None:
    pedido: PedidoAprovacao | None = PedidoAprovacao.objects.filter(
        tipo=tipo, origem_tipo=origem_tipo, origem_id=origem_id, status=S.PENDENTE
    ).first()
    return pedido


def pedir(
    *,
    tipo: str,
    origem_tipo: str,
    origem_id: int,
    origem_codigo: str | None,
    filial_id: int,
    solicitante: Any,
    titulo: str,
    detalhe: str,
    motivo: str | None = None,
    valor_centavos: int | None = None,
    pct: Decimal | None = None,
    dados: dict[str, Any] | None = None,
    resumo: Resumo | None = None,
) -> PedidoRef:
    """Grava o pedido `pendente` e a auditoria (APR-10), na transação de quem chama, e avisa
    quem pode aprovar (USR-17, "Aprovação pedida")."""
    with transaction.atomic():
        existente = _pendente_igual(tipo, origem_tipo, origem_id)
        if existente is not None:
            raise PedidoPendente(existente.pk)
        try:
            with transaction.atomic():
                pedido = PedidoAprovacao.objects.create(
                    tipo=tipo,
                    origem_tipo=origem_tipo,
                    origem_id=origem_id,
                    origem_codigo=origem_codigo or "",
                    filial_id=filial_id,
                    solicitante=solicitante,
                    titulo=titulo,
                    detalhe=detalhe,
                    motivo_pedido=(motivo or "")[:300],
                    valor_centavos=valor_centavos,
                    pct=pct,
                    dados=dados or {},
                    resumo=resumo.como_dict() if resumo is not None else {},
                )
        except IntegrityError as erro:  # o mesmo pedido numa corrida
            existente = _pendente_igual(tipo, origem_tipo, origem_id)
            if existente is None:
                raise
            raise PedidoPendente(existente.pk) from erro
        registrar_evento(
            "pedido_aprovacao.pedir",
            Categoria.OPERACAO,
            objeto=pedido,
            depois=retrato(pedido),
            motivo=motivo or "",
            regra="APR-10",
        )
        avisar_quem_decide(pedido)
    return ref(pedido)


# APR-04: a diferença no caixa já avisa os gerentes pelo `financeiro`, sempre, fora dos grupos
# de "Avisos para mim" (contrato `perfil.md`); um segundo aviso do mesmo pedido seria repetido.
TIPOS_COM_AVISO_PROPRIO = frozenset({"APR-04"})
EXTRAS_QUE_APROVAM = ("aprovar_desconto", "cancelar_contrato")


def quem_decide(pedido: PedidoAprovacao) -> list[int]:
    """Quem pode aprovar este pedido agora: o tipo (tabela "Quem decide") e a filial, menos
    quem pediu (APR-09)."""
    from .selectors import QUEM_DECIDE  # selectors importa services

    decide = QUEM_DECIDE[pedido.tipo]
    candidatos = (
        get_user_model()
        .objects.filter(status="ativo")
        .filter(
            Q(perfil__in=("administrador", "gerente"))
            | Q(permissoes_extras__overlap=list(EXTRAS_QUE_APROVAM))
        )
        .exclude(pk=pedido.solicitante_id)
    )
    return [
        pessoa.pk
        for pessoa in candidatos
        if decide(pessoa)
        and (pessoa.perfil == "administrador" or pedido.filial_id in filiais_permitidas(pessoa))
    ]


def avisar_quem_decide(pedido: PedidoAprovacao) -> int:
    """USR-17: o aviso "Aprovação pedida" no sino de quem pode aprovar, com o grupo (quem
    desligou não recebe). O pedido continua em Aprovações e no início de todo jeito."""
    if pedido.tipo in TIPOS_COM_AVISO_PROPRIO:
        return 0
    assunto = pedido.titulo
    if pedido.origem_codigo:
        assunto = f"{assunto} da {pedido.origem_codigo}"
    return avisar(
        quem_decide(pedido),
        tipo="aprovacao_pedida",
        titulo=f"Aprovação pedida: {assunto}"[:200],
        link="/aprovacoes",
        chave=f"pedido-aprovacao-{pedido.pk}",
        grupo=GrupoAviso.APROVACAO_PEDIDA,
    )


def _publicar_decisao(pedido: PedidoAprovacao, decidido_por_id: int | None, motivo: str) -> None:
    publicar(
        "aprovacoes.pedido_decidido",
        pedido_id=pedido.pk,
        tipo=pedido.tipo,
        status=pedido.status,
        origem_tipo=pedido.origem_tipo,
        origem_id=pedido.origem_id,
        dados=pedido.dados,
        decidido_por_id=decidido_por_id,
        motivo=motivo,
        motivo_pedido=pedido.motivo_pedido,
        proprio_pedido=pedido.decidido_pelo_solicitante,
    )


def quem_pediu_nao_decide() -> SemPermissao:
    return SemPermissao("APR-09", "Outra pessoa precisa decidir este pedido")


def _travar_pendente(pedido: PedidoAprovacao) -> PedidoAprovacao:
    travado: PedidoAprovacao = PedidoAprovacao.objects.select_for_update().get(pk=pedido.pk)
    if travado.status != S.PENDENTE:
        rotulo = S(travado.status).label.lower()
        raise TransicaoInvalida(
            "transicao_pedido",
            f"Este pedido já foi {rotulo}",
            {"de": travado.status},
        )
    return travado


def _decidir(pedido: PedidoAprovacao, decisor: Any, novo: str, motivo: str) -> PedidoAprovacao:
    """Aprovar ou recusar: quem pediu não decide, salvo o administrador, com a marca (APR-09); a
    decisão entra na auditoria (APR-10) e o evento leva a origem a aplicar o efeito na mesma
    transação. O perfil é o de quem decide agora, não o de quando pediu."""
    with transaction.atomic():
        travado = _travar_pendente(pedido)
        proprio = travado.solicitante_id == decisor.pk
        if proprio and getattr(decisor, "perfil", "") != "administrador":
            raise quem_pediu_nao_decide()
        travado.aprovador = decisor
        travado.decidido_pelo_solicitante = proprio
        travado.decidido_em = relogio.agora()
        travado.motivo_recusa = motivo if novo == S.RECUSADO else ""
        acao = "aprovar" if novo == S.APROVADO else "recusar"
        estados.transicionar(
            travado,
            novo,
            motivo=motivo,
            acao=f"pedido_aprovacao.{acao}",
            regra="APR-10",
            mais_campos=(
                "aprovador",
                "decidido_em",
                "motivo_recusa",
                *(("decidido_pelo_solicitante",) if proprio else ()),
            ),
        )
        _publicar_decisao(travado, decisor.pk, motivo)
    return travado


def aprovar(pedido: PedidoAprovacao, decisor: Any, motivo: str = "") -> PedidoAprovacao:
    return _decidir(pedido, decisor, S.APROVADO, motivo.strip()[:300])


def recusar(pedido: PedidoAprovacao, decisor: Any, motivo: str) -> PedidoAprovacao:
    """Recusar exige motivo (APR-07); o serializer já recusa motivo vazio."""
    return _decidir(pedido, decisor, S.RECUSADO, motivo.strip()[:300])


def cancelar(pedido: PedidoAprovacao, solicitante: Any) -> PedidoAprovacao:
    """Quem pediu desiste. A origem volta ao estado anterior pelo evento."""
    with transaction.atomic():
        travado = _travar_pendente(pedido)
        if travado.solicitante_id != solicitante.pk:
            raise SemPermissao("so_quem_pediu", "Só quem fez o pedido pode cancelar")
        travado.decidido_em = relogio.agora()
        estados.transicionar(
            travado,
            S.CANCELADO,
            acao="pedido_aprovacao.cancelar",
            regra="APR-10",
            mais_campos=("decidido_em",),
        )
        _publicar_decisao(travado, solicitante.pk, "")
    return travado


def cancelar_pendentes(*, origem_tipo: str, origem_id: int, motivo: str) -> int:
    """A origem deixou de existir ou mudou: os pendentes ficam `cancelado` e publicam
    `aprovacoes.pedido_decidido`."""
    cancelados = 0
    with transaction.atomic():
        pedidos = PedidoAprovacao.objects.select_for_update().filter(
            origem_tipo=origem_tipo, origem_id=origem_id, status=S.PENDENTE
        )
        for pedido in pedidos:
            pedido.decidido_em = relogio.agora()
            estados.transicionar(
                pedido,
                S.CANCELADO,
                motivo=motivo,
                acao="pedido_aprovacao.cancelar",
                regra="APR-10",
                mais_campos=("decidido_em",),
            )
            _publicar_decisao(pedido, None, motivo)
            cancelados += 1
    return cancelados
