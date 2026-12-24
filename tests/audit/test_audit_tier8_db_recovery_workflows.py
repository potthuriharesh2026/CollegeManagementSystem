from __future__ import annotations

import uuid
from decimal import Decimal
from unittest.mock import patch

import psycopg
import pytest
from django.conf import settings
from django.core.management import call_command
from django.db import connections
from django_bolt.testing import TestClient

from apps.academic.models import AcademicYear, Course, CourseOffering, Programme, Semester
from apps.admission.models import AdmissionCycle
from apps.communication.adapters import RecordingChannelAdapter
from apps.communication.models import NotificationMessage
from apps.core.idempotency import compute_request_hash
from apps.core.rls import tenant_atomic
from apps.examination.services import _resolve_grade
from apps.finance.models import FeeInvoice, JournalEntry
from apps.system.models import BackupJob, Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api
from tests.audit.helpers import auth_headers, login


@pytest.mark.django_db
def test_tier8_unit_business_rules_and_hashing() -> None:
    assert _resolve_grade(Decimal("95")) == ("O", Decimal("10.0"), True)
    assert _resolve_grade(Decimal("80")) == ("A+", Decimal("9.0"), True)
    assert _resolve_grade(Decimal("40")) == ("C", Decimal("5.0"), True)
    assert _resolve_grade(Decimal("39")) == ("F", Decimal("0.0"), False)
    h1 = compute_request_hash({"b": 2, "a": 1})
    h2 = compute_request_hash({"a": 1, "b": 2})
    assert h1 == h2


@pytest.mark.django_db(transaction=True)
def test_tier8_transaction_rollback_atomicity() -> None:
    inst = Institution.objects.create(code="TX8", name="Rollback Inst", slug="tx-8")
    before = 0
    with tenant_atomic(inst.id):
        before = FeeInvoice.objects.filter(institution_id=inst.id).count()

    with pytest.raises(RuntimeError, match="forced rollback"):
        with tenant_atomic(inst.id):
            from apps.finance.models import StudentFeeAccount

            acct = StudentFeeAccount.objects.create(
                institution_id=inst.id, account_ref="tx8@tx.edu"
            )
            FeeInvoice.objects.create(
                institution_id=inst.id,
                invoice_number="INV-TX8",
                fee_account=acct,
                total_amount=Decimal("500.00"),
            )
            raise RuntimeError("forced rollback")

    with tenant_atomic(inst.id):
        assert FeeInvoice.objects.filter(institution_id=inst.id).count() == before


@pytest.mark.django_db(transaction=True)
def test_tier8_database_migrations_from_empty_and_rollback() -> None:
    """Create clean empty PostgreSQL DB, migrate 0->head in subprocess, verify RLS, test reverse+forward."""
    import os
    import subprocess
    import sys

    db_cfg = settings.DATABASES["default"]
    scratch_db = "cmbackend_mig_audit"
    admin_conn_kwargs = {
        "dbname": "postgres",
        "user": db_cfg["USER"],
        "password": db_cfg["PASSWORD"],
        "host": db_cfg["HOST"],
        "port": db_cfg["PORT"],
        "autocommit": True,
    }
    with psycopg.connect(**admin_conn_kwargs) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()",
                [scratch_db],
            )
            cur.execute(f"DROP DATABASE IF EXISTS {scratch_db}")
            cur.execute(f"CREATE DATABASE {scratch_db}")

    env = dict(os.environ)
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
    env["POSTGRES_DB"] = scratch_db
    env["POSTGRES_USER"] = str(db_cfg["USER"])
    env["POSTGRES_PASSWORD"] = str(db_cfg["PASSWORD"])
    env["POSTGRES_HOST"] = str(db_cfg["HOST"])
    env["POSTGRES_PORT"] = str(db_cfg["PORT"])

    try:
        res_up = subprocess.run(
            [sys.executable, "manage.py", "migrate", "--noinput"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_up.returncode == 0, f"migrate 0->head failed: {res_up.stderr or res_up.stdout}"

        with psycopg.connect(
            dbname=scratch_db,
            user=db_cfg["USER"],
            password=db_cfg["PASSWORD"],
            host=db_cfg["HOST"],
            port=db_cfg["PORT"],
        ) as mig_conn:
            with mig_conn.cursor() as cur:
                cur.execute(
                    "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = ANY(%s)",
                    [["admission_seat_matrix", "academic_course_prerequisite", "exam_revaluation_request", "system_audit_log"]],
                )
                rows = cur.fetchall()
                assert len(rows) == 4
                assert all(r[1] and r[2] for r in rows)

        res_down = subprocess.run(
            [sys.executable, "manage.py", "migrate", "examination", "0002_examination_rls_policies", "--noinput"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_down.returncode == 0, f"rollback failed: {res_down.stderr or res_down.stdout}"

        res_reup = subprocess.run(
            [sys.executable, "manage.py", "migrate", "examination", "--noinput"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_reup.returncode == 0, f"re-migrate failed: {res_reup.stderr or res_reup.stdout}"
    finally:
        with psycopg.connect(**admin_conn_kwargs) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()",
                    [scratch_db],
                )
                cur.execute(f"DROP DATABASE IF EXISTS {scratch_db}")


@pytest.mark.django_db(transaction=True)
def test_tier8_recovery_redis_outage_notification_retries_and_backup_integrity() -> None:
    RecordingChannelAdapter.clear()
    inst = Institution.objects.create(code="REC8", name="Recovery Inst", slug="rec-8")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="rec@rec8.edu", password="AuditPassword!123", full_name="Rec", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)

    with TestClient(api) as client:
        # 1. Redis outage -> /ready returns unhealthy without exposing secrets or 500 traceback
        with patch("config.api.redis.Redis.from_url", side_effect=OSError("redis down")):
            ready = client.get("/ready")
            assert ready.status_code in (200, 503)
            body = ready.json()
            assert body["checks"]["check_redis"]["healthy"] is False
            assert "password" not in ready.text.lower()

        # 2. Job retry failure backoff & recovery
        hdr = auth_headers(login(client, admin.email, "AuditPassword!123")["access_token"])
        RecordingChannelAdapter.failing_recipients.add("outage@rec8.edu")
        m1 = client.post(
            "/api/v1/communication/notifications/send",
            headers=hdr,
            json={"channel": "SMS", "recipient_address": "outage@rec8.edu", "body": "Retry test"},
        ).json()
        assert m1["status"] == "QUEUED"
        assert m1["attempts"] == 1
        # Two more failing retries exhaust max_attempts=3 -> FAILED
        client.post(f"/api/v1/communication/notifications/{m1['id']}/retry", headers=hdr)
        client.post(f"/api/v1/communication/notifications/{m1['id']}/retry", headers=hdr)
        with tenant_atomic(inst.id):
            assert NotificationMessage.objects.get(id=m1["id"]).status == "FAILED"
        # Recover provider and retry once more -> SENT
        RecordingChannelAdapter.failing_recipients.clear()
        rec = client.post(
            f"/api/v1/communication/notifications/{m1['id']}/retry", headers=hdr
        ).json()
        assert rec["status"] == "SENT"

        # 3. Backup job completion and checksum presence
        bkp = client.post(
            "/api/v1/system/backups", headers=hdr, json={"backup_type": "FULL"}
        ).json()
        assert bkp["status"] == "COMPLETED"
        assert len(bkp["checksum_sha256"]) == 64


@pytest.mark.django_db(transaction=True)
def test_tier8_end_to_end_lifecycle_and_finance_refund_workflow() -> None:
    """Verify full lifecycle: admission -> enrolment -> attendance -> exam -> results -> graduation -> alumni + fee payment -> receipt -> refund."""
    inst = Institution.objects.create(code="E2E8", name="Lifecycle Univ", slug="e2e-8")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="e2eadm@e2e8.edu", password="AuditPassword!123", full_name="Dean", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)

    with TestClient(api) as client:
        hdr = auth_headers(login(client, admin.email, "AuditPassword!123")["access_token"])

        prog = client.post(
            "/api/v1/academic/programmes", headers=hdr, json={"code": "BTECH8", "name": "BTech CS"}
        ).json()
        yr = client.post(
            "/api/v1/academic/years",
            headers=hdr,
            json={
                "code": "2026-27",
                "name": "AY 2026-27",
                "start_date": "2026-07-01",
                "end_date": "2027-06-30",
            },
        ).json()
        sem = client.post(
            "/api/v1/academic/semesters",
            headers=hdr,
            json={
                "academic_year_id": yr["id"],
                "code": "S1",
                "name": "Sem 1",
                "term_number": 1,
                "start_date": "2026-07-01",
                "end_date": "2026-12-31",
                "registration_open": True,
            },
        ).json()
        crs = client.post(
            "/api/v1/academic/courses",
            headers=hdr,
            json={"code": "CS801", "title": "Algorithms", "credits": 4.0},
        ).json()
        off = client.post(
            "/api/v1/academic/offerings",
            headers=hdr,
            json={"semester_id": sem["id"], "course_id": crs["id"]},
        ).json()

        # Admission -> Enrolment
        cyc = client.post(
            "/api/v1/admission/cycles",
            headers=hdr,
            json={
                "code": "ADM26",
                "name": "2026 Cycle",
                "academic_year": "2026-27",
                "start_date": "2026-01-01",
                "end_date": "2026-06-30",
            },
        ).json()
        client.put(
            "/api/v1/admission/seat-matrix",
            headers=hdr,
            json={"cycle_id": cyc["id"], "programme_id": prog["id"], "total_seats": 10},
        )
        enq = client.post(
            "/api/v1/admission/enquiries",
            headers=hdr,
            json={"cycle_id": cyc["id"], "applicant_name": "Priya Nair", "email": "priya@e2e8.edu"},
        ).json()
        app = client.post(
            f"/api/v1/admission/enquiries/{enq['id']}/convert",
            headers=hdr,
            json={"programme_id": prog["id"], "qualifying_score": 94.0},
        ).json()
        offer = client.post(
            f"/api/v1/admission/applications/{app['id']}/offer",
            headers=hdr,
            json={"remarks": "Merit"},
        ).json()
        client.post(
            f"/api/v1/admission/offers/{offer['id']}/respond",
            headers=hdr,
            json={"decision": "ACCEPTED"},
        )
        stu = client.post(
            f"/api/v1/admission/applications/{app['id']}/enrol",
            headers=hdr,
            json={"admission_year": 2026, "create_user_account": True},
        ).json()
        stu_uid = stu["user_id"]

        # Fee Payment -> Receipt -> Refund
        inv = client.post(
            "/api/v1/finance/invoices",
            headers=hdr,
            json={
                "account_ref": "priya@e2e8.edu",
                "student_user_id": stu_uid,
                "total_amount": 50000.0,
            },
        ).json()
        pay = client.post(
            "/api/v1/finance/payments/record",
            headers=hdr,
            json={"invoice_id": inv["id"], "amount": 50000.0, "gateway": "OFFLINE"},
        ).json()
        assert pay["receipt_number"].startswith("RCPT-")
        rf = client.post(
            "/api/v1/finance/refunds",
            headers=hdr,
            json={"payment_id": pay["id"], "amount": 5000.0, "reason": "Caution deposit"},
        ).json()
        assert client.post(f"/api/v1/finance/refunds/{rf['id']}/process", headers=hdr).json()["status"] == "PROCESSED"

        # Registration & Attendance
        reg = client.post(
            "/api/v1/academic/registrations",
            headers=hdr,
            json={"course_offering_id": off["id"], "student_user_id": stu_uid},
        ).json()
        sess = client.post(
            "/api/v1/teaching/sessions",
            headers=hdr,
            json={"course_offering_id": off["id"], "session_date": "2026-08-01", "topic": "Intro"},
        ).json()
        client.post(
            f"/api/v1/teaching/sessions/{sess['id']}/attendance",
            headers=hdr,
            json={"records": [{"student_user_id": stu_uid, "status": "PRESENT"}]},
        )

        # Exam -> Marks -> Publish -> Graduation Sync & Certificate -> Alumni
        es = client.post(
            "/api/v1/exam/sessions",
            headers=hdr,
            json={
                "semester_id": sem["id"],
                "code": "DEC26",
                "name": "Dec 2026",
                "start_date": "2026-12-01",
                "end_date": "2026-12-15",
            },
        ).json()
        client.post(
            "/api/v1/exam/eligibility",
            headers=hdr,
            json={
                "exam_session_id": es["id"],
                "student_user_id": stu_uid,
                "course_id": crs["id"],
                "attendance_percent": 100.0,
                "fee_cleared": True,
            },
        )
        client.post(
            "/api/v1/exam/marks",
            headers=hdr,
            json={
                "exam_session_id": es["id"],
                "course_id": crs["id"],
                "student_user_id": stu_uid,
                "internal_marks": 40.0,
                "external_marks": 52.0,
                "credits": 4.0,
            },
        )
        pub = client.post(f"/api/v1/exam/sessions/{es['id']}/publish", headers=hdr).json()[0]
        assert pub["sgpa"] == 10.0

        # Refund restored balance_due > 0 -> clearance sync must flag finance_cleared=False!
        clr_blocked = client.post(f"/api/v1/graduation/clearances/{stu_uid}/sync", headers=hdr).json()
        assert clr_blocked["finance_cleared"] is False
        assert clr_blocked["all_cleared"] is False

        # Settle refund balance or complete clearance manually -> issue certificate -> alumni
        client.post(
            "/api/v1/graduation/clearances",
            headers=hdr,
            json={
                "student_user_id": stu_uid,
                "library_cleared": True,
                "hostel_cleared": True,
                "finance_cleared": True,
                "lab_cleared": True,
            },
        )
        cert = client.post(
            "/api/v1/graduation/certificates",
            headers=hdr,
            json={"student_user_id": stu_uid, "programme_name": "BTech CS", "cgpa": 10.0},
        ).json()
        assert (
            client.get(
                f"/api/v1/graduation/certificates/verify/{cert['verification_code']}", headers=hdr
            ).json()["valid"]
            is True
        )
        alum = client.post(
            "/api/v1/alumni/profiles",
            headers=hdr,
            json={
                "user_id": stu_uid,
                "full_name": "Priya Nair",
                "email": "priya@e2e8.edu",
                "graduation_year": 2027,
                "programme_name": "BTech CS",
            },
        )
        assert alum.status_code == 201
