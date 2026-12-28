from __future__ import annotations

import pytest
from django_bolt.testing import TestClient

from apps.core.outbox import relay_pending_outbox_events
from apps.system.models import User
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_full_end_to_end_college_lifecycle_across_modules() -> None:
    """End-to-end integration test spanning Modules O, N, B, F, E, A, C, D, G, H, I, J, K, L, M."""
    User.objects.create_superuser(
        email="super@cmplatform.local",
        password="SuperPlatformPassword!123",
    )

    with TestClient(api) as client:
        # 1. Module O: Platform Admin provisions Institution & Admin
        super_tok = client.post(
            "/api/v1/auth/login",
            json={"email": "super@cmplatform.local", "password": "SuperPlatformPassword!123"},
        ).json()["access_token"]
        super_hdr = {"Authorization": f"Bearer {super_tok}"}

        inst_resp = client.post(
            "/api/v1/system/institutions",
            headers=super_hdr,
            json={
                "code": "E2E01",
                "name": "End-to-End University",
                "slug": "e2e-01",
                "admin_email": "admin@e2e01.edu",
                "admin_password": "AdminE2EPassword!123",
                "admin_full_name": "E2E Registrar",
            },
        )
        assert inst_resp.status_code == 201
        inst_tok = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@e2e01.edu", "password": "AdminE2EPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {inst_tok}"}

        campus = client.post(
            "/api/v1/system/campuses",
            headers=hdr,
            json={"code": "MAIN", "name": "Main Campus", "is_main": True},
        ).json()
        dept = client.post(
            "/api/v1/system/departments",
            headers=hdr,
            json={"code": "CSE", "name": "CSE", "campus_id": campus["id"]},
        ).json()

        # 2. Module B: Programme, Year, Semester, Course, Offering
        prog = client.post(
            "/api/v1/academic/programmes",
            headers=hdr,
            json={"code": "BTECH", "name": "B.Tech CSE", "department_id": dept["id"]},
        ).json()
        yr = client.post(
            "/api/v1/academic/years",
            headers=hdr,
            json={
                "code": "2026-27",
                "name": "AY 2026-27",
                "start_date": "2026-08-01",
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
                "start_date": "2026-08-01",
                "end_date": "2026-12-20",
                "registration_open": True,
            },
        ).json()
        course = client.post(
            "/api/v1/academic/courses",
            headers=hdr,
            json={"code": "CS101", "title": "Algorithms", "credits": 4.0},
        ).json()
        offering = client.post(
            "/api/v1/academic/offerings",
            headers=hdr,
            json={"semester_id": sem["id"], "course_id": course["id"], "programme_id": prog["id"]},
        ).json()

        # 3. Module A: Admission Cycle -> Application -> Enrol Student
        cycle = client.post(
            "/api/v1/admission/cycles",
            headers=hdr,
            json={
                "code": "ADM-2026",
                "name": "2026 Admissions",
                "start_date": "2026-03-01",
                "end_date": "2026-07-31",
            },
        ).json()
        app = client.post(
            "/api/v1/admission/applications",
            headers=hdr,
            json={
                "cycle_id": cycle["id"],
                "programme_id": prog["id"],
                "applicant_name": "Kavya Sharma",
                "email": "kavya@e2e01.edu",
                "qualifying_score": 95.0,
            },
        ).json()
        student = client.post(
            f"/api/v1/admission/applications/{app['id']}/enrol",
            headers=hdr,
            json={
                "admission_year": 2026,
                "campus_id": campus["id"],
                "department_id": dept["id"],
            },
        ).json()
        stu_uid = student["user_id"]

        # 4. Module B + C: Course registration + class session + attendance
        reg = client.post(
            "/api/v1/academic/registrations",
            headers=hdr,
            json={
                "course_offering_id": offering["id"],
                "student_user_id": stu_uid,
                "student_id": student["id"],
            },
        )
        assert reg.status_code == 201
        sess = client.post(
            "/api/v1/teaching/sessions",
            headers=hdr,
            json={
                "course_offering_id": offering["id"],
                "session_date": "2026-08-10",
                "topic": "Sorting",
            },
        ).json()
        client.post(
            f"/api/v1/teaching/sessions/{sess['id']}/attendance",
            headers=hdr,
            json={"entries": [{"student_user_id": stu_uid, "status": "PRESENT"}]},
        )
        att_pct = client.get(
            f"/api/v1/teaching/attendance/summary?course_offering_id={offering['id']}&student_user_id={stu_uid}",
            headers=hdr,
        ).json()["percentage"]
        assert att_pct == 100.0

        # 5. Module E: Fee Invoice + Idempotent Payment
        inv = client.post(
            "/api/v1/finance/invoices",
            headers=hdr,
            json={
                "account_ref": "kavya@e2e01.edu",
                "total_amount": 75000.0,
                "student_user_id": stu_uid,
            },
        ).json()
        pay = client.post(
            "/api/v1/finance/payments/record",
            headers={**hdr, "Idempotency-Key": "e2e-fee-1"},
            json={"invoice_id": inv["id"], "amount": 75000.0, "gateway": "NEFT"},
        ).json()
        assert pay["status"] == "CAPTURED"

        # 6. Module D: Exam eligibility, hall ticket, marks, publish, transcript
        exam_sess = client.post(
            "/api/v1/exam/sessions",
            headers=hdr,
            json={
                "semester_id": sem["id"],
                "code": "END-2026",
                "name": "End Sem 2026",
                "start_date": "2026-12-01",
                "end_date": "2026-12-15",
            },
        ).json()
        client.post(
            "/api/v1/exam/eligibility",
            headers=hdr,
            json={
                "exam_session_id": exam_sess["id"],
                "student_user_id": stu_uid,
                "course_id": course["id"],
                "attendance_percent": att_pct,
                "fee_cleared": True,
            },
        )
        assert (
            client.post(
                "/api/v1/exam/hall-tickets",
                headers=hdr,
                json={"exam_session_id": exam_sess["id"], "student_user_id": stu_uid},
            ).status_code
            == 201
        )
        client.post(
            "/api/v1/exam/marks",
            headers=hdr,
            json={
                "exam_session_id": exam_sess["id"],
                "course_id": course["id"],
                "student_user_id": stu_uid,
                "internal_marks": 36.0,
                "external_marks": 54.0,
                "credits": 4.0,
            },
        )
        res = client.post(f"/api/v1/exam/sessions/{exam_sess['id']}/publish", headers=hdr).json()
        assert res[0]["cgpa"] == 10.0

        # 7. Module K + L: Graduation Clearance -> Degree Certificate -> Alumni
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
            json={"student_user_id": stu_uid, "programme_name": "B.Tech CSE", "cgpa": 10.0},
        ).json()
        assert cert["verification_code"]

        alum = client.post(
            "/api/v1/alumni/profiles",
            headers=hdr,
            json={
                "user_id": stu_uid,
                "full_name": "Kavya Sharma",
                "email": "kavya@e2e01.edu",
                "graduation_year": 2026,
                "programme_name": "B.Tech CSE",
            },
        )
        assert alum.status_code == 201

        # 8. Outbox relay + OpenAPI check
        assert relay_pending_outbox_events() >= 1
        schema = client.get("/docs/openapi.json").json()
        assert len(schema["paths"]) >= 75
