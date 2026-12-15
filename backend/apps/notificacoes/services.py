"""Envio de avisos: o sino e, quando pedido, o e-mail (AUT-17, ADR 0035, item 6). Push e
WhatsApp entram com o contrato de notificações."""

import logging
from collections.abc import Iterable
from datetime import date
from email.headerregistry import Address
from email.utils import parseaddr
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django_tenants.utils import tenant_context

from comum import relogio, resumo_do_dia
from comum.conexao import conexao
from comum.empresa import nome_da_empresa
from comum.erros import NaoEncontrado
from comum.links import link_interno

from .models import DESLIGADOS_POR_PADRAO, GrupoAviso, Notificacao, PreferenciaAviso

logger = logging.getLogger(__name__)


def remetente() -> str:
    """O endereço de `DEFAULT_FROM_EMAIL` com o nome da locadora, como na régua (AUT-03)."""
    _, endereco = parseaddr(settings.DEFAULT_FROM_EMAIL)
    return str(Address(display_name=nome_da_empresa(), addr_spec=endereco))


def _mandar_emails(destinatarios: list[int], titulo: str) -> None:
    enderecos = (
        get_user_model()
        .objects.filter(pk__in=destinatarios)
        .exclude(email="")
        .values_list("email", flat=True)
    )
    de = remetente()
    for endereco in enderecos:
        send_mail(subject=titulo, message=titulo, from_email=de, recipient_list=[endereco])


def avisar(
    destinatarios: Iterable[int],
    *,
    tipo: str,
    titulo: str,
    link: str = "",
    urgente: bool = False,
    chave: str = "",
    por_email: bool = False,
    grupo: str = "",
    cobre: Iterable[str] = (),
) -> int:
    """Um aviso no sino de cada destinatário. Com `chave`, quem já recebeu não recebe de novo
    (tarefas automáticas que rodam mais de uma vez no dia), nem num aviso próprio nem dentro de
    um agrupado. Com `cobre`, o aviso agrupado vale também pelas chaves listadas (AUT-21): quem
    o recebe não recebe depois o aviso de nenhuma delas. Com `por_email`, depois do commit,
    o mesmo título por e-mail só para quem recebeu o aviso agora, com o remetente da locadora.
    Com `grupo` (USR-17), quem desligou o grupo fica de fora, no sino e no e-mail; o aviso
    urgente (tarefa urgente da AUT-06) chega sempre. Devolve quantos foram criados."""
    criados = 0
    novos: list[int] = []
    gravados: list[int] = []
    alvo = set(destinatarios)
    link = link_interno(link)  # AUT-22: só caminho interno da locadora
    cobertas = sorted(set(cobre))
    if grupo and not urgente:
        alvo = quem_recebe(alvo, grupo)
    if chave and alvo:
        alvo -= set(
            Notificacao.objects.filter(
                destinatario_id__in=alvo, chaves_cobertas__contains=[chave]
            ).values_list("destinatario_id", flat=True)
        )
    with transaction.atomic():
        for destinatario_id in alvo:
            if chave:
                aviso, novo = Notificacao.objects.get_or_create(
                    destinatario_id=destinatario_id,
                    chave=chave,
                    defaults={
                        "tipo": tipo,
                        "titulo": titulo,
                        "link": link,
                        "urgente": urgente,
                        "chaves_cobertas": cobertas,
                    },
                )
            else:
                aviso = Notificacao.objects.create(
                    destinatario_id=destinatario_id,
                    tipo=tipo,
                    titulo=titulo,
                    link=link,
                    urgente=urgente,
                    chaves_cobertas=cobertas,
                )
                novo = True
            criados += int(novo)
            if novo:
                novos.append(destinatario_id)
                gravados.append(aviso.pk)
        if gravados:
            # A hora do aviso é a do relógio do Giro (a data simulada no desenvolvimento), não a
            # da gravação: `criado_em` é `auto_now_add` (achado 2 da conferência da T-538).
            Notificacao.objects.filter(pk__in=gravados).update(criado_em=relogio.agora())
        if por_email and novos:
            # A empresa de agora: o commit pode chegar com a conexão já em outro schema (T-420).
            empresa = conexao().tenant

            def _depois() -> None:
                with tenant_context(empresa):
                    _mandar_emails(novos, titulo)

            transaction.on_commit(_depois)
    return criados


def ja_avisados(destinatarios: Iterable[int], chaves: Iterable[str]) -> dict[int, set[str]]:
    """Para cada pessoa, quais das `chaves` ela já recebeu, num aviso próprio (a `chave`) ou
    dentro de um agrupado (`chaves_cobertas`). Uma consulta só."""
    pedidas = set(chaves)
    pessoas = set(destinatarios)
    recebidas: dict[int, set[str]] = {pk: set() for pk in pessoas}
    if not pedidas or not pessoas:
        return recebidas
    linhas = Notificacao.objects.filter(destinatario_id__in=pessoas).filter(
        Q(chave__in=pedidas) | Q(chaves_cobertas__overlap=list(pedidas))
    )
    for destinatario_id, chave, cobertas in linhas.values_list(
        "destinatario_id", "chave", "chaves_cobertas"
    ):
        recebidas[destinatario_id] |= ({chave} | set(cobertas)) & pedidas
    return recebidas


# --- Sino (AUT-22) ---


def ler(usuario: Any, notificacao_id: int) -> None:
    """Marca um aviso da própria pessoa como lido; de outra pessoa ou inexistente, 404. Ler de
    novo não muda a hora da primeira leitura."""
    if not Notificacao.objects.filter(pk=notificacao_id, destinatario=usuario).exists():
        raise NaoEncontrado("notificacao", "Aviso não encontrado")
    Notificacao.objects.filter(
        pk=notificacao_id, destinatario=usuario, lida_em__isnull=True
    ).update(lida_em=relogio.agora())


def ler_todas(usuario: Any) -> int:
    return Notificacao.objects.filter(destinatario=usuario, lida_em__isnull=True).update(
        lida_em=relogio.agora()
    )


# --- Avisos para mim (USR-17) ---


def quem_recebe(destinatarios: Iterable[int], grupo: str) -> set[int]:
    """Os destinatários com o grupo ligado (sem linha, o padrão do grupo). Uma consulta só."""
    alvo = set(destinatarios)
    if not alvo:
        return alvo
    GrupoAviso(grupo)  # grupo fora do enum é erro de programação
    escolhas = dict(
        PreferenciaAviso.objects.filter(usuario_id__in=alvo, grupo=grupo).values_list(
            "usuario_id", "ligado"
        )
    )
    padrao = grupo not in DESLIGADOS_POR_PADRAO
    return {pk for pk in alvo if escolhas.get(pk, padrao)}


def ligar_aviso(usuario: object, grupo: str, ligado: bool) -> None:
    """A chave de um grupo (USR-17). Quem chama já conferiu que o perfil recebe o grupo."""
    PreferenciaAviso.objects.update_or_create(
        usuario=usuario, grupo=grupo, defaults={"ligado": ligado}
    )


# --- Resumo do dia (AUT-20) ---

PERFIS_DO_RESUMO = ("administrador", "gerente", "financeiro")
DIAS_DA_MARCA_DO_RESUMO = 3  # a marca "já mandei hoje" só precisa durar o dia


def mandar_resumo_do_dia(dia: date) -> int:
    """AUT-20, às 19:00: o e-mail do resumo a quem está ativo, tem perfil que recebe e ligou a
    chave (USR-17, desligada por padrão). Uma vez por pessoa por dia (a marca
    `resumo:<aaaa-mm-dd>` no cache da empresa); dia sem movimento não sai. Sem auditoria por
    envio. Devolve quantos e-mails saíram."""
    pessoas = list(
        get_user_model()
        .objects.filter(perfil__in=PERFIS_DO_RESUMO, status="ativo")
        .exclude(email="")
        .order_by("pk")
    )
    ligados = quem_recebe([p.pk for p in pessoas], GrupoAviso.RESUMO_DO_DIA)
    de = remetente()
    enviados = 0
    for pessoa in pessoas:
        if pessoa.pk not in ligados:
            continue
        resumo = resumo_do_dia.montar(pessoa, dia)
        if resumo is None or not resumo.tem_movimento:
            continue
        marca = f"resumo:{dia.isoformat()}:{pessoa.pk}"
        if not cache.add(marca, 1, timeout=DIAS_DA_MARCA_DO_RESUMO * 24 * 60 * 60):
            continue
        try:
            send_mail(
                subject=resumo.assunto,
                message="\n".join(resumo.linhas),
                from_email=de,
                recipient_list=[pessoa.email],
            )
        except Exception as erro:  # B2 da Segurança no #865: uma falha não para as outras
            # Sem dado pessoal no registro: nem o endereço nem a mensagem do servidor de e-mail,
            # que pode repeti-lo; só o id da pessoa e o tipo do erro. A marca sai, para uma
            # nova execução do mesmo dia poder tentar de novo.
            cache.delete(marca)
            logger.warning(
                "Resumo do dia não enviado",
                extra={"usuario_id": pessoa.pk, "erro": type(erro).__name__},
            )
            continue
        enviados += 1
    return enviados
