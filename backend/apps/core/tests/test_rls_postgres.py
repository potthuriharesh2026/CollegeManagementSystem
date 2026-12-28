from __future__ import annotations

import uuid

import pytest
from django.db import connection, transaction

from apps.core.models import OutboxEvent
from apps.core.rls import tenant_context


@pytest.mark.django_db
def test_postgres_rls_isolates_tenant_rows() -> None:
    """Verify PostgreSQL RLS prevents cross-tenant reads under non-superuser role."""
    assert connection.vendor == "postgresql"

    inst_a = uuid.uuid4()
    inst_b = uuid.uuid4()

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'cm_app') THEN
                        CREATE ROLE cm_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
                    END IF;
                END
                $$;
                GRANT USAGE ON SCHEMA public TO cm_app;
                GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO cm_app;
                """
            )
            cursor.execute("SET LOCAL ROLE cm_app")
        with tenant_context(inst_a):
            OutboxEvent.objects.create(
                institution_id=inst_a,
                event_type="system.rls.test",
                aggregate_type="Institution",
                aggregate_id=inst_a,
                payload={"tenant": "A"},
            )
            assert OutboxEvent.objects.count() == 1

        with tenant_context(inst_b):
            assert OutboxEvent.objects.count() == 0

        with tenant_context(None):
            assert OutboxEvent.objects.count() == 0


@pytest.mark.django_db
def test_outbox_relay_works_under_cm_app_rls() -> None:
    """Verify relay_pending_outbox_events claims and dispatches rows under non-superuser cm_app."""
    from apps.core.outbox import (
        clear_outbox_handlers,
        register_outbox_handler,
        relay_pending_outbox_events,
    )
    from apps.system.models import Institution

    inst = Institution.objects.create(
        name="RLS Outbox Inst",
        code=f"RLSO-{uuid.uuid4().hex[:6].upper()}",
        status=Institution.Status.ACTIVE,
    )
    received: list[str] = []
    clear_outbox_handlers()
    register_outbox_handler("system.rls.relay", lambda ev: received.append(str(ev.id)))

    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    DO $$
                    BEGIN
                        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'cm_app') THEN
                            CREATE ROLE cm_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
                        END IF;
                    END
                    $$;
                    GRANT USAGE ON SCHEMA public TO cm_app;
                    GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO cm_app;
                    """
                )
                cursor.execute("SET LOCAL ROLE cm_app")
            with tenant_context(inst.id):
                ev = OutboxEvent.objects.create(
                    institution_id=inst.id,
                    event_type="system.rls.relay",
                    aggregate_type="Institution",
                    aggregate_id=inst.id,
                    payload={"ok": True},
                )
            with tenant_context(None):
                count = relay_pending_outbox_events(batch_size=10)
            assert count >= 1
            assert str(ev.id) in received
            with tenant_context(inst.id):
                ev.refresh_from_db()
                assert ev.status == OutboxEvent.Status.PUBLISHED
    finally:
        clear_outbox_handlers()
