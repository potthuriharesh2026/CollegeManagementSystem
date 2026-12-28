from __future__ import annotations

import pytest
from django_bolt.testing import TestClient

from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_student_dev_counselling_mentoring_grievance_antiragging_survey_welfare() -> None:
    inst = Institution.objects.create(code="SD01", name="Student Dev Inst", slug="sd-01")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="dean@sd01.edu",
        password="SdPassword!123",
        full_name="Dean Student Welfare",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    stu = User.objects.create_user(
        email="stu@sd01.edu",
        password="StuPassword!123",
        full_name="Student One",
        institution=inst,
    )

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "dean@sd01.edu", "password": "SdPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        assert (
            client.post(
                "/api/v1/student-dev/counselling",
                headers=hdr,
                json={
                    "student_user_id": str(stu.id),
                    "counsellor_user_id": str(admin.id),
                    "scheduled_at": "2026-09-01T14:00:00Z",
                    "topic": "Academic Stress",
                },
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/student-dev/mentoring",
                headers=hdr,
                json={
                    "mentor_user_id": str(admin.id),
                    "student_user_id": str(stu.id),
                    "meeting_date": "2026-09-02",
                    "summary": "Reviewed semester plan",
                },
            ).status_code
            == 201
        )

        grv = client.post(
            "/api/v1/student-dev/grievances",
            headers=hdr,
            json={
                "subject": "Hostel WiFi",
                "description": "Slow speeds in Block B",
                "category": "HOSTEL",
                "is_anonymous": True,
            },
        )
        assert grv.status_code == 201
        assert (
            client.post(
                f"/api/v1/student-dev/grievances/{grv.json()['id']}/resolve",
                headers=hdr,
                json={"status": "RESOLVED", "resolution_notes": "Router upgraded"},
            ).json()["status"]
            == "RESOLVED"
        )

        arg = client.post(
            "/api/v1/student-dev/anti-ragging",
            headers=hdr,
            json={
                "location": "Main Gate",
                "incident_date": "2026-09-03",
                "description": "Verbal harassment reported",
                "severity": "CRITICAL",
            },
        )
        assert arg.status_code == 201
        assert (
            client.post(
                "/api/v1/student-dev/discipline",
                headers=hdr,
                json={
                    "student_user_id": str(stu.id),
                    "incident_summary": "Code of conduct violation",
                    "action_taken": "Written warning",
                    "penalty_type": "WARNING",
                },
            ).status_code
            == 201
        )

        surv = client.post(
            "/api/v1/student-dev/surveys",
            headers=hdr,
            json={"title": "Campus Facilities Survey", "questions": [{"q": "Rating?"}]},
        )
        assert surv.status_code == 201
        assert (
            client.post(
                f"/api/v1/student-dev/surveys/{surv.json()['id']}/respond",
                headers=hdr,
                json={
                    "student_user_id": str(stu.id),
                    "respondent_user_id": str(stu.id),
                    "answers": {"q1": 5},
                },
            ).status_code
            == 201
        )

        welf = client.post(
            "/api/v1/student-dev/welfare",
            headers=hdr,
            json={
                "student_user_id": str(stu.id),
                "scheme_name": "Merit-cum-Means Aid",
                "amount_requested": 15000.0,
            },
        )
        assert welf.status_code == 201
        assert (
            client.post(
                f"/api/v1/student-dev/welfare/{welf.json()['id']}/approve", headers=hdr
            ).json()["status"]
            == "APPROVED"
        )
        assert (
            client.post(
                f"/api/v1/student-dev/welfare/{welf.json()['id']}/disburse", headers=hdr
            ).json()["status"]
            == "DISBURSED"
        )

        # Verify GETs, counselling PATCH, anti-ragging PATCH, survey analytics
        cs_list = client.get("/api/v1/student-dev/counselling", headers=hdr).json()
        assert len(cs_list) == 1
        assert (
            client.patch(
                f"/api/v1/student-dev/counselling/{cs_list[0]['id']}",
                headers=hdr,
                json={"status": "COMPLETED", "confidential_notes": "Follow up next week"},
            ).json()["status"]
            == "COMPLETED"
        )
        assert len(client.get("/api/v1/student-dev/mentoring", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/student-dev/grievances", headers=hdr).json()) == 1
        assert (
            client.patch(
                f"/api/v1/student-dev/anti-ragging/{arg.json()['id']}",
                headers=hdr,
                json={"status": "INQUIRY", "committee_action": "Summoned witnesses"},
            ).json()["status"]
            == "INQUIRY"
        )
        assert len(client.get("/api/v1/student-dev/anti-ragging", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/student-dev/discipline", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/student-dev/surveys", headers=hdr).json()) == 1
        analytics = client.get(
            f"/api/v1/student-dev/surveys/{surv.json()['id']}/analytics", headers=hdr
        ).json()
        assert analytics["total_responses"] == 1
        assert analytics["numeric_averages"]["q1"] == 5.0
        assert len(client.get("/api/v1/student-dev/welfare", headers=hdr).json()) == 1
