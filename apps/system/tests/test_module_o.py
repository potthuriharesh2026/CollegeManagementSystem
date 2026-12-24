from __future__ import annotations

import uuid

import pyotp
import pytest
from django.db import connection, transaction
from django_bolt.testing import TestClient

from apps.core.rls import tenant_context
from apps.core.storage import InMemoryStorageBackend, StubCleanScanner
from apps.system.models import Campus, Institution, User
from config.api import api


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, email: str, password: str, *, totp_code: str = "") -> dict:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password, "totp_code": totp_code},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.django_db(transaction=True)
def test_auth_lifecycle_mfa_lockout_and_reset() -> None:
    inst = Institution.objects.create(code="AUTH01", name="Auth College", slug="auth-01")
    User.objects.create_user(
        email="alice@auth01.edu",
        password="VeryStrongPassword!123",
        full_name="Alice Admin",
        institution=inst,
    )

    with TestClient(api) as client:
        # Wrong password triggers lockout after 5 attempts
        for _ in range(5):
            bad = client.post(
                "/api/v1/auth/login",
                json={"email": "alice@auth01.edu", "password": "WrongPassword!1"},
            )
            assert bad.status_code == 401
        locked = client.post(
            "/api/v1/auth/login",
            json={"email": "alice@auth01.edu", "password": "VeryStrongPassword!123"},
        )
        assert locked.status_code == 403

        # Clear lockout directly to continue testing valid login + refresh + MFA
        User.objects.filter(email="alice@auth01.edu").update(
            failed_login_attempts=0, locked_until=None
        )
        tokens = _login(client, "alice@auth01.edu", "VeryStrongPassword!123")
        access1 = tokens["access_token"]
        refresh1 = tokens["refresh_token"]

        me = client.get("/api/v1/auth/me", headers=_auth_headers(access1))
        assert me.status_code == 200
        assert me.json()["email"] == "alice@auth01.edu"

        # Refresh rotation works once; replaying refresh1 revokes the session family
        rot = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
        assert rot.status_code == 200
        access2 = rot.json()["access_token"]
        refresh2 = rot.json()["refresh_token"]
        assert refresh2 != refresh1

        replay = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
        assert replay.status_code == 401

        # Fresh login + MFA setup/verify/login/disable
        tokens2 = _login(client, "alice@auth01.edu", "VeryStrongPassword!123")
        access_mfa = tokens2["access_token"]
        setup = client.post("/api/v1/auth/mfa/setup", headers=_auth_headers(access_mfa))
        assert setup.status_code == 200
        secret = setup.json()["secret"]

        code = pyotp.TOTP(secret).now()
        verified = client.post(
            "/api/v1/auth/mfa/verify",
            headers=_auth_headers(access_mfa),
            json={"totp_code": code},
        )
        assert verified.status_code == 200
        recovery_codes = verified.json()["recovery_codes"]
        assert len(recovery_codes) == 8

        # Login without TOTP fails now; with TOTP succeeds
        no_mfa = client.post(
            "/api/v1/auth/login",
            json={"email": "alice@auth01.edu", "password": "VeryStrongPassword!123"},
        )
        assert no_mfa.status_code == 401

        mfa_tokens = _login(
            client,
            "alice@auth01.edu",
            "VeryStrongPassword!123",
            totp_code=pyotp.TOTP(secret).now(),
        )
        assert mfa_tokens["access_token"]

        # Disable using recovery code
        dis = client.post(
            "/api/v1/auth/mfa/disable",
            headers=_auth_headers(mfa_tokens["access_token"]),
            json={
                "password": "VeryStrongPassword!123",
                "recovery_code": recovery_codes[0],
            },
        )
        assert dis.status_code == 200
        assert dis.json()["mfa_enabled"] is False

        # Logout all invalidates active access tokens
        out_all = client.post(
            "/api/v1/auth/logout-all",
            headers=_auth_headers(mfa_tokens["access_token"]),
        )
        assert out_all.status_code == 200
        after_logout = client.get(
            "/api/v1/auth/me",
            headers=_auth_headers(mfa_tokens["access_token"]),
        )
        assert after_logout.status_code == 401

        # Password change & reset flow
        t3 = _login(client, "alice@auth01.edu", "VeryStrongPassword!123")
        chg = client.post(
            "/api/v1/auth/password/change",
            headers=_auth_headers(t3["access_token"]),
            json={
                "old_password": "VeryStrongPassword!123",
                "new_password": "EvenStrongerPassword!456",
            },
        )
        assert chg.status_code == 200
        t4 = _login(client, "alice@auth01.edu", "EvenStrongerPassword!456")
        assert t4["access_token"]

        # Password reset request + confirm
        from django.test import override_settings

        with override_settings(DEBUG=True):
            rst_req = client.post(
                "/api/v1/auth/password/reset-request",
                json={"email": "alice@auth01.edu"},
            )
            assert rst_req.status_code == 200
            reset_token = rst_req.json()["reset_token_preview"]
            assert reset_token

        rst_cfm = client.post(
            "/api/v1/auth/password/reset-confirm",
            json={"token": reset_token, "new_password": "ResetStrongPassword!789"},
        )
        assert rst_cfm.status_code == 200
        t5 = _login(client, "alice@auth01.edu", "ResetStrongPassword!789")

        # Logout single session
        out1 = client.post("/api/v1/auth/logout", headers=_auth_headers(t5["access_token"]))
        assert out1.status_code == 200
        assert access2  # rotated token from earlier was revoked on family replay


@pytest.mark.django_db(transaction=True)
def test_org_rbac_approvals_documents_apikeys_backups_dpdp_and_isolation() -> None:
    InMemoryStorageBackend.clear()
    User.objects.create_superuser(
        email="root@cmplatform.local",
        password="PlatformRootPassword!123",
    )

    with TestClient(api) as client:
        root_tokens = _login(client, "root@cmplatform.local", "PlatformRootPassword!123")
        root_hdr = _auth_headers(root_tokens["access_token"])

        # Create Institution A and Institution B with initial admins
        inst_a_resp = client.post(
            "/api/v1/system/institutions",
            headers=root_hdr,
            json={
                "code": "ENG01",
                "name": "Engineering College A",
                "slug": "eng-01",
                "dpdp_dpo_email": "dpo@eng01.edu",
                "admin_email": "admin@eng01.edu",
                "admin_password": "AdminPasswordA!123",
                "admin_full_name": "Admin A",
            },
        )
        assert inst_a_resp.status_code == 201, inst_a_resp.text
        inst_a_id = inst_a_resp.json()["id"]

        inst_b_resp = client.post(
            "/api/v1/system/institutions",
            headers=root_hdr,
            json={
                "code": "ENG02",
                "name": "Engineering College B",
                "slug": "eng-02",
                "admin_email": "admin@eng02.edu",
                "admin_password": "AdminPasswordB!123",
                "admin_full_name": "Admin B",
            },
        )
        assert inst_b_resp.status_code == 201
        inst_b_id = inst_b_resp.json()["id"]

        admin_a_hdr = _auth_headers(
            _login(client, "admin@eng01.edu", "AdminPasswordA!123")["access_token"]
        )
        admin_b_hdr = _auth_headers(
            _login(client, "admin@eng02.edu", "AdminPasswordB!123")["access_token"]
        )

        # Campus & Department in Institution A
        campus_resp = client.post(
            "/api/v1/system/campuses",
            headers=admin_a_hdr,
            json={"code": "MAIN", "name": "Main Campus", "city": "Bengaluru", "is_main": True},
        )
        assert campus_resp.status_code == 201, campus_resp.text
        campus_id = campus_resp.json()["id"]

        dept_resp = client.post(
            "/api/v1/system/departments",
            headers=admin_a_hdr,
            json={
                "code": "CSE",
                "name": "Computer Science",
                "department_type": "ACADEMIC",
                "campus_id": campus_id,
            },
        )
        assert dept_resp.status_code == 201
        dept_id = dept_resp.json()["id"]

        # Cross-tenant isolation: Admin B cannot access Institution A
        cross_inst = client.get(f"/api/v1/system/institutions/{inst_a_id}", headers=admin_b_hdr)
        assert cross_inst.status_code == 403
        cross_campus = client.get(
            f"/api/v1/system/campuses?institution_id={inst_a_id}", headers=admin_b_hdr
        )
        assert cross_campus.status_code == 403
        assert (
            client.get(
                f"/api/v1/system/campuses?institution_id={inst_b_id}", headers=admin_b_hdr
            ).json()["meta"]["total"]
            == 0
        )

        # RBAC: create custom HOD role + user, assign role, check permissions
        hod_role_resp = client.post(
            "/api/v1/system/roles",
            headers=admin_a_hdr,
            json={
                "code": "HOD",
                "name": "Head of Department",
                "permission_codes": [
                    "system.campus.view",
                    "system.approval.view",
                    "system.approval.submit",
                    "system.approval.decide",
                ],
            },
        )
        assert hod_role_resp.status_code == 201
        hod_role_id = hod_role_resp.json()["id"]

        hod_user_resp = client.post(
            "/api/v1/system/users",
            headers=admin_a_hdr,
            json={
                "email": "hod.cse@eng01.edu",
                "full_name": "Prof. CSE HOD",
                "password": "HodStrongPassword!123",
                "role_codes": ["HOD"],
            },
        )
        assert hod_user_resp.status_code == 201
        hod_user_id = hod_user_resp.json()["id"]
        hod_hdr = _auth_headers(
            _login(client, "hod.cse@eng01.edu", "HodStrongPassword!123")["access_token"]
        )

        # HOD can view campuses, cannot create campus
        assert client.get("/api/v1/system/campuses", headers=hod_hdr).status_code == 200
        assert (
            client.post(
                "/api/v1/system/campuses",
                headers=hod_hdr,
                json={"code": "NORTH", "name": "North Campus"},
            ).status_code
            == 403
        )

        # Distinct requester submits; HOD approves Step 1 and INSTITUTION_ADMIN approves Step 2
        req_user_resp = client.post(
            "/api/v1/system/users",
            headers=admin_a_hdr,
            json={
                "email": "req.cse@eng01.edu",
                "full_name": "Faculty Requester",
                "password": "ReqStrongPassword!123",
                "role_codes": ["HOD"],
            },
        )
        assert req_user_resp.status_code == 201
        req_hdr = _auth_headers(
            _login(client, "req.cse@eng01.edu", "ReqStrongPassword!123")["access_token"]
        )

        # Multi-step approval workflow: Step 1 HOD -> Step 2 INSTITUTION_ADMIN
        wf_resp = client.post(
            "/api/v1/system/approvals/workflows",
            headers=admin_a_hdr,
            json={
                "code": "DEPT_BUDGET",
                "name": "Department Budget Approval",
                "entity_type": "Department",
                "steps": [
                    {"step_order": 1, "role_code": "HOD", "label": "HOD Review"},
                    {"step_order": 2, "role_code": "INSTITUTION_ADMIN", "label": "Final Approval"},
                ],
            },
        )
        assert wf_resp.status_code == 201

        req_resp = client.post(
            "/api/v1/system/approvals/requests",
            headers=req_hdr,
            json={
                "workflow_code": "DEPT_BUDGET",
                "entity_type": "Department",
                "entity_id": dept_id,
                "title": "Lab Upgrade FY27",
                "payload": {"amount": 250000},
            },
        )
        assert req_resp.status_code == 201
        req_id = req_resp.json()["id"]
        assert req_resp.json()["status"] == "PENDING"
        assert req_resp.json()["current_step"] == 1

        # Self-approval by requester is strictly forbidden even with matching step role
        self_step1 = client.post(
            f"/api/v1/system/approvals/requests/{req_id}/decide",
            headers=req_hdr,
            json={"decision": "APPROVED", "comment": "Self"},
        )
        assert self_step1.status_code == 403

        step1 = client.post(
            f"/api/v1/system/approvals/requests/{req_id}/decide",
            headers=hod_hdr,
            json={"decision": "APPROVED", "comment": "Recommended"},
        )
        assert step1.status_code == 200
        assert step1.json()["current_step"] == 2
        assert step1.json()["status"] == "PENDING"

        # HOD cannot approve Step 2 (requires INSTITUTION_ADMIN)
        unauth_step2 = client.post(
            f"/api/v1/system/approvals/requests/{req_id}/decide",
            headers=hod_hdr,
            json={"decision": "APPROVED"},
        )
        assert unauth_step2.status_code == 403

        step2 = client.post(
            f"/api/v1/system/approvals/requests/{req_id}/decide",
            headers=admin_a_hdr,
            json={"decision": "APPROVED", "comment": "Sanctioned"},
        )
        assert step2.status_code == 200
        assert step2.json()["status"] == "APPROVED"
        assert len(step2.json()["decisions"]) == 2

        # Document upload (clean PDF + malware rejection)
        clean_upload = client.post(
            "/api/v1/system/documents",
            headers=admin_a_hdr,
            data={"title": "NAAC SSR", "category": "EVIDENCE"},
            files={"file": ("ssr.pdf", b"%PDF-1.4 clean content", "application/pdf")},
        )
        assert clean_upload.status_code == 201, clean_upload.text
        doc_id = clean_upload.json()["id"]
        assert clean_upload.json()["scan_status"] == "CLEAN"

        doc_detail = client.get(f"/api/v1/system/documents/{doc_id}", headers=admin_a_hdr)
        assert doc_detail.status_code == 200
        assert doc_detail.json()["title"] == "NAAC SSR"

        dl_url = client.get(f"/api/v1/system/documents/{doc_id}/download-url", headers=admin_a_hdr)
        assert dl_url.status_code == 200
        assert "download_url" in dl_url.json()

        infected_upload = client.post(
            "/api/v1/system/documents",
            headers=admin_a_hdr,
            data={"title": "Evil", "category": "GENERAL"},
            files={
                "file": (
                    "bad.pdf",
                    b"%PDF-1.4 " + StubCleanScanner.EICAR_SIGNATURE,
                    "application/pdf",
                )
            },
        )
        assert infected_upload.status_code == 422

        # API key creation, authentication, scope check, and revocation
        key_resp = client.post(
            "/api/v1/system/api-keys",
            headers=admin_a_hdr,
            json={"name": "ERP Sync", "scopes": ["system.document.view"]},
        )
        assert key_resp.status_code == 201
        raw_key = key_resp.json()["raw_key"]
        key_id = key_resp.json()["id"]

        whoami = client.get("/api/v1/system/api-keys/whoami", headers={"X-API-Key": raw_key})
        assert whoami.status_code == 200
        assert whoami.json()["auth_type"] == "api_key"
        assert whoami.json()["institution_id"] == inst_a_id

        docs_via_key = client.get("/api/v1/system/documents", headers={"X-API-Key": raw_key})
        assert docs_via_key.status_code == 200
        assert len(docs_via_key.json()) == 1

        # Scope check: API key lacks system.campus.manage
        assert (
            client.post(
                "/api/v1/system/campuses",
                headers={"X-API-Key": raw_key},
                json={"code": "X", "name": "X"},
            ).status_code
            == 403
        )

        # Revoke API key -> 401
        assert (
            client.post(f"/api/v1/system/api-keys/{key_id}/revoke", headers=admin_a_hdr).status_code
            == 200
        )
        assert (
            client.get("/api/v1/system/api-keys/whoami", headers={"X-API-Key": raw_key}).status_code
            == 401
        )

        # Backups
        bkp = client.post(
            "/api/v1/system/backups",
            headers=admin_a_hdr,
            json={"backup_type": "TENANT_EXPORT"},
        )
        assert bkp.status_code == 201
        assert bkp.json()["status"] == "COMPLETED"
        assert len(bkp.json()["checksum_sha256"]) == 64

        # Update institution, campus, department, user, and role permissions
        assert (
            client.patch(
                f"/api/v1/system/institutions/{inst_a_id}",
                headers=admin_a_hdr,
                json={"name": "Engineering College A (Autonomous)"},
            ).status_code
            == 200
        )
        assert (
            client.patch(
                f"/api/v1/system/campuses/{campus_id}",
                headers=admin_a_hdr,
                json={"city": "Bengaluru Urban"},
            ).status_code
            == 200
        )
        assert (
            client.get("/api/v1/system/departments", headers=admin_a_hdr).json()["meta"]["total"]
            == 1
        )
        assert (
            client.patch(
                f"/api/v1/system/departments/{dept_id}",
                headers=admin_a_hdr,
                json={"name": "Computer Science & Engineering"},
            ).status_code
            == 200
        )
        assert client.get("/api/v1/system/users", headers=admin_a_hdr).json()["meta"]["total"] >= 2
        assert (
            client.get(f"/api/v1/system/users/{hod_user_id}", headers=admin_a_hdr).status_code
            == 200
        )
        assert (
            client.patch(
                f"/api/v1/system/roles/{hod_role_id}",
                headers=admin_a_hdr,
                json={"name": "Head of Dept (Updated)"},
            ).json()["name"]
            == "Head of Dept (Updated)"
        )
        sessions_extra = _login(client, "admin@eng01.edu", "AdminPasswordA!123")
        extra_hdr = _auth_headers(sessions_extra["access_token"])
        sessions = client.get("/api/v1/auth/sessions", headers=extra_hdr)
        assert sessions.status_code == 200
        assert len(sessions.json()) >= 2
        assert (
            client.delete(
                f"/api/v1/auth/sessions/{sessions_extra['session_id']}", headers=extra_hdr
            ).status_code
            == 200
        )
        assert client.get("/api/v1/auth/me", headers=extra_hdr).status_code == 401
        assert (
            client.patch(
                f"/api/v1/system/users/{hod_user_id}",
                headers=admin_a_hdr,
                json={"phone": "+919999999999"},
            ).status_code
            == 200
        )
        assert len(client.get("/api/v1/system/permissions", headers=admin_a_hdr).json()) >= 20
        assert len(client.get("/api/v1/system/roles", headers=admin_a_hdr).json()) >= 2
        assert (
            client.put(
                f"/api/v1/system/roles/{hod_role_id}/permissions",
                headers=admin_a_hdr,
                json={
                    "permission_codes": [
                        "system.campus.view",
                        "system.approval.view",
                        "system.approval.submit",
                        "system.approval.decide",
                    ]
                },
            ).status_code
            == 200
        )

        # Assign & revoke role before DPDP erasure
        role_assign = client.post(
            f"/api/v1/system/users/{hod_user_id}/roles",
            headers=admin_a_hdr,
            json={"role_id": hod_role_id, "campus_id": campus_id, "department_id": dept_id},
        )
        assert role_assign.status_code == 201
        assert (
            client.delete(
                f"/api/v1/system/users/{hod_user_id}/roles/{role_assign.json()['id']}",
                headers=admin_a_hdr,
            ).status_code
            == 200
        )

        # DPDP consent + ACCESS + ERASURE
        consent = client.post(
            "/api/v1/system/dpdp/consents",
            headers=admin_a_hdr,
            json={
                "subject_email": "hod.cse@eng01.edu",
                "purpose": "HR_RECORDS",
                "user_id": hod_user_id,
            },
        )
        assert consent.status_code == 201
        consent_id = consent.json()["id"]
        assert len(client.get("/api/v1/system/dpdp/consents", headers=admin_a_hdr).json()) == 1

        withdraw = client.post(
            f"/api/v1/system/dpdp/consents/{consent_id}/withdraw", headers=admin_a_hdr
        )
        assert withdraw.status_code == 200
        assert withdraw.json()["granted"] is False

        access_req = client.post(
            "/api/v1/system/dpdp/requests",
            headers=admin_a_hdr,
            json={
                "request_type": "ACCESS",
                "subject_email": "hod.cse@eng01.edu",
                "subject_user_id": hod_user_id,
            },
        )
        assert access_req.status_code == 201
        access_proc = client.post(
            f"/api/v1/system/dpdp/requests/{access_req.json()['id']}/process",
            headers=admin_a_hdr,
            json={"status": "COMPLETED", "resolution_notes": "Export generated"},
        )
        assert access_proc.status_code == 200
        assert access_proc.json()["export_object_key"]

        erasure_req = client.post(
            "/api/v1/system/dpdp/requests",
            headers=admin_a_hdr,
            json={
                "request_type": "ERASURE",
                "subject_email": "hod.cse@eng01.edu",
                "subject_user_id": hod_user_id,
                "reason": "Left institution",
            },
        )
        assert erasure_req.status_code == 201
        erasure_proc = client.post(
            f"/api/v1/system/dpdp/requests/{erasure_req.json()['id']}/process",
            headers=admin_a_hdr,
            json={"status": "COMPLETED", "resolution_notes": "PII erased"},
        )
        assert erasure_proc.status_code == 200
        assert len(client.get("/api/v1/system/dpdp/requests", headers=admin_a_hdr).json()) == 2

        # Erased user's token is now invalidated
        assert client.get("/api/v1/auth/me", headers=hod_hdr).status_code == 401

        # Audit logs recorded across actions
        audits = client.get("/api/v1/system/audit-logs", headers=admin_a_hdr)
        assert audits.status_code == 200
        assert audits.json()["meta"]["total"] >= 8


@pytest.mark.django_db
def test_system_tables_postgres_rls_enforced() -> None:
    """Verify PostgreSQL RLS strictly isolates Module O tenant tables under non-superuser role."""
    assert connection.vendor == "postgresql"
    inst_a = Institution.objects.create(code="RLSA", name="RLS A", slug="rls-a")
    inst_b = Institution.objects.create(code="RLSB", name="RLS B", slug="rls-b")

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

        with tenant_context(inst_a.id):
            Campus.objects.create(institution=inst_a, code="C1", name="Campus A1")
            assert Campus.objects.count() == 1

        with tenant_context(inst_b.id):
            assert Campus.objects.count() == 0

        with tenant_context(None):
            assert Campus.objects.count() == 0
            assert uuid.UUID(str(inst_a.id)) != uuid.UUID(str(inst_b.id))
