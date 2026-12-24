from __future__ import annotations

import uuid

import pytest
from django_bolt.testing import TestClient

from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_graduation_alumni_and_accreditation_flows() -> None:
    inst = Institution.objects.create(code="KLM01", name="KLM Institute", slug="klm-01")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="klm@klm01.edu",
        password="KlmPassword!123",
        full_name="Registrar & IQAC",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    stu = User.objects.create_user(
        email="grad@klm01.edu",
        password="GradPassword!123",
        full_name="Graduating Student",
        institution=inst,
    )

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "klm@klm01.edu", "password": "KlmPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        # Graduation: incomplete clearance blocks certificate issuance
        conv = client.post(
            "/api/v1/graduation/convocations",
            headers=hdr,
            json={"code": "CONV-2026", "name": "12th Convocation", "ceremony_date": "2027-01-15"},
        )
        assert conv.status_code == 201

        assert (
            client.post(
                "/api/v1/graduation/clearances",
                headers=hdr,
                json={
                    "student_user_id": str(stu.id),
                    "library_cleared": True,
                    "hostel_cleared": False,
                    "finance_cleared": True,
                    "lab_cleared": True,
                },
            ).json()["all_cleared"]
            is False
        )
        assert (
            client.post(
                "/api/v1/graduation/certificates",
                headers=hdr,
                json={
                    "student_user_id": str(stu.id),
                    "programme_name": "B.Tech CSE",
                    "cgpa": 9.1,
                    "convocation_id": conv.json()["id"],
                },
            ).status_code
            == 409
        )

        # Complete all clearances -> issue & verify degree certificate
        assert (
            client.post(
                "/api/v1/graduation/clearances",
                headers=hdr,
                json={
                    "student_user_id": str(stu.id),
                    "library_cleared": True,
                    "hostel_cleared": True,
                    "finance_cleared": True,
                    "lab_cleared": True,
                },
            ).json()["all_cleared"]
            is True
        )
        cert = client.post(
            "/api/v1/graduation/certificates",
            headers=hdr,
            json={
                "student_user_id": str(stu.id),
                "programme_name": "B.Tech CSE",
                "cgpa": 9.1,
                "convocation_id": conv.json()["id"],
            },
        )
        assert cert.status_code == 201
        vcode = cert.json()["verification_code"]

        verified = client.get(f"/api/v1/graduation/certificates/verify/{vcode}", headers=hdr)
        assert verified.status_code == 200
        assert verified.json()["valid"] is True
        assert verified.json()["cgpa"] == 9.1

        # Alumni: profile, mentorship, event, donation
        alum = client.post(
            "/api/v1/alumni/profiles",
            headers=hdr,
            json={
                "user_id": str(stu.id),
                "full_name": "Graduating Student",
                "email": "grad@klm01.edu",
                "graduation_year": 2026,
                "programme_name": "B.Tech CSE",
                "current_company": "Acme Tech",
                "willing_to_mentor": True,
            },
        )
        assert alum.status_code == 201
        alum_id = alum.json()["id"]
        assert len(client.get("/api/v1/alumni/profiles", headers=hdr).json()) == 1

        assert (
            client.post(
                "/api/v1/alumni/mentorships",
                headers=hdr,
                json={
                    "alumni_id": alum_id,
                    "student_user_id": str(admin.id),
                    "topic": "System Design",
                },
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/alumni/events",
                headers=hdr,
                json={"title": "Annual Alumni Meet", "event_date": "2027-02-10"},
            ).status_code
            == 201
        )
        don = client.post(
            "/api/v1/alumni/donations",
            headers=hdr,
            json={"alumni_id": alum_id, "amount": 25000.0},
        )
        assert don.status_code == 201
        assert don.json()["receipt_reference"].startswith("ALUM-")

        # Accreditation: NAAC cycle, metric, evidence, IQAC audit report
        cyc = client.post(
            "/api/v1/accreditation/cycles",
            headers=hdr,
            json={"framework": "NAAC", "code": "NAAC-2026", "title": "NAAC Cycle 3"},
        )
        assert cyc.status_code == 201
        cyc_id = cyc.json()["id"]

        m1 = client.post(
            "/api/v1/accreditation/metrics",
            headers=hdr,
            json={
                "cycle_id": cyc_id,
                "criterion_code": "C1.1",
                "title": "Curricular Design",
                "target_value": 100.0,
                "achieved_value": 92.0,
            },
        )
        assert m1.status_code == 201

        assert (
            client.post(
                "/api/v1/accreditation/evidence",
                headers=hdr,
                json={
                    "metric_id": m1.json()["id"],
                    "document_id": str(uuid.uuid4()),
                    "title": "BOS Minutes 2026",
                },
            ).status_code
            == 201
        )

        rep = client.post(
            "/api/v1/accreditation/iqac-reports",
            headers=hdr,
            json={"cycle_id": cyc_id},
        )
        assert rep.status_code == 201
        assert rep.json()["overall_score"] == 92.0

        # Verify new Module K, L, M GET/PATCH/workflow endpoints
        assert len(client.get("/api/v1/graduation/clearances", headers=hdr).json()) == 1
        assert (
            client.post(f"/api/v1/graduation/clearances/{stu.id}/sync", headers=hdr).json()[
                "all_cleared"
            ]
            is True
        )
        assert len(client.get("/api/v1/graduation/convocations", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/graduation/certificates", headers=hdr).json()) == 1
        rev_cert = client.post(
            f"/api/v1/graduation/certificates/{cert.json()['id']}/revoke", headers=hdr
        )
        assert rev_cert.json()["revoked"] is True
        assert (
            client.get(f"/api/v1/graduation/certificates/verify/{vcode}", headers=hdr).json()[
                "valid"
            ]
            is False
        )

        assert (
            client.patch(
                f"/api/v1/alumni/profiles/{alum_id}",
                headers=hdr,
                json={"designation": "Staff Engineer"},
            ).json()["designation"]
            == "Staff Engineer"
        )
        assert len(client.get("/api/v1/alumni/mentorships", headers=hdr).json()) == 1
        ev_id = client.get("/api/v1/alumni/events", headers=hdr).json()[0]["id"]
        assert (
            client.post(f"/api/v1/alumni/events/{ev_id}/rsvp", headers=hdr).json()["rsvp_count"]
            == 1
        )
        assert len(client.get("/api/v1/alumni/donations", headers=hdr).json()) == 1

        assert len(client.get("/api/v1/accreditation/cycles", headers=hdr).json()) == 1
        assert (
            client.patch(
                f"/api/v1/accreditation/cycles/{cyc_id}",
                headers=hdr,
                json={"status": "SUBMITTED"},
            ).json()["status"]
            == "SUBMITTED"
        )
        summary = client.get(f"/api/v1/accreditation/cycles/{cyc_id}/summary", headers=hdr).json()
        assert summary["metrics_count"] == 1
        assert summary["evidence_count"] == 1
        assert len(client.get("/api/v1/accreditation/metrics", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/accreditation/evidence", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/accreditation/iqac-reports", headers=hdr).json()) == 1
