from __future__ import annotations

import uuid

import pytest
from django_bolt.testing import TestClient

from apps.academic.models import Programme
from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_admission_full_crud_seat_matrix_offers_enrolment_and_promotion() -> None:
    inst = Institution.objects.create(code="ADM01", name="Admission Inst", slug="adm-01")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="admadmin@adm01.edu",
        password="AdmPassword!123",
        full_name="Admissions Chair",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    prog = Programme.objects.create(institution=inst, code="BCA", name="BCA")

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "admadmin@adm01.edu", "password": "AdmPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        # 1. Cycle create, list, detail, patch
        cycle = client.post(
            "/api/v1/admission/cycles",
            headers=hdr,
            json={
                "code": "2026-INTAKE",
                "name": "2026 Intake",
                "start_date": "2026-03-01",
                "end_date": "2026-08-31",
            },
        )
        assert cycle.status_code == 201
        cycle_id = cycle.json()["id"]
        assert len(client.get("/api/v1/admission/cycles?is_active=true", headers=hdr).json()) == 1
        assert client.get(f"/api/v1/admission/cycles/{cycle_id}", headers=hdr).status_code == 200
        assert (
            client.patch(
                f"/api/v1/admission/cycles/{cycle_id}",
                headers=hdr,
                json={"name": "2026 Main Intake"},
            ).json()["name"]
            == "2026 Main Intake"
        )

        # 2. Seat Matrix: 1 GENERAL seat
        sm = client.put(
            "/api/v1/admission/seat-matrix",
            headers=hdr,
            json={
                "cycle_id": cycle_id,
                "programme_id": str(prog.id),
                "category": "GENERAL",
                "total_seats": 1,
            },
        )
        assert sm.status_code == 200
        assert sm.json()["available_seats"] == 1
        assert (
            len(
                client.get(f"/api/v1/admission/seat-matrix?cycle_id={cycle_id}", headers=hdr).json()
            )
            == 1
        )

        # 3. Enquiry create, list, update, convert to application
        enq = client.post(
            "/api/v1/admission/enquiries",
            headers=hdr,
            json={
                "cycle_id": cycle_id,
                "programme_id": str(prog.id),
                "applicant_name": "Rohan Kumar",
                "email": "rohan@applicant.edu",
            },
        )
        assert enq.status_code == 201
        enq_id = enq.json()["id"]
        assert (
            client.get(f"/api/v1/admission/enquiries?cycle_id={cycle_id}", headers=hdr).json()[
                "meta"
            ]["total"]
            == 1
        )
        assert (
            client.patch(
                f"/api/v1/admission/enquiries/{enq_id}",
                headers=hdr,
                json={"status": "CONTACTED", "notes": "Called candidate"},
            ).json()["status"]
            == "CONTACTED"
        )
        app1 = client.post(
            f"/api/v1/admission/enquiries/{enq_id}/convert",
            headers=hdr,
            json={"category": "GENERAL", "qualifying_score": 88.5},
        )
        assert app1.status_code == 201
        app1_id = app1.json()["id"]

        app2 = client.post(
            "/api/v1/admission/applications",
            headers=hdr,
            json={
                "cycle_id": cycle_id,
                "programme_id": str(prog.id),
                "applicant_name": "Priya Nair",
                "email": "priya@applicant.edu",
                "category": "GENERAL",
                "qualifying_score": 92.0,
            },
        )
        assert app2.status_code == 201
        app2_id = app2.json()["id"]

        # Applications list, search, update
        apps_page = client.get("/api/v1/admission/applications?search=Priya", headers=hdr).json()
        assert apps_page["meta"]["total"] == 1
        assert (
            client.patch(
                f"/api/v1/admission/applications/{app2_id}",
                headers=hdr,
                json={"phone": "+919800000099"},
            ).json()["phone"]
            == "+919800000099"
        )

        # 4. Entrance scores + Merit list generate & GET
        assert (
            client.post(
                f"/api/v1/admission/applications/{app1_id}/entrance-score",
                headers=hdr,
                json={
                    "exam_name": "CM-CET",
                    "roll_number": "CET101",
                    "score": 80.0,
                    "exam_date": "2026-05-10",
                },
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/v1/admission/applications/{app2_id}/entrance-score",
                headers=hdr,
                json={
                    "exam_name": "CM-CET",
                    "roll_number": "CET102",
                    "score": 85.0,
                    "exam_date": "2026-05-10",
                },
            ).status_code
            == 200
        )

        merit = client.post(
            "/api/v1/admission/merit-list",
            headers=hdr,
            json={"cycle_id": cycle_id, "programme_id": str(prog.id), "top_n": 10},
        )
        assert merit.status_code == 200
        assert merit.json()[0]["id"] == app2_id
        assert merit.json()[0]["merit_rank"] == 1
        merit_get = client.get(
            f"/api/v1/admission/merit-list?cycle_id={cycle_id}&programme_id={prog.id}",
            headers=hdr,
        )
        assert merit_get.status_code == 200
        assert len(merit_get.json()) == 2

        # 5. Document verification + list
        ver = client.post(
            f"/api/v1/admission/applications/{app2_id}/verify",
            headers=hdr,
            json={
                "document_id": str(uuid.uuid4()),
                "document_type": "MARKSHEET_12",
                "status": "VERIFIED",
            },
        )
        assert ver.status_code == 201
        assert (
            len(
                client.get(
                    f"/api/v1/admission/applications/{app2_id}/verifications", headers=hdr
                ).json()
            )
            == 1
        )

        # 6. Issue offer -> accept -> enrol -> detail check
        offer = client.post(
            f"/api/v1/admission/applications/{app2_id}/offer",
            headers=hdr,
            json={"remarks": "Merit Rank 1"},
        )
        assert offer.status_code == 201
        offer_id = offer.json()["id"]
        assert len(client.get("/api/v1/admission/offers?status=ISSUED", headers=hdr).json()) == 1

        accepted = client.post(
            f"/api/v1/admission/offers/{offer_id}/respond",
            headers=hdr,
            json={"decision": "ACCEPTED"},
        )
        assert accepted.status_code == 200
        assert accepted.json()["status"] == "ACCEPTED"

        detail = client.get(f"/api/v1/admission/applications/{app2_id}", headers=hdr)
        assert detail.status_code == 200
        assert detail.json()["entrance_score"]["roll_number"] == "CET102"
        assert detail.json()["offer"]["status"] == "ACCEPTED"

        stu = client.post(
            f"/api/v1/admission/applications/{app2_id}/enrol",
            headers=hdr,
            json={"admission_year": 2026, "roll_number": "BCA26001"},
        )
        assert stu.status_code == 201
        stu_id = stu.json()["id"]

        # Seat matrix filled -> second GENERAL applicant enrolment is blocked (409)
        blocked_enrol = client.post(
            f"/api/v1/admission/applications/{app1_id}/enrol",
            headers=hdr,
            json={"admission_year": 2026},
        )
        assert blocked_enrol.status_code == 409

        # 7. Student list, detail, update, promote
        assert (
            client.get(
                f"/api/v1/admission/students?programme_id={prog.id}&search=Priya", headers=hdr
            ).json()["meta"]["total"]
            == 1
        )
        assert (
            client.patch(
                f"/api/v1/admission/students/{stu_id}",
                headers=hdr,
                json={"roll_number": "BCA-2026-001"},
            ).json()["roll_number"]
            == "BCA-2026-001"
        )
        prom = client.post(
            "/api/v1/admission/students/promote",
            headers=hdr,
            json={"programme_id": str(prog.id), "from_semester": 1, "to_semester": 2},
        )
        assert prom.status_code == 200
        assert prom.json()["promoted"] == 1

        # 8. Guardian CRUD
        grd = client.post(
            f"/api/v1/admission/students/{stu_id}/guardians",
            headers=hdr,
            json={"name": "Suresh Nair", "relation": "Father", "phone": "+919800000001"},
        )
        assert grd.status_code == 201
        grd_id = grd.json()["id"]

        stu_detail = client.get(f"/api/v1/admission/students/{stu_id}", headers=hdr)
        assert stu_detail.status_code == 200
        assert stu_detail.json()["student"]["current_semester"] == 2
        assert len(stu_detail.json()["guardians"]) == 1

        assert (
            len(client.get(f"/api/v1/admission/students/{stu_id}/guardians", headers=hdr).json())
            == 1
        )
        assert (
            client.patch(
                f"/api/v1/admission/guardians/{grd_id}",
                headers=hdr,
                json={"phone": "+919800000002"},
            ).json()["phone"]
            == "+919800000002"
        )
        assert (
            client.delete(f"/api/v1/admission/guardians/{grd_id}", headers=hdr).status_code == 200
        )
