from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from django_bolt.testing import TestClient

from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api
from tests.audit.helpers import auth_headers, login


@pytest.mark.django_db(transaction=True)
def test_tier5_handworked_sgpa_cgpa_and_revaluation_math() -> None:
    """Verify exact SGPA/CGPA hand-worked calculation across two sessions + revaluation."""
    inst = Institution.objects.create(code="EXAUD5", name="Exam Audit 5", slug="exam-aud-5")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="coe@aud5.edu", password="AuditPassword!123", full_name="COE", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    stu = User.objects.create_user(
        email="stu@aud5.edu", password="AuditPassword!123", full_name="Stu", institution=inst
    )

    c1, c2, c3 = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    with TestClient(api) as client:
        hdr = auth_headers(login(client, admin.email, "AuditPassword!123")["access_token"])

        s1 = client.post(
            "/api/v1/exam/sessions",
            headers=hdr,
            json={
                "semester_id": str(uuid.uuid4()),
                "code": "S1",
                "name": "Sem 1",
                "start_date": "2026-05-01",
                "end_date": "2026-05-15",
            },
        ).json()["id"]
        # Course 1: 4 cr, 88 marks -> A+ (9.0); Course 2: 3 cr, 56 marks -> B (6.0)
        # Expected S1 weighted GP = 4*9 + 3*6 = 54; SGPA = 54 / 7 = 7.71
        m1 = client.post(
            "/api/v1/exam/marks",
            headers=hdr,
            json={
                "exam_session_id": s1,
                "course_id": c1,
                "student_user_id": str(stu.id),
                "internal_marks": 38.0,
                "external_marks": 50.0,
                "credits": 4.0,
            },
        ).json()
        m2 = client.post(
            "/api/v1/exam/marks",
            headers=hdr,
            json={
                "exam_session_id": s1,
                "course_id": c2,
                "student_user_id": str(stu.id),
                "internal_marks": 20.0,
                "external_marks": 36.0,
                "credits": 3.0,
            },
        ).json()
        pub1 = client.post(f"/api/v1/exam/sessions/{s1}/publish", headers=hdr).json()[0]
        assert pub1["sgpa"] == 7.71
        assert pub1["cgpa"] == 7.71

        # Revaluation raises c2 external 36 -> 45 (65 total -> B+ -> 7.0)
        # New S1 weighted GP = 36 + 21 = 57; SGPA = 57 / 7 = 8.14
        rev = client.post(
            "/api/v1/exam/revaluations",
            headers=hdr,
            json={"marks_entry_id": m2["id"], "reason": "Re-totalling"},
        ).json()
        client.post(
            f"/api/v1/exam/revaluations/{rev['id']}/resolve",
            headers=hdr,
            json={"status": "APPROVED", "revised_external_marks": 45.0},
        )
        res1_after = client.get(
            f"/api/v1/exam/results?exam_session_id={s1}&student_user_id={stu.id}", headers=hdr
        ).json()[0]
        assert res1_after["sgpa"] == 8.14

        # Session 2: Course 3 (3 cr, 95 -> O -> 10.0). Note prev CGPA uses (8.14 * 7 + 30) / 10 = 86.98/10 = 8.70
        s2 = client.post(
            "/api/v1/exam/sessions",
            headers=hdr,
            json={
                "semester_id": str(uuid.uuid4()),
                "code": "S2",
                "name": "Sem 2",
                "start_date": "2026-12-01",
                "end_date": "2026-12-15",
            },
        ).json()["id"]
        client.post(
            "/api/v1/exam/marks",
            headers=hdr,
            json={
                "exam_session_id": s2,
                "course_id": c3,
                "student_user_id": str(stu.id),
                "internal_marks": 40.0,
                "external_marks": 55.0,
                "credits": 3.0,
            },
        )
        pub2 = client.post(f"/api/v1/exam/sessions/{s2}/publish", headers=hdr).json()[0]
        assert pub2["sgpa"] == 10.0
        assert pub2["cgpa"] == 8.7


@pytest.mark.django_db(transaction=True)
def test_tier5_concurrent_capacity_limits_seat_course_hostel_library() -> None:
    """Concurrent capacity claims must respect hard quotas (1 seat, 1 hostel bed, 1 book copy)."""
    inst = Institution.objects.create(code="RACE5", name="Race College", slug="race-5")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="race@r5.edu", password="AuditPassword!123", full_name="Race", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    students = [
        User.objects.create_user(
            email=f"st{i}@r5.edu", password="AuditPassword!123", full_name=f"S{i}", institution=inst
        )
        for i in range(4)
    ]

    with TestClient(api) as client:
        hdr = auth_headers(login(client, admin.email, "AuditPassword!123")["access_token"])

        # 1. Hostel room capacity=1
        room = client.post(
            "/api/v1/campus-ops/hostel/rooms",
            headers=hdr,
            json={"hostel_name": "Block R", "room_number": "1", "capacity": 1},
        ).json()

        with ThreadPoolExecutor(max_workers=4) as pool:
            hostel_codes = list(
                pool.map(
                    lambda s: client.post(
                        "/api/v1/campus-ops/hostel/allocations",
                        headers=hdr,
                        json={"room_id": room["id"], "student_user_id": str(s.id)},
                    ).status_code,
                    students,
                )
            )
        assert hostel_codes.count(201) == 1
        assert hostel_codes.count(409) == 3

        # 2. Library book available_copies=1
        book = client.post(
            "/api/v1/campus-ops/library/books",
            headers=hdr,
            json={"isbn": "978-RACE", "title": "Concurrency", "total_copies": 1},
        ).json()
        with ThreadPoolExecutor(max_workers=4) as pool:
            loan_codes = list(
                pool.map(
                    lambda s: client.post(
                        "/api/v1/campus-ops/library/loans",
                        headers=hdr,
                        json={
                            "book_id": book["id"],
                            "borrower_user_id": str(s.id),
                            "due_date": "2027-01-01",
                        },
                    ).status_code,
                    students,
                )
            )
        assert loan_codes.count(201) == 1
        assert loan_codes.count(409) == 3

        # 3. Academic course offering max_capacity=1
        yr = client.post(
            "/api/v1/academic/years",
            headers=hdr,
            json={
                "code": "2026R",
                "name": "2026",
                "start_date": "2026-01-01",
                "end_date": "2026-12-31",
            },
        ).json()
        sem = client.post(
            "/api/v1/academic/semesters",
            headers=hdr,
            json={
                "academic_year_id": yr["id"],
                "code": "S1R",
                "name": "S1",
                "term_number": 1,
                "start_date": "2026-01-01",
                "end_date": "2026-06-30",
                "registration_open": True,
            },
        ).json()
        crs = client.post(
            "/api/v1/academic/courses", headers=hdr, json={"code": "CR1", "title": "Cap"}
        ).json()
        off = client.post(
            "/api/v1/academic/offerings",
            headers=hdr,
            json={"semester_id": sem["id"], "course_id": crs["id"], "max_capacity": 1},
        ).json()
        with ThreadPoolExecutor(max_workers=4) as pool:
            reg_codes = list(
                pool.map(
                    lambda s: client.post(
                        "/api/v1/academic/registrations",
                        headers=hdr,
                        json={"course_offering_id": off["id"], "student_user_id": str(s.id)},
                    ).status_code,
                    students,
                )
            )
        assert reg_codes.count(201) == 1
        assert reg_codes.count(409) == 3

        # 4. Admission SeatMatrix quota=1
        prog = client.post(
            "/api/v1/academic/programmes", headers=hdr, json={"code": "PRG-R", "name": "BTech"}
        ).json()
        cyc = client.post(
            "/api/v1/admission/cycles",
            headers=hdr,
            json={
                "code": "ADM-R",
                "name": "Adm Race",
                "academic_year": "2026-27",
                "start_date": "2026-01-01",
                "end_date": "2026-06-01",
            },
        ).json()
        sm = client.put(
            "/api/v1/admission/seat-matrix",
            headers=hdr,
            json={
                "cycle_id": cyc["id"],
                "programme_id": prog["id"],
                "category": "GENERAL",
                "total_seats": 1,
            },
        )
        assert sm.status_code == 200
        apps_created = []
        for idx in range(4):
            a = client.post(
                "/api/v1/admission/applications",
                headers=hdr,
                json={
                    "cycle_id": cyc["id"],
                    "programme_id": prog["id"],
                    "applicant_name": f"App {idx}",
                    "email": f"app{idx}@r5.edu",
                    "category": "GENERAL",
                    "qualifying_score": 90.0 + idx,
                },
            ).json()
            apps_created.append(a)
        with ThreadPoolExecutor(max_workers=4) as pool:
            offer_codes = list(
                pool.map(
                    lambda a: client.post(
                        f"/api/v1/admission/applications/{a['id']}/offer",
                        headers=hdr,
                        json={"remarks": "Race offer"},
                    ).status_code,
                    apps_created,
                )
            )
        # Check concurrent enrol_applicant respects SeatMatrix total_seats=1
        with ThreadPoolExecutor(max_workers=4) as pool:
            enrol_codes = list(
                pool.map(
                    lambda a: client.post(
                        f"/api/v1/admission/applications/{a['id']}/enrol",
                        headers=hdr,
                        json={"admission_year": 2026},
                    ).status_code,
                    apps_created,
                )
            )
        assert enrol_codes.count(201) == 1, f"Enrolment seat race! {enrol_codes}"
        assert enrol_codes.count(409) == 3

        assert offer_codes.count(201) == 1, f"Seat race over-offered! {offer_codes}"
        assert offer_codes.count(409) == 3
