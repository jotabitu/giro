"""Envios de `contas`: convite por e-mail (USR-01; pelo WhatsApp só com a chave
`GIRO_WHATSAPP_CLIENTE_FINAL`, ADR 0034), link de nova senha e aviso de bloqueio (USR-06).

Recebem só ids; tokens são gerados aqui, na hora do envio, e nunca passam pela fila.
"""

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from comum import enderecos, relogio
from comum.empresa import nome_da_empresa
from comum.tarefas import tarefa_de_empresa
from integracoes.whatsapp import enviar_whatsapp, whatsapp_ao_cliente_final

from .models import Convite, RedefinicaoSenha, Usuario
from .services import host_da_empresa, link_do_convite, renovar_token, renovar_token_de_senha


def _marca_e_host(schema_name: str) -> tuple[str, str]:
    return nome_da_empresa(), host_da_empresa(schema_name)


@shared_task(name="contas_enviar_convite")
@tarefa_de_empresa
def contas_enviar_convite(schema_name: str, convite_id: int) -> None:
    convite = Convite.objects.select_related("usuario").filter(pk=convite_id).first()
    # P-06: o convite que outro (o link copiado, um reenvio) já invalidou, ou que venceu, não sai:
    # o link do e-mail estaria morto (B-01 da T-252).
    if convite is None or convite.aceito_em is not None or convite.expira_em <= relogio.agora():
        return
    marca, host = _marca_e_host(schema_name)
    token = renovar_token(convite)
    usuario = convite.usuario
    link = link_do_convite(host, token)
    send_mail(
        subject=f"{marca}: seu convite de acesso",
        message=(
            f"Olá, {usuario.nome}. A {marca} convidou você para acessar o sistema.\n"
            f"Crie sua senha em: {link}\n"
            "O link vale por 7 dias."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[usuario.email],
    )
    # USR-01: na fase 1, o convite vai só por e-mail (ADR 0034). Com `GIRO_WHATSAPP_CLIENTE_FINAL`
    # ligada e celular, o mesmo link também por WhatsApp, com a marca da locadora.
    if usuario.celular and whatsapp_ao_cliente_final():
        enviar_whatsapp(
            usuario.celular,
            f"{marca}: você foi convidado para acessar o sistema. "
            f"Crie sua senha em {link} (vale por 7 dias).",
        )
        Convite.objects.filter(pk=convite.pk).update(enviado_whatsapp=True)


@shared_task(name="contas_enviar_redefinicao_senha")
@tarefa_de_empresa
def contas_enviar_redefinicao_senha(schema_name: str, pedido_id: int) -> None:
    """Link de 1 hora. O token vai no fragmento da URL, que não chega a servidor nem proxy."""
    pedido = RedefinicaoSenha.objects.select_related("usuario").filter(pk=pedido_id).first()
    if pedido is None or pedido.usado_em is not None:
        return
    marca, host = _marca_e_host(schema_name)
    token = renovar_token_de_senha(pedido)
    send_mail(
        subject=f"{marca}: crie uma senha nova",
        message=(
            f"Olá, {pedido.usuario.nome}. Recebemos um pedido para criar uma senha nova.\n"
            f"Crie em: {enderecos.link(host, '/entrar/redefinir#' + token)}\n"
            "O link vale por 1 hora e serve uma vez só. Se não foi você, ignore este e-mail."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[pedido.usuario.email],
    )


@shared_task(name="contas_avisar_bloqueio")
@tarefa_de_empresa
def contas_avisar_bloqueio(schema_name: str, usuario_id: int) -> None:
    """USR-06: os administradores ativos sabem que um acesso foi bloqueado por 15 minutos."""
    from .selectors import administradores

    usuario = Usuario.objects.filter(pk=usuario_id).first()
    destinatarios = list(administradores().values_list("email", flat=True))
    if usuario is None or not destinatarios:
        return
    marca, _ = _marca_e_host(schema_name)
    send_mail(
        subject=f"{marca}: acesso bloqueado por tentativas erradas",
        message=(
            f"O acesso de {usuario.nome} ({usuario.email}) foi bloqueado por 15 minutos "
            "depois de 5 tentativas erradas.\n"
            "Se não foi a pessoa, confira as sessões dela em Administração, Usuários."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=destinatarios,
    )


CANAIS_DE_LOGIN = {"painel": "painel da plataforma", "admin": "Django Admin"}


@shared_task(name="contas_avisar_bloqueio_da_equipe")
def contas_avisar_bloqueio_da_equipe(usuario_id: int, canal: str, ip_mascarado: str | None) -> None:
    """M1 (ADR 0046, item 1): cada bloqueio da `PLT-08`, no painel ou no Admin, vai por e-mail a
    todos os donos ativos da plataforma, com o e-mail bloqueado, o canal, o IP mascarado (/24) e
    o fim do bloqueio. Roda no `public`."""
    from django.utils import timezone
    from django_tenants.utils import get_public_schema_name, schema_context

    from .models import FuncaoPlataforma, StatusUsuario

    with schema_context(get_public_schema_name()):
        usuario = Usuario.objects.filter(pk=usuario_id).first()
        donos = list(
            Usuario.objects.filter(
                funcao_plataforma=FuncaoPlataforma.DONO, status=StatusUsuario.ATIVO
            ).values_list("email", flat=True)
        )
        if usuario is None or not donos:
            return
        fim = (
            timezone.localtime(usuario.bloqueado_ate).strftime("%d/%m/%Y %H:%M")
            if usuario.bloqueado_ate is not None
            else "já destravado"
        )
        send_mail(
            subject="Giro: acesso da equipe bloqueado por tentativas erradas",
            message=(
                f"O acesso de {usuario.email} foi bloqueado por 15 minutos.\n"
                f"Onde: {CANAIS_DE_LOGIN.get(canal, canal or 'painel da plataforma')}\n"
                f"IP: {ip_mascarado or 'desconhecido'}\n"
                f"Bloqueado até: {fim}\n"
                "Se não foi essa pessoa tentando entrar, confira a auditoria da plataforma. "
                "Para destravar antes dos 15 minutos, rode no servidor: "
                f"python manage.py destravar_login_plataforma {usuario.email}."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=donos,
        )


# --- Troca do e-mail de acesso (USR-12) ---


def _remetente(marca: str) -> str:
    """O endereço de `DEFAULT_FROM_EMAIL` com o nome da marca (o mesmo de
    `notificacoes.remetente`, que fica acima de `contas`, ADR 0011)."""
    from email.headerregistry import Address
    from email.utils import parseaddr

    _, endereco = parseaddr(settings.DEFAULT_FROM_EMAIL)
    return str(Address(display_name=marca, addr_spec=endereco))


def _enviar_troca_email(pedido_id: int, marca: str, host: str, caminho: str, quem: str) -> None:
    """O link de 1 hora ao e-mail novo e o aviso ao atual, sem link e com o novo mascarado (A-2).
    O token é gerado aqui, na hora do envio, e nunca passa pela fila."""
    from .models import TrocaEmail
    from .troca_email import mascarar, renovar_token

    pedido = TrocaEmail.objects.select_related("usuario").filter(pk=pedido_id).first()
    agora = relogio.agora()
    if (
        pedido is None
        or pedido.confirmada_em is not None
        or pedido.cancelada_em is not None
        or pedido.expira_em <= agora
    ):
        return
    token = renovar_token(pedido)
    usuario = pedido.usuario
    de = _remetente(marca)
    send_mail(
        subject=f"{marca}: confirme seu novo e-mail de acesso",
        message=(
            f"Olá, {usuario.nome}. Para usar este e-mail no acesso {quem}, confirme em:\n"
            f"{enderecos.link(host, caminho + '#' + token)}\n"
            "O link vale por 1 hora e serve uma vez só. Se não foi você, ignore este e-mail."
        ),
        from_email=de,
        recipient_list=[pedido.email_novo],
    )
    send_mail(
        subject=f"{marca}: pedido para trocar seu e-mail de acesso",
        message=(
            f"Olá, {usuario.nome}. Pediram para trocar o seu e-mail de acesso para "
            f"{mascarar(pedido.email_novo)}.\n"
            "O e-mail só muda quando o novo endereço confirmar.\n"
            "Se não foi você, troque sua senha: isso cancela a troca."
        ),
        from_email=de,
        recipient_list=[usuario.email],
    )


def _avisar_email_trocado(marca: str, email_antigo: str, email_novo: str, falar_com: str) -> None:
    from .troca_email import mascarar

    send_mail(
        subject=f"{marca}: seu e-mail de acesso mudou",
        message=(
            f"Seu e-mail de acesso mudou. Agora você entra com {mascarar(email_novo)}.\n"
            f"Se não foi você, fale com {falar_com}."
        ),
        from_email=_remetente(marca),
        recipient_list=[email_antigo],
    )


@shared_task(name="contas_enviar_troca_email")
@tarefa_de_empresa
def contas_enviar_troca_email(schema_name: str, pedido_id: int) -> None:
    marca, host = _marca_e_host(schema_name)
    _enviar_troca_email(pedido_id, marca, host, "/entrar/confirmar-email", f"à {marca}")


@shared_task(name="contas_avisar_email_trocado")
@tarefa_de_empresa
def contas_avisar_email_trocado(schema_name: str, email_antigo: str, email_novo: str) -> None:
    """Depois da confirmação, o aviso ao e-mail antigo, com o novo mascarado."""
    marca, _ = _marca_e_host(schema_name)
    _avisar_email_trocado(marca, email_antigo, email_novo, "o administrador")


# PLT-22: a troca da equipe Giro roda no `public`, com a marca Giro e o link do painel.
MARCA_DA_EQUIPE = "Giro"
CONFIRMAR_NO_PAINEL = "/plataforma/entrar/confirmar-email"


@shared_task(name="contas_enviar_troca_email_da_equipe")
def contas_enviar_troca_email_da_equipe(pedido_id: int) -> None:
    from django_tenants.utils import get_public_schema_name, schema_context

    publico = get_public_schema_name()
    with schema_context(publico):
        host = host_da_empresa(publico)
        _enviar_troca_email(
            pedido_id, MARCA_DA_EQUIPE, host, CONFIRMAR_NO_PAINEL, "ao painel do Giro"
        )


@shared_task(name="contas_avisar_email_trocado_da_equipe")
def contas_avisar_email_trocado_da_equipe(email_antigo: str, email_novo: str) -> None:
    _avisar_email_trocado(MARCA_DA_EQUIPE, email_antigo, email_novo, "o Dono da plataforma")


@shared_task(name="contas_limpar_trocas_de_email")
@tarefa_de_empresa
def contas_limpar_trocas_de_email(schema_name: str) -> int:
    """M-6: pedidos encerrados há mais de 30 dias saem."""
    from .troca_email import limpar_antigas

    return limpar_antigas()


@shared_task(name="contas_limpar_trocas_de_email_de_todas")
def contas_limpar_trocas_de_email_de_todas(**_: object) -> int:
    """Chamada pelo Beat, uma vez por dia: uma tarefa por empresa que opera, e a equipe Giro no
    `public` (PLT-22), aqui mesmo."""
    from django_tenants.utils import get_public_schema_name, schema_context

    from comum.tarefas import para_cada_empresa

    from .troca_email import limpar_antigas

    with schema_context(get_public_schema_name()):
        limpar_antigas()
    return para_cada_empresa(contas_limpar_trocas_de_email)
