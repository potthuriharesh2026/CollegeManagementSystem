from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import UUID

from django.db import connection, transaction

_current_institution_id: ContextVar[UUID | None] = ContextVar(
    "current_institution_id", default=None
)

RLS_SETTING_NAME = "app.current_institution_id"


def get_current_institution_id() -> UUID | None:
    """Return the active tenant institution UUID bound to the current execution context."""
    return _current_institution_id.get()


def apply_pg_rls_context(institution_id: UUID | None) -> None:
    """Set or reset the PostgreSQL session/transaction tenant GUC when running on PostgreSQL."""
    if connection.vendor != "postgresql":
        return
    value = str(institution_id) if institution_id is not None else ""
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config(%s, %s, true)", [RLS_SETTING_NAME, value])


@contextmanager
def tenant_context(institution_id: UUID | None) -> Iterator[UUID | None]:
    """Bind an institution UUID to both ContextVar and PostgreSQL RLS local setting."""
    token = _current_institution_id.set(institution_id)
    apply_pg_rls_context(institution_id)
    try:
        yield institution_id
    finally:
        _current_institution_id.reset(token)
        if not (connection.in_atomic_block and connection.needs_rollback):
            apply_pg_rls_context(_current_institution_id.get())


@contextmanager
def tenant_atomic(institution_id: UUID | None) -> Iterator[UUID | None]:
    """Run an atomic DB transaction with PostgreSQL RLS tenant context strictly bound."""
    with transaction.atomic(), tenant_context(institution_id):
        yield institution_id


def rls_policy_sql(table_name: str, column_name: str = "institution_id") -> str:
    """Return SQL statements to enable and force strict PostgreSQL RLS on a tenant table."""
    policy_name = f"{table_name}_tenant_isolation"
    return f"""
    ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY;
    ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS {policy_name} ON {table_name};
    CREATE POLICY {policy_name} ON {table_name}
        USING ({column_name} = NULLIF(current_setting('{RLS_SETTING_NAME}', true), '')::uuid)
        WITH CHECK ({column_name} = NULLIF(current_setting('{RLS_SETTING_NAME}', true), '')::uuid);
    """.strip()


def drop_rls_policy_sql(table_name: str) -> str:
    """Reverse SQL for dropping a PostgreSQL RLS policy on a table."""
    policy_name = f"{table_name}_tenant_isolation"
    return f"""
    DROP POLICY IF EXISTS {policy_name} ON {table_name};
    ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;
    ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;
    """.strip()
