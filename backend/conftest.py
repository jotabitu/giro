"""Fixtures comuns: duas empresas de teste (A e B), cada uma com seu schema e subdomínio.

As empresas são criadas uma vez por sessão, fora da transação dos testes. Cada teste roda numa
transação que volta no fim.

T-526: o schema de empresa criado pelo `plataforma.banco.criar_schema` dentro de um teste é uma
reserva já migrada, renomeada na transação do teste (o rollback devolve a reserva), em vez de
rodar as migrações da empresa de novo a cada criação.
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

# Schemas migrados de verdade uma vez por sessão, à espera de um `criar_schema` (T-526). O seed
# cria 5 empresas; teste que cria mais que as reservas que sobram segue pelas migrações.
RESERVAS = tuple(f"reserva_t526_{numero}" for numero in range(1, 7))


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker, _schema_da_reserva):
    from apps.plataforma.models import Dominio, Empresa

    with django_db_blocker.unblock():
        _migrar_reservas()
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
        _sem_autovacuum()


def _sem_autovacuum() -> None:
    """Desliga o autovacuum e o autoanalyze das tabelas gravadas fora da transação dos testes
    (reservas, `public`, empresas A e B; a cópia semeada herda pelo `TEMPLATE`).

    Desde as reservas (T-526), essas tabelas são confirmadas, e o autovacuum passa por elas no
    meio da sessão. O ANALYZE grava as estatísticas na linha da tabela em `pg_class`; se o teste
    já mexeu nessa linha (o `GRANT` das concessões ao criar a empresa), ele espera a transação do
    teste, segurando a tabela. O `DROP SCHEMA` do apagamento (AUD-08) espera o ANALYZE: deadlock
    (CI da develop no c4bb0661, `test_aud_08_nao_apaga_outra_empresa`). Os testes sempre voltam
    a transação: no banco de teste não há o que limpar.
    """
    from django.db import connection
    from psycopg import sql

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT n.nspname, c.relname FROM pg_class c"
            " JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE c.relkind IN ('r', 'm')"
            " AND n.nspname <> 'information_schema' AND n.nspname NOT LIKE 'pg\\_%'"
        )
        for schema, tabela in cursor.fetchall():
            comando = sql.SQL(
                "ALTER TABLE {} SET (autovacuum_enabled = false, toast.autovacuum_enabled = false)"
            ).format(sql.Identifier(schema, tabela))
            cursor.execute(comando.as_string(connection.connection))


def _migrar_reservas() -> None:
    """Cria e migra as reservas. Roda em toda sessão: com `--reuse-db`, uma migração nova da
    branch chega às reservas antes de qualquer teste (sem nada novo, é rápido)."""
    from django.core.management import call_command
    from django.db import connection

    for reserva in RESERVAS:
        conexao().set_schema_to_public()
        with connection.cursor() as cursor:
            cursor.execute(f'CREATE SCHEMA IF NOT EXISTS "{reserva}"')
        call_command(
            "migrate_schemas", tenant=True, schema_name=reserva, interactive=False, verbosity=0
        )
    conexao().set_schema_to_public()


def _usar_reserva(schema: str) -> None:
    """Troca o schema vazio que o `criar_schema` acabou de criar por uma reserva migrada, com
    `ALTER SCHEMA ... RENAME` na transação do teste: o rollback do teste devolve a reserva.

    Só no caminho comum: conexão `default`, sem `SET ROLE` e schema ainda sem nada (retomada de
    schema já começado e os testes de papéis da ADR 0040 seguem pelas migrações de verdade), e
    só se ainda houver reserva. O dono do schema volta a ser o que o serviço escolheu; as
    concessões o `post_migrate` e o serviço reaplicam logo depois, como antes.
    """
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user = session_user")
        linha = cursor.fetchone()
        if not (linha and linha[0]):
            return
        cursor.execute(
            "SELECT pg_get_userbyid(n.nspowner),"
            " (SELECT count(*) FROM pg_class c WHERE c.relnamespace = n.oid)"
            " + (SELECT count(*) FROM pg_proc p WHERE p.pronamespace = n.oid),"
            " (SELECT min(r.nspname) FROM pg_namespace r WHERE r.nspname = ANY(%s))"
            " FROM pg_namespace n WHERE n.nspname = %s",
            [list(RESERVAS), schema],
        )
        linha = cursor.fetchone()
        if linha is None or linha[1] or linha[2] is None:
            return
        dono, _, reserva = linha
        cursor.execute(f'DROP SCHEMA "{schema}" CASCADE')  # vazio: só leva as regras padrão
        cursor.execute(f'ALTER SCHEMA "{reserva}" RENAME TO "{schema}"')
        cursor.execute(f'ALTER SCHEMA "{schema}" OWNER TO "{dono}"')
        # O `SET search_path` de função é texto e não acompanha o rename: o `auditoria_expurgar`
        # (SECURITY DEFINER, search_path fixo no schema, ADR 0016) apagaria na reserva.
        cursor.execute(
            "SELECT p.oid::regprocedure::text, c.valor"
            " FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace,"
            " unnest(p.proconfig) AS c(valor)"
            " WHERE n.nspname = %s AND c.valor LIKE %s",
            [schema, f"search_path=%{reserva}%"],
        )
        for funcao, valor in cursor.fetchall():
            caminho = valor.removeprefix("search_path=").replace(f'"{reserva}"', reserva)
            novo = ", ".join(
                f'"{schema}"' if parte.strip() == reserva else parte.strip()
                for parte in caminho.split(",")
            )
            qualificada = funcao if "." in funcao.split("(")[0] else f'"{schema}".{funcao}'
            cursor.execute(f"ALTER FUNCTION {qualificada} SET search_path = {novo}")


@pytest.fixture(scope="session", autouse=True)
def _schema_da_reserva() -> Iterator[None]:
    """Antes do `migrate_schemas` do `plataforma.banco.criar_schema`, põe uma reserva no lugar do
    schema vazio; o `migrate_schemas` de verdade roda em seguida (nada a aplicar, mas o
    `post_migrate` e as concessões rodam como em produção)."""
    from apps.plataforma import banco

    original = banco.call_command

    def migrar(nome: str, *args: Any, **opcoes: Any) -> Any:
        if (
            nome == "migrate_schemas"
            and opcoes.get("tenant")
            and opcoes.get("database", "default") == "default"
            and opcoes.get("schema_name")
        ):
            _usar_reserva(opcoes["schema_name"])
        return original(nome, *args, **opcoes)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(banco, "call_command", migrar)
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
