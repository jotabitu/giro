"""Tarefas da plataforma: aviso de 90% do plano (PLT-03), correção noturna do uso, aviso de
entrada do suporte e fim dos acessos vencidos (PLT-07, AUT-15), baixa das faturas da assinatura
pelo webhook da conta principal (PLT-14), as notas que esperavam o endereço (PLT-15), a virada
dos estados da assinatura (PLT-01, PLT-02, PLT-04, PLT-06), a geração, a emissão e a cobrança no
cartão das faturas (PLT-02, PLT-04, PLT-13), a régua da assinatura (AUT-13) e o aviso e o
apagamento da empresa cancelada (AUD-08)."""

import logging
from typing import Any
from zoneinfo import ZoneInfo

from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django_tenants.utils import get_public_schema_name, schema_context

from comum.erros import ParceiroForaDoAr
from comum.tarefas import para_cada_empresa, tarefa_de_empresa
from integracoes.pagamentos.base import ParceiroIndisponivel

from .models import Empresa, Item

logger = logging.getLogger(__name__)

FUSO = "America/Sao_Paulo"
# PLT-13, CA-ASS-63: a linha do e-mail do boleto quando o Pix automático ainda não foi autorizado.
PIX_AUTOMATICO_PENDENTE = (
    "Seu Pix automático ainda não foi autorizado. Esta fatura vai por boleto com Pix."
)


@shared_task(name="plataforma_avisar_limite_90")
@tarefa_de_empresa
def plataforma_avisar_limite_90(schema_name: str, item: str) -> int:
    """E-mail "limite do plano em 90%" aos administradores ativos, com a marca da locadora."""
    from .selectors import uso_do_plano

    with schema_context(get_public_schema_name()):
        empresa = Empresa.objects.prontas().select_related("plano").get(schema_name=schema_name)
        uso = uso_do_plano(empresa)[item]
    destinatarios = list(
        get_user_model()
        .objects.filter(perfil="administrador", status="ativo")
        .values_list("email", flat=True)
    )
    if not destinatarios:
        return 0
    nome_item = Item(item).label
    send_mail(
        subject=f"{empresa.nome_exibicao}: limite do plano em 90%",
        message=(
            f"Sua empresa usa {uso['usado']} de {uso['limite']} {nome_item} do plano. "
            f"Ao chegar a {uso['limite']}, não dá para cadastrar mais {nome_item}, e o que já "
            "está cadastrado continua funcionando. Para aumentar o limite, mude de plano em "
            "Assinatura."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=destinatarios,
    )
    return len(destinatarios)


@shared_task(name="plataforma_avisar_entrada_do_suporte")
@tarefa_de_empresa(inclui_suspensas=True)
def plataforma_avisar_entrada_do_suporte(schema_name: str, acesso_suporte_id: int) -> int:
    """PLT-07: os administradores ativos sabem na hora que o suporte entrou, por quê e até
    quando."""
    from .models import AcessoSuporte

    with schema_context(get_public_schema_name()):
        acesso = AcessoSuporte.objects.select_related("usuario", "empresa").get(
            pk=acesso_suporte_id
        )
        nome, marca = acesso.usuario.nome, acesso.empresa.nome_exibicao
    destinatarios = list(
        get_user_model()
        .objects.filter(perfil="administrador", status="ativo")
        .values_list("email", flat=True)
    )
    if not destinatarios:
        return 0
    fim = acesso.fim.astimezone(ZoneInfo(FUSO)).strftime("%H:%M")
    send_mail(
        subject=f"{marca}: o suporte entrou no sistema",
        message=(
            f"{nome}, da equipe de suporte, entrou no sistema da {marca} "
            f'com a permissão "{acesso.get_permissao_display()}" até {fim}.\n'
            f"Motivo: {acesso.motivo}\n"
            "Você pode encerrar ou bloquear o acesso do suporte em Administração."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=destinatarios,
    )
    return len(destinatarios)


@shared_task(name="aut_15_encerrar_acessos_de_suporte_vencidos")
def aut_15_encerrar_acessos_de_suporte_vencidos(**_: Any) -> int:
    """AUT-15, a cada minuto: o acesso de suporte vencido vai para `encerrado` (PLT-07)."""
    from .services import encerrar_acessos_vencidos

    return encerrar_acessos_vencidos()


@shared_task(name="plataforma_virar_estados")
def plataforma_virar_estados(**_: Any) -> dict[str, Any]:
    """Às 00:05: faturas vencidas em `atrasada` (D+1), os planos agendados que valem hoje
    (PLT-04) e os estados das empresas (PLT-01, PLT-02; tabela de transições de `assinatura.md`).
    Idempotente no mesmo dia."""
    from .services import virar_estados

    virada = virar_estados()
    return {
        "atrasadas": virada.atrasadas,
        "mudancas_de_plano": virada.mudancas_de_plano,
        "estados": virada.estados,
    }


@shared_task(name="plataforma_gerar_faturas")
def plataforma_gerar_faturas(**_: Any) -> dict[str, Any]:
    """Às 06:00 (PLT-02): faturas do período seguinte 5 dias antes do vencimento, com a
    conferência do downgrade agendado (PLT-04); a emissão no parceiro; e o cartão guardado no
    vencimento, com uma tentativa a mais. Idempotente no mesmo dia."""
    from .services import gerar_faturas

    geracao = gerar_faturas()
    return {
        "faturas": geracao.faturas,
        "emitidas": geracao.emitidas,
        "cartoes": geracao.cartoes,
    }


@shared_task(
    name="plataforma_cobrar_cartao",
    autoretry_for=(ParceiroForaDoAr,),
    retry_backoff=60,
    retry_backoff_max=60 * 60,
    max_retries=24,
)
def plataforma_cobrar_cartao(fatura_id: int) -> str:
    """PLT-04: a diferença do upgrade no cartão guardado, na hora. Parceiro fora do ar: tenta de
    novo mais tarde (a tentativa não conta)."""
    from comum import relogio

    from .services import cobrar_cartao_da_fatura

    return cobrar_cartao_da_fatura(fatura_id, relogio.hoje())


@shared_task(name="plataforma_enviar_boleto")
def plataforma_enviar_boleto(fatura_id: int, pix_pendente: bool = False) -> int:
    """PLT-02: o boleto (com Pix) vai por e-mail no dia em que é criado, 5 dias antes do
    vencimento, para o e-mail de cobrança e os administradores (PLT-15). Marca Giro. Com
    `pix_pendente`, a fatura saiu em boleto porque o Pix automático não foi autorizado (PLT-13)."""
    from comum.dinheiro import formatar_reais

    from .calendario import descricao_da_fatura, dia_e_mes
    from .models import FaturaAssinatura
    from .services import destinatarios_da_cobranca, enviar_a_cada_um

    with schema_context(get_public_schema_name()):
        fatura = FaturaAssinatura.objects.select_related("empresa", "plano").get(pk=fatura_id)
        if fatura.cobranca_tipo != "boleto" or not fatura.cobranca_boleto_url:
            return 0
        destinatarios = destinatarios_da_cobranca(fatura.empresa)
    if not destinatarios:
        return 0
    descricao = descricao_da_fatura(
        fatura.tipo, fatura.plano.nome, fatura.ciclo, fatura.periodo_inicio, fatura.periodo_fim
    )
    vence = dia_e_mes(fatura.vencimento)
    return enviar_a_cada_um(
        destinatarios,
        f"Giro: boleto da fatura {fatura.codigo}, vence em {vence}",
        (
            (f"{PIX_AUTOMATICO_PENDENTE}\n" if pix_pendente else "")
            + f"A fatura {fatura.codigo} da {fatura.empresa.nome_exibicao} ({descricao}), de "
            f"{formatar_reais(int(fatura.valor_centavos))}, vence em {vence}.\n"
            f"Boleto: {fatura.cobranca_boleto_url}\n"
            f"Linha digitável: {fatura.cobranca_linha_digitavel}\n"
            # Sem o Pix do boleto (a conta sem chave Pix), sem a linha vazia (T-305).
            + (
                f"Pix copia e cola: {fatura.cobranca_pix_copia_e_cola}\n"
                if fatura.cobranca_pix_copia_e_cola
                else ""
            )
            + "Você também paga pelo botão Pagar, em Assinatura."
        ),
    )


@shared_task(name="plataforma_avisar_downgrade_recusado")
def plataforma_avisar_downgrade_recusado(
    empresa_id: int, plano_id: int, vencimento: str, excede: dict[str, Any]
) -> int:
    """PLT-04 (CA-ASS-40): o downgrade agendado deixou de caber na geração da fatura. O
    administrador e o e-mail de cobrança recebem o motivo, como na recusa."""
    from datetime import date

    from .calendario import dia_e_mes
    from .models import Plano
    from .services import (
        destinatarios_da_cobranca,
        enviar_a_cada_um,
        motivo_do_downgrade_recusado,
    )

    with schema_context(get_public_schema_name()):
        empresa = Empresa.objects.prontas().select_related("plano").get(pk=empresa_id)
        agendado = Plano.objects.get(pk=plano_id)
        destinatarios = destinatarios_da_cobranca(empresa)
    if not destinatarios or empresa.plano is None:
        return 0
    dia = dia_e_mes(date.fromisoformat(vencimento))
    return enviar_a_cada_um(
        destinatarios,
        f"Giro: a mudança para o plano {agendado.nome} não aconteceu",
        (
            f"A empresa {empresa.nome_exibicao} ia mudar para o plano {agendado.nome} em {dia}, "
            f"{motivo_do_downgrade_recusado(excede, agendado.nome)}\n"
            f"Por isso, a fatura de {dia} saiu pelo plano {empresa.plano.nome}, e a empresa "
            "continua nele. Para mudar, resolva o que está acima e escolha o plano de novo em "
            "Assinatura."
        ),
    )


@shared_task(name="aut_13_regua_assinatura")
def aut_13_regua_assinatura(**_: Any) -> dict[str, int]:
    """AUT-13, às 09:00 (PLT-02): D-3 lembrete por e-mail; D0 e D+3 e-mail e WhatsApp; D+7 aviso
    de suspensão e a tarefa de ligação da equipe. Idempotente no mesmo dia."""
    from .services import regua_da_assinatura

    return regua_da_assinatura()


@shared_task(name="plataforma_recalcular_uso")
@tarefa_de_empresa(inclui_suspensas=True)
def plataforma_recalcular_uso(schema_name: str) -> dict[str, int]:
    from .services import recalcular_uso

    with schema_context(get_public_schema_name()):
        empresa = Empresa.objects.prontas().get(schema_name=schema_name)
    return recalcular_uso(empresa)


@shared_task(name="plataforma_recalcular_uso_de_todas")
def plataforma_recalcular_uso_de_todas(**_: Any) -> int:
    """Agendada pelo Beat de madrugada; enfileira uma correção por empresa."""
    return para_cada_empresa(plataforma_recalcular_uso, inclui_suspensas=True)


@shared_task(
    name="plataforma_processar_webhook_fatura",
    autoretry_for=(ParceiroIndisponivel,),
    retry_backoff=60,
    retry_backoff_max=60 * 60,
    max_retries=24,
)
def plataforma_processar_webhook_fatura(webhook_id: int) -> str:
    """PLT-14: baixa da fatura da assinatura pelo aviso da conta principal, depois de consultar
    a cobrança no parceiro. Parceiro fora do ar: tenta de novo mais tarde (o aviso fica sem
    `processado_em`)."""
    from .services import processar_webhook_fatura

    return processar_webhook_fatura(webhook_id)


@shared_task(name="plataforma_pedir_notas_pendentes")
def plataforma_pedir_notas_pendentes(empresa_id: int) -> int:
    """PLT-15: quando a empresa passa a ter endereço, pede as notas das faturas pagas que
    esperavam por ele. Só com `GIRO_NFSE_ASSINATURA_ATIVA`; a emissão é da T-197 (bloqueada até
    o cadastro municipal), e até lá esta tarefa só conta as que esperam."""
    from .models import FaturaAssinatura, StatusFatura
    from .services import nfse_ligada

    if not nfse_ligada():
        return 0
    with schema_context(get_public_schema_name()):
        return FaturaAssinatura.objects.filter(
            empresa_id=empresa_id, status=StatusFatura.PAGA, nota_situacao=""
        ).count()


@shared_task(
    name="plataforma_encerrar_forma_pagamento",
    autoretry_for=(ParceiroForaDoAr,),
    retry_backoff=60,
    retry_backoff_max=60 * 60,
    max_retries=24,
)
def plataforma_encerrar_forma_pagamento(empresa_id: int) -> str:
    """PLT-06, ADR 0023: a empresa virou `cancelada`; a autorização do Pix automático é cancelada
    no parceiro, o token do cartão é esquecido e a forma fica nula. Parceiro fora do ar: tenta de
    novo mais tarde."""
    from .services import encerrar_forma_pagamento

    return encerrar_forma_pagamento(empresa_id)


@shared_task(name="aud_08_avisar_apagamento")
def aud_08_avisar_apagamento(**_: Any) -> int:
    """AUD-08, às 09:00, no public: o aviso aos administradores 7 dias antes do apagamento da
    empresa `cancelada`, uma vez só."""
    from .services import avisar_apagamentos

    return avisar_apagamentos()


@shared_task(name="aud_08_apagar_empresas")
def aud_08_apagar_empresas(**_: Any) -> int:
    """AUD-08, ADR 0025, às 03:30, no public: apaga de vez a empresa `cancelada` no 90º dia
    (arquivos, schema e o que é dela no public), uma por vez. Precisa da DATABASE_URL_MIGRACAO."""
    from .services import apagar_empresas

    return apagar_empresas()


@shared_task(
    name="plataforma_atualizar_pagador",
    autoretry_for=(ParceiroForaDoAr,),
    retry_backoff=60,
    retry_backoff_max=60 * 60,
    max_retries=24,
)
def plataforma_atualizar_pagador(empresa_id: int) -> str:
    """PLT-15: os dados fiscais mudaram; o pagador da empresa na conta principal muda antes da
    próxima cobrança. Parceiro fora do ar: tenta de novo mais tarde."""
    from .services import atualizar_pagador

    with schema_context(get_public_schema_name()):
        empresa = Empresa.objects.prontas().get(pk=empresa_id)
        return atualizar_pagador(empresa)


# --- Compra pública (`compra.md`, T-435) ---


@shared_task(name="plataforma_executar_pedido_compra", acks_late=True)
def plataforma_executar_pedido_compra(pedido_id: int) -> str:
    """Cria a empresa do pedido confirmado (o schema leva segundos), na fila `banco` (ADR 0040).
    Sem nova tentativa automática: a falha vira `falhou` e avisa a equipe. Reentregue
    (`acks_late`), retoma a reserva do mesmo pedido; o pedido é a trava."""
    from .compra import executar_pedido_compra

    return executar_pedido_compra(pedido_id)


@shared_task(name="plataforma.criar_empresa", acks_late=True)
def plataforma_criar_empresa(pedido_id: int) -> str:
    """A criação pedida pelo Django Admin (ADR 0040, item 6), na fila `banco`. Só recebe o
    `pedido_id`, nunca um nome de schema; o mesmo caminho da compra pública."""
    from .compra import executar_pedido_compra

    return executar_pedido_compra(int(pedido_id))


@shared_task(name="plataforma_alarmar_reservas_presas")
def plataforma_alarmar_reservas_presas(**_: Any) -> int:
    """ADR 0040, item 3: diária, no public. Empresa reservada sem schema pronto há mais de 1 hora
    vai ao Sentry (a compensação falhou ou a tarefa caiu)."""
    from .selectors import reservas_presas

    presas = reservas_presas()
    if presas:
        logger.error("ADR 0040: empresas sem schema pronto há mais de 1 hora: %s", presas)
    return len(presas)


@shared_task(name="plataforma_expirar_pedidos_compra")
def plataforma_expirar_pedidos_compra() -> dict[str, int]:
    """Diária: pedidos vencidos e, 7 dias depois, os dados pessoais deles."""
    from .compra import expirar_pedidos_compra

    return expirar_pedidos_compra()


@shared_task(name="plataforma_fotografar_mes")
def plataforma_fotografar_mes(**_: Any) -> bool:
    """Às 00:10 (ADR 0046, item 4): a foto do mês corrente, se ainda não existe. Idempotente; a
    foto nunca é reescrita. Devolve se tirou a foto agora."""
    from .services import fotografar_mes

    return fotografar_mes()[1]


@shared_task(name="plataforma_avisar_administradores")
def plataforma_avisar_administradores(
    empresa_id: int, assunto: str, texto: str, com_cobranca: bool = False
) -> int:
    """T-525 leva 2: o e-mail das ações da equipe (estender o teste, suspender, mudar plano ou
    ciclo) aos administradores ativos da empresa e, com `com_cobranca`, ao e-mail de cobrança
    (PLT-04, PLT-15, PLT-17, PLT-18). Um e-mail por endereço; nunca leva o detalhe da equipe."""
    from .services import _administradores_ativos, destinatarios_da_cobranca, enviar_a_cada_um

    with schema_context(get_public_schema_name()):
        empresa = Empresa.objects.prontas().get(pk=empresa_id)
        if empresa.apagada_em is not None:
            return 0
        destinatarios = (
            destinatarios_da_cobranca(empresa) if com_cobranca else _administradores_ativos(empresa)
        )
    return enviar_a_cada_um(destinatarios, assunto, texto)


@shared_task(
    name="plataforma_reemitir_fatura",
    autoretry_for=(ParceiroForaDoAr,),
    retry_backoff=60,
    retry_backoff_max=60 * 60,
    max_retries=24,
)
def plataforma_reemitir_fatura(fatura_id: int) -> str:
    """PLT-18: a 1ª fatura com o vencimento novo da extensão do teste. Cancela a cobrança antiga
    no parceiro e emite a nova se a data de emissão já chegou. Parceiro fora do ar: tenta de
    novo mais tarde."""
    from .services import reemitir_fatura

    return reemitir_fatura(fatura_id)


@shared_task(name="plataforma_enviar_cobranca")
def plataforma_enviar_cobranca(evento_id: int) -> int:
    """PLT-19: o e-mail e o WhatsApp de uma cobrança à mão, depois do commit do evento
    `fatura_assinatura.cobrar`. Não leva dado pessoal na fila: só o id do evento."""
    from .cobranca import enviar_cobranca

    return enviar_cobranca(evento_id)


@shared_task(
    name="plataforma_cobrar_fatura",
    autoretry_for=(ParceiroForaDoAr,),
    retry_backoff=60,
    max_retries=5,
)
def plataforma_cobrar_fatura(fatura_id: int, ator: dict[str, Any]) -> str:
    """PLT-19, "Cobrar todas atrasadas": a cobrança de uma fatura, com o seu evento, em nome de
    quem pediu. A que deixou de estar `atrasada` (paga entre a tela e a tarefa) fica de fora."""
    from comum.auditoria import Ator, usar_ator
    from comum.erros import Conflito

    from .cobranca import cobrar_fatura

    with usar_ator(Ator(**ator)):
        try:
            cobranca = cobrar_fatura(fatura_id, so_atrasada=True)
        except Conflito:
            return "ignorada"
    return "repetida" if cobranca.repetida else "enviada"


@shared_task(name="plataforma_avisar_teste_acabando")
def plataforma_avisar_teste_acabando(**_: Any) -> int:
    """PLT-23 (ponto T-539 · 2, A): "Teste acabando sem forma de pagamento", 3 dias antes do fim
    do teste, uma vez por empresa, no sino do Sucesso do cliente e do Dono. Idempotente."""
    from .avisos import avisar_testes_acabando

    return avisar_testes_acabando()


@shared_task(name="plataforma_sincronizar_demandas_git")
def plataforma_sincronizar_demandas_git(**_: Any) -> dict[str, int]:
    """PLT-28: liga as demandas às branches, PRs e commits do GitHub e move para a frente."""
    from .demandas_git import sincronizar

    resultado = sincronizar()
    return {"movidas": resultado["movidas"], "commits": resultado["commits"]}
