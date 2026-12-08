"""Leituras de `notificacoes`: as chaves de "Avisos para mim" que cada perfil recebe (USR-17) e
o sino da pessoa (AUT-22)."""

from typing import Any

from django.db.models import QuerySet

from .models import DESLIGADOS_POR_PADRAO, GrupoAviso, Notificacao, PreferenciaAviso

G = GrupoAviso

# USR-17, tabela "Quem recebe". `aprovacao_pedida` também para quem tem uma extra de aprovar
# (USR-03): `aprovar_desconto` (APR-01) ou `cancelar_contrato` (APR-02).
PERFIS_DO_GRUPO: dict[str, frozenset[str]] = {
    G.PARCELA_ATRASADA: frozenset({"administrador", "financeiro", "gerente"}),
    G.APROVACAO_PEDIDA: frozenset({"administrador", "gerente"}),
    G.DOCUMENTO_VENCENDO: frozenset({"administrador", "gerente"}),
    G.RESUMO_DO_DIA: frozenset({"administrador", "gerente", "financeiro"}),
}
EXTRAS_QUE_APROVAM = frozenset({"aprovar_desconto", "cancelar_contrato"})

# Manutenção chegando fica sem chave até o módulo de manutenção ter as preventivas (USR-17,
# decisão do dono de 08 dez 2026): fora da lista e 400 no PATCH.
GRUPOS_SEM_AVISO = frozenset({G.MANUTENCAO_CHEGANDO.value})


def recebe(usuario: Any, grupo: str) -> bool:
    if grupo in GRUPOS_SEM_AVISO or grupo not in PERFIS_DO_GRUPO:
        return False
    if getattr(usuario, "perfil", "") in PERFIS_DO_GRUPO[grupo]:
        return True
    extras = set(getattr(usuario, "permissoes_extras", None) or [])
    return grupo == G.APROVACAO_PEDIDA and bool(extras & EXTRAS_QUE_APROVAM)


def grupos_do_perfil(usuario: Any) -> list[str]:
    """Na ordem da tela, só os grupos que o perfil da pessoa pode receber."""
    return [grupo.value for grupo in GrupoAviso if recebe(usuario, grupo.value)]


def avisos_da_pessoa(usuario: Any) -> list[dict[str, Any]]:
    """`GET eu/avisos`: cada grupo do perfil com a escolha da pessoa ou o padrão."""
    escolhas = dict(PreferenciaAviso.objects.filter(usuario=usuario).values_list("grupo", "ligado"))
    return [
        {"grupo": grupo, "ligado": escolhas.get(grupo, grupo not in DESLIGADOS_POR_PADRAO)}
        for grupo in grupos_do_perfil(usuario)
    ]


# --- Sino (AUT-22) ---

POR_PAGINA = 20


def link_interno(link: str) -> str:
    r"""O `link` é sempre um caminho interno da locadora (começa com `/`, nunca `//` nem `/\`);
    qualquer outro vira vazio, e a tela não segue link de fora."""
    if link.startswith("/") and not link.startswith(("//", "/\\")):
        return link
    return ""


def do_sino(usuario: Any, *, nao_lidas: bool = False) -> QuerySet[Notificacao]:
    """Só os avisos da própria pessoa, mais recentes primeiro."""
    qs = Notificacao.objects.filter(destinatario=usuario).order_by("-criado_em", "-id")
    return qs.filter(lida_em__isnull=True) if nao_lidas else qs


def contar_nao_lidas(usuario: Any) -> int:
    return Notificacao.objects.filter(destinatario=usuario, lida_em__isnull=True).count()


def pagina_do_sino(usuario: Any, *, nao_lidas: bool, pagina: int) -> dict[str, Any]:
    """`GET /api/notificacoes/`: 20 por página; `proxima` é o número da próxima página ou
    `None`. O contador vem sempre, com qualquer filtro (o número do sino)."""
    inicio = (pagina - 1) * POR_PAGINA
    itens = list(do_sino(usuario, nao_lidas=nao_lidas)[inicio : inicio + POR_PAGINA + 1])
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
        "proxima": pagina + 1 if len(itens) > POR_PAGINA else None,
    }
