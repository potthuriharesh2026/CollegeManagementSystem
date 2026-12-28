from __future__ import annotations

import logging
import uuid
from decimal import Decimal
from typing import ClassVar

import psycopg
import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django_bolt.testing import TestClient

from apps.academic.models import AcademicYear, Course, CourseOffering, Programme, Semester
from apps.admission.models import AdmissionCycle
from apps.core.rls import tenant_atomic
from apps.examination.models import ExamSession, StudentSemesterResult
from apps.examination.services import _resolve_grade
from apps.finance.services import verify_webhook_signature
from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api
from tests.audit.helpers import auth_headers, login, setup_two_tenants


@pytest.mark.django_db(transaction=True)
def test_tier9_cm_app_cannot_update_or_delete_audit_log() -> None:
    """DEF-H3 regression: cm_app role holds INSERT/SELECT only on system_audit_log."""
    db_cfg = settings.DATABASES["default"]
    inst = Institution.objects.create(code="AUDR9", name="Audit Immut", slug="audit-immut-9")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="imm9@t9.edu", password="AuditPassword!123", full_name="Imm9", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    with TestClient(api) as client:
        hdr = auth_headers(login(client, admin.email, "AuditPassword!123")["access_token"])
        client.post(
            "/api/v1/finance/invoices",
            headers=hdr,
            json={"account_ref": "imm@t9.edu", "total_amount": 1000.0},
        )

    with (
        psycopg.connect(
            dbname=db_cfg["NAME"],
            user="cm_app",
            password="cm_app_password",
            host=db_cfg["HOST"],
            port=db_cfg["PORT"],
        ) as conn,
        conn.cursor() as cur,
    ):
        cur.execute("SELECT set_config('app.current_institution_id', %s, false)", [str(inst.id)])
        cur.execute("SELECT id FROM system_audit_log WHERE institution_id = %s", [str(inst.id)])
        row = cur.fetchone()
        assert row is not None
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute(
                "UPDATE system_audit_log SET action = 'tampered' WHERE id = %s",
                [str(row[0])],
            )
        conn.rollback()
        cur.execute("SELECT set_config('app.current_institution_id', %s, false)", [str(inst.id)])
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute("DELETE FROM system_audit_log WHERE id = %s", [str(row[0])])
        conn.rollback()


@pytest.mark.django_db(transaction=True)
def test_tier9_webhook_secret_no_fallback_when_prod_mode(settings) -> None:
    """DEF-H4 regression: verify_webhook_signature refuses SECRET_KEY fallback outside dev/test."""
    settings.DEBUG = False
    settings.TESTING = False
    settings.FINANCE_WEBHOOK_SECRET = ""
    with pytest.raises(ImproperlyConfigured, match="FINANCE_WEBHOOK_SECRET"):
        verify_webhook_signature(b"{}", "abc")


@pytest.mark.django_db(transaction=True)
def test_tier9_st101_db_overflow_fk_and_tenant_atomic_recovery(caplog) -> None:
    """DEF-H5 & DEF-L2 regression: bad inputs return 422/409 RFC 9457 with no 500 or ERROR logs."""
    inst_a, _, admin_a, _, _ = setup_two_tenants("FUZ9")

    with TestClient(api) as client:
        hdr = auth_headers(login(client, admin_a.email, "AuditPassword!123")["access_token"])
        caplog.clear()
        with caplog.at_level(logging.ERROR, logger="django.server"):
            # Unlinked foreign key on exam/marks -> clean 422 instead of IntegrityError 500
            bad_fk = client.post(
                "/api/v1/exam/marks",
                headers=hdr,
                json={
                    "exam_session_id": str(uuid.uuid4()),
                    "course_id": str(uuid.uuid4()),
                    "student_user_id": str(uuid.uuid4()),
                    "internal_marks": 20.0,
                    "external_marks": 50.0,
                },
            )
            assert bad_fk.status_code == 422
            assert bad_fk.headers.get("content-type", "").startswith("application/problem+json")

            # Integer overflow in PositiveSmallIntegerField -> clean 422 instead of DataError 500
            prog = client.post(
                "/api/v1/academic/programmes",
                headers=hdr,
                json={"code": "P-OVF", "name": "Overflow Prog"},
            ).json()
            bad_int = client.patch(
                f"/api/v1/academic/programmes/{prog['id']}",
                headers=hdr,
                json={"duration_years": 9999999999},
            )
            assert bad_int.status_code == 422

            # Numeric overflow in Decimal(6,2) -> clean 422 instead of DataError/TME 500
            yr = AcademicYear.objects.create(
                institution=inst_a,
                code="26",
                name="26",
                start_date="2026-01-01",
                end_date="2026-12-31",
            )
            sem = Semester.objects.create(
                institution=inst_a,
                academic_year=yr,
                code="S1",
                name="S1",
                term_number=1,
                start_date="2026-01-01",
                end_date="2026-06-30",
            )
            crs = Course.objects.create(institution=inst_a, code="C-OVF", title="Course Ovf")
            off = CourseOffering.objects.create(institution=inst_a, semester=sem, course=crs)
            asgn = client.post(
                "/api/v1/teaching/assignments",
                headers=hdr,
                json={
                    "course_offering_id": str(off.id),
                    "title": "HW1",
                    "due_at": "2026-10-01T23:59:00Z",
                    "max_marks": 100.0,
                },
            ).json()
            bad_dec = client.patch(
                f"/api/v1/teaching/assignments/{asgn['id']}",
                headers=hdr,
                json={"max_marks": 9223372036854775807},
            )
            assert bad_dec.status_code == 422

            # Duplicate unique code in tenant_atomic -> 409 Conflict (no TransactionManagementError)
            dup = client.post(
                "/api/v1/academic/programmes",
                headers=hdr,
                json={"code": "P-OVF", "name": "Dup Prog"},
            )
            assert dup.status_code == 409

        # Expected 4xx client errors should not spam django.server ERROR tracebacks
        assert not [
            r for r in caplog.records if r.name == "django.server" and r.levelno >= logging.ERROR
        ]


@pytest.mark.django_db(transaction=True)
def test_tier9_openapi_security_and_whoami_contract() -> None:
    """DEF-M2 & DEF-M3 (ST108) regression: OpenAPI has securitySchemes/4xx and whoami matches."""
    inst = Institution.objects.create(code="OAP9", name="OpenAPI", slug="openapi-9")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="oap9@t9.edu", password="AuditPassword!123", full_name="Oap9", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)

    with TestClient(api) as client:
        hdr = auth_headers(login(client, admin.email, "AuditPassword!123")["access_token"])
        spec = client.get("/docs/openapi.json").json()
        schemes = spec["components"]["securitySchemes"]
        assert "BearerAuth" in schemes
        assert "ApiKeyAuth" in schemes
        assert "WebhookSignature" in schemes

        progs_get = spec["paths"]["/api/v1/academic/programmes"]["get"]
        assert progs_get["security"] == [{"BearerAuth": []}, {"ApiKeyAuth": []}]
        assert "401" in progs_get["responses"]
        assert "403" in progs_get["responses"]

        health_get = spec["paths"]["/health"]["get"]
        assert "security" not in health_get

        # Unsupported HTTP method 501 from Rust core maps to 405 via api_error_formatter
        from django_bolt.error_handlers import BoltError

        from apps.core.errors import api_error_formatter

        class _DummyReq:
            path = "/api/v1/meta"
            headers: ClassVar[dict[str, str]] = {}

        fmt_resp = api_error_formatter(
            BoltError(status=501, kind="not_implemented", detail="Not Implemented"),
            _DummyReq(),
        )
        assert fmt_resp.status_code == 405

        # whoami response must conform strictly to WhoAmIOut schema (institution_id is uuid/null)
        who = client.get("/api/v1/system/api-keys/whoami", headers=hdr)
        assert who.status_code == 200
        body = who.json()
        assert body["auth_type"] == "jwt"
        assert body["institution_id"] == str(inst.id)
        assert isinstance(body["permissions"], list)


@pytest.mark.django_db(transaction=True)
def test_tier9_grading_fractional_enrolment_conflict_and_graduation_hold() -> None:
    """DEF-M3 (_resolve_grade 89.5), DEF-M1 (cross-tenant email), DEF-M4 (FAIL blocks clearance)."""
    assert _resolve_grade(Decimal("89.5")) == ("A+", Decimal("9.0"), True)
    assert _resolve_grade(Decimal("39.5")) == ("F", Decimal("0.0"), False)

    inst_a, _, admin_a, admin_b, viewer_a = setup_two_tenants("GRD9")
    prog_a = Programme.objects.create(institution=inst_a, code="BTECH", name="BTech")
    cyc_a = AdmissionCycle.objects.create(
        institution=inst_a,
        code="CY9",
        name="CY9",
        start_date="2026-01-01",
        end_date="2026-06-01",
    )

    with TestClient(api) as client:
        hdr_a = auth_headers(login(client, admin_a.email, "AuditPassword!123")["access_token"])
        app = client.post(
            "/api/v1/admission/applications",
            headers=hdr_a,
            json={
                "cycle_id": str(cyc_a.id),
                "programme_id": str(prog_a.id),
                "applicant_name": "Cross User",
                "email": admin_b.email,
                "category": "GENERAL",
            },
        ).json()
        enr = client.post(
            f"/api/v1/admission/applications/{app['id']}/enrol",
            headers=hdr_a,
            json={"admission_year": 2026},
        )
        assert enr.status_code == 409

        # Academic FAIL result must block GraduationClearance sync all_cleared
        yr = AcademicYear.objects.create(
            institution=inst_a, code="26", name="26", start_date="2026-01-01", end_date="2026-12-31"
        )
        sem = Semester.objects.create(
            institution=inst_a,
            academic_year=yr,
            code="S1",
            name="S1",
            term_number=1,
            start_date="2026-01-01",
            end_date="2026-06-30",
        )
        with tenant_atomic(inst_a.id):
            sess = ExamSession.objects.create(
                institution=inst_a,
                semester_id=sem.id,
                code="ES9",
                name="ES9",
                start_date="2026-05-01",
                end_date="2026-05-15",
            )
            StudentSemesterResult.objects.create(
                institution=inst_a,
                exam_session=sess,
                student_user_id=viewer_a.id,
                total_credits=Decimal("4.0"),
                earned_credits=Decimal("0.0"),
                sgpa=Decimal("0.00"),
                cgpa=Decimal("0.00"),
                result_status="FAIL",
            )
        clr = client.post(f"/api/v1/graduation/clearances/{viewer_a.id}/sync", headers=hdr_a).json()
        assert clr["all_cleared"] is False

        # DEF-C2: Peer self-service IDOR blocked across remaining modules too
        hdr_v = auth_headers(login(client, viewer_a.email, "AuditPassword!123")["access_token"])

        crs = Course.objects.create(institution=inst_a, code="C-IDOR", title="IDOR")
        off = CourseOffering.objects.create(institution=inst_a, semester=sem, course=crs)
        r_reg = client.post(
            "/api/v1/academic/registrations",
            headers=hdr_v,
            json={"course_offering_id": str(off.id), "student_user_id": str(admin_a.id)},
        )
        assert r_reg.status_code == 403

        r_welf = client.post(
            "/api/v1/student-dev/welfare",
            headers=hdr_v,
            json={
                "student_user_id": str(admin_a.id),
                "scheme_name": "Aid",
                "amount_requested": 100.0,
            },
        )
        assert r_welf.status_code == 403

        r_pref = client.post(
            "/api/v1/communication/preferences",
            headers=hdr_v,
            json={
                "user_id": str(admin_a.id),
                "channel": "EMAIL",
                "category": "FINANCE",
                "is_opted_in": False,
            },
        )
        assert r_pref.status_code == 403
