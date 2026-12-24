from __future__ import annotations

import uuid

import pytest
from django_bolt.testing import TestClient

from config.api import api
from tests.audit.helpers import auth_headers, login, setup_two_tenants


@pytest.mark.django_db(transaction=True)
def test_tier3_rbac_403_matrix_for_readonly_viewer_and_non_superadmin() -> None:
    inst_a, _, admin_a, _, viewer_a = setup_two_tenants("RBAC3")

    with TestClient(api) as client:
        hdr_v = auth_headers(login(client, viewer_a.email, "AuditPassword!123")["access_token"])
        hdr_a = auth_headers(login(client, admin_a.email, "AuditPassword!123")["access_token"])

        # Non-platform-admin must get 403 on POST /system/institutions
        assert (
            client.post(
                "/api/v1/system/institutions",
                headers=hdr_a,
                json={"code": "NEWINST", "name": "New", "slug": "new-inst"},
            ).status_code
            == 403
        )

        # Viewer (only *.view permissions) must get 403 on all *.manage write endpoints
        manage_probes = [
            ("POST", "/api/v1/system/campuses", {"code": "C2", "name": "C2"}),
            (
                "POST",
                "/api/v1/system/users",
                {"email": "x@rbac.edu", "full_name": "X", "password": "VeryStrongPassword!123"},
            ),
            ("POST", "/api/v1/system/roles", {"code": "R2", "name": "R2"}),
            ("POST", "/api/v1/system/api-keys", {"name": "K2", "scopes": []}),
            ("POST", "/api/v1/system/backups", {"backup_type": "FULL"}),
            (
                "POST",
                "/api/v1/communication/templates",
                {"code": "T1", "name": "T1", "channel": "EMAIL", "body_template": "Hi"},
            ),
            ("POST", "/api/v1/academic/programmes", {"code": "P2", "name": "P2"}),
            (
                "POST",
                "/api/v1/admission/cycles",
                {
                    "code": "C2",
                    "name": "C2",
                    "academic_year": "2026",
                    "start_date": "2026-01-01",
                    "end_date": "2026-05-01",
                },
            ),
            ("POST", "/api/v1/finance/fee-heads", {"code": "FH2", "name": "FH2"}),
            (
                "POST",
                "/api/v1/hr/employees",
                {
                    "employee_code": "E2",
                    "full_name": "E2",
                    "email": "e2@r.edu",
                    "designation": "Prof",
                    "date_of_joining": "2026-01-01",
                    "base_salary": 1000.0,
                },
            ),
            ("POST", "/api/v1/campus-ops/facilities", {"code": "F2", "name": "F2"}),
            (
                "POST",
                "/api/v1/placement/employers",
                {"code": "EMP2", "name": "Emp 2"},
            ),
            (
                "POST",
                "/api/v1/research/patents",
                {
                    "application_number": "PAT2",
                    "title": "Pat",
                    "inventors": ["A"],
                    "filing_date": "2026-01-01",
                },
            ),
            (
                "POST",
                "/api/v1/graduation/convocations",
                {"code": "CONV2", "name": "Conv", "ceremony_date": "2027-01-01"},
            ),
            (
                "POST",
                "/api/v1/alumni/events",
                {"title": "Meet", "event_date": "2027-01-01"},
            ),
            (
                "POST",
                "/api/v1/accreditation/cycles",
                {"framework": "NAAC", "code": "ACC2", "title": "Cycle 2"},
            ),
        ]
        for method, url, body in manage_probes:
            r = client.request(method, url, headers=hdr_v, json=body)
            assert r.status_code == 403, f"Expected 403 for {method} {url}, got {r.status_code}"


@pytest.mark.django_db(transaction=True)
def test_tier3_field_level_masking_and_mass_assignment() -> None:
    inst_a, _, admin_a, _, viewer_a = setup_two_tenants("FLD3")

    with TestClient(api) as client:
        hdr_a = auth_headers(login(client, admin_a.email, "AuditPassword!123")["access_token"])
        hdr_v = auth_headers(login(client, viewer_a.email, "AuditPassword!123")["access_token"])

        # Seed Quiz & Counselling session
        prog = client.post(
            "/api/v1/academic/programmes",
            headers=hdr_a,
            json={"code": "P-F", "name": "Prog F"},
        ).json()
        yr = client.post(
            "/api/v1/academic/years",
            headers=hdr_a,
            json={
                "code": "2026",
                "name": "2026",
                "start_date": "2026-01-01",
                "end_date": "2026-12-31",
            },
        ).json()
        sem = client.post(
            "/api/v1/academic/semesters",
            headers=hdr_a,
            json={
                "academic_year_id": yr["id"],
                "code": "S1",
                "name": "Sem 1",
                "term_number": 1,
                "start_date": "2026-01-01",
                "end_date": "2026-06-30",
            },
        ).json()
        crs = client.post(
            "/api/v1/academic/courses",
            headers=hdr_a,
            json={"code": "CS-F", "title": "CS F"},
        ).json()
        off = client.post(
            "/api/v1/academic/offerings",
            headers=hdr_a,
            json={"semester_id": sem["id"], "course_id": crs["id"]},
        ).json()
        qz = client.post(
            "/api/v1/teaching/quizzes",
            headers=hdr_a,
            json={
                "course_offering_id": off["id"],
                "title": "Secret Key Quiz",
                "questions": [{"q": "1+1?", "options": ["1", "2"], "correct": 1}],
            },
        ).json()

        # Viewer without tl.manage must NOT see answer key
        qz_detail_v = client.get(f"/api/v1/teaching/quizzes/{qz['id']}", headers=hdr_v)
        assert qz_detail_v.status_code == 200
        assert "correct" not in qz_detail_v.json()["questions"][0]

        # Counselling confidential_notes masked for viewer without student_dev.manage
        cs = client.post(
            "/api/v1/student-dev/counselling",
            headers=hdr_a,
            json={
                "student_user_id": str(viewer_a.id),
                "counsellor_user_id": str(admin_a.id),
                "scheduled_at": "2026-09-01T10:00:00Z",
                "topic": "Career",
            },
        ).json()
        client.patch(
            f"/api/v1/student-dev/counselling/{cs['id']}",
            headers=hdr_a,
            json={"confidential_notes": "PRIVATE MEDICAL CONTEXT"},
        )
        cs_v = client.get("/api/v1/student-dev/counselling", headers=hdr_v).json()
        assert cs_v[0]["confidential_notes"] == ""

        # Mass assignment attempt on user creation (`is_platform_admin` not in UserCreateIn)
        u_resp = client.post(
            "/api/v1/system/users",
            headers=hdr_a,
            json={
                "email": "mass@fld.edu",
                "full_name": "Mass User",
                "password": "VeryStrongPassword!123",
                "is_platform_admin": True,
                "token_version": 99,
            },
        )
        # Either rejected (422) OR ignored (`is_platform_admin` remains False)
        if u_resp.status_code == 201:
            assert u_resp.json()["is_platform_admin"] is False
        else:
            assert u_resp.status_code == 422


@pytest.mark.django_db(transaction=True)
def test_tier3_idor_victim_impersonation_on_view_gated_post_routes() -> None:
    """Audit probe: can Viewer A submit HR leave / Welfare / Placement apply for Admin A's UUID?"""
    inst_a, _, admin_a, _, viewer_a = setup_two_tenants("IDOR3")

    with TestClient(api) as client:
        hdr_a = auth_headers(login(client, admin_a.email, "AuditPassword!123")["access_token"])
        hdr_v = auth_headers(login(client, viewer_a.email, "AuditPassword!123")["access_token"])

        emp_admin = client.post(
            "/api/v1/hr/employees",
            headers=hdr_a,
            json={
                "employee_code": "EMP-ADM",
                "full_name": "Admin Emp",
                "email": admin_a.email,
                "designation": "Dean",
                "date_of_joining": "2026-01-01",
                "base_salary": 90000.0,
                "user_id": str(admin_a.id),
            },
        ).json()
        lt = client.post(
            "/api/v1/hr/leave-types",
            headers=hdr_a,
            json={"code": "CL", "name": "Casual Leave", "annual_quota_days": 10.0},
        ).json()

        # Viewer A tries to apply leave on behalf of Admin A's employee record
        idor_leave = client.post(
            "/api/v1/hr/leave-requests",
            headers=hdr_v,
            json={
                "employee_id": emp_admin["id"],
                "leave_type_id": lt["id"],
                "start_date": "2026-09-10",
                "end_date": "2026-09-11",
                "reason": "Impersonated leave",
            },
        )
        assert idor_leave.status_code in (401, 403), (
            f"IDOR vulnerability: VIEWER submitted leave for another user ({idor_leave.status_code})"
        )


@pytest.mark.django_db(transaction=True)
def test_tier3_approval_self_approval_and_validation_boundaries() -> None:
    inst_a, _, admin_a, _, viewer_a = setup_two_tenants("VAL3")

    with TestClient(api) as client:
        hdr_a = auth_headers(login(client, admin_a.email, "AuditPassword!123")["access_token"])

        # Setup self-approval test: platform/institution admin submits request and tries to approve own request
        wf = client.post(
            "/api/v1/system/approvals/workflows",
            headers=hdr_a,
            json={
                "code": "WF-SELF",
                "name": "Self Test",
                "entity_type": "Generic",
                "steps": [{"step_order": 1, "role_code": "INSTITUTION_ADMIN", "label": "S1"}],
            },
        )
        assert wf.status_code == 201
        req = client.post(
            "/api/v1/system/approvals/requests",
            headers=hdr_a,
            json={
                "workflow_code": "WF-SELF",
                "entity_type": "Generic",
                "entity_id": str(uuid.uuid4()),
                "title": "Self approve test",
            },
        ).json()
        self_dec = client.post(
            f"/api/v1/system/approvals/requests/{req['id']}/decide",
            headers=hdr_a,
            json={"decision": "APPROVED"},
        )
        assert self_dec.status_code == 403

        # Boundary & SQLi / validation tests
        assert (
            client.post(
                "/api/v1/finance/invoices",
                headers=hdr_a,
                json={"account_ref": "bad@val.edu", "total_amount": -500.0},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/hr/payroll/runs",
                headers=hdr_a,
                json={"year": 2026, "month": 13},
            ).status_code
            == 422
        )
        # SQL injection probe in search query param must execute parameterized safely
        sqli = client.get(
            "/api/v1/hr/employees?search=' OR 1=1 --",
            headers=hdr_a,
        )
        assert sqli.status_code == 200
        assert sqli.json()["meta"]["total"] == 0
        # Oversized / missing payload fields return 422 RFC 9457
        missing = client.post("/api/v1/academic/programmes", headers=hdr_a, json={})
        assert missing.status_code == 422
        assert missing.headers.get("content-type", "").startswith("application/problem+json")
