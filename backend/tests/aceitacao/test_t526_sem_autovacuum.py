# ruff: noqa: F811 - as fixtures importadas voltam como parâmetro dos testes
"""T-526: o autovacuum não passa nas tabelas confirmadas do banco de teste.

As reservas, o `public`, as empresas A e B e a cópia semeada são gravados fora da transação dos
testes. Com o autovacuum ligado, um ANALYZE no meio de um teste que acabou de dar `GRANT` numa
reserva renomeada espera a transação do teste (a linha da tabela em `pg_class`), e o
`DROP SCHEMA` do apagamento espera o ANALYZE: deadlock no `test_aud_08_nao_apaga_outra_empresa`
(CI da develop no c4bb0661, run 47865552617).
"""

from django.db import connection

from .test_t127_seed import _seed_do_modulo, semeado  # noqa: F401 - fixtures

# A tabela e a TOAST dela: o `toast.autovacuum_enabled` fica nas opções da TOAST.
_COM_AUTOVACUUM = (
    "SELECT n.nspname || '.' || c.relname FROM pg_class c"
    " JOIN pg_namespace n ON n.oid = c.relnamespace"
    " LEFT JOIN pg_class t ON t.oid = c.reltoastrelid"
    " WHERE c.relkind IN ('r', 'm')"
    " AND n.nspname <> 'information_schema' AND n.nspname NOT LIKE 'pg\\_%%'"
    " AND (NOT coalesce(c.reloptions, '{}') @> %s"
    " OR (t.oid IS NOT NULL AND NOT coalesce(t.reloptions, '{}') @> %s))"
)
_DESLIGADO = ["autovacuum_enabled=false"]


def _com_autovacuum() -> list[str]:
    with connection.cursor() as cursor:
        cursor.execute(_COM_AUTOVACUUM, [_DESLIGADO, _DESLIGADO])
        return [linha[0] for linha in cursor.fetchall()]


def _schemas() -> set[str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT nspname FROM pg_namespace")
        return {linha[0] for linha in cursor.fetchall()}


def test_aud_08_tabelas_do_banco_de_teste_sem_autovacuum(db):
    assert {"public", "empresa_a", "reserva_t526_1"} <= _schemas()
    assert _com_autovacuum() == []


def test_aud_08_copia_semeada_sem_autovacuum(semeado):
    assert "motorapida" in _schemas()
    assert _com_autovacuum() == []
