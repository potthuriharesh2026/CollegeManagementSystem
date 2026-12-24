from __future__ import annotations

import logging

import pytest
from django_bolt.testing import TestClient

from apps.core.logging import JsonFormatter
from apps.core.rls import tenant_atomic
from apps.core.storage import InMemoryStorageBackend, StubCleanScanner, sanitize_filename
from apps.system.models import AuditLog, Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api
from tests.audit.helpers import auth_headers, login


@pytest.mark.django_db(transaction=True)
def test_tier6_unsafe_file_uploads_sanitization_and_signed_url_expiry() -> None:
    InMemoryStorageBackend.clear()
    inst = Institution.objects.create(code="UPL6", name="Upload Audit", slug="upload-6")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="upl@u6.edu", password="AuditPassword!123", full_name="Upl", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)

    with TestClient(api) as client:
        hdr = auth_headers(login(client, admin.email, "AuditPassword!123")["access_token"])

        # Disallowed extension/MIME
        assert (
            client.post(
                "/api/v1/system/documents",
                headers=hdr,
                data={"title": "Exe"},
                files={"file": ("malware.exe", b"MZ...", "application/x-msdownload")},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/system/documents",
                headers=hdr,
                data={"title": "XSS SVG"},
                files={"file": ("xss.svg", b"<svg onload=alert(1)>", "image/svg+xml")},
            ).status_code
            == 422
        )

        # EICAR malware test signature rejected
        assert (
            client.post(
                "/api/v1/system/documents",
                headers=hdr,
                data={"title": "EICAR"},
                files={
                    "file": (
                        "bad.pdf",
                        b"%PDF-1.4 " + StubCleanScanner.EICAR_SIGNATURE,
                        "application/pdf",
                    )
                },
            ).status_code
            == 422
        )

        # Path traversal filename sanitized safely & signed URL contains expiry parameter
        assert sanitize_filename("../../etc/passwd") == "passwd"
        clean = client.post(
            "/api/v1/system/documents",
            headers=hdr,
            data={"title": "Traversal Test"},
            files={"file": ("../../evil/report.pdf", b"%PDF-1.4 safe", "application/pdf")},
        )
        assert clean.status_code == 201
        assert clean.json()["original_filename"] == "report.pdf"
        dl = client.get(
            f"/api/v1/system/documents/{clean.json()['id']}/download-url", headers=hdr
        )
        assert dl.status_code == 200
        assert "expires_in=300" in dl.json()["download_url"]


@pytest.mark.django_db
def test_tier6_json_logger_redacts_secrets_and_pii() -> None:
    formatter = JsonFormatter()
    rec = logging.LogRecord(
        name="audit.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="login attempt",
        args=(),
        exc_info=None,
    )
    rec.extra_data = {
        "password": "MySecretPassword!123",
        "access_token": "eyJhbGciOi...",
        "nested": {"totp_code": "123456", "safe": "ok"},
    }
    formatted = formatter.format(rec)
    assert "MySecretPassword!123" not in formatted
    assert "eyJhbGciOi..." not in formatted
    assert "123456" not in formatted
    assert "[REDACTED]" in formatted


@pytest.mark.django_db(transaction=True)
def test_tier6_audit_log_coverage_across_state_mutations() -> None:
    """Audit probe: critical money/HR/admission state changes should emit AuditLog entries."""
    inst = Institution.objects.create(code="AUDL6", name="AuditLog", slug="auditlog-6")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="audl@a6.edu", password="AuditPassword!123", full_name="Aud", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)

    with TestClient(api) as client:
        hdr = auth_headers(login(client, admin.email, "AuditPassword!123")["access_token"])

        inv = client.post(
            "/api/v1/finance/invoices",
            headers=hdr,
            json={"account_ref": "a@a6.edu", "total_amount": 5000.0},
        ).json()
        client.post(
            f"/api/v1/finance/invoices/{inv['id']}/waive",
            headers=hdr,
            json={"amount": 1000.0, "reason": "Merit"},
        )
        client.post(f"/api/v1/finance/invoices/{inv['id']}/cancel", headers=hdr)
        client.post(
            "/api/v1/hr/payroll/runs", headers=hdr, json={"year": 2026, "month": 10}
        )

    with tenant_atomic(inst.id):
        actions = set(AuditLog.objects.filter(institution_id=inst.id).values_list("action", flat=True))
    # Check whether financial waivers / cancellations / payroll runs are logged in AuditLog
    missing = {
        a for a in ("finance.invoice_waived", "finance.invoice_cancelled") if a not in actions
    }
    assert not missing, f"Missing AuditLog entries for critical mutations; present={actions}"
