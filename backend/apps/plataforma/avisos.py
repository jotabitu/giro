"""Sino e avisos do painel da plataforma (PLT-23) e "Avisos para mim" da equipe (PLT-22).

Tudo no `public`: os avisos da equipe nunca entram no schema de uma locadora, e os da locadora
(`notificacoes`, no schema dela) nunca entram aqui. A forma da API é a do sino da locadora
(AUT-22), mas os dados são outros (ADR 0011: `notificacoes` fica abaixo da `plataforma`).

Regras de quem recebe: só a equipe `ativo` da função da tabela; quem fez a ação no painel não
recebe o aviso dela; os três urgentes ignoram a chave. Nenhum aviso manda e-mail (ponto T-539 · 3,
A): os e-mails de hoje continuam como estão.
"""

from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any

from django.contrib.auth import get_user_model
from django.db import transaction
from django_tenants.utils import get_public_schema_name, schema_context

from comum import relogio
from comum.auditoria import TipoAtor, ator_atual
from comum.erros import NaoEncontrado
from comum.links import link_interno

from .calendario import dia_e_mes
from .models import AvisoEquipe, GrupoAvisoEquipe, PreferenciaAvisoEquipe

G = GrupoAvisoEquipe

DONO, SUPORTE, FINANCEIRO, SUCESSO = "dono", "suporte", "financeiro", "sucesso"

# PLT-23, coluna "Quem recebe".
QUEM_RECEBE: dict[str, frozenset[str]] = {
    G.EMPRESA_NOVA: frozenset({DONO, SUCESSO}),
    G.COMPRA_ESPERA: frozenset({DONO}),
    G.TESTE_ACABANDO: frozenset({SUCESSO, DONO}),
    G.FATURA_ATRASADA: frozenset({FINANCEIRO, DONO}),
    G.CARTAO_RECUSADO: frozenset({FINANCEIRO, DONO}),
    G.LIGAR_PARA_EMPRESA: frozenset({FINANCEIRO, DONO}),
    G.EMPRESA_SUSPENSA: frozenset({DONO, FINANCEIRO, SUCESSO, SUPORTE}),
    G.CANCELAMENTO_MARCADO: frozenset({DONO, SUCESSO}),
    G.ACESSO_BLOQUEADO: frozenset({DONO}),
    G.SUPORTE_BLOQUEADO: frozenset({SUPORTE, SUCESSO, DONO}),
}
# PLT-23, coluna "Chave": "não: urgente, chega sempre".
URGENTES = frozenset({G.COMPRA_ESPERA.value, G.LIGAR_PARA_EMPRESA.value, G.ACESSO_BLOQUEADO.value})

POR_PAGINA = 20
PAGINA_MAXIMA = 1000  # o mesmo teto do sino da locadora (B1 da Segurança no #868)

FORA_DA_FUNCAO = "Este aviso não está disponível para a sua função."

# Os caminhos do painel no frontend (`app/(plataforma)/plataforma`).
LINK_EMPRESAS = "/plataforma/empresas"
LINK_AUDITORIA = "/plataforma/auditoria"


def link_da_empresa(empresa_id: int) -> str:
    return f"{LINK_EMPRESAS}/{empresa_id}"


def link_da_fatura(fatura_id: int) -> str:
    return f"/plataforma/cobranca/{fatura_id}"


# --- Quem recebe ---


def recebe(funcao: str, grupo: str) -> bool:
    return funcao in QUEM_RECEBE.get(grupo, frozenset())


def grupos_com_chave(funcao: str) -> list[str]:
    """Na ordem da tabela, só os avisos com chave que a função recebe (PLT-22)."""
    return [g.value for g in GrupoAvisoEquipe if g.value not in URGENTES and recebe(funcao, g)]


def quem_fez_no_painel() -> int | None:
    """A pessoa da equipe que está agindo agora no painel (ou no Django Admin), para não receber
    o aviso do que ela mesma fez. Na empresa (o administrador da locadora) e nas tarefas, `None`:
    o `id` do ator de lá é de outra tabela de usuários, mesmo quando o serviço roda no `public`."""
    ator = ator_atual()
    if ator.tipo != TipoAtor.USUARIO or ator.id is None or not ator.equipe:
        return None
    return int(ator.id)


def avisar_equipe(
    grupo: str,
    titulo: str,
    *,
    link: str = "",
    chave: str = "",
    exceto: Iterable[int | None] = (),
) -> int:
    """Um aviso no sino de cada pessoa `ativo` da equipe que a tabela manda avisar, menos
    `exceto` e, fora dos urgentes, quem desligou a chave. Com `chave`, quem já recebeu não
    recebe de novo. Na transação de quem chama. Devolve quantos foram criados."""
    urgente = grupo in URGENTES
    fora = {pk for pk in exceto if pk is not None}
    link = link_interno(link)
    with schema_context(get_public_schema_name()), transaction.atomic():
        alvo = set(
            get_user_model()
            .objects.filter(funcao_plataforma__in=QUEM_RECEBE[grupo], status="ativo")
            .exclude(pk__in=fora)
            .values_list("pk", flat=True)
        )
        if not urgente and alvo:
            desligados = PreferenciaAvisoEquipe.objects.filter(
                usuario_id__in=alvo, grupo=grupo, ligado=False
            ).values_list("usuario_id", flat=True)
            alvo -= set(desligados)
        gravados: list[int] = []
        for destinatario_id in sorted(alvo):
            dados = {"tipo": grupo, "titulo": titulo[:200], "link": link, "urgente": urgente}
            if chave:
                aviso, novo = AvisoEquipe.objects.get_or_create(
                    destinatario_id=destinatario_id, chave=chave, defaults=dados
                )
            else:
                aviso = AvisoEquipe.objects.create(destinatario_id=destinatario_id, **dados)
                novo = True
            if novo:
                gravados.append(aviso.pk)
        if gravados:
            # A hora do relógio do Giro (a data simulada), não a da gravação (`auto_now_add`).
            AvisoEquipe.objects.filter(pk__in=gravados).update(criado_em=relogio.agora())
    return len(gravados)


# --- Os avisos da PLT-23 ---


def empresa_nova(empresa: Any, *, exceto: int | None) -> int:
    return avisar_equipe(
        G.EMPRESA_NOVA,
        f"{empresa.nome_exibicao} criou a conta",
        link=link_da_empresa(empresa.pk),
        chave=f"empresa_nova:{empresa.pk}",
        exceto=[exceto],
    )


def compra_espera(pedido: Any, *, falhou: bool) -> int:
    nome = pedido.nome_exibicao or "Uma compra"
    if falhou:
        titulo, motivo = f"{nome}: a compra falhou ao criar a empresa", "falha"
    else:
        titulo, motivo = f"{nome} passou do teto do dia", "teto"
    return avisar_equipe(
        G.COMPRA_ESPERA, titulo, link=LINK_EMPRESAS, chave=f"compra_espera:{pedido.pk}:{motivo}"
    )


def teste_acabando(empresa: Any, hoje: date) -> int:
    dias = (empresa.teste_fim - hoje).days
    quando = "amanhã" if dias == 1 else f"em {dias} dias"
    return avisar_equipe(
        G.TESTE_ACABANDO,
        f"{empresa.nome_exibicao}, {quando}",
        link=link_da_empresa(empresa.pk),
        chave=f"teste_acabando:{empresa.pk}",  # uma vez por empresa (PLT-23)
    )


def fatura_atrasada(fatura: Any) -> int:
    return avisar_equipe(
        G.FATURA_ATRASADA,
        f"{fatura.codigo} de {fatura.empresa.nome_exibicao} venceu em "
        f"{dia_e_mes(fatura.vencimento)}",
        link=link_da_fatura(fatura.pk),
        chave=f"fatura_atrasada:{fatura.pk}",  # uma vez por fatura (PLT-23)
    )


def cartao_recusado(fatura: Any) -> int:
    return avisar_equipe(
        G.CARTAO_RECUSADO,
        f"{fatura.empresa.nome_exibicao}, pela 2ª vez",
        link=link_da_fatura(fatura.pk),
        chave=f"cartao_recusado:{fatura.pk}",
    )


def ligar_para_empresa(fatura: Any) -> int:
    return avisar_equipe(
        G.LIGAR_PARA_EMPRESA,
        f"{fatura.empresa.nome_exibicao} · {fatura.codigo} atrasada há 7 dias",
        link=link_da_fatura(fatura.pk),
        chave=f"ligar_para_empresa:{fatura.pk}",
    )


MOTIVO_DA_SUSPENSAO = {
    "atraso": "por falta de pagamento",
    "teste_vencido": "pelo fim do teste",
}


def empresa_suspensa(empresa: Any, *, exceto: int | None) -> int:
    motivo = MOTIVO_DA_SUSPENSAO.get(str(empresa.suspensao_motivo), "pela equipe")
    return avisar_equipe(
        G.EMPRESA_SUSPENSA,
        f"{empresa.nome_exibicao}, {motivo}",
        link=link_da_empresa(empresa.pk),
        exceto=[exceto],
    )


def cancelamento_marcado(empresa: Any, *, desfeito: bool, exceto: int | None) -> int:
    if desfeito:
        titulo = f"{empresa.nome_exibicao} desfez o cancelamento"
    elif empresa.acesso_ate is not None:
        titulo = f"{empresa.nome_exibicao}, para {dia_e_mes(empresa.acesso_ate)}"
    else:
        titulo = f"{empresa.nome_exibicao}, na hora"
    return avisar_equipe(
        G.CANCELAMENTO_MARCADO, titulo, link=link_da_empresa(empresa.pk), exceto=[exceto]
    )


def acesso_bloqueado(usuario_id: int) -> int:
    with schema_context(get_public_schema_name()):
        nome = get_user_model().objects.filter(pk=usuario_id).values_list("nome", flat=True).first()
    return avisar_equipe(
        G.ACESSO_BLOQUEADO,
        f"{nome or 'Uma pessoa da equipe'}, por tentativas erradas",
        link=LINK_AUDITORIA,
    )


def suporte_bloqueado(empresa: Any) -> int:
    return avisar_equipe(
        G.SUPORTE_BLOQUEADO,
        f"{empresa.nome_exibicao} bloqueou o acesso do suporte",
        link=link_da_empresa(empresa.pk),
    )


def avisar_testes_acabando(hoje: date | None = None) -> int:
    """Tarefa diária (PLT-23, ponto T-539 · 2, A): a empresa `em_teste` sem forma de pagamento
    cujo teste acaba nos próximos 3 dias avisa uma vez (a `chave` é da empresa); a rodada perdida
    avisa na seguinte, ainda dentro dos 3 dias."""
    from .models import Empresa, FormaPagamentoAssinatura

    hoje = hoje or relogio.hoje()
    criados = 0
    with schema_context(get_public_schema_name()):
        com_forma = FormaPagamentoAssinatura.objects.exclude(forma="").values("empresa_id")
        empresas = (
            Empresa.objects.prontas()
            .exclude(schema_name=get_public_schema_name())
            .filter(
                status=Empresa.Status.EM_TESTE,
                cancelamento_pedido_em__isnull=True,
                teste_fim__gt=hoje,
                teste_fim__lte=hoje + timedelta(days=3),
            )
            .exclude(pk__in=com_forma)
            .order_by("teste_fim", "pk")
        )
        for empresa in empresas:
            criados += teste_acabando(empresa, hoje)
    return criados


# --- Avisos para mim (PLT-22) ---


def avisos_da_pessoa(usuario: Any) -> list[dict[str, Any]]:
    with schema_context(get_public_schema_name()):
        escolhas = dict(
            PreferenciaAvisoEquipe.objects.filter(usuario_id=usuario.pk).values_list(
                "grupo", "ligado"
            )
        )
    return [
        {"grupo": grupo, "ligado": escolhas.get(grupo, True)}
        for grupo in grupos_com_chave(usuario.funcao_plataforma)
    ]


def ligar_aviso(usuario: Any, grupo: str, ligado: bool) -> None:
    """Uma chave por clique, sem auditoria (preferência pessoal). Quem chama já conferiu que a
    função recebe o grupo."""
    with schema_context(get_public_schema_name()):
        PreferenciaAvisoEquipe.objects.update_or_create(
            usuario_id=usuario.pk, grupo=grupo, defaults={"ligado": ligado}
        )


# --- Sino (PLT-23, a forma da AUT-22) ---


def contar_nao_lidas(usuario: Any) -> int:
    return AvisoEquipe.objects.filter(destinatario_id=usuario.pk, lida_em__isnull=True).count()


def pagina_do_sino(usuario: Any, *, nao_lidas: bool, pagina: int) -> dict[str, Any]:
    """Só os avisos da própria pessoa, mais recentes primeiro, 20 por página."""
    pagina = min(max(pagina, 1), PAGINA_MAXIMA)
    inicio = (pagina - 1) * POR_PAGINA
    qs = AvisoEquipe.objects.filter(destinatario_id=usuario.pk).order_by("-criado_em", "-id")
    if nao_lidas:
        qs = qs.filter(lida_em__isnull=True)
    itens = list(qs[inicio : inicio + POR_PAGINA + 1])
    return {
        "resultados": [
            {
                "id": aviso.pk,
                "tipo": aviso.tipo,
                "titulo": aviso.titulo,
                "link": link_interno(aviso.link),
                "urgente": aviso.urgente,
                "criado_em": aviso.criado_em,
                "lida_em": aviso.lida_em,
            }
            for aviso in itens[:POR_PAGINA]
        ],
        "nao_lidas": contar_nao_lidas(usuario),
        "proxima": pagina + 1 if len(itens) > POR_PAGINA and pagina < PAGINA_MAXIMA else None,
    }


def ler(usuario: Any, aviso_id: int) -> None:
    """De outra pessoa ou inexistente, 404. Ler de novo não muda a hora da primeira leitura."""
    if not AvisoEquipe.objects.filter(pk=aviso_id, destinatario_id=usuario.pk).exists():
        raise NaoEncontrado("aviso", "Aviso não encontrado")
    AvisoEquipe.objects.filter(
        pk=aviso_id, destinatario_id=usuario.pk, lida_em__isnull=True
    ).update(lida_em=relogio.agora())


def ler_todas(usuario: Any) -> int:
    return AvisoEquipe.objects.filter(destinatario_id=usuario.pk, lida_em__isnull=True).update(
        lida_em=relogio.agora()
    )
