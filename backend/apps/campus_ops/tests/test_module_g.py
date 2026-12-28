from __future__ import annotations

import pytest
from django_bolt.testing import TestClient

from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_campus_ops_bookings_library_hostel_transport_security_and_inventory() -> None:
    inst = Institution.objects.create(code="OPS01", name="Ops College", slug="ops-01")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="ops@ops01.edu",
        password="OpsPassword!123",
        full_name="Estate Officer",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)
    stu = User.objects.create_user(
        email="stu@ops01.edu",
        password="StuPassword!123",
        full_name="Hostel Student",
        institution=inst,
    )

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "ops@ops01.edu", "password": "OpsPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        # Facility + booking conflict check
        fac = client.post(
            "/api/v1/campus-ops/facilities",
            headers=hdr,
            json={"code": "AUDI-1", "name": "Main Auditorium", "capacity": 500},
        )
        assert fac.status_code == 201
        fac_id = fac.json()["id"]

        b1 = client.post(
            "/api/v1/campus-ops/bookings",
            headers=hdr,
            json={
                "facility_id": fac_id,
                "purpose": "Orientation",
                "start_at": "2026-08-10T09:00:00Z",
                "end_at": "2026-08-10T12:00:00Z",
            },
        )
        assert b1.status_code == 201
        assert (
            client.post(
                "/api/v1/campus-ops/bookings",
                headers=hdr,
                json={
                    "facility_id": fac_id,
                    "purpose": "Conflict Event",
                    "start_at": "2026-08-10T11:00:00Z",
                    "end_at": "2026-08-10T13:00:00Z",
                },
            ).status_code
            == 409
        )

        # Maintenance ticket + Security visitor
        tkt = client.post(
            "/api/v1/campus-ops/maintenance/tickets",
            headers=hdr,
            json={"title": "Projector bulb", "priority": "HIGH", "facility_id": fac_id},
        )
        assert tkt.status_code == 201
        assert (
            client.post(
                f"/api/v1/campus-ops/maintenance/tickets/{tkt.json()['id']}/resolve",
                headers=hdr,
            ).json()["status"]
            == "RESOLVED"
        )

        vis = client.post(
            "/api/v1/campus-ops/security/visitors/checkin",
            headers=hdr,
            json={"visitor_name": "Vendor X", "purpose": "Lab Delivery"},
        )
        assert vis.status_code == 201
        assert (
            client.post(
                f"/api/v1/campus-ops/security/visitors/{vis.json()['id']}/checkout",
                headers=hdr,
            ).json()["checked_out_at"]
            is not None
        )

        # Library issue & return
        bk = client.post(
            "/api/v1/campus-ops/library/books",
            headers=hdr,
            json={
                "isbn": "978-0131103627",
                "title": "The C Programming Language",
                "total_copies": 1,
            },
        )
        assert bk.status_code == 201
        ln = client.post(
            "/api/v1/campus-ops/library/loans",
            headers=hdr,
            json={
                "book_id": bk.json()["id"],
                "borrower_user_id": str(stu.id),
                "due_date": "2026-09-01",
            },
        )
        assert ln.status_code == 201
        assert (
            client.post(
                "/api/v1/campus-ops/library/loans",
                headers=hdr,
                json={
                    "book_id": bk.json()["id"],
                    "borrower_user_id": str(admin.id),
                    "due_date": "2026-09-01",
                },
            ).status_code
            == 409
        )
        assert (
            client.post(
                f"/api/v1/campus-ops/library/loans/{ln.json()['id']}/return", headers=hdr
            ).json()["status"]
            == "RETURNED"
        )

        # Hostel & Transport capacity + vacate/cancel
        rm = client.post(
            "/api/v1/campus-ops/hostel/rooms",
            headers=hdr,
            json={"hostel_name": "Block A", "room_number": "101", "capacity": 1},
        )
        assert rm.status_code == 201
        alloc = client.post(
            "/api/v1/campus-ops/hostel/allocations",
            headers=hdr,
            json={"room_id": rm.json()["id"], "student_user_id": str(stu.id)},
        )
        assert alloc.status_code == 201
        assert (
            client.post(
                "/api/v1/campus-ops/hostel/allocations",
                headers=hdr,
                json={"room_id": rm.json()["id"], "student_user_id": str(admin.id)},
            ).status_code
            == 409
        )
        vac = client.post(
            f"/api/v1/campus-ops/hostel/allocations/{alloc.json()['id']}/vacate", headers=hdr
        )
        assert vac.status_code == 200
        assert vac.json()["status"] == "VACATED"
        assert (
            len(
                client.get(
                    "/api/v1/campus-ops/hostel/rooms?available_only=true", headers=hdr
                ).json()
            )
            == 1
        )
        assert len(client.get("/api/v1/campus-ops/hostel/allocations", headers=hdr).json()) == 1

        rt = client.post(
            "/api/v1/campus-ops/transport/routes",
            headers=hdr,
            json={"route_code": "R-01", "name": "City Center", "capacity": 2},
        )
        assert rt.status_code == 201
        tp = client.post(
            "/api/v1/campus-ops/transport/passes",
            headers=hdr,
            json={
                "route_id": rt.json()["id"],
                "student_user_id": str(stu.id),
                "valid_until": "2027-06-30",
            },
        )
        assert tp.status_code == 201
        assert (
            client.post(
                f"/api/v1/campus-ops/transport/passes/{tp.json()['id']}/cancel", headers=hdr
            ).json()["status"]
            == "CANCELLED"
        )
        assert len(client.get("/api/v1/campus-ops/transport/routes", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/campus-ops/transport/passes", headers=hdr).json()) == 1

        # Lab inventory + low-stock filter + overdue book fine + remaining GETs
        inv = client.post(
            "/api/v1/campus-ops/inventory",
            headers=hdr,
            json={
                "sku": "OSC-100",
                "name": "Digital Oscilloscope",
                "lab_name": "ECE Lab",
                "quantity_on_hand": 12,
                "reorder_level": 5,
            },
        )
        assert inv.status_code == 201
        low_inv = client.post(
            "/api/v1/campus-ops/inventory",
            headers=hdr,
            json={
                "sku": "RES-10",
                "name": "Resistor Pack",
                "lab_name": "ECE Lab",
                "quantity_on_hand": 2,
                "reorder_level": 5,
            },
        )
        assert low_inv.status_code == 201
        assert (
            len(client.get("/api/v1/campus-ops/inventory?low_stock_only=true", headers=hdr).json())
            == 1
        )
        assert (
            client.post(
                "/api/v1/campus-ops/library/loans",
                headers=hdr,
                json={
                    "book_id": bk.json()["id"],
                    "borrower_user_id": str(stu.id),
                    "due_date": "2020-01-01",
                },
            ).status_code
            == 201
        )
        overdue_id = client.get(
            "/api/v1/campus-ops/library/loans?status=ISSUED", headers=hdr
        ).json()[0]["id"]
        ret_overdue = client.post(
            f"/api/v1/campus-ops/library/loans/{overdue_id}/return", headers=hdr
        )
        assert ret_overdue.json()["fine_amount"] > 0

        assert len(client.get("/api/v1/campus-ops/facilities", headers=hdr).json()) == 1
        assert (
            client.patch(
                f"/api/v1/campus-ops/facilities/{fac_id}",
                headers=hdr,
                json={"capacity": 600},
            ).json()["capacity"]
            == 600
        )
        assert (
            client.post(
                f"/api/v1/campus-ops/bookings/{b1.json()['id']}/cancel", headers=hdr
            ).json()["status"]
            == "CANCELLED"
        )
        assert len(client.get("/api/v1/campus-ops/bookings", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/campus-ops/maintenance/tickets", headers=hdr).json()) == 1
        assert len(client.get("/api/v1/campus-ops/security/visitors", headers=hdr).json()) == 1
        assert (
            len(
                client.get(
                    "/api/v1/campus-ops/library/books?search=Programming", headers=hdr
                ).json()
            )
            == 1
        )
