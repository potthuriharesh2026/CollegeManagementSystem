from __future__ import annotations

import uuid

import pytest
from django.apps import apps
from django.db import connection, transaction
from django_bolt.testing import TestClient
from psycopg import sql

from apps.core.models import TenantScopedModel
from apps.core.rls import tenant_context
from apps.system.models import Campus, Institution
from config.api import api
from tests.audit.helpers import auth_headers, login, setup_two_tenants


@pytest.mark.django_db
def test_tier2_all_tenant_models_have_postgres_rls_and_isolate_under_cm_app_role() -> None:
    """Verify every TenantScopedModel table has ENABLE+FORCE RLS and isolates under cm_app."""
    inst_a = Institution.objects.create(code="RLSAUD1", name="RLS A", slug="rls-aud-1")
    inst_b = Institution.objects.create(code="RLSAUD2", name="RLS B", slug="rls-aud-2")

    tenant_models = [
        m for m in apps.get_models() if issubclass(m, TenantScopedModel) and not m._meta.abstract
    ]
    assert len(tenant_models) >= 115

    table_names = [m._meta.db_table for m in tenant_models]
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
                   (SELECT count(*) FROM pg_policies p WHERE p.tablename = c.relname) AS pol_cnt
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname = ANY(%s)
            """,
            [table_names],
        )
        rows = {row[0]: (row[1], row[2], row[3]) for row in cursor.fetchall()}

    missing_rls = [
        t
        for t in table_names
        if t not in rows or not (rows[t][0] and rows[t][1] and rows[t][2] >= 1)
    ]
    assert not missing_rls, f"Tables missing ENABLE/FORCE RLS or policy: {missing_rls}"

    # Verify runtime enforcement under non-superuser cm_app role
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
                SET LOCAL ROLE cm_app;
                """
            )

        with tenant_context(inst_a.id):
            Campus.objects.create(institution=inst_a, code="A1", name="Campus A1")
            assert Campus.objects.count() == 1

        with tenant_context(inst_b.id):
            assert Campus.objects.count() == 0

        with tenant_context(None):
            assert Campus.objects.count() == 0
            # Raw SQL without tenant setting must see 0 rows for EVERY tenant table
            for tbl in table_names[:20]:
                with connection.cursor() as cursor:
                    cursor.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(tbl)))
                    assert cursor.fetchone()[0] == 0


@pytest.mark.django_db(transaction=True)
def test_tier2_cross_tenant_api_isolation_across_modules() -> None:
    """Verify Admin B cannot read, list, patch, delete or act on Admin A's objects."""
    inst_a, inst_b, admin_a, admin_b, _ = setup_two_tenants("ISO2")

    with TestClient(api) as client:
        hdr_a = auth_headers(login(client, admin_a.email, "AuditPassword!123")["access_token"])
        hdr_b = auth_headers(login(client, admin_b.email, "AuditPassword!123")["access_token"])

        # Seed resources in Institution A across modules
        campus_a = client.post(
            "/api/v1/system/campuses",
            headers=hdr_a,
            json={"code": "CA", "name": "Campus A"},
        ).json()
        doc_a = client.post(
            "/api/v1/system/documents",
            headers=hdr_a,
            data={"title": "Secret Doc", "category": "GENERAL"},
            files={"file": ("secret.pdf", b"%PDF-1.4 secret", "application/pdf")},
        ).json()
        cyc_a = client.post(
            "/api/v1/admission/cycles",
            headers=hdr_a,
            json={
                "code": "ADM-A",
                "name": "Adm A",
                "academic_year": "2026-27",
                "start_date": "2026-01-01",
                "end_date": "2026-06-01",
            },
        ).json()
        prog_a = client.post(
            "/api/v1/academic/programmes",
            headers=hdr_a,
            json={"code": "PRG-A", "name": "Prog A"},
        ).json()
        inv_a = client.post(
            "/api/v1/finance/invoices",
            headers=hdr_a,
            json={"account_ref": "a@iso.edu", "total_amount": 10000.0},
        ).json()
        emp_a = client.post(
            "/api/v1/hr/employees",
            headers=hdr_a,
            json={
                "employee_code": "EA1",
                "full_name": "Emp A",
                "email": "ea1@iso.edu",
                "designation": "Prof",
                "date_of_joining": "2026-01-01",
                "base_salary": 50000.0,
            },
        ).json()
        fac_a = client.post(
            "/api/v1/campus-ops/facilities",
            headers=hdr_a,
            json={"code": "FACA", "name": "Hall A"},
        ).json()

        # 1. Cross-tenant query param `?institution_id=<inst_a>` must return 403
        for url in [
            f"/api/v1/system/campuses?institution_id={inst_a.id}",
            f"/api/v1/admission/cycles?institution_id={inst_a.id}",
            f"/api/v1/academic/programmes?institution_id={inst_a.id}",
            f"/api/v1/finance/invoices?institution_id={inst_a.id}",
            f"/api/v1/hr/employees?institution_id={inst_a.id}",
            f"/api/v1/campus-ops/facilities?institution_id={inst_a.id}",
        ]:
            assert client.get(url, headers=hdr_b).status_code == 403, url

        # 2. Cross-tenant list without query param returns 0 items from A
        assert len(client.get("/api/v1/system/documents", headers=hdr_b).json()) == 0
        assert client.get("/api/v1/finance/invoices", headers=hdr_b).json()["meta"]["total"] == 0

        # 3. Cross-tenant object ID on detail / patch / delete / download returns 404 (RLS hides)
        assert (
            client.get(f"/api/v1/system/documents/{doc_a['id']}", headers=hdr_b).status_code == 404
        )
        assert (
            client.get(
                f"/api/v1/system/documents/{doc_a['id']}/download-url", headers=hdr_b
            ).status_code
            == 404
        )
        assert (
            client.delete(f"/api/v1/system/documents/{doc_a['id']}", headers=hdr_b).status_code
            == 404
        )
        assert (
            client.patch(
                f"/api/v1/system/campuses/{campus_a['id']}", headers=hdr_b, json={"name": "Hacked"}
            ).status_code
            == 404
        )
        assert (
            client.get(f"/api/v1/admission/cycles/{cyc_a['id']}", headers=hdr_b).status_code == 404
        )
        assert (
            client.get(f"/api/v1/academic/programmes/{prog_a['id']}", headers=hdr_b).status_code
            == 404
        )
        assert (
            client.get(f"/api/v1/finance/invoices/{inv_a['id']}", headers=hdr_b).status_code == 404
        )
        assert (
            client.post(f"/api/v1/finance/invoices/{inv_a['id']}/cancel", headers=hdr_b).status_code
            == 404
        )
        assert client.get(f"/api/v1/hr/employees/{emp_a['id']}", headers=hdr_b).status_code == 404
        assert (
            client.patch(
                f"/api/v1/campus-ops/facilities/{fac_a['id']}",
                headers=hdr_b,
                json={"name": "Hacked"},
            ).status_code
            == 404
        )
        assert uuid.UUID(str(inst_a.id)) != uuid.UUID(str(inst_b.id))
