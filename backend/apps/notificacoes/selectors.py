"""Leituras de `notificacoes`: as chaves de "Avisos para mim" que cada perfil recebe (USR-17)."""

from typing import Any

from .models import DESLIGADOS_POR_PADRAO, GrupoAviso, PreferenciaAviso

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
