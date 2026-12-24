from __future__ import annotations

import pytest
from django_bolt.testing import TestClient

from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_placement_and_research_end_to_end() -> None:
    inst = Institution.objects.create(code="PR01", name="Placement & Research", slug="pr-01")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="pr@pr01.edu",
        password="PrPassword!123",
        full_name="TPO & Dean R&D",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    stu = User.objects.create_user(
        email="stu@pr01.edu",
        password="StuPassword!123",
        full_name="Graduating Student",
        institution=inst,
    )

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "pr@pr01.edu", "password": "PrPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        # Placement
        emp = client.post(
            "/api/v1/placement/employers",
            headers=hdr,
            json={"code": "ACME", "name": "Acme Tech", "industry": "Software"},
        )
        assert emp.status_code == 201
        emp_id = emp.json()["id"]

        drv = client.post(
            "/api/v1/placement/drives",
            headers=hdr,
            json={
                "employer_id": emp_id,
                "title": "SDE-1 Campus Drive",
                "drive_date": "2026-10-15",
                "min_cgpa": 7.5,
                "ctc_lpa": 14.0,
            },
        )
        assert drv.status_code == 201
        drv_id = drv.json()["id"]

        # Below CGPA threshold -> 422
        assert (
            client.post(
                f"/api/v1/placement/drives/{drv_id}/apply",
                headers=hdr,
                json={"student_user_id": str(stu.id), "cgpa": 6.8},
            ).status_code
            == 422
        )

        app = client.post(
            f"/api/v1/placement/drives/{drv_id}/apply",
            headers=hdr,
            json={"student_user_id": str(stu.id), "cgpa": 8.6},
        )
        assert app.status_code == 201

        off = client.post(
            "/api/v1/placement/offers",
            headers=hdr,
            json={"application_id": app.json()["id"], "role_title": "SDE-1", "ctc_lpa": 14.0},
        )
        assert off.status_code == 201
        acc = client.post(f"/api/v1/placement/offers/{off.json()['id']}/accept", headers=hdr)
        assert acc.status_code == 200
        assert acc.json()["accepted"] is True

        intern = client.post(
            "/api/v1/placement/internships",
            headers=hdr,
            json={
                "student_user_id": str(stu.id),
                "employer_id": emp_id,
                "role_title": "Summer Intern",
                "start_date": "2026-05-01",
                "end_date": "2026-07-31",
                "stipend_monthly": 40000.0,
            },
        )
        assert intern.status_code == 201
        assert (
            client.post(
                f"/api/v1/placement/internships/{intern.json()['id']}/complete", headers=hdr
            ).json()["completed"]
            is True
        )
        assert len(client.get("/api/v1/placement/employers", headers=hdr).json()) == 1
        assert (
            client.patch(
                f"/api/v1/placement/employers/{emp_id}",
                headers=hdr,
                json={"industry": "Enterprise Software"},
            ).json()["industry"]
            == "Enterprise Software"
        )
        assert len(client.get("/api/v1/placement/drives", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/placement/applications", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/placement/offers", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/placement/internships", headers=hdr).json()) == 1

        # Research
        gr = client.post(
            "/api/v1/research/grants",
            headers=hdr,
            json={
                "grant_code": "DST-2026-01",
                "title": "AI for Healthcare",
                "funding_agency": "DST",
                "principal_investigator_id": str(admin.id),
                "sanctioned_amount": 2500000.0,
                "start_date": "2026-04-01",
            },
        )
        assert gr.status_code == 201
        assert (
            client.post(
                f"/api/v1/research/grants/{gr.json()['id']}/utilize",
                headers=hdr,
                json={"amount": 500000.0},
            ).json()["utilized_amount"]
            == 500000.0
        )
        assert len(client.get("/api/v1/research/grants", headers=hdr).json()) == 1
        assert (
            client.post(
                "/api/v1/research/publications",
                headers=hdr,
                json={
                    "title": "Graph Neural Models",
                    "journal_or_conference": "IEEE Access",
                    "publication_year": 2026,
                    "lead_author_id": str(admin.id),
                    "indexing": "SCOPUS",
                },
            ).status_code
            == 201
        )
        assert len(client.get("/api/v1/research/publications", headers=hdr).json()) == 1
        pat = client.post(
            "/api/v1/research/patents",
            headers=hdr,
            json={
                "application_number": "IN2026001234",
                "title": "Smart Campus Sensor",
                "inventors": ["Dr. Rao"],
                "filing_date": "2026-06-15",
            },
        )
        assert pat.status_code == 201
        assert (
            client.patch(
                f"/api/v1/research/patents/{pat.json()['id']}",
                headers=hdr,
                json={"status": "GRANTED"},
            ).json()["status"]
            == "GRANTED"
        )
        assert len(client.get("/api/v1/research/patents", headers=hdr).json()) == 1
        phd = client.post(
            "/api/v1/research/phd-scholars",
            headers=hdr,
            json={
                "scholar_user_id": str(stu.id),
                "supervisor_user_id": str(admin.id),
                "registration_number": "PHD2601",
                "research_topic": "Federated Learning",
            },
        )
        assert phd.status_code == 201
        assert (
            client.patch(
                f"/api/v1/research/phd-scholars/{phd.json()['id']}/stage",
                headers=hdr,
                json={"stage": "SYNOPSIS"},
            ).json()["stage"]
            == "SYNOPSIS"
        )
        assert len(client.get("/api/v1/research/phd-scholars", headers=hdr).json()) == 1
