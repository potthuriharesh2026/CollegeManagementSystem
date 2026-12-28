from __future__ import annotations

import uuid

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django_bolt.testing import TestClient

from apps.core.storage import InMemoryStorageBackend
from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api
from tests.audit.helpers import auth_headers, login


@pytest.mark.django_db(transaction=True)
def test_tier7_all_16_previously_untested_endpoints_and_404_sweeps() -> None:
    InMemoryStorageBackend.clear()
    User.objects.create_superuser(email="root7@aud.local", password="PlatformRootPassword!123")
    inst = Institution.objects.create(code="AUDT7", name="Audit 7", slug="audit-7")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="adm@aud7.edu", password="AuditPassword!123", full_name="Admin 7", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    stu = User.objects.create_user(
        email="stu@aud7.edu", password="AuditPassword!123", full_name="Stu 7", institution=inst
    )

    with TestClient(api) as client:
        root_hdr = auth_headers(
            login(client, "root7@aud.local", "PlatformRootPassword!123")["access_token"]
        )
        hdr = auth_headers(login(client, admin.email, "AuditPassword!123")["access_token"])

        # 1. System 6 endpoints
        assert client.get("/api/v1/system/institutions", headers=root_hdr).status_code == 200
        client.post(
            "/api/v1/system/approvals/workflows",
            headers=hdr,
            json={
                "code": "WF7",
                "name": "WF 7",
                "entity_type": "Doc",
                "steps": [{"step_order": 1, "role_code": "INSTITUTION_ADMIN", "label": "Approve"}],
            },
        )
        assert len(client.get("/api/v1/system/approvals/workflows", headers=hdr).json()) == 1
        client.post(
            "/api/v1/system/approvals/requests",
            headers=hdr,
            json={
                "workflow_code": "WF7",
                "entity_type": "Doc",
                "entity_id": str(uuid.uuid4()),
                "title": "Req 7",
            },
        )
        assert len(client.get("/api/v1/system/approvals/requests", headers=hdr).json()) == 1
        doc = client.post(
            "/api/v1/system/documents",
            headers=hdr,
            data={"title": "DelDoc"},
            files={"file": ("d.pdf", b"%PDF-1.4 x", "application/pdf")},
        ).json()
        assert (
            client.delete(f"/api/v1/system/documents/{doc['id']}", headers=hdr).status_code == 200
        )
        assert client.get(f"/api/v1/system/documents/{doc['id']}", headers=hdr).status_code == 404
        client.post(
            "/api/v1/system/api-keys",
            headers=hdr,
            json={"name": "K7", "scopes": ["system.user.view"]},
        )
        assert len(client.get("/api/v1/system/api-keys", headers=hdr).json()) == 1
        client.post("/api/v1/system/backups", headers=hdr, json={"backup_type": "FULL"})
        assert len(client.get("/api/v1/system/backups", headers=hdr).json()) == 1

        # 2. Academic 4 endpoints
        prog = client.post(
            "/api/v1/academic/programmes", headers=hdr, json={"code": "BTECH7", "name": "BTech 7"}
        ).json()
        assert len(client.get("/api/v1/academic/programmes", headers=hdr).json()) == 1
        client.post(
            "/api/v1/academic/regulations",
            headers=hdr,
            json={"code": "R26", "name": "Reg 26", "programme_id": prog["id"]},
        )
        assert len(client.get("/api/v1/academic/regulations", headers=hdr).json()) == 1
        yr = client.post(
            "/api/v1/academic/years",
            headers=hdr,
            json={
                "code": "AY26",
                "name": "AY26",
                "start_date": "2026-01-01",
                "end_date": "2026-12-31",
            },
        ).json()
        client.post(
            "/api/v1/academic/semesters",
            headers=hdr,
            json={
                "academic_year_id": yr["id"],
                "code": "SEM1",
                "name": "Sem 1",
                "term_number": 1,
                "start_date": "2026-01-01",
                "end_date": "2026-06-30",
            },
        )
        assert len(client.get("/api/v1/academic/semesters", headers=hdr).json()) == 1
        crs = client.post(
            "/api/v1/academic/courses", headers=hdr, json={"code": "CS7", "title": "CS 7"}
        ).json()
        client.post(
            "/api/v1/academic/curriculum",
            headers=hdr,
            json={"programme_id": prog["id"], "course_id": crs["id"], "semester_number": 1},
        )
        assert (
            len(
                client.get(
                    f"/api/v1/academic/programmes/{prog['id']}/curriculum", headers=hdr
                ).json()
            )
            == 1
        )

        # 3. HR 2 endpoints
        emp = client.post(
            "/api/v1/hr/employees",
            headers=hdr,
            json={
                "employee_code": "EMP7",
                "full_name": "Emp 7",
                "email": "emp7@aud7.edu",
                "designation": "Prof",
                "date_of_joining": "2026-01-01",
                "base_salary": 60000.0,
            },
        )
        assert emp.status_code == 201
        post_job = client.post(
            "/api/v1/hr/recruitment/postings",
            headers=hdr,
            json={"code": "JOB7", "title": "Lecturer", "vacancies": 1},
        ).json()
        upd_job = client.patch(
            f"/api/v1/hr/recruitment/postings/{post_job['id']}",
            headers=hdr,
            json={"status": "CLOSED", "vacancies": 0},
        )
        assert upd_job.status_code == 200
        assert upd_job.json()["status"] == "CLOSED"

        # 4. Finance reject refund
        inv = client.post(
            "/api/v1/finance/invoices",
            headers=hdr,
            json={"account_ref": "rf7@aud7.edu", "total_amount": 2000.0},
        ).json()
        pay = client.post(
            "/api/v1/finance/payments/record",
            headers=hdr,
            json={"invoice_id": inv["id"], "amount": 2000.0, "gateway": "OFFLINE"},
        ).json()
        rf = client.post(
            "/api/v1/finance/refunds",
            headers=hdr,
            json={"payment_id": pay["id"], "amount": 500.0, "reason": "Dup"},
        ).json()
        rej = client.post(
            f"/api/v1/finance/refunds/{rf['id']}/reject",
            headers=hdr,
            json={"reason": "Ineligible"},
        )
        assert rej.status_code == 200
        assert rej.json()["status"] == "REJECTED"

        # 5. Campus Ops ticket PATCH
        tkt = client.post(
            "/api/v1/campus-ops/maintenance/tickets",
            headers=hdr,
            json={"title": "AC leak", "priority": "LOW"},
        ).json()
        tkt_upd = client.patch(
            f"/api/v1/campus-ops/maintenance/tickets/{tkt['id']}",
            headers=hdr,
            json={"status": "IN_PROGRESS", "priority": "HIGH"},
        )
        assert tkt_upd.status_code == 200
        assert tkt_upd.json()["status"] == "IN_PROGRESS"

        # 6. Placement drive PATCH & application status PATCH
        emplr = client.post(
            "/api/v1/placement/employers", headers=hdr, json={"code": "CO7", "name": "Co7"}
        ).json()
        drv = client.post(
            "/api/v1/placement/drives",
            headers=hdr,
            json={"employer_id": emplr["id"], "title": "Drive 7", "drive_date": "2026-10-01"},
        ).json()
        app = client.post(
            f"/api/v1/placement/drives/{drv['id']}/apply",
            headers=hdr,
            json={"student_user_id": str(stu.id), "cgpa": 8.0},
        ).json()
        st_upd = client.patch(
            f"/api/v1/placement/applications/{app['id']}/status",
            headers=hdr,
            json={"status": "SHORTLISTED"},
        )
        assert st_upd.status_code == 200
        assert st_upd.json()["status"] == "SHORTLISTED"
        drv_upd = client.patch(
            f"/api/v1/placement/drives/{drv['id']}", headers=hdr, json={"is_open": False}
        )
        assert drv_upd.status_code == 200
        assert drv_upd.json()["is_open"] is False

        # Non-existent UUIDs must cleanly return 404
        fake_id = str(uuid.uuid4())
        for url in [
            f"/api/v1/admission/cycles/{fake_id}",
            f"/api/v1/academic/programmes/{fake_id}",
            f"/api/v1/exam/sessions/{fake_id}",
            f"/api/v1/finance/invoices/{fake_id}",
            f"/api/v1/hr/employees/{fake_id}",
            f"/api/v1/system/users/{fake_id}",
        ]:
            assert client.get(url, headers=hdr).status_code == 404


@pytest.mark.django_db(transaction=True)
def test_tier7_query_count_nplus1_check_on_list_endpoints() -> None:
    """Measure SQL query count with 15 rows to flag any N+1 loops (> 8 queries for 15 rows)."""
    inst = Institution.objects.create(code="NP1", name="NPlus1", slug="nplus1")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="np1@np1.edu", password="AuditPassword!123", full_name="NP1", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)

    with TestClient(api) as client:
        hdr = auth_headers(login(client, admin.email, "AuditPassword!123")["access_token"])

        for i in range(15):
            client.post(
                "/api/v1/system/roles", headers=hdr, json={"code": f"R{i}", "name": f"Role {i}"}
            )
            client.post(
                "/api/v1/finance/invoices",
                headers=hdr,
                json={"account_ref": f"s{i}@np1.edu", "total_amount": 1000.0},
            )
            inv_id = client.get("/api/v1/finance/invoices", headers=hdr).json()["items"][0]["id"]
            client.post(
                "/api/v1/finance/payments/record",
                headers=hdr,
                json={"invoice_id": inv_id, "amount": 500.0, "gateway": "OFFLINE"},
            )

        with CaptureQueriesContext(connection) as ctx_roles:
            r_roles = client.get("/api/v1/system/roles", headers=hdr)
        assert r_roles.status_code == 200
        assert (
            len(ctx_roles) <= 10
        ), f"N+1 query spike on GET /system/roles: {len(ctx_roles)} queries for ~18 roles"

        with CaptureQueriesContext(connection) as ctx_inv:
            r_inv = client.get("/api/v1/finance/invoices", headers=hdr)
        assert r_inv.status_code == 200
        assert (
            len(ctx_inv) <= 10
        ), f"N+1 query spike on GET /finance/invoices: {len(ctx_inv)} queries"

        with CaptureQueriesContext(connection) as ctx_pay:
            r_pay = client.get("/api/v1/finance/payments", headers=hdr)
        assert r_pay.status_code == 200
        assert (
            len(ctx_pay) <= 10
        ), f"N+1 query spike on GET /finance/payments: {len(ctx_pay)} queries"
