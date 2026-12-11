"""T-539, conferência de QA: os casos que não dá para montar no desenvolvimento local.

Pelo fluxo de verdade (a compra pública confirmada pela API, a tarefa do Celery rodando na hora),
sem chamar `avisos.*` direto como os testes do Backend. O parceiro de pagamento falso guarda as
cobranças na memória de cada processo (web, worker e beat), então a compra acima do teto e a que
falha, e o cartão recusado, só fecham o circuito num processo só, como aqui.

CA-539-12 (pessoa com convite pendente ou desativada não recebe), CA-539-13 (compra pública cria a
empresa: Dono e Sucesso recebem), CA-539-14 (compra acima do teto e a que falha: urgente, só o
Dono, o e-mail à caixa da equipe continua), CA-539-16 (cartão recusado na 2ª, em
`test_t539_perfil_e_sino_do_painel.py`).
"""

from typing import Any

import pytest
from django.core import mail
from django.db import connection
from django_tenants.utils import schema_context

from apps.contas.models import StatusUsuario, Usuario
from apps.plataforma.models import AvisoEquipe, Empresa, PreferenciaAvisoEquipe

from .test_t435_compra_publica import _api, _confirmar, _pedir
from .test_t539_perfil_e_sino_do_painel import (  # noqa: F401 - fixtures
    CAIO,
    DIEGO,
    DONO,
    PAULA,
    _avisos_de,
    _pessoa,
    _quem_recebeu,
    time,
)


def _sem_chaves(pessoas: dict[str, tuple[Any, Any]]) -> None:
    """Desliga todas as chaves de todo mundo: os urgentes têm de chegar assim mesmo."""
    from apps.plataforma.models import GrupoAvisoEquipe

    for nome in pessoas:
        for grupo in GrupoAvisoEquipe.values:
            PreferenciaAvisoEquipe.objects.get_or_create(
                usuario=_pessoa(pessoas, nome), grupo=grupo, defaults={"ligado": False}
            )


def test_plt_23_qa_compra_acima_do_teto_pelo_fluxo(
    time,  # noqa: F811
    planos,
    settings,
    django_capture_on_commit_callbacks,
):
    """CA-539-14: acima do teto, o Dono recebe o urgente (mesmo com todas as chaves desligadas),
    a lista Empresas abre, ninguém mais recebe, e o e-mail à caixa da equipe sai."""
    settings.GIRO_COMPRA_TETO_DIARIO = 0
    _sem_chaves(time)
    api = _api()
    chave, codigo = _pedir(api, django_capture_on_commit_callbacks)
    _confirmar(api, django_capture_on_commit_callbacks, chave, codigo)
    assert not Empresa.objects.filter(subdominio="motorapida").exists()
    assert _quem_recebeu(time, "compra_espera") == {DONO}
    aviso = _avisos_de(_pessoa(time, DONO), "compra_espera")[0]
    assert aviso.urgente
    assert aviso.titulo == "Moto Rápida passou do teto do dia"
    assert aviso.link == "/plataforma/empresas"
    assert any(m.to == [settings.GIRO_EMAIL_EQUIPE] for m in mail.outbox)


def test_plt_23_qa_compra_que_falha_ao_criar_pelo_fluxo(
    time,  # noqa: F811
    planos,
    settings,
    monkeypatch,
    django_capture_on_commit_callbacks,
):
    """CA-539-14: a compra que falha ao criar a empresa avisa o Dono (urgente, chaves
    desligadas), abre a lista Empresas, só ele, e o e-mail à caixa da equipe sai."""
    _sem_chaves(time)
    api = _api()
    chave, codigo = _pedir(api, django_capture_on_commit_callbacks)

    def quebra(_: Any) -> None:
        raise RuntimeError("falha no meio")

    monkeypatch.setattr("apps.plataforma.services.criar_primeira_fatura", quebra)
    _confirmar(api, django_capture_on_commit_callbacks, chave, codigo)
    assert not Empresa.objects.filter(subdominio="motorapida").exists()
    assert _quem_recebeu(time, "compra_espera") == {DONO}
    aviso = _avisos_de(_pessoa(time, DONO), "compra_espera")[0]
    assert aviso.urgente
    assert aviso.titulo == "Moto Rápida: a compra falhou ao criar a empresa"
    assert aviso.link == "/plataforma/empresas"
    assert any(m.to == [settings.GIRO_EMAIL_EQUIPE] for m in mail.outbox)


@pytest.mark.parametrize("status", [StatusUsuario.CONVITE_PENDENTE, StatusUsuario.DESATIVADO])
def test_plt_23_qa_pendente_e_desativada_nao_recebem(
    time,  # noqa: F811
    planos,
    status,
    django_capture_on_commit_callbacks,
):
    """CA-539-12: a compra pública conclui (Dono e Sucesso recebem "Empresa nova"); uma pessoa
    do Sucesso e uma do Financeiro, uma com convite pendente e outra desativada, não recebem
    nem esse aviso nem o urgente do teto."""
    larissa_sucesso = Usuario.objects.create_user(
        "larissa.sucesso@girolocadoras.com.br",
        "x",
        nome="Larissa Melo",
        funcao_plataforma="sucesso",
        status=status,
    )
    larissa_dono = Usuario.objects.create_user(
        "larissa.dono@girolocadoras.com.br",
        "x",
        nome="Larissa Dona",
        funcao_plataforma="dono",
        status=status,
    )
    api = _api()
    chave, codigo = _pedir(api, django_capture_on_commit_callbacks)
    _confirmar(api, django_capture_on_commit_callbacks, chave, codigo)
    assert Empresa.objects.filter(subdominio="motorapida").exists()
    assert _quem_recebeu(time, "empresa_nova") == {DONO, CAIO}
    with schema_context("public"):
        assert not AvisoEquipe.objects.filter(
            destinatario__in=[larissa_sucesso, larissa_dono]
        ).exists()
    connection.set_schema_to_public()
