"""T-522 B2 · O passo Preços sai do assistente, do funil e de Configurações (ADR 0043).

Regras: IMP-05, IMP-07, LOC-02 (cartão "Extras", T-522 · 2), PLT-12. A migração `plataforma 0017`
tira da etapa Preços a empresa que estava parada nela, com `etapa_implantacao_desde` novo, e o
`"precos"` guardado nos passos feitos não conta mais. A importação com o Veículo de cada modelo
está em `test_t440_importacao_sem_filial.py` e `test_t027_importacao.py`.
"""

import importlib
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

from django.apps import apps as django_apps
from django.db import connection
from django.urls import Resolver404, resolve

from apps.plataforma import selectors, services
from apps.plataforma.models import Empresa, UsoEmpresa


def _migracao() -> Any:
    return importlib.import_module("apps.plataforma.migrations.0017_funil_sem_precos")


def _parada(empresa: Empresa, etapa: str, passos: dict[str, str], desde: Any) -> None:
    UsoEmpresa.objects.update_or_create(empresa=empresa, defaults={"passos_implantacao": passos})
    Empresa._base_manager.filter(pk=empresa.pk).update(
        etapa_implantacao=etapa, etapa_implantacao_desde=desde
    )


def test_imp_05_funil_sem_precos() -> None:
    """O funil é Conta → Marca → Filial → Dados → 1ª locação; o passo Preços não existe."""
    assert [etapa for etapa, _ in services.FUNIL] == [
        "conta",
        "marca",
        "filial",
        "dados",
        "primeira_locacao",
    ]
    assert "precos" not in Empresa.EtapaImplantacao.values
    assert "precos" not in dict(services.PASSOS_IMPLANTACAO)
    assert "precos" not in dict(selectors.PASSOS_DO_ASSISTENTE)
    feitos = {"conta": "2026-10-01", "marca": "2026-10-01", "filial": "2026-10-01"}
    assert services.etapa_do_funil(feitos) == "dados"
    # O "precos" guardado de antes não muda a conta.
    assert services.etapa_do_funil({**feitos, "precos": "2026-10-02"}) == "dados"


def test_imp_05_migracao_tira_a_empresa_da_etapa_precos(empresa_a, relogio) -> None:
    """A empresa parada em Preços há 5 dias vai para Dados, com `etapa_implantacao_desde` na
    hora da migração: não cai em "precisam de ajuda" por um passo que não fez."""
    antes = relogio.agora - timedelta(days=5)
    passos = {
        "conta": "2026-10-01",
        "marca": "2026-10-01",
        "filial": "2026-10-01",
        "precos": "2026-10-02",
    }
    _parada(empresa_a, "precos", passos, antes)
    editor = SimpleNamespace(connection=SimpleNamespace(alias=connection.alias))
    _migracao().tirar_da_etapa_precos(django_apps, editor)
    empresa = Empresa._base_manager.get(pk=empresa_a.pk)
    assert empresa.etapa_implantacao == "dados"
    assert empresa.etapa_implantacao_desde > antes
    # O passo guardado fica (nada se apaga) e é ignorado.
    assert "precos" in UsoEmpresa.objects.get(empresa=empresa_a).passos_implantacao
    # Idempotente: rodar de novo não mexe em quem já saiu.
    desde = empresa.etapa_implantacao_desde
    _migracao().tirar_da_etapa_precos(django_apps, editor)
    assert Empresa._base_manager.get(pk=empresa_a.pk).etapa_implantacao_desde == desde


def test_imp_05_migracao_pula_as_etapas_ja_feitas(empresa_a, empresa_b, relogio) -> None:
    """Parada em Preços com a importação já feita, vai para a 1ª locação; a empresa de outra
    etapa não muda."""
    antes = relogio.agora - timedelta(days=5)
    feitos = {p: "2026-10-01" for p in ("conta", "marca", "filial", "importar")}
    _parada(empresa_a, "precos", feitos, antes)
    _parada(empresa_b, "marca", {"conta": "2026-10-01"}, antes)
    _migracao().tirar_da_etapa_precos(django_apps, None)
    assert Empresa._base_manager.get(pk=empresa_a.pk).etapa_implantacao == "primeira_locacao"
    outra = Empresa._base_manager.get(pk=empresa_b.pk)
    assert (outra.etapa_implantacao, outra.etapa_implantacao_desde) == ("marca", antes)


def test_imp_07_registrar_passo_precos_recusa() -> None:
    try:
        services.registrar_passo_implantacao("precos")
    except ValueError as erro:
        assert "precos" in str(erro)
    else:
        raise AssertionError("o passo precos saiu da lista")


def test_loc_01_rotas_de_categoria_e_planos_sairam() -> None:
    """ADR 0043, item 4: saem as rotas de categoria, preços da categoria, histórico e as listas
    de planos especiais e de compra; `/api/extras/` fica."""
    for rota in (
        "/api/categorias/",
        "/api/categorias/1/",
        "/api/categorias/1/precos/",
        "/api/precos/historico/",
        "/api/planos-especiais/",
        "/api/planos-compra/",
        "/api/importacoes/1/categorias/",
    ):
        try:
            resolve(rota, urlconf="config.urls")
        except Resolver404:
            continue
        raise AssertionError(f"{rota} ainda existe")
    assert resolve("/api/extras/", urlconf="config.urls")
    assert resolve("/api/importacoes/1/tipos/", urlconf="config.urls")
