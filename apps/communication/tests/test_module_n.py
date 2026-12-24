from __future__ import annotations

import pytest
from django_bolt.testing import TestClient

from apps.communication.adapters import RecordingChannelAdapter
from apps.core.outbox import enqueue_outbox_event, relay_pending_outbox_events
from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_communication_circulars_templates_retries_and_consent() -> None:
    RecordingChannelAdapter.clear()
    inst = Institution.objects.create(code="COM01", name="Comm College", slug="com-01")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="admin@com01.edu",
        password="CommPassword!123",
        full_name="Comm Admin",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)

    student = User.objects.create_user(
        email="student@com01.edu",
        password="StudentPassword!123",
        full_name="Student One",
        institution=inst,
    )

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@com01.edu", "password": "CommPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        # Template + render + send
        t_resp = client.post(
            "/api/v1/communication/templates",
            headers=hdr,
            json={
                "code": "FEE_DUE",
                "name": "Fee Reminder",
                "channel": "EMAIL",
                "subject_template": "Fee due for {{name}}",
                "body_template": "Please pay INR {{amount}}.",
                "variables_schema": ["name", "amount"],
            },
        )
        assert t_resp.status_code == 201
        assert len(client.get("/api/v1/communication/templates", headers=hdr).json()) == 1

        # Circular create + publish (emits outbox event)
        c_resp = client.post(
            "/api/v1/communication/circulars",
            headers=hdr,
            json={
                "title": "Semester Registration Open",
                "body": "Register by Friday.",
                "category": "ACADEMIC",
                "target_audience": "STUDENTS",
            },
        )
        assert c_resp.status_code == 201
        circ_id = c_resp.json()["id"]
        pub_resp = client.post(f"/api/v1/communication/circulars/{circ_id}/publish", headers=hdr)
        assert pub_resp.status_code == 200
        assert pub_resp.json()["status"] == "PUBLISHED"
        assert (
            client.get("/api/v1/communication/circulars", headers=hdr).json()["meta"]["total"] == 1
        )

        # Send notification via template -> delivered via adapter
        msg_ok = client.post(
            "/api/v1/communication/notifications/send",
            headers=hdr,
            json={
                "channel": "EMAIL",
                "recipient_address": "student@com01.edu",
                "recipient_user_id": str(student.id),
                "template_code": "FEE_DUE",
                "variables": {"name": "Student One", "amount": 5000},
            },
        )
        assert msg_ok.status_code == 201, msg_ok.text
        assert msg_ok.json()["status"] == "SENT"
        assert "INR 5000" in msg_ok.json()["body"]

        # Simulate failing recipient -> retry after recovery succeeds
        RecordingChannelAdapter.failing_recipients.add("flaky@com01.edu")
        msg_fail = client.post(
            "/api/v1/communication/notifications/send",
            headers=hdr,
            json={
                "channel": "SMS",
                "recipient_address": "flaky@com01.edu",
                "body": "Urgent alert",
            },
        )
        assert msg_fail.status_code == 201
        assert msg_fail.json()["status"] == "QUEUED"
        assert msg_fail.json()["attempts"] == 1

        RecordingChannelAdapter.failing_recipients.clear()
        retried = client.post(
            f"/api/v1/communication/notifications/{msg_fail.json()['id']}/retry",
            headers=hdr,
        )
        assert retried.status_code == 200
        assert retried.json()["status"] == "SENT"
        assert retried.json()["attempts"] == 2

        # Opt-out preference blocks delivery
        opt_out = client.post(
            "/api/v1/communication/preferences",
            headers=hdr,
            json={
                "user_id": str(student.id),
                "channel": "WHATSAPP",
                "category": "MARKETING",
                "is_opted_in": False,
            },
        )
        assert opt_out.status_code == 200
        skipped = client.post(
            "/api/v1/communication/notifications/send",
            headers=hdr,
            json={
                "channel": "WHATSAPP",
                "category": "MARKETING",
                "recipient_user_id": str(student.id),
                "recipient_address": "+919876543210",
                "body": "Campus fest",
            },
        )
        assert skipped.status_code == 201
        assert skipped.json()["status"] == "SKIPPED_NO_CONSENT"
        assert len(client.get("/api/v1/communication/notifications", headers=hdr).json()) >= 3

        # Outbox relay triggers in-app notification on system.approval.decided
        enqueue_outbox_event(
            institution_id=inst.id,
            event_type="system.approval.decided",
            aggregate_type="ApprovalRequest",
            aggregate_id=circ_id,
            payload={"status": "APPROVED"},
        )
        assert relay_pending_outbox_events() >= 1

        # Circular update, broadcast fan-out, archive, and notification detail with attempts
        assert (
            client.patch(
                f"/api/v1/communication/circulars/{circ_id}",
                headers=hdr,
                json={"title": "Semester Registration Extended"},
            ).json()["title"]
            == "Semester Registration Extended"
        )
        bcast = client.post(f"/api/v1/communication/circulars/{circ_id}/broadcast", headers=hdr)
        assert bcast.status_code == 200
        assert bcast.json()["dispatched_count"] == 2
        assert (
            client.post(f"/api/v1/communication/circulars/{circ_id}/archive", headers=hdr).json()[
                "status"
            ]
            == "ARCHIVED"
        )
        detail = client.get(
            f"/api/v1/communication/notifications/{msg_fail.json()['id']}", headers=hdr
        )
        assert detail.status_code == 200
        assert len(detail.json()["delivery_attempts"]) == 2
