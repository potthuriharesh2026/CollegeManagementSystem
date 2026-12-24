from __future__ import annotations

import pytest
from django_bolt.testing import TestClient

from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_academic_full_crud_prerequisites_offerings_and_registrations() -> None:
    inst = Institution.objects.create(code="ACAD1", name="Acad Inst", slug="acad-1")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="admin@acad1.edu",
        password="AcadPassword!123",
        full_name="Dean Academics",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    s1 = User.objects.create_user(
        email="stu1@acad1.edu",
        password="StuPassword!123",
        full_name="Student 1",
        institution=inst,
    )
    s2 = User.objects.create_user(
        email="stu2@acad1.edu",
        password="StuPassword!123",
        full_name="Student 2",
        institution=inst,
    )

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@acad1.edu", "password": "AcadPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        # Programmes CRUD
        prog = client.post(
            "/api/v1/academic/programmes",
            headers=hdr,
            json={"code": "BTECH-CSE", "name": "B.Tech CSE", "degree_level": "UG"},
        )
        assert prog.status_code == 201
        prog_id = prog.json()["id"]
        assert client.get(f"/api/v1/academic/programmes/{prog_id}", headers=hdr).status_code == 200
        assert (
            client.patch(
                f"/api/v1/academic/programmes/{prog_id}",
                headers=hdr,
                json={"name": "B.Tech Computer Science"},
            ).json()["name"]
            == "B.Tech Computer Science"
        )

        # Regulations CRUD
        reg = client.post(
            "/api/v1/academic/regulations",
            headers=hdr,
            json={"code": "R26", "name": "Regulation 2026", "programme_id": prog_id},
        )
        assert reg.status_code == 201
        reg_id = reg.json()["id"]
        assert (
            client.patch(
                f"/api/v1/academic/regulations/{reg_id}",
                headers=hdr,
                json={"min_attendance_percent": 80.0},
            ).json()["min_attendance_percent"]
            == 80.0
        )

        # Academic Years & Semesters CRUD
        yr = client.post(
            "/api/v1/academic/years",
            headers=hdr,
            json={
                "code": "2026-27",
                "name": "AY 2026-27",
                "start_date": "2026-08-01",
                "end_date": "2027-06-30",
                "is_current": True,
            },
        )
        assert yr.status_code == 201
        yr_id = yr.json()["id"]
        assert len(client.get("/api/v1/academic/years", headers=hdr).json()) == 1
        assert (
            client.patch(
                f"/api/v1/academic/years/{yr_id}",
                headers=hdr,
                json={"name": "Academic Year 2026-27"},
            ).json()["name"]
            == "Academic Year 2026-27"
        )

        sem = client.post(
            "/api/v1/academic/semesters",
            headers=hdr,
            json={
                "academic_year_id": yr_id,
                "code": "2026-ODD",
                "name": "Odd Semester 2026",
                "term_number": 1,
                "start_date": "2026-08-01",
                "end_date": "2026-12-20",
                "registration_open": True,
                "is_current": True,
            },
        )
        assert sem.status_code == 201
        sem_id = sem.json()["id"]
        assert (
            client.patch(
                f"/api/v1/academic/semesters/{sem_id}",
                headers=hdr,
                json={"name": "Odd Sem 2026"},
            ).json()["name"]
            == "Odd Sem 2026"
        )

        # Courses + Prerequisites
        c1 = client.post(
            "/api/v1/academic/courses",
            headers=hdr,
            json={"code": "CS101", "title": "Intro to Programming", "credits": 4.0},
        ).json()
        c2 = client.post(
            "/api/v1/academic/courses",
            headers=hdr,
            json={"code": "CS201", "title": "Data Structures", "credits": 4.0},
        ).json()
        assert client.get(f"/api/v1/academic/courses/{c2['id']}", headers=hdr).status_code == 200
        assert (
            client.patch(
                f"/api/v1/academic/courses/{c2['id']}",
                headers=hdr,
                json={"title": "Data Structures & Algorithms"},
            ).json()["title"]
            == "Data Structures & Algorithms"
        )
        assert (
            client.get("/api/v1/academic/courses?search=Algorithms", headers=hdr).json()["meta"][
                "total"
            ]
            == 1
        )

        pre = client.post(
            "/api/v1/academic/prerequisites",
            headers=hdr,
            json={"course_id": c2["id"], "prerequisite_course_id": c1["id"]},
        )
        assert pre.status_code == 201
        assert (
            len(
                client.get(f"/api/v1/academic/courses/{c2['id']}/prerequisites", headers=hdr).json()
            )
            == 1
        )

        # Curriculum add & delete
        curr = client.post(
            "/api/v1/academic/curriculum",
            headers=hdr,
            json={
                "programme_id": prog_id,
                "course_id": c1["id"],
                "semester_number": 1,
                "regulation_id": reg_id,
            },
        )
        assert curr.status_code == 201
        curr2 = client.post(
            "/api/v1/academic/curriculum",
            headers=hdr,
            json={"programme_id": prog_id, "course_id": c2["id"], "semester_number": 2},
        )
        assert curr2.status_code == 201
        assert (
            client.delete(
                f"/api/v1/academic/curriculum/{curr2.json()['id']}", headers=hdr
            ).status_code
            == 200
        )

        # Offerings CRUD
        off1 = client.post(
            "/api/v1/academic/offerings",
            headers=hdr,
            json={
                "semester_id": sem_id,
                "course_id": c1["id"],
                "programme_id": prog_id,
                "max_capacity": 1,
            },
        ).json()
        off2 = client.post(
            "/api/v1/academic/offerings",
            headers=hdr,
            json={
                "semester_id": sem_id,
                "course_id": c2["id"],
                "programme_id": prog_id,
                "max_capacity": 5,
            },
        ).json()
        assert (
            len(client.get(f"/api/v1/academic/offerings?semester_id={sem_id}", headers=hdr).json())
            == 2
        )
        assert client.patch(
            f"/api/v1/academic/offerings/{off1['id']}",
            headers=hdr,
            json={"faculty_user_id": str(admin.id)},
        ).json()["faculty_user_id"] == str(admin.id)

        # Student 1 cannot register for CS201 without completing CS101 prerequisite -> 409
        blocked_pre = client.post(
            "/api/v1/academic/registrations",
            headers=hdr,
            json={"course_offering_id": off2["id"], "student_user_id": str(s1.id)},
        )
        assert blocked_pre.status_code == 409

        # Register CS101, complete it, then CS201 registration succeeds
        reg1 = client.post(
            "/api/v1/academic/registrations",
            headers=hdr,
            json={"course_offering_id": off1["id"], "student_user_id": str(s1.id)},
        )
        assert reg1.status_code == 201
        reg1_id = reg1.json()["id"]

        # Capacity full on off1 -> s2 blocked (409)
        assert (
            client.post(
                "/api/v1/academic/registrations",
                headers=hdr,
                json={"course_offering_id": off1["id"], "student_user_id": str(s2.id)},
            ).status_code
            == 409
        )

        assert (
            client.post(f"/api/v1/academic/registrations/{reg1_id}/complete", headers=hdr).json()[
                "status"
            ]
            == "COMPLETED"
        )
        reg_cs201 = client.post(
            "/api/v1/academic/registrations",
            headers=hdr,
            json={"course_offering_id": off2["id"], "student_user_id": str(s1.id)},
        )
        assert reg_cs201.status_code == 201

        assert (
            len(
                client.get(
                    f"/api/v1/academic/registrations?student_user_id={s1.id}", headers=hdr
                ).json()
            )
            == 2
        )
        summary = client.get(
            f"/api/v1/academic/registrations/summary?semester_id={sem_id}&student_user_id={s1.id}",
            headers=hdr,
        )
        assert summary.status_code == 200
        assert summary.json()["total_credits"] == 4.0

        # Drop reg_cs201
        assert (
            client.post(
                f"/api/v1/academic/registrations/{reg_cs201.json()['id']}/drop", headers=hdr
            ).json()["status"]
            == "DROPPED"
        )
