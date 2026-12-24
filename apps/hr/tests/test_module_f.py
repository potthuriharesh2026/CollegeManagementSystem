from __future__ import annotations

import pytest
from django_bolt.testing import TestClient

from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_hr_recruitment_attendance_leave_payroll_review_and_exit() -> None:
    inst = Institution.objects.create(code="HR01", name="HR College", slug="hr-01")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="hradmin@hr01.edu",
        password="HrPassword!123",
        full_name="HR Director",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "hradmin@hr01.edu", "password": "HrPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        # Recruitment -> Hire into Employee
        post_resp = client.post(
            "/api/v1/hr/recruitment/postings",
            headers=hdr,
            json={"code": "FAC-CSE-01", "title": "Assistant Professor CSE", "vacancies": 2},
        )
        assert post_resp.status_code == 201
        app_resp = client.post(
            "/api/v1/hr/recruitment/applications",
            headers=hdr,
            json={
                "posting_id": post_resp.json()["id"],
                "candidate_name": "Dr. Anita Rao",
                "candidate_email": "anita@example.edu",
            },
        )
        assert app_resp.status_code == 201
        assert len(client.get("/api/v1/hr/recruitment/postings", headers=hdr).json()) == 1
        assert (
            client.patch(
                f"/api/v1/hr/recruitment/applications/{app_resp.json()['id']}/stage",
                headers=hdr,
                json={"status": "SHORTLISTED", "notes": "Strong research"},
            ).json()["status"]
            == "SHORTLISTED"
        )
        hire_resp = client.post(
            f"/api/v1/hr/recruitment/applications/{app_resp.json()['id']}/hire",
            headers=hdr,
            json={
                "employee_code": "EMP001",
                "designation": "Assistant Professor",
                "date_of_joining": "2026-08-01",
                "base_salary": 80000.0,
            },
        )
        assert hire_resp.status_code == 200
        emp_id = hire_resp.json()["id"]
        assert (
            client.get("/api/v1/hr/employees?search=Anita", headers=hdr).json()["meta"]["total"]
            == 1
        )
        assert client.get(f"/api/v1/hr/employees/{emp_id}", headers=hdr).status_code == 200
        assert (
            client.patch(
                f"/api/v1/hr/employees/{emp_id}",
                headers=hdr,
                json={"designation": "Associate Professor"},
            ).json()["designation"]
            == "Associate Professor"
        )
        assert len(client.get("/api/v1/hr/recruitment/applications", headers=hdr).json()) == 1

        # Attendance + checkout
        att = client.post(
            "/api/v1/hr/attendance",
            headers=hdr,
            json={"employee_id": emp_id, "attendance_date": "2026-08-02", "status": "PRESENT"},
        )
        assert att.status_code == 201
        chk = client.post(f"/api/v1/hr/attendance/{att.json()['id']}/checkout", headers=hdr)
        assert chk.status_code == 200
        assert chk.json()["check_out_at"] is not None
        assert (
            len(client.get(f"/api/v1/hr/attendance?employee_id={emp_id}", headers=hdr).json()) == 1
        )

        # Leave type + apply + approve + cancel restores balance
        lt = client.post(
            "/api/v1/hr/leave-types",
            headers=hdr,
            json={"code": "CL", "name": "Casual Leave", "annual_quota_days": 10.0},
        )
        assert lt.status_code == 201
        assert len(client.get("/api/v1/hr/leave-types", headers=hdr).json()) == 1
        lr = client.post(
            "/api/v1/hr/leave-requests",
            headers=hdr,
            json={
                "employee_id": emp_id,
                "leave_type_id": lt.json()["id"],
                "start_date": "2026-08-10",
                "end_date": "2026-08-11",
                "reason": "Personal",
            },
        )
        assert lr.status_code == 201
        assert lr.json()["days_count"] == 2.0
        dec = client.post(
            f"/api/v1/hr/leave-requests/{lr.json()['id']}/decide",
            headers=hdr,
            json={"decision": "APPROVED"},
        )
        assert dec.status_code == 200
        assert dec.json()["status"] == "APPROVED"
        assert (
            client.get(f"/api/v1/hr/leave-balances?employee_id={emp_id}", headers=hdr).json()[0][
                "remaining_days"
            ]
            == 8.0
        )
        cancel = client.post(f"/api/v1/hr/leave-requests/{lr.json()['id']}/cancel", headers=hdr)
        assert cancel.json()["status"] == "CANCELLED"
        assert (
            client.get(f"/api/v1/hr/leave-balances?employee_id={emp_id}", headers=hdr).json()[0][
                "remaining_days"
            ]
            == 10.0
        )
        assert len(client.get("/api/v1/hr/leave-requests", headers=hdr).json()) == 1

        # Payroll run + mark paid + list payslips
        pay = client.post(
            "/api/v1/hr/payroll/runs",
            headers=hdr,
            json={"year": 2026, "month": 8},
        )
        assert pay.status_code == 201
        run_id = pay.json()["id"]
        assert len(pay.json()["payslips"]) == 1
        assert pay.json()["total_net"] == 86400.0
        assert client.get(f"/api/v1/hr/payroll/runs/{run_id}", headers=hdr).status_code == 200
        assert (
            client.post(f"/api/v1/hr/payroll/runs/{run_id}/mark-paid", headers=hdr).json()["status"]
            == "PAID"
        )
        assert len(client.get("/api/v1/hr/payroll/runs?year=2026", headers=hdr).json()) == 1
        assert (
            len(client.get(f"/api/v1/hr/payroll/payslips?employee_id={emp_id}", headers=hdr).json())
            == 1
        )

        # Performance review
        rev = client.post(
            "/api/v1/hr/reviews",
            headers=hdr,
            json={
                "employee_id": emp_id,
                "review_period": "2026-H2",
                "rating": 5,
                "goals_summary": "Published 2 papers",
            },
        )
        assert rev.status_code == 201
        assert len(client.get(f"/api/v1/hr/reviews?employee_id={emp_id}", headers=hdr).json()) == 1

        # Exit clearance
        ext = client.post(
            "/api/v1/hr/exits",
            headers=hdr,
            json={
                "employee_id": emp_id,
                "resignation_date": "2026-11-01",
                "last_working_date": "2026-11-30",
            },
        )
        assert ext.status_code == 201
        done = client.post(f"/api/v1/hr/exits/{ext.json()['id']}/complete", headers=hdr)
        assert done.status_code == 200
        assert done.json()["status"] == "COMPLETED"
        assert len(client.get("/api/v1/hr/exits", headers=hdr).json()) == 1
