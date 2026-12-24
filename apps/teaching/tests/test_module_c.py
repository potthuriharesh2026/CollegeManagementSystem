from __future__ import annotations

import uuid

import pytest
from django_bolt.testing import TestClient

from apps.system.models import Institution, Role, RolePermission, User, UserRoleAssignment
from apps.system.permissions_catalog import (
    ensure_permissions_seeded,
    seed_institution_default_roles,
)
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_teaching_full_crud_progress_quiz_privacy_and_feedback() -> None:
    inst = Institution.objects.create(code="TL01", name="Teaching Inst", slug="tl-01")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="tladmin@tl01.edu",
        password="TlPassword!123",
        full_name="Faculty Lead",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)

    # Create a student role with only tl.view so we test answer-key hiding on GET /quizzes/{id}
    perms = {p.code: p for p in ensure_permissions_seeded()}
    stu_role = Role.objects.create(institution=inst, code="STUDENT", name="Student")
    RolePermission.objects.create(institution=inst, role=stu_role, permission=perms["tl.view"])
    student = User.objects.create_user(
        email="stu@tl01.edu",
        password="StuPassword!123",
        full_name="Student A",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=student, role=stu_role)
    offering_id = str(uuid.uuid4())

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "tladmin@tl01.edu", "password": "TlPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        stu_tok = client.post(
            "/api/v1/auth/login",
            json={"email": "stu@tl01.edu", "password": "StuPassword!123"},
        ).json()["access_token"]
        stu_hdr = {"Authorization": f"Bearer {stu_tok}"}

        # Classrooms CRUD
        room = client.post(
            "/api/v1/teaching/classrooms",
            headers=hdr,
            json={"code": "LH-101", "name": "Lecture Hall 101", "capacity": 80},
        )
        assert room.status_code == 201
        room_id = room.json()["id"]
        assert len(client.get("/api/v1/teaching/classrooms", headers=hdr).json()) == 1
        assert (
            client.patch(
                f"/api/v1/teaching/classrooms/{room_id}",
                headers=hdr,
                json={"capacity": 90},
            ).json()["capacity"]
            == 90
        )

        # Timetable create, conflict, list, delete
        slot1 = client.post(
            "/api/v1/teaching/timetable-slots",
            headers=hdr,
            json={
                "course_offering_id": offering_id,
                "classroom_id": room_id,
                "day_of_week": 1,
                "start_time": "09:00:00",
                "end_time": "10:00:00",
                "faculty_user_id": str(admin.id),
            },
        )
        assert slot1.status_code == 201
        assert (
            len(
                client.get(
                    f"/api/v1/teaching/timetable-slots?classroom_id={room_id}", headers=hdr
                ).json()
            )
            == 1
        )
        assert (
            client.post(
                "/api/v1/teaching/timetable-slots",
                headers=hdr,
                json={
                    "course_offering_id": str(uuid.uuid4()),
                    "classroom_id": room_id,
                    "day_of_week": 1,
                    "start_time": "09:30:00",
                    "end_time": "10:30:00",
                },
            ).status_code
            == 409
        )

        slot_del = client.post(
            "/api/v1/teaching/timetable-slots",
            headers=hdr,
            json={
                "course_offering_id": offering_id,
                "classroom_id": room_id,
                "day_of_week": 2,
                "start_time": "11:00:00",
                "end_time": "12:00:00",
            },
        )
        assert (
            client.delete(
                f"/api/v1/teaching/timetable-slots/{slot_del.json()['id']}", headers=hdr
            ).status_code
            == 200
        )

        # Sessions & Attendance list/summary
        s1 = client.post(
            "/api/v1/teaching/sessions",
            headers=hdr,
            json={
                "course_offering_id": offering_id,
                "session_date": "2026-08-03",
                "topic": "Intro",
                "timetable_slot_id": slot1.json()["id"],
            },
        )
        s2 = client.post(
            "/api/v1/teaching/sessions",
            headers=hdr,
            json={
                "course_offering_id": offering_id,
                "session_date": "2026-08-05",
                "topic": "Trees",
            },
        )
        assert (
            len(
                client.get(
                    f"/api/v1/teaching/sessions?course_offering_id={offering_id}", headers=hdr
                ).json()
            )
            == 2
        )
        client.post(
            f"/api/v1/teaching/sessions/{s1.json()['id']}/attendance",
            headers=hdr,
            json={"entries": [{"student_user_id": str(student.id), "status": "PRESENT"}]},
        )
        client.post(
            f"/api/v1/teaching/sessions/{s2.json()['id']}/attendance",
            headers=hdr,
            json={"entries": [{"student_user_id": str(student.id), "status": "ABSENT"}]},
        )
        assert (
            len(
                client.get(
                    f"/api/v1/teaching/sessions/{s1.json()['id']}/attendance", headers=hdr
                ).json()
            )
            == 1
        )
        summary = client.get(
            f"/api/v1/teaching/attendance/summary?course_offering_id={offering_id}&student_user_id={student.id}",
            headers=hdr,
        )
        assert summary.json()["percentage"] == 50.0

        # Materials publish, list, delete
        mat = client.post(
            "/api/v1/teaching/materials",
            headers=hdr,
            json={
                "course_offering_id": offering_id,
                "title": "Week 1 Slides",
                "external_url": "https://lms.example.edu/week1",
            },
        )
        assert mat.status_code == 201
        assert (
            len(
                client.get(
                    f"/api/v1/teaching/materials?course_offering_id={offering_id}", headers=hdr
                ).json()
            )
            == 1
        )
        assert (
            client.delete(f"/api/v1/teaching/materials/{mat.json()['id']}", headers=hdr).status_code
            == 200
        )

        # Assignments CRUD + Submissions list + Grading
        asgn = client.post(
            "/api/v1/teaching/assignments",
            headers=hdr,
            json={
                "course_offering_id": offering_id,
                "title": "Lab 1",
                "due_at": "2026-08-20T23:59:00Z",
                "max_marks": 20.0,
            },
        )
        assert asgn.status_code == 201
        asgn_id = asgn.json()["id"]
        assert (
            len(
                client.get(
                    f"/api/v1/teaching/assignments?course_offering_id={offering_id}", headers=hdr
                ).json()
            )
            == 1
        )
        assert (
            client.patch(
                f"/api/v1/teaching/assignments/{asgn_id}",
                headers=hdr,
                json={"title": "Lab 1 (Updated)"},
            ).json()["title"]
            == "Lab 1 (Updated)"
        )

        sub = client.post(
            f"/api/v1/teaching/assignments/{asgn_id}/submit",
            headers=stu_hdr,
            json={"submission_text": "Done"},
        )
        assert sub.status_code == 201
        assert (
            len(
                client.get(
                    f"/api/v1/teaching/assignments/{asgn_id}/submissions", headers=hdr
                ).json()
            )
            == 1
        )
        grd = client.post(
            f"/api/v1/teaching/submissions/{sub.json()['id']}/grade",
            headers=hdr,
            json={"marks_awarded": 18.5, "feedback": "Well done"},
        )
        assert grd.json()["marks_awarded"] == 18.5

        # Quizzes list, detail (hides answers from student!), attempt, list attempts
        quiz = client.post(
            "/api/v1/teaching/quizzes",
            headers=hdr,
            json={
                "course_offering_id": offering_id,
                "title": "Quiz 1",
                "max_marks": 10.0,
                "questions": [
                    {"id": "q1", "prompt": "2+2?", "correct": "B", "marks": 5},
                    {"id": "q2", "prompt": "3+3?", "correct": "A", "marks": 5},
                ],
            },
        )
        assert quiz.status_code == 201
        quiz_id = quiz.json()["id"]
        assert len(client.get("/api/v1/teaching/quizzes", headers=stu_hdr).json()) == 1

        stu_q_detail = client.get(f"/api/v1/teaching/quizzes/{quiz_id}", headers=stu_hdr).json()
        assert "correct" not in stu_q_detail["questions"][0]
        fac_q_detail = client.get(f"/api/v1/teaching/quizzes/{quiz_id}", headers=hdr).json()
        assert fac_q_detail["questions"][0]["correct"] == "B"

        att = client.post(
            f"/api/v1/teaching/quizzes/{quiz_id}/attempt",
            headers=stu_hdr,
            json={"answers": {"q1": "B", "q2": "C"}},
        )
        assert att.status_code == 201
        assert att.json()["score"] == 5.0
        assert (
            len(client.get(f"/api/v1/teaching/quizzes/{quiz_id}/attempts", headers=stu_hdr).json())
            == 1
        )

        # Feedback + Summary + Course Progress Dashboard
        fb = client.post(
            "/api/v1/teaching/feedback",
            headers=stu_hdr,
            json={"course_offering_id": offering_id, "rating": 5, "comments": "Great course"},
        )
        assert fb.status_code == 201
        fb_sum = client.get(
            f"/api/v1/teaching/feedback?course_offering_id={offering_id}", headers=hdr
        ).json()
        assert fb_sum["responses_count"] == 1
        assert fb_sum["average_rating"] == 5.0

        prog = client.get(
            f"/api/v1/teaching/progress?course_offering_id={offering_id}&student_user_id={student.id}",
            headers=stu_hdr,
        ).json()
        assert prog["attendance_percentage"] == 50.0
        assert prog["assignments_submitted"] == 1
        assert prog["assignment_marks_obtained"] == 18.5
        assert prog["quiz_marks_obtained"] == 5.0
