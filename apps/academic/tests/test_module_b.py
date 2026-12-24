from __future__ import annotations

from datetime import date, timedelta

import pytest
from django.db import connection
from django_bolt.testing import TestClient

from apps.academic.models import CourseOffering
from apps.core.rls import tenant_atomic
from apps.system.models import (
    AuditLog,
    Institution,
    Permission,
    Role,
    RolePermission,
    User,
    UserRoleAssignment,
)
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


def _create_student_viewer_role(inst: Institution) -> Role:
    perm = Permission.objects.get(code="academic.view")
    role = Role.objects.create(institution=inst, code="STUDENT", name="Student")
    RolePermission.objects.create(institution=inst, role=role, permission=perm)
    return role


@pytest.mark.django_db(transaction=True)
def test_academic_phase1_validation_cycles_reregister_drop_privacy_and_audit() -> None:
    inst_a = Institution.objects.create(code="ACPHA", name="Acad Phase A", slug="acad-ph-a")
    role_a = seed_institution_default_roles(inst_a)
    stu_role_a = _create_student_viewer_role(inst_a)

    inst_b = Institution.objects.create(code="ACPHB", name="Acad Phase B", slug="acad-ph-b")
    role_b = seed_institution_default_roles(inst_b)

    admin_a = User.objects.create_user(
        email="admin@acpha.edu", password="Password!123", full_name="Admin A", institution=inst_a
    )
    UserRoleAssignment.objects.create(institution=inst_a, user=admin_a, role=role_a)

    s1 = User.objects.create_user(
        email="s1@acpha.edu", password="Password!123", full_name="Stu 1", institution=inst_a
    )
    UserRoleAssignment.objects.create(institution=inst_a, user=s1, role=stu_role_a)

    s2 = User.objects.create_user(
        email="s2@acpha.edu", password="Password!123", full_name="Stu 2", institution=inst_a
    )
    UserRoleAssignment.objects.create(institution=inst_a, user=s2, role=stu_role_a)

    admin_b = User.objects.create_user(
        email="admin@acphb.edu", password="Password!123", full_name="Admin B", institution=inst_b
    )
    UserRoleAssignment.objects.create(institution=inst_b, user=admin_b, role=role_b)

    with TestClient(api) as client:
        tok_a = client.post(
            "/api/v1/auth/login", json={"email": "admin@acpha.edu", "password": "Password!123"}
        ).json()["access_token"]
        tok_s1 = client.post(
            "/api/v1/auth/login", json={"email": "s1@acpha.edu", "password": "Password!123"}
        ).json()["access_token"]
        tok_b = client.post(
            "/api/v1/auth/login", json={"email": "admin@acphb.edu", "password": "Password!123"}
        ).json()["access_token"]

        hdr_a = {"Authorization": f"Bearer {tok_a}"}
        hdr_s1 = {"Authorization": f"Bearer {tok_s1}"}
        hdr_b = {"Authorization": f"Bearer {tok_b}"}

        # Cross-tenant department FK must be blocked
        campus_b = client.post(
            "/api/v1/system/campuses",
            headers=hdr_b,
            json={"code": "CB", "name": "Campus B", "is_main": True},
        ).json()
        dept_b = client.post(
            "/api/v1/system/departments",
            headers=hdr_b,
            json={"code": "DB", "name": "Dept B", "campus_id": campus_b["id"]},
        ).json()
        assert (
            client.post(
                "/api/v1/academic/programmes",
                headers=hdr_a,
                json={"code": "X1", "name": "Bad Dept", "department_id": dept_b["id"]},
            ).status_code
            == 404
        )

        # Domain bounds validation
        assert (
            client.post(
                "/api/v1/academic/programmes",
                headers=hdr_a,
                json={"code": "BAD", "name": "Bad Prog", "duration_years": 0},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/academic/courses",
                headers=hdr_a,
                json={"code": "BAD1", "title": "Zero Credits", "credits": 0},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/academic/courses",
                headers=hdr_a,
                json={"code": "BAD2", "title": "Bad Marks", "max_marks": 50, "pass_marks": 60},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/academic/regulations",
                headers=hdr_a,
                json={
                    "code": "BADREG",
                    "name": "Bad Scale",
                    "grading_scale": [
                        {"grade": "A", "min_marks": 80, "max_marks": 70, "grade_point": 9.0}
                    ],
                },
            ).status_code
            == 422
        )

        # Seed valid courses & test circular prerequisite detection + DELETE prerequisite
        ca = client.post(
            "/api/v1/academic/courses", headers=hdr_a, json={"code": "CS10", "title": "C A"}
        ).json()
        cb = client.post(
            "/api/v1/academic/courses", headers=hdr_a, json={"code": "CS20", "title": "C B"}
        ).json()
        cc = client.post(
            "/api/v1/academic/courses", headers=hdr_a, json={"code": "CS30", "title": "C C"}
        ).json()

        p1 = client.post(
            "/api/v1/academic/prerequisites",
            headers=hdr_a,
            json={"course_id": cb["id"], "prerequisite_course_id": ca["id"]},
        )
        assert p1.status_code == 201
        p2 = client.post(
            "/api/v1/academic/prerequisites",
            headers=hdr_a,
            json={"course_id": cc["id"], "prerequisite_course_id": cb["id"]},
        )
        assert p2.status_code == 201

        # Cycle: CS10 <- CS30 closes CS10 <- CS30 <- CS20 <- CS10
        cycle = client.post(
            "/api/v1/academic/prerequisites",
            headers=hdr_a,
            json={"course_id": ca["id"], "prerequisite_course_id": cc["id"]},
        )
        assert cycle.status_code == 422

        # Delete prerequisite p2 and confirm cycle is no longer blocked or list shrinks
        assert (
            client.delete(
                f"/api/v1/academic/prerequisites/{p2.json()['id']}", headers=hdr_a
            ).status_code
            == 200
        )
        assert (
            len(
                client.get(
                    f"/api/v1/academic/courses/{cc['id']}/prerequisites", headers=hdr_a
                ).json()
            )
            == 0
        )

        # Re-register after drop + atomic enrolled_count + horizontal read privacy
        yr = client.post(
            "/api/v1/academic/years",
            headers=hdr_a,
            json={
                "code": "2026-27",
                "name": "AY26",
                "start_date": "2026-08-01",
                "end_date": "2027-06-30",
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
                "start_date": "2026-08-01",
                "end_date": "2026-12-20",
                "registration_open": True,
            },
        ).json()
        off = client.post(
            "/api/v1/academic/offerings",
            headers=hdr_a,
            json={"semester_id": sem["id"], "course_id": ca["id"], "max_capacity": 10},
        ).json()
        # Cross-tenant user rejected in registration & offering assignment
        assert (
            client.post(
                "/api/v1/academic/registrations",
                headers=hdr_a,
                json={"course_offering_id": off["id"], "student_user_id": str(admin_b.id)},
            ).status_code
            == 404
        )
        assert (
            client.patch(
                f"/api/v1/academic/offerings/{off['id']}",
                headers=hdr_a,
                json={"faculty_user_id": str(admin_b.id)},
            ).status_code
            == 404
        )

        r1 = client.post(
            "/api/v1/academic/registrations",
            headers=hdr_a,
            json={"course_offering_id": off["id"], "student_user_id": str(s1.id)},
        )
        assert r1.status_code == 201
        r2 = client.post(
            "/api/v1/academic/registrations",
            headers=hdr_a,
            json={"course_offering_id": off["id"], "student_user_id": str(s2.id)},
        )
        assert r2.status_code == 201

        # Horizontal privacy: student s1 cannot read s2's registrations or summary
        assert (
            client.get(
                f"/api/v1/academic/registrations?student_user_id={s2.id}", headers=hdr_s1
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/v1/academic/registrations/summary?semester_id={sem['id']}&student_user_id={s2.id}",
                headers=hdr_s1,
            ).status_code
            == 403
        )
        # Unfiltered GET as s1 returns ONLY s1's own registration
        s1_list = client.get("/api/v1/academic/registrations", headers=hdr_s1).json()
        assert len(s1_list) == 1
        assert s1_list[0]["student_user_id"] == str(s1.id)

        # Drop r1 -> enrolled_count decrements to 1, re-registering reactivates row -> count 2
        dropped = client.post(
            f"/api/v1/academic/registrations/{r1.json()['id']}/drop", headers=hdr_a
        )
        assert dropped.status_code == 200
        assert dropped.json()["status"] == "DROPPED"
        assert CourseOffering.objects.get(id=off["id"]).enrolled_count == 1

        re_reg = client.post(
            "/api/v1/academic/registrations",
            headers=hdr_a,
            json={"course_offering_id": off["id"], "student_user_id": str(s1.id)},
        )
        assert re_reg.status_code == 201
        assert re_reg.json()["id"] == r1.json()["id"]
        assert re_reg.json()["status"] == "REGISTERED"
        assert CourseOffering.objects.get(id=off["id"]).enrolled_count == 2

    with tenant_atomic(inst_a.id):
        actions = set(
            AuditLog.objects.filter(institution_id=inst_a.id).values_list("action", flat=True)
        )
        assert "academic.prerequisite_added" in actions
        assert "academic.prerequisite_deleted" in actions
        assert "academic.course_dropped" in actions


@pytest.mark.django_db(transaction=True)
def test_academic_phase2_features_calendar_workload_electives_progression_and_custom_grading() -> (
    None
):
    inst = Institution.objects.create(code="ACPH2", name="Acad Phase 2", slug="acad-ph-2")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="dean@acph2.edu", password="Password!123", full_name="Dean Ph2", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    prof = User.objects.create_user(
        email="prof@acph2.edu", password="Password!123", full_name="Prof Workload", institution=inst
    )

    inst_other = Institution.objects.create(code="ACOTH", name="Other Inst", slug="ac-oth")
    role_other = seed_institution_default_roles(inst_other)
    admin_other = User.objects.create_user(
        email="admin@acoth.edu",
        password="Password!123",
        full_name="Admin Other",
        institution=inst_other,
    )
    UserRoleAssignment.objects.create(institution=inst_other, user=admin_other, role=role_other)

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login", json={"email": "dean@acph2.edu", "password": "Password!123"}
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}
        tok_oth = client.post(
            "/api/v1/auth/login", json={"email": "admin@acoth.edu", "password": "Password!123"}
        ).json()["access_token"]
        hdr_oth = {"Authorization": f"Bearer {tok_oth}"}

        campus = client.post(
            "/api/v1/system/campuses",
            headers=hdr,
            json={"code": "MAIN", "name": "Main", "is_main": True},
        ).json()
        dept = client.post(
            "/api/v1/system/departments",
            headers=hdr,
            json={"code": "CSE", "name": "CSE", "campus_id": campus["id"]},
        ).json()
        prog = client.post(
            "/api/v1/academic/programmes",
            headers=hdr,
            json={"code": "MTECH", "name": "M.Tech AI", "department_id": dept["id"]},
        ).json()

        # Regulation with custom grading scale, credit cap=6, faculty hours=6, progression rules
        custom_scale = [
            {"grade": "DIST", "min_marks": 65, "max_marks": 100, "grade_point": 9.5, "pass": True},
            {
                "grade": "PASS",
                "min_marks": 45,
                "max_marks": 64.99,
                "grade_point": 6.5,
                "pass": True,
            },
            {
                "grade": "FAIL",
                "min_marks": 0,
                "max_marks": 44.99,
                "grade_point": 0.0,
                "pass": False,
            },
        ]
        reg = client.post(
            "/api/v1/academic/regulations",
            headers=hdr,
            json={
                "code": "R26-AI",
                "name": "AI Regulation",
                "programme_id": prog["id"],
                "min_semester_credits": 2.0,
                "max_semester_credits": 6.0,
                "min_cgpa_for_promotion": 6.5,
                "max_backlogs_for_promotion": 1,
                "max_faculty_weekly_hours": 6,
                "grading_scale": custom_scale,
            },
        )
        assert reg.status_code == 201
        assert reg.json()["max_faculty_weekly_hours"] == 6

        yr = client.post(
            "/api/v1/academic/years",
            headers=hdr,
            json={
                "code": "2026-27",
                "name": "AY26",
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

        # Enrol two students via Admission -> creates StudentRecord linked to prog
        cycle = client.post(
            "/api/v1/admission/cycles",
            headers=hdr,
            json={
                "code": "ADM-AI",
                "name": "AI Admissions",
                "start_date": "2026-03-01",
                "end_date": "2026-07-31",
            },
        ).json()
        stu_records = []
        for idx in (1, 2, 3):
            app = client.post(
                "/api/v1/admission/applications",
                headers=hdr,
                json={
                    "cycle_id": cycle["id"],
                    "programme_id": prog["id"],
                    "applicant_name": f"Learner {idx}",
                    "email": f"learner{idx}@acph2.edu",
                    "qualifying_score": 90.0,
                },
            ).json()
            rec = client.post(
                f"/api/v1/admission/applications/{app['id']}/enrol",
                headers=hdr,
                json={
                    "admission_year": 2026,
                    "campus_id": campus["id"],
                    "department_id": dept["id"],
                },
            ).json()
            stu_records.append(rec)

        # Courses: 2 electives in PE1 (3 credits, 4h/wk each) + 1 core (4 credits, 4h/wk)
        el1 = client.post(
            "/api/v1/academic/courses",
            headers=hdr,
            json={
                "code": "AI-E1",
                "title": "NLP Elective",
                "credits": 3.0,
                "lecture_hours": 4,
                "tutorial_hours": 0,
                "practical_hours": 0,
            },
        ).json()
        el2 = client.post(
            "/api/v1/academic/courses",
            headers=hdr,
            json={
                "code": "AI-E2",
                "title": "Vision Elective",
                "credits": 3.0,
                "lecture_hours": 4,
                "tutorial_hours": 0,
                "practical_hours": 0,
            },
        ).json()
        core = client.post(
            "/api/v1/academic/courses",
            headers=hdr,
            json={
                "code": "AI-C1",
                "title": "Deep Learning Core",
                "credits": 4.0,
                "lecture_hours": 4,
                "tutorial_hours": 0,
                "practical_hours": 0,
            },
        ).json()

        client.post(
            "/api/v1/academic/curriculum",
            headers=hdr,
            json={
                "programme_id": prog["id"],
                "course_id": el1["id"],
                "semester_number": 1,
                "is_mandatory": False,
                "elective_group": "PE1",
            },
        )
        client.post(
            "/api/v1/academic/curriculum",
            headers=hdr,
            json={
                "programme_id": prog["id"],
                "course_id": el2["id"],
                "semester_number": 1,
                "is_mandatory": False,
                "elective_group": "PE1",
            },
        )

        # Faculty workload cap: 1st offering succeeds (4h <= 6h), 2nd rejected (8h > 6h)
        off_el1 = client.post(
            "/api/v1/academic/offerings",
            headers=hdr,
            json={
                "semester_id": sem["id"],
                "course_id": el1["id"],
                "programme_id": prog["id"],
                "faculty_user_id": str(prof.id),
            },
        )
        assert off_el1.status_code == 201
        off_el2_over = client.post(
            "/api/v1/academic/offerings",
            headers=hdr,
            json={
                "semester_id": sem["id"],
                "course_id": el2["id"],
                "programme_id": prog["id"],
                "faculty_user_id": str(prof.id),
            },
        )
        assert off_el2_over.status_code == 409

        # GET /faculty-workload reports prof's 4 weekly hours vs max 6h
        wl = client.get(f"/api/v1/academic/faculty-workload?semester_id={sem['id']}", headers=hdr)
        assert wl.status_code == 200
        assert len(wl.json()) == 1
        assert wl.json()[0]["total_weekly_hours"] == 4
        assert wl.json()[0]["max_allowed_weekly_hours"] == 6
        assert wl.json()[0]["overloaded"] is False

        # Create off_el2 & off_core without prof
        off_el2 = client.post(
            "/api/v1/academic/offerings",
            headers=hdr,
            json={"semester_id": sem["id"], "course_id": el2["id"], "programme_id": prog["id"]},
        ).json()
        off_core = client.post(
            "/api/v1/academic/offerings",
            headers=hdr,
            json={"semester_id": sem["id"], "course_id": core["id"], "programme_id": prog["id"]},
        ).json()

        # Elective group exclusivity & semester credit cap
        stu1_uid = stu_records[0]["user_id"]
        reg_el1 = client.post(
            "/api/v1/academic/registrations",
            headers=hdr,
            json={"course_offering_id": off_el1.json()["id"], "student_user_id": stu1_uid},
        )
        assert reg_el1.status_code == 201
        # Same elective group PE1 blocked -> 409
        assert (
            client.post(
                "/api/v1/academic/registrations",
                headers=hdr,
                json={"course_offering_id": off_el2["id"], "student_user_id": stu1_uid},
            ).status_code
            == 409
        )
        # Semester credit cap (3 + 4 = 7 > 6) blocked -> 409
        assert (
            client.post(
                "/api/v1/academic/registrations",
                headers=hdr,
                json={"course_offering_id": off_core["id"], "student_user_id": stu1_uid},
            ).status_code
            == 409
        )

        # Academic Calendar CRUD + ADD_DROP_DEADLINE enforcement
        cal_future = client.post(
            "/api/v1/academic/calendar",
            headers=hdr,
            json={
                "academic_year_id": yr["id"],
                "semester_id": sem["id"],
                "title": "Mid-Term Break",
                "event_type": "HOLIDAY",
                "start_date": "2026-10-10",
                "end_date": "2026-10-12",
                "is_working_day": False,
            },
        )
        assert cal_future.status_code == 201
        ev_id = cal_future.json()["id"]
        assert len(client.get("/api/v1/academic/calendar", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/academic/calendar", headers=hdr_oth).json()) == 0
        assert (
            client.patch(
                f"/api/v1/academic/calendar/{ev_id}", headers=hdr, json={"title": "Autumn Break"}
            ).json()["title"]
            == "Autumn Break"
        )

        past_day = (date.today() - timedelta(days=2)).isoformat()
        deadline = client.post(
            "/api/v1/academic/calendar",
            headers=hdr,
            json={
                "academic_year_id": yr["id"],
                "semester_id": sem["id"],
                "title": "Add/Drop Closed",
                "event_type": "ADD_DROP_DEADLINE",
                "start_date": past_day,
                "end_date": past_day,
            },
        )
        assert deadline.status_code == 201
        # Registration and drop now blocked by passed deadline -> 409
        assert (
            client.post(
                f"/api/v1/academic/registrations/{reg_el1.json()['id']}/drop", headers=hdr
            ).status_code
            == 409
        )
        assert (
            client.post(
                "/api/v1/academic/registrations",
                headers=hdr,
                json={
                    "course_offering_id": off_core["id"],
                    "student_user_id": stu_records[1]["user_id"],
                },
            ).status_code
            == 409
        )
        assert (
            client.delete(
                f"/api/v1/academic/calendar/{deadline.json()['id']}", headers=hdr
            ).status_code
            == 200
        )

        # Phase 3 + Phase 2 Progression:
        # Custom regulation grading in Examination + PROMOTED / PROBATION / DETAINED evaluation
        ex_sess = client.post(
            "/api/v1/exam/sessions",
            headers=hdr,
            json={
                "semester_id": sem["id"],
                "code": "AI-END-1",
                "name": "AI Sem 1 Exam",
                "start_date": "2026-12-01",
                "end_date": "2026-12-15",
            },
        ).json()

        # Stu 1: 68 marks -> custom scale "DIST" (gp 9.5, pass True) -> PROMOTED
        m1 = client.post(
            "/api/v1/exam/marks",
            headers=hdr,
            json={
                "exam_session_id": ex_sess["id"],
                "course_id": el1["id"],
                "student_user_id": stu_records[0]["user_id"],
                "internal_marks": 28.0,
                "external_marks": 40.0,
                "credits": 3.0,
            },
        )
        assert m1.status_code == 201
        assert m1.json()["grade"] == "DIST"
        assert m1.json()["grade_point"] == 9.5

        # Stu 2: 50 marks -> "PASS" (gp 6.5 < updated min_cgpa 7.0) with 0 backlogs -> PROBATION
        client.patch(
            f"/api/v1/academic/regulations/{reg.json()['id']}",
            headers=hdr,
            json={"min_cgpa_for_promotion": 7.0},
        )
        client.post(
            "/api/v1/exam/marks",
            headers=hdr,
            json={
                "exam_session_id": ex_sess["id"],
                "course_id": el1["id"],
                "student_user_id": stu_records[1]["user_id"],
                "internal_marks": 20.0,
                "external_marks": 30.0,
                "credits": 3.0,
            },
        )

        # Stu 3: 2 courses failed -> 2 backlogs > max_backlogs_for_promotion (1) -> DETAINED
        for cid in (el1["id"], core["id"]):
            client.post(
                "/api/v1/exam/marks",
                headers=hdr,
                json={
                    "exam_session_id": ex_sess["id"],
                    "course_id": cid,
                    "student_user_id": stu_records[2]["user_id"],
                    "internal_marks": 10.0,
                    "external_marks": 20.0,
                    "credits": 3.0,
                },
            )

        pub = client.post(f"/api/v1/exam/sessions/{ex_sess['id']}/publish", headers=hdr)
        assert pub.status_code == 200

        prog_res = client.post(
            "/api/v1/academic/progressions/evaluate",
            headers=hdr,
            json={
                "programme_id": prog["id"],
                "academic_year_id": yr["id"],
                "from_semester": 1,
                "exam_session_id": ex_sess["id"],
            },
        )
        assert prog_res.status_code == 201
        by_stu = {row["student_user_id"]: row for row in prog_res.json()}
        assert by_stu[stu_records[0]["user_id"]]["outcome"] == "PROMOTED"
        assert by_stu[stu_records[0]["user_id"]]["to_semester"] == 2
        assert by_stu[stu_records[1]["user_id"]]["outcome"] == "PROBATION"
        assert by_stu[stu_records[1]["user_id"]]["to_semester"] == 2
        assert by_stu[stu_records[2]["user_id"]]["outcome"] == "DETAINED"
        assert by_stu[stu_records[2]["user_id"]]["to_semester"] == 1
        assert by_stu[stu_records[2]["user_id"]]["backlog_count"] == 2

        listed = client.get(f"/api/v1/academic/progressions?programme_id={prog['id']}", headers=hdr)
        assert listed.status_code == 200
        assert len(listed.json()) == 3
        # Other institution cannot see calendar or progressions, and RLS is enabled & forced
        assert len(client.get("/api/v1/academic/calendar", headers=hdr_oth).json()) == 0
        assert len(client.get("/api/v1/academic/progressions", headers=hdr_oth).json()) == 0
        with connection.cursor() as cur:
            cur.execute(
                """
                SELECT relname, relrowsecurity, relforcerowsecurity
                FROM pg_class
                WHERE relname IN ('academic_calendar_event', 'academic_student_progression')
                ORDER BY relname
                """
            )
            rls_rows = cur.fetchall()
        assert rls_rows == [
            ("academic_calendar_event", True, True),
            ("academic_student_progression", True, True),
        ]
