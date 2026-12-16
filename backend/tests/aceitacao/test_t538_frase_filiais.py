"""T-538: frase própria para `usuario.alterar_filiais` na atividade recente (`USR-17`; opção (a)
do Orquestrador para o achado 4 da conferência da T-538). A auditoria não muda: só a frase curta.

O convite grava as filiais da pessoa no mesmo instante; sem a frase, a atividade da Mariana em
07 out mostrava "fez uma ação de segurança" ao lado de "convidou João Silva".
"""

from types import SimpleNamespace
from typing import Any

from django.db import connection
from django_tenants.utils import tenant_context

from apps.auditoria.models import EventoAuditoria
from apps.auditoria.selectors import atividade_de
from apps.auditoria.textos import frase_curta
from apps.contas.models import Usuario
from apps.plataforma.models import Empresa

from .test_t127_seed import _seed_do_modulo, semeado  # noqa: F401 - fixtures


def test_usr_17_frase_de_definir_as_filiais(semeado):  # noqa: F811
    with tenant_context(Empresa.objects.get(subdominio="motorapida")):
        joao = Usuario.objects.get(email="joao@motorapida.com.br")
        mariana = Usuario.objects.get(email="mariana@motorapida.com.br")
        filiais = EventoAuditoria.objects.filter(
            acao="usuario.alterar_filiais", objeto_id=joao.pk
        ).first()
        assert filiais is not None
        assert frase_curta(filiais, {}) == "definiu as filiais de João Silva"
        sem_pessoa: Any = SimpleNamespace(
            acao="usuario.alterar_filiais", objeto_id=None, categoria="seguranca"
        )
        assert frase_curta(sem_pessoa, {}) == "definiu as filiais de uma pessoa"
        # "Meu perfil da Mariana em 07 out" (`dados-de-teste.md`, 3 linhas com o "entrou"):
        # o convite e as filiais do João, de 06 out, sem frase genérica.
        frases = [item["frase"] for item in atividade_de(mariana.pk)][:2]
    connection.set_schema_to_public()
    assert sorted(frases) == ["convidou João Silva", "definiu as filiais de João Silva"]
