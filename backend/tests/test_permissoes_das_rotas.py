"""Toda view da empresa mantém as permissões padrão (F-01 da T-064).

Declarar `permission_classes` à mão derruba `EmpresaOperando` (empresa sem operação só lê) e
`EscopoDeFilial` (USR-07). Use `comum.permissoes.com_padrao(...)`. Exceção só com motivo.
"""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

from django.urls import URLPattern, URLResolver
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.views import APIView

from apps.contas.api.acesso import VIEWS_DE_ACESSO
from apps.contas.api.usuarios import VIEWS_DE_CONVITE
from apps.contratos.api.views import VIEWS_DE_ASSINATURA
from apps.vendas.api.fase_1c import VIEWS_DA_PROPOSTA_PUBLICA
from apps.vendas.api.vitrine_publica import VIEWS_DA_VITRINE_PUBLICA
from apps.vistorias.api.views import VIEWS_DO_RECIBO_PUBLICO
from comum.permissoes import EmpresaOperando, EscopoDeFilial
from config import urls

# Documentação da API: aberta por EXPOR_DOCUMENTACAO_DA_API e fechada em produção (S-17).
# Acesso à conta (entrar, 2 etapas, renovar, sair, eu, sessões e senha, T-011): com a empresa
# suspensa as pessoas entram para ler e exportar, e cuidar da própria conta não é operação. O
# convite (consultar e aceitar, T-069) também: é criar o próprio acesso. O link de assinatura
# de contrato (S-15, T-090) é do cliente final, sem login nem filial; mantém `EmpresaOperando`.
# A página pública do recibo (T-411) também é do cliente final e só lê: vale com a empresa
# suspensa. A página pública da proposta (T-502, fase 1c, VEN-15) é igual: o cliente lê o PDF
# pelo token, sem login nem filial. O site público da vitrine (T-483, ADR 0045) é do visitante,
# sem login nem filial; a empresa suspensa já cai na "não encontrada" pelo resolvedor.
EXCECOES: set[type[APIView]] = {
    SpectacularAPIView,
    SpectacularSwaggerView,
    *VIEWS_DE_ACESSO,
    *VIEWS_DE_CONVITE,
    *VIEWS_DE_ASSINATURA,
    *VIEWS_DO_RECIBO_PUBLICO,
    *VIEWS_DA_PROPOSTA_PUBLICA,
    *VIEWS_DA_VITRINE_PUBLICA,
}
METODOS = ("get", "post", "put", "patch", "delete")


def _views(padroes: list[Any], prefixo: str = "") -> list[tuple[str, type[APIView]]]:
    achadas: list[tuple[str, type[APIView]]] = []
    for padrao in padroes:
        if isinstance(padrao, URLResolver):
            achadas += _views(padrao.url_patterns, prefixo + str(padrao.pattern))
        elif isinstance(padrao, URLPattern):
            classe = getattr(padrao.callback, "view_class", None) or getattr(
                padrao.callback, "cls", None
            )
            if classe is not None and issubclass(classe, APIView):
                achadas.append((prefixo + str(padrao.pattern), classe))
    return achadas


def test_toda_view_da_empresa_tem_as_permissoes_padrao():
    views = _views(urls.urlpatterns)
    assert len(views) > 10  # o urlconf foi mesmo percorrido
    faltando = []
    for rota, classe in views:
        if classe in EXCECOES:
            continue
        for metodo in METODOS:
            if not hasattr(classe, metodo):
                continue
            view = classe()
            view.request = SimpleNamespace(method=metodo.upper())  # type: ignore[assignment]
            tipos = {type(permissao) for permissao in view.get_permissions()}
            for exigida in (EmpresaOperando, EscopoDeFilial):
                if exigida not in tipos:
                    faltando.append(f"{metodo.upper()} {rota}: sem {exigida.__name__}")
    assert faltando == []


def test_outros_apps_filtram_filial_so_por_filtrar_por_filial():
    """Ninguém lê `filial_da_requisicao` e filtra por conta própria (F-02 da T-064)."""
    raiz = Path(__file__).resolve().parent.parent / "apps"
    usam = [
        str(arquivo.relative_to(raiz))
        for arquivo in raiz.rglob("*.py")
        if arquivo.parts[len(raiz.parts)] != "filiais"
        and "filial_da_requisicao" in arquivo.read_text(encoding="utf-8")
    ]
    assert usam == []


# PLT-12, ADR 0024, item 4: as rotas por recurso de `docs/api/plataforma.md`.
RECURSO_DAS_ROTAS = {
    "api/locacoes/": "locacoes_vistoria",
    "api/vistorias/": "locacoes_vistoria",
    "api/devolucoes/": "locacoes_vistoria",
    "api/publico/recibos/": "locacoes_vistoria",  # T-411: a página pública do recibo
    "api/publico/propostas/": "vendas_comissoes",  # T-502 1c: a página pública da proposta
    "api/publico/vitrine/": "vitrine",  # T-483: o site público, plano conferido no resolvedor
    "api/financeiro/despesas/": "manutencao_despesas",
    "api/financeiro/conciliacao/": "conciliacao",
    "api/relatorios/": "relatorios",
    # T-418 (VEN-21, VEN-22): o link de vários e os controles da vitrine são do recurso vitrine;
    # o mostruário e o PDF ficam no de vendas. A primeira chave que casa vale.
    "api/vendas/mostruario/selecao/": "vitrine",
    "api/vendas/vitrine/": "vitrine",
    "api/vendas/": "vendas_comissoes",
    "api/financeiro/comissoes/": "vendas_comissoes",
    "api/manutencao/": "manutencao_despesas",
    "api/recebimentos/": "recebimento_parceiro",
    "api/financeiro/pendencias-pagamento/": "recebimento_parceiro",
}
APPS_DE_MODULO = ("apps.locacoes.", "apps.vistorias.", "apps.vendas.", "apps.manutencao.")


def test_plt_12_rotas_por_recurso():
    erradas = []
    for rota, classe in _views(urls.urlpatterns):
        esperado = next((r for p, r in RECURSO_DAS_ROTAS.items() if rota.startswith(p)), None)
        if rota.endswith("/cobranca/") and rota.startswith("api/financeiro/contas-receber/"):
            esperado = "recebimento_parceiro"
        declarado = getattr(classe, "recurso_do_plano", None)
        if classe.__module__.startswith(APPS_DE_MODULO) and declarado is None:
            erradas.append(f"{rota}: view de módulo sem recurso")
        elif esperado is not None and declarado != esperado:
            erradas.append(f"{rota}: {declarado} em vez de {esperado}")
        elif esperado is None and declarado is not None:
            erradas.append(f"{rota}: {declarado} fora da tabela")
    assert erradas == []
    assert "comum.permissoes.ModuloDoPlano" in str(_padrao())


def _padrao() -> list[Any]:
    from rest_framework.settings import api_settings

    return list(api_settings.DEFAULT_PERMISSION_CLASSES)
