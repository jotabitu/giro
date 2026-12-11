"""Troca do e-mail de acesso (`USR-12`; contrato `docs/api/perfil.md`, "Troca de e-mail"; A-2,
M-2, M-3 e M-6 da Segurança no #859).

- Pedir: senha e 2 etapas recentes já conferidas na view. Cancela o pedido em aberto e cria o
  novo, com a sessão que pediu; depois do commit, o link de 1 hora vai ao e-mail novo e o aviso,
  ao antigo. O token só existe no e-mail (a tarefa gera o token na hora, como a redefinição).
- Confirmar: público, pelo token no corpo. Pedido e pessoa travados; vencido, usado, cancelado,
  pessoa fora do `ativo` ou sessão do pedido revogada ou vencida: uma resposta só (410).
- Cancelar (`cancelar_aberta`): troca e redefinição de senha, desativação, desligar e trocar o
  aparelho das 2 etapas, redefinir as 2 etapas e qualquer revogação da sessão do pedido.
"""

from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.db.models.functions import Lower
from rest_framework import status

from comum import relogio
from comum.auditoria import Categoria, TipoAtor, ator_atual, registrar_evento, usar_ator
from comum.conexao import schema_atual
from comum.erros import Conflito, ErroDeNegocio, ErroDeValidacao, MuitasTentativas

from .models import (
    VALIDADE_DO_LINK_DE_SENHA,
    MotivoRevogacao,
    Sessao,
    StatusUsuario,
    TrocaEmail,
    Usuario,
)

PEDIDOS_POR_HORA = 3
GUARDAR_POR = timedelta(days=30)  # M-6: o e-mail novo pode ser de outra pessoa, digitado errado
EMAIL_EM_USO = ("email_em_uso", "Este e-mail já é usado por outra pessoa desta empresa.")
# PLT-22: no `public`, a checagem é contra a equipe Giro inteira.
EMAIL_EM_USO_NA_EQUIPE = (
    "email_em_uso",
    "Este e-mail já é usado por outra pessoa da equipe Giro.",
)


def _na_equipe() -> bool:
    from django_tenants.utils import get_public_schema_name

    return bool(schema_atual() == get_public_schema_name())


def _email_em_uso() -> Conflito:
    return Conflito(*(EMAIL_EM_USO_NA_EQUIPE if _na_equipe() else EMAIL_EM_USO))


def _agendar(tarefa_da_empresa: Any, tarefa_da_equipe: Any, *args: Any) -> None:
    """Depois do commit, a tarefa do schema da empresa ou, no `public`, a da equipe Giro (que
    roda no `public`, com a marca Giro e o link do painel)."""
    if _na_equipe():
        transaction.on_commit(lambda: tarefa_da_equipe.delay(*args))
    else:
        schema = schema_atual()
        transaction.on_commit(lambda: tarefa_da_empresa.delay(schema, *args))


MESMO_EMAIL = "Este já é o seu e-mail de acesso."
MUITOS_PEDIDOS = (
    "muitas_requisicoes",
    "Você já pediu 3 trocas na última hora. Espere um pouco e tente de novo.",
)


class LinkDaTrocaExpirado(ErroDeNegocio):
    status_http = status.HTTP_410_GONE

    def __init__(self) -> None:
        super().__init__("link_expirado", "Este link venceu. Peça a troca de novo em Meu perfil.")


def _hash(token: str) -> str:
    from .services import hash_do_token

    return hash_do_token(token)


def _de_outra_pessoa(usuario: Usuario, email: str) -> bool:
    """Em qualquer status, inclusive desativada ou com convite pendente (USR-12, item 2)."""
    return bool(
        Usuario.objects.annotate(minusculo=Lower("email"))
        .filter(minusculo=email)
        .exclude(pk=usuario.pk)
        .exists()
    )


def mascarar(email: str) -> str:
    """`m***@g***.com`: o aviso ao e-mail antigo não leva o novo inteiro (A-2)."""
    local, _, dominio = email.partition("@")
    nome, ponto, fim = dominio.partition(".")
    return f"{local[:1]}***@{nome[:1]}***{ponto}{fim}"


def aberta(usuario: Usuario) -> TrocaEmail | None:
    """O pedido em aberto e ainda no prazo (o `troca_email_pendente` do `eu`)."""
    return (
        TrocaEmail.objects.filter(
            usuario=usuario,
            confirmada_em__isnull=True,
            cancelada_em__isnull=True,
            expira_em__gt=relogio.agora(),
        )
        .order_by("-pedido_em")
        .first()
    )


def cancelar_aberta(usuario: Usuario | int) -> bool:
    """Cancela o pedido em aberto da pessoa, na transação de quem chama. Devolve se havia."""
    usuario_id = usuario if isinstance(usuario, int) else usuario.pk
    return bool(
        TrocaEmail.objects.filter(
            usuario_id=usuario_id, confirmada_em__isnull=True, cancelada_em__isnull=True
        ).update(cancelada_em=relogio.agora())
    )


def cancelar_da_sessao(sessao: Sessao) -> None:
    """A-2: qualquer revogação da sessão que fez o pedido cancela o pedido."""
    TrocaEmail.objects.filter(
        sessao_id=sessao.pk, confirmada_em__isnull=True, cancelada_em__isnull=True
    ).update(cancelada_em=relogio.agora())


def _travar(usuario: Usuario) -> Usuario:
    travado: Usuario = Usuario.objects.select_for_update().get(pk=usuario.pk)
    return travado


def pedir(usuario: Usuario, email_novo: str, *, sessao_id: int | None) -> TrocaEmail:
    """A senha e as 2 etapas recentes já foram conferidas. Grava `usuario.pedir_troca_email`."""
    from .services import _novo_token

    email = email_novo.strip().lower()
    if email == usuario.email.lower():
        raise ErroDeValidacao({"email_novo": [MESMO_EMAIL]})
    if _de_outra_pessoa(usuario, email):
        raise _email_em_uso()
    agora = relogio.agora()
    with transaction.atomic():
        usuario = _travar(usuario)
        recentes = TrocaEmail.objects.filter(
            usuario=usuario, pedido_em__gt=agora - timedelta(hours=1)
        ).count()
        if recentes >= PEDIDOS_POR_HORA:
            raise MuitasTentativas(*MUITOS_PEDIDOS)
        cancelar_aberta(usuario)
        pedido = TrocaEmail.objects.create(
            usuario=usuario,
            email_novo=email,
            token_hash=_novo_token()[1],  # trocado pelo token do envio
            sessao_id=sessao_id,
            pedido_em=agora,
            expira_em=agora + VALIDADE_DO_LINK_DE_SENHA,
        )
        registrar_evento(
            "usuario.pedir_troca_email", Categoria.SEGURANCA, objeto=usuario, regra="USR-12"
        )
        from .tasks import contas_enviar_troca_email, contas_enviar_troca_email_da_equipe

        _agendar(contas_enviar_troca_email, contas_enviar_troca_email_da_equipe, pedido.pk)
    return pedido


def cancelar(usuario: Usuario) -> bool:
    """`DELETE eu/email/`: evento só quando havia pedido."""
    with transaction.atomic():
        usuario = _travar(usuario)
        havia = cancelar_aberta(usuario)
        if havia:
            registrar_evento(
                "usuario.cancelar_troca_email",
                Categoria.SEGURANCA,
                objeto=usuario,
                regra="USR-12",
            )
    return havia


def renovar_token(pedido: TrocaEmail) -> str:
    from .services import _novo_token

    token, token_hash = _novo_token()
    pedido.token_hash = token_hash
    pedido.save(update_fields=["token_hash", "atualizado_em"])
    return token


def _pedido_vale(pedido: TrocaEmail, agora: datetime) -> bool:
    usuario = pedido.usuario
    sessao = pedido.sessao
    return (
        pedido.confirmada_em is None
        and pedido.cancelada_em is None
        and pedido.expira_em > agora
        and usuario.status == StatusUsuario.ATIVO
        and sessao is not None
        and sessao.ativa_em(agora)
    )


def confirmar(token: str) -> Usuario:
    """O e-mail muda, as outras sessões (menos a do pedido) são encerradas e o antigo é avisado.

    Toda recusa cancela o pedido ainda aberto e só depois levanta o erro, para o cancelamento
    ficar gravado (a exceção dentro da transação desfaria o cancelamento)."""
    from . import sessoes

    erro: ErroDeNegocio | None = None
    token_hash = _hash(token)
    with transaction.atomic():
        # A pessoa é travada antes do pedido, na mesma ordem de `trocar_senha`, da desativação e
        # do `pedir` (B1 da Segurança no #871): sem isso, uma corrida dava deadlock.
        usuario_id = (
            TrocaEmail.objects.filter(token_hash=token_hash)
            .values_list("usuario_id", flat=True)
            .first()
        )
        if usuario_id is None:
            raise LinkDaTrocaExpirado
        travado = Usuario.objects.select_for_update().get(pk=usuario_id)
        pedido = (
            TrocaEmail.objects.select_for_update(of=("self",))
            .select_related("sessao")
            .filter(token_hash=token_hash, usuario_id=usuario_id)
            .first()
        )
        if pedido is None:  # o token mudou entre as duas leituras
            raise LinkDaTrocaExpirado
        pedido.usuario = travado
        agora = relogio.agora()
        if not _pedido_vale(pedido, agora):
            erro = LinkDaTrocaExpirado()
        elif _de_outra_pessoa(pedido.usuario, pedido.email_novo):
            erro = _email_em_uso()
        else:
            usuario = pedido.usuario
            antigo = usuario.email
            try:
                with transaction.atomic():
                    usuario.email = pedido.email_novo
                    usuario.save(update_fields=["email", "atualizado_em"])
            except IntegrityError:  # M-3: corrida no `Lower(email)` único
                erro = _email_em_uso()
            else:
                pedido.confirmada_em = agora
                pedido.save(update_fields=["confirmada_em", "atualizado_em"])
                sessoes.revogar_todas(
                    usuario, MotivoRevogacao.EMAIL_ALTERADO, exceto=pedido.sessao_id
                )
                # A própria pessoa é o ator, com o IP e o aparelho de quem confirmou.
                ator = replace(
                    ator_atual(), tipo=TipoAtor.USUARIO, id=usuario.pk, nome=usuario.nome
                )
                with usar_ator(ator):
                    registrar_evento(
                        "usuario.trocar_email",
                        Categoria.SEGURANCA,
                        objeto=usuario,
                        regra="USR-12",
                    )
                from .tasks import (
                    contas_avisar_email_trocado,
                    contas_avisar_email_trocado_da_equipe,
                )

                _agendar(
                    contas_avisar_email_trocado,
                    contas_avisar_email_trocado_da_equipe,
                    antigo,
                    usuario.email,
                )
                return usuario
        if pedido.confirmada_em is None and pedido.cancelada_em is None:
            pedido.cancelada_em = agora
            pedido.save(update_fields=["cancelada_em", "atualizado_em"])
    raise erro


def limpar_antigas() -> int:
    """M-6: pedidos confirmados, cancelados ou vencidos há mais de 30 dias saem. O evento de
    auditoria não guarda o endereço e fica."""
    limite = relogio.agora() - GUARDAR_POR
    encerrada = Q(confirmada_em__lt=limite) | Q(cancelada_em__lt=limite) | Q(expira_em__lt=limite)
    apagados, _ = TrocaEmail.objects.filter(encerrada).delete()
    return int(apagados)
