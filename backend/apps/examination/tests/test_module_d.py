from __future__ import annotations

import uuid

import pytest
from django_bolt.testing import TestClient

from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_exam_eligibility_hall_ticket_marks_sgpa_cgpa_and_transcript() -> None:
    inst = Institution.objects.create(code="EXM01", name="Exam College", slug="exm-01")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="coe@exm01.edu",
        password="ExamPassword!123",
        full_name="Controller of Exams",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    stu = User.objects.create_user(
        email="stu@exm01.edu",
        password="StuPassword!123",
        full_name="Student Exam",
        institution=inst,
    )
    sem_id = str(uuid.uuid4())
    c1_id = str(uuid.uuid4())
    c2_id = str(uuid.uuid4())

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "coe@exm01.edu", "password": "ExamPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        sess = client.post(
            "/api/v1/exam/sessions",
            headers=hdr,
            json={
                "semester_id": sem_id,
                "code": "2026-ENDSEM",
                "name": "End Sem Dec 2026",
                "start_date": "2026-12-01",
                "end_date": "2026-12-15",
            },
        )
        assert sess.status_code == 201
        sess_id = sess.json()["id"]

        assert client.get("/api/v1/exam/sessions", headers=hdr).json()["meta"]["total"] == 1
        assert client.get(f"/api/v1/exam/sessions/{sess_id}", headers=hdr).status_code == 200
        upd_sess = client.patch(
            f"/api/v1/exam/sessions/{sess_id}",
            headers=hdr,
            json={"name": "End Sem Dec 2026 Revised"},
        )
        assert upd_sess.status_code == 200
        assert upd_sess.json()["name"] == "End Sem Dec 2026 Revised"

        sched1 = client.post(
            "/api/v1/exam/schedules",
            headers=hdr,
            json={
                "exam_session_id": sess_id,
                "course_id": c1_id,
                "exam_date": "2026-12-02",
                "start_time": "09:30:00",
                "end_time": "12:30:00",
            },
        )
        assert sched1.status_code == 201
        sched_temp = client.post(
            "/api/v1/exam/schedules",
            headers=hdr,
            json={
                "exam_session_id": sess_id,
                "course_id": c2_id,
                "exam_date": "2026-12-04",
                "start_time": "09:30:00",
                "end_time": "12:30:00",
            },
        )
        assert sched_temp.status_code == 201
        assert (
            len(client.get(f"/api/v1/exam/schedules?exam_session_id={sess_id}", headers=hdr).json())
            == 2
        )
        assert (
            client.delete(
                f"/api/v1/exam/schedules/{sched_temp.json()['id']}", headers=hdr
            ).status_code
            == 204
        )

        # Low attendance -> ineligible -> hall ticket blocked
        elig_fail = client.post(
            "/api/v1/exam/eligibility",
            headers=hdr,
            json={
                "exam_session_id": sess_id,
                "student_user_id": str(stu.id),
                "course_id": c1_id,
                "attendance_percent": 65.0,
                "fee_cleared": True,
            },
        )
        assert elig_fail.status_code == 201
        assert elig_fail.json()["is_eligible"] is False

        ht_blocked = client.post(
            "/api/v1/exam/hall-tickets",
            headers=hdr,
            json={"exam_session_id": sess_id, "student_user_id": str(stu.id)},
        )
        assert ht_blocked.status_code == 409

        # Condonation override -> eligible -> seating plan + hall ticket issued
        elig_ok = client.post(
            "/api/v1/exam/eligibility",
            headers=hdr,
            json={
                "exam_session_id": sess_id,
                "student_user_id": str(stu.id),
                "course_id": c1_id,
                "attendance_percent": 65.0,
                "fee_cleared": True,
                "override_reason": "Medical condonation",
            },
        )
        assert elig_ok.json()["is_eligible"] is True
        assert (
            len(
                client.get(
                    f"/api/v1/exam/eligibility?exam_session_id={sess_id}&is_eligible=true",
                    headers=hdr,
                ).json()
            )
            == 1
        )

        plan = client.post(
            f"/api/v1/exam/sessions/{sess_id}/seating-plan",
            headers=hdr,
            json={"rooms": [{"room_code": "AUDI", "capacity": 5}]},
        )
        assert plan.status_code == 200
        assert plan.json()[0]["seat_number"] == "AUDI-001"
        assert (
            len(
                client.get(
                    f"/api/v1/exam/hall-tickets?exam_session_id={sess_id}", headers=hdr
                ).json()
            )
            == 1
        )

        # Marks entry + moderation before publish:
        # c1 (4 cr, 90 + 2 grace -> 92 -> O -> 10.0), c2 (4 cr, 74 -> A -> 8.0) -> SGPA 9.0
        m1 = client.post(
            "/api/v1/exam/marks",
            headers=hdr,
            json={
                "exam_session_id": sess_id,
                "course_id": c1_id,
                "student_user_id": str(stu.id),
                "internal_marks": 38.0,
                "external_marks": 52.0,
                "credits": 4.0,
            },
        )
        assert m1.status_code == 201
        mod = client.post(
            "/api/v1/exam/marks/moderate",
            headers=hdr,
            json={"exam_session_id": sess_id, "course_id": c1_id, "grace_marks": 2.0},
        )
        assert mod.status_code == 200
        assert mod.json()[0]["total_marks"] == 92.0
        assert mod.json()[0]["moderated"] is True
        assert mod.json()[0]["grade"] == "O"

        m2 = client.post(
            "/api/v1/exam/marks",
            headers=hdr,
            json={
                "exam_session_id": sess_id,
                "course_id": c2_id,
                "student_user_id": str(stu.id),
                "internal_marks": 26.0,
                "external_marks": 38.0,
                "credits": 4.0,
            },
        )
        assert m2.status_code == 201
        assert m2.json()["grade"] == "B+"
        assert (
            len(client.get(f"/api/v1/exam/marks?exam_session_id={sess_id}", headers=hdr).json())
            == 2
        )

        pub = client.post(f"/api/v1/exam/sessions/{sess_id}/publish", headers=hdr)
        assert pub.status_code == 200
        res_id = pub.json()[0]["id"]
        assert pub.json()[0]["sgpa"] == 8.5
        assert pub.json()[0]["result_status"] == "PASS"

        # Withhold and release result
        wh = client.post(
            f"/api/v1/exam/results/{res_id}/status",
            headers=hdr,
            json={"withhold": True},
        )
        assert wh.status_code == 200
        assert wh.json()["result_status"] == "WITHHELD"
        rel = client.post(
            f"/api/v1/exam/results/{res_id}/status",
            headers=hdr,
            json={"withhold": False},
        )
        assert rel.status_code == 200
        assert rel.json()["result_status"] == "PASS"
        assert (
            len(client.get(f"/api/v1/exam/results?exam_session_id={sess_id}", headers=hdr).json())
            == 1
        )

        # Locked marks cannot be altered directly after publication
        locked = client.post(
            "/api/v1/exam/marks",
            headers=hdr,
            json={
                "exam_session_id": sess_id,
                "course_id": c1_id,
                "student_user_id": str(stu.id),
                "internal_marks": 10.0,
                "external_marks": 10.0,
            },
        )
        assert locked.status_code == 409

        # Revaluation raises c2 external marks 38 -> 48 (74 -> A -> 8.0), recomputing SGPA=9.0
        rev = client.post(
            "/api/v1/exam/revaluations",
            headers=hdr,
            json={"marks_entry_id": m2.json()["id"], "reason": "Part B re-totalling"},
        )
        assert rev.status_code == 201
        rev_id = rev.json()["id"]
        assert (
            len(
                client.get(
                    f"/api/v1/exam/revaluations?exam_session_id={sess_id}&status=PENDING",
                    headers=hdr,
                ).json()
            )
            == 1
        )
        resolved = client.post(
            f"/api/v1/exam/revaluations/{rev_id}/resolve",
            headers=hdr,
            json={
                "status": "APPROVED",
                "revised_external_marks": 48.0,
                "evaluator_remarks": "10 marks added in Q4",
            },
        )
        assert resolved.status_code == 200
        assert resolved.json()["status"] == "APPROVED"

        updated_res = client.get(
            f"/api/v1/exam/results?student_user_id={stu.id}", headers=hdr
        ).json()[0]
        assert updated_res["sgpa"] == 9.0

        # Official transcript + list + SHA-256 verification
        tr = client.post(f"/api/v1/exam/transcripts/{stu.id}", headers=hdr)
        assert tr.status_code == 201
        assert tr.json()["cgpa"] == 9.0
        vhash = tr.json()["verification_hash"]
        assert len(vhash) == 64
        assert (
            len(
                client.get(f"/api/v1/exam/transcripts?student_user_id={stu.id}", headers=hdr).json()
            )
            == 1
        )
        verify = client.get(f"/api/v1/exam/transcripts/verify/{vhash}", headers=hdr)
        assert verify.status_code == 200
        assert verify.json()["valid"] is True
