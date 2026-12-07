"""Fixtures comuns: duas empresas de teste (A e B), cada uma com seu schema e subdomínio.

As empresas são criadas uma vez por sessão, fora da transação dos testes. Cada teste roda numa
transação que volta no fim.

T-526: o schema de toda empresa de teste nasce por cópia do schema base (`TENANT_BASE_SCHEMA`),
migrado uma vez por sessão, em vez de rodar as migrações da empresa de novo a cada criação.
"""

from collections.abc import Iterator
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from comum.conexao import conexao

EMPRESAS_DE_TESTE = {
    "empresa_a": ("Empresa A", "empresa-a.localhost"),
    "empresa_b": ("Empresa B", "empresa-b.localhost"),
}


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker, _schema_por_copia):
    from apps.plataforma.models import Dominio, Empresa

    with django_db_blocker.unblock():
        _schema_base()
        for schema, (nome, dominio) in EMPRESAS_DE_TESTE.items():
            empresa = Empresa.objects.filter(schema_name=schema).first()
            if empresa is None:
                empresa = Empresa(
                    schema_name=schema, nome_exibicao=nome, status=Empresa.Status.ATIVA
                )
                empresa.save()
            Dominio.objects.get_or_create(
                domain=dominio, defaults={"tenant": empresa, "is_primary": True}
            )
        conexao().set_schema_to_public()
        _papeis_de_banco(["public", *EMPRESAS_DE_TESTE])


def _schema_base() -> None:
    """Cria e migra o schema base (T-526). Roda em toda sessão: com `--reuse-db`, uma migração
    nova da branch chega à base antes de qualquer cópia."""
    from django.conf import settings
    from django.core.management import call_command
    from django.db import connection

    base = settings.TENANT_BASE_SCHEMA
    conexao().set_schema_to_public()
    with connection.cursor() as cursor:
        cursor.execute(f'CREATE SCHEMA IF NOT EXISTS "{base}"')
    call_command("migrate_schemas", tenant=True, schema_name=base, interactive=False, verbosity=0)
    conexao().set_schema_to_public()


def _copiar_base(schema: str) -> None:
    """Troca o schema vazio que o `criar_schema` acabou de criar por uma cópia da base migrada.

    Só no caminho comum: conexão `default`, sem `SET ROLE` e schema ainda sem nada (retomada de
    schema já começado e os testes de papéis da ADR 0040 seguem pelas migrações de verdade). O
    dono do schema volta a ser o que o serviço escolheu; as concessões o `post_migrate` e o
    serviço reaplicam logo depois, como antes.
    """
    from django.conf import settings
    from django.db import connection
    from django_tenants.clone import CloneSchema

    base = settings.TENANT_BASE_SCHEMA
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user = session_user")
        linha = cursor.fetchone()
        if not (linha and linha[0]):
            return
        cursor.execute(
            "SELECT pg_get_userbyid(n.nspowner),"
            " (SELECT count(*) FROM pg_class c WHERE c.relnamespace = n.oid)"
            " + (SELECT count(*) FROM pg_proc p WHERE p.pronamespace = n.oid),"
            " EXISTS (SELECT 1 FROM pg_namespace b WHERE b.nspname = %s)"
            " FROM pg_namespace n WHERE n.nspname = %s",
            [base, schema],
        )
        linha = cursor.fetchone()
        if linha is None or linha[1] or not linha[2]:
            return
        dono = linha[0]
        cursor.execute(f'DROP SCHEMA "{schema}" CASCADE')  # vazio: só leva as regras padrão
    CloneSchema().clone_schema(base, schema, "DATA")
    with connection.cursor() as cursor:
        cursor.execute(f'ALTER SCHEMA "{schema}" OWNER TO "{dono}"')


def _search_path_da_copia(schema: str) -> None:
    """O `clone_schema` copia o `SET search_path` das funções como está, apontando para a base: o
    `auditoria_expurgar` (SECURITY DEFINER, search_path fixo no schema, ADR 0016) apagaria na
    base. Aponta cada um para o schema da cópia, como a migração faria nele."""
    import re

    from django.conf import settings
    from django.db import connection

    base = re.compile(rf'(?<![\w"])"?{re.escape(settings.TENANT_BASE_SCHEMA)}"?(?![\w"])')
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT p.oid::regprocedure::text, c.valor"
            " FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace,"
            " unnest(p.proconfig) AS c(valor)"
            " WHERE n.nspname = %s AND c.valor LIKE 'search\\_path=%%'",
            [schema],
        )
        for funcao, valor in cursor.fetchall():
            caminho = valor.removeprefix("search_path=")
            novo = base.sub(f'"{schema}"', caminho)
            if novo != caminho:
                qualificada = funcao if "." in funcao.split("(")[0] else f'"{schema}".{funcao}'
                cursor.execute(f"ALTER FUNCTION {qualificada} SET search_path = {novo}")


@pytest.fixture(scope="session", autouse=True)
def _schema_por_copia() -> Iterator[None]:
    """Antes do `migrate_schemas` do `plataforma.banco.criar_schema`, põe a cópia da base no
    lugar do schema vazio; o `migrate_schemas` de verdade roda em seguida (nada a aplicar, mas o
    `post_migrate` e as concessões rodam como em produção). Toda cópia, a do `Empresa.save()`
    também, sai com o `search_path` das funções acertado."""
    from django_tenants.clone import CloneSchema

    from apps.plataforma import banco

    original = banco.call_command
    clonar = CloneSchema.clone_schema

    def clonar_e_acertar(self: Any, base: str, schema: str, *args: Any, **opcoes: Any) -> Any:
        resultado = clonar(self, base, schema, *args, **opcoes)
        _search_path_da_copia(schema)
        return resultado

    def migrar(nome: str, *args: Any, **opcoes: Any) -> Any:
        if (
            nome == "migrate_schemas"
            and opcoes.get("tenant")
            and opcoes.get("database", "default") == "default"
            and opcoes.get("schema_name")
        ):
            _copiar_base(opcoes["schema_name"])
        return original(nome, *args, **opcoes)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(banco, "call_command", migrar)
        patch.setattr(CloneSchema, "clone_schema", clonar_e_acertar)
        yield


def _papeis_de_banco(schemas: list[str]) -> None:
    """Papéis da ADR 0016 no banco de teste, para provar os REVOKE com `SET ROLE giro_app`."""
    from django.db import connection

    from apps.auditoria.banco import aplicar_permissoes

    with connection.cursor() as cursor:
        for papel in ("giro_app", "giro_expurgo"):
            # Papel é global do cluster e cada worker do xdist tem o próprio banco: dois workers
            # podem criar o mesmo papel ao mesmo tempo (T-429). Um SELECT antes não fecha a janela,
            # então o CREATE tolera "já existe" (duplicate_object ou, na corrida, unique_violation).
            # Qualquer outro erro continua subindo.
            cursor.execute(
                f"DO $$ BEGIN CREATE ROLE {papel} NOLOGIN; "
                "EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL; END $$"
            )
        for schema in schemas:
            aplicar_permissoes(cursor, schema)


def _entrar(schema: str) -> Iterator["object"]:
    from apps.plataforma.models import Empresa

    empresa = Empresa.objects.get(schema_name=schema)
    conexao().set_tenant(empresa)
    try:
        yield empresa
    finally:
        conexao().set_schema_to_public()


@pytest.fixture
def empresa_a(db):
    yield from _entrar("empresa_a")


@pytest.fixture
def empresa_b(db):
    yield from _entrar("empresa_b")


@pytest.fixture
def publico(db):
    conexao().set_schema_to_public()
    yield
    conexao().set_schema_to_public()


class Relogio:
    """Relógio congelado na data de referência dos testes (07 out 2026, 10:00 em São Paulo).

    Troca `comum.relogio.agora`; `em("2026-10-13 10:00")` anda o relógio.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self._agora = datetime(2026, 10, 7, 10, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        monkeypatch.setattr("comum.relogio.agora", lambda: self._agora)

    def em(self, texto: str) -> datetime:
        self._agora = datetime.fromisoformat(texto).replace(tzinfo=ZoneInfo("America/Sao_Paulo"))
        return self._agora

    @property
    def agora(self) -> datetime:
        return self._agora


@pytest.fixture
def relogio(monkeypatch) -> Relogio:
    return Relogio(monkeypatch)


@pytest.fixture(autouse=True)
def _cache_limpo():
    """O limite de requisições (comum.limites) conta no cache: cada teste começa do zero."""
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def _whatsapp_vazio():
    """A caixa do WhatsApp falso é da memória do processo, como o `mail.outbox`: cada teste
    começa vazio. Sem isso, um teste com `GIRO_WHATSAPP_CLIENTE_FINAL` ligada deixava a mensagem
    para o próximo do mesmo worker (T-463, CI do #544)."""
    from integracoes.whatsapp.falso import caixa_de_saida

    caixa_de_saida.clear()
    yield
    caixa_de_saida.clear()
