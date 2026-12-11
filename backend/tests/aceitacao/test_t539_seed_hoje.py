"""T-539: o seed da Moto Rápida deslocado para hoje (`seed_moto_rapida --hoje`, `seed/hoje.py`).

Com a data real, o seed de 07 out 2026 fica velho e a virada do dia suspende as empresas. No modo
para hoje, a história é a mesma (os números de `docs/regras/dados-de-teste.md`) e toda data anda
de 07 out 2026 até o dia do relógio. Aqui, 11 dez 2026: 65 dias.
"""

from datetime import date, timedelta
from typing import Any

import pytest
from django.db import connection
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.auditoria.models import EventoAuditoria
from apps.plataforma.models import AvisoEquipe, Empresa, FaturaAssinatura, FotoMensalPlataforma
from apps.plataforma.tasks import (
    aut_13_regua_assinatura,
    plataforma_gerar_faturas,
    plataforma_virar_estados,
)
from comum.erros import ErroDeNegocio
from integracoes.pagamentos import falso as pagamentos
from seed import hoje as seed_hoje

from .test_t525_seed_plataforma import ESTADOS_DE_07_OUT

HOJE = date(2026, 12, 11)
DIAS = 65  # 07 out → 11 dez


def _dia(valor: Any) -> date:
    return timezone.localtime(valor).date()


@pytest.fixture
def semeado_hoje(publico: Any, relogio: Any) -> Any:
    pagamentos.limpar()
    resultado, dias = seed_hoje.semear(HOJE)
    connection.set_schema_to_public()
    assert dias == DIAS
    relogio.em("2026-12-11 12:00")
    # As empresas A e B do conftest não são do caso.
    Empresa.objects.filter(schema_name__in=("empresa_a", "empresa_b")).update(schema_pronto_em=None)
    yield resultado
    pagamentos.limpar()


def _estados() -> dict[str, str]:
    return dict(
        Empresa.objects.filter(subdominio__in=ESTADOS_DE_07_OUT).values_list("subdominio", "status")
    )


def test_plt_02_seed_para_hoje_mantem_o_caso_e_a_virada_nao_suspende(semeado_hoje, relogio):
    """Os estados de 07 out valem hoje; datas e prazos andaram 65 dias; as tarefas do beat de
    hoje não suspendem nem criam fatura."""
    assert _estados() == ESTADOS_DE_07_OUT

    moto = Empresa.objects.get(subdominio="motorapida")
    assert moto.teste_fim == date(2026, 10, 21) + timedelta(days=DIAS)
    assert moto.dia_vencimento == (moto.teste_fim + timedelta(days=1)).day  # PLT-01
    fat_0003 = FaturaAssinatura.objects.get(empresa__subdominio="rodavida", codigo="FAT-0003")
    assert fat_0003.vencimento == date(2026, 10, 1) + timedelta(days=DIAS)
    assert fat_0003.status == "atrasada"
    assert FotoMensalPlataforma.objects.get().mes == date(2026, 12, 1)

    # O sino da equipe e as auditorias andaram junto.
    compra = AvisoEquipe.objects.filter(tipo="compra_espera").get()
    assert _dia(compra.criado_em) == HOJE
    criar = EventoAuditoria.objects.filter(acao="empresa.criar").order_by("ocorrido_em").last()
    assert criar is not None and _dia(criar.ocorrido_em) > date(2026, 11, 1)
    with schema_context(moto.schema_name):
        ultimo = EventoAuditoria.objects.order_by("-ocorrido_em").first()
        assert ultimo is not None and _dia(ultimo.ocorrido_em) <= HOJE
        assert _dia(ultimo.ocorrido_em) >= HOJE - timedelta(days=1)
    connection.set_schema_to_public()

    antes = list(FaturaAssinatura.objects.order_by("pk").values_list("pk", "status"))
    relogio.em("2026-12-11 00:05")
    assert plataforma_virar_estados()["estados"] == {}
    relogio.em("2026-12-11 06:00")
    assert plataforma_gerar_faturas()["faturas"] == 0
    relogio.em("2026-12-11 09:00")
    aut_13_regua_assinatura()
    connection.set_schema_to_public()
    assert _estados() == ESTADOS_DE_07_OUT
    assert list(FaturaAssinatura.objects.order_by("pk").values_list("pk", "status")) == antes


def test_plt_02_seed_para_hoje_so_numa_base_sem_a_moto_rapida(semeado_hoje):
    with pytest.raises(ErroDeNegocio) as erro:
        seed_hoje.semear(HOJE)
    assert erro.value.codigo == "seed_hoje_base_usada"
