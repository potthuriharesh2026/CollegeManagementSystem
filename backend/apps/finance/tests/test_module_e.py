from __future__ import annotations

import hashlib
import hmac
import json

import pytest
from django.conf import settings
from django.utils import timezone
from django_bolt.testing import TestClient

from apps.core.rls import tenant_atomic
from apps.finance.models import JournalEntry
from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api


@pytest.mark.django_db(transaction=True)
def test_finance_invoicing_idempotent_payments_webhook_refund_ledger_and_recon() -> None:
    inst = Institution.objects.create(code="FIN01", name="Finance College", slug="fin-01")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="finadmin@fin01.edu",
        password="FinPassword!123",
        full_name="Finance Officer",
        institution=inst,
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)

    with TestClient(api) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "finadmin@fin01.edu", "password": "FinPassword!123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        head = client.post(
            "/api/v1/finance/fee-heads",
            headers=hdr,
            json={"code": "TUI", "name": "Tuition Fee", "category": "TUITION"},
        )
        assert head.status_code == 201

        fs = client.post(
            "/api/v1/finance/fee-structures",
            headers=hdr,
            json={
                "code": "BTECH-S1",
                "name": "BTech Sem 1 Fee",
                "line_items": [{"fee_head_code": "TUI", "amount": 50000}],
            },
        )
        assert fs.status_code == 201

        inv = client.post(
            "/api/v1/finance/invoices",
            headers=hdr,
            json={"account_ref": "stu001@fin01.edu", "fee_structure_id": fs.json()["id"]},
        )
        assert inv.status_code == 201
        inv_id = inv.json()["id"]
        assert inv.json()["total_amount"] == 50000.0

        # Idempotent offline partial payment
        pay1 = client.post(
            "/api/v1/finance/payments/record",
            headers={**hdr, "Idempotency-Key": "pay-idem-001"},
            json={"invoice_id": inv_id, "amount": 20000.0, "gateway": "NEFT"},
        )
        assert pay1.status_code == 201
        assert pay1.json()["status"] == "CAPTURED"
        assert pay1.json()["receipt_number"].startswith("RCPT-")
        assert pay1.json()["replayed"] is False

        pay1_replay = client.post(
            "/api/v1/finance/payments/record",
            headers={**hdr, "Idempotency-Key": "pay-idem-001"},
            json={"invoice_id": inv_id, "amount": 20000.0, "gateway": "NEFT"},
        )
        assert pay1_replay.status_code == 201
        assert pay1_replay.json()["replayed"] is True
        assert pay1_replay.json()["id"] == pay1.json()["id"]

        # Gateway initiated payment + HMAC signed webhook capture
        pay2 = client.post(
            "/api/v1/finance/payments/record",
            headers=hdr,
            json={
                "invoice_id": inv_id,
                "amount": 30000.0,
                "gateway": "RAZORPAY",
                "gateway_order_id": "ORD-RZP-1001",
            },
        )
        assert pay2.status_code == 201
        assert pay2.json()["status"] == "INITIATED"

        webhook_body = json.dumps(
            {
                "institution_id": str(inst.id),
                "gateway_order_id": "ORD-RZP-1001",
                "gateway_payment_id": "pay_rzp_999",
                "amount": 30000.0,
                "status": "CAPTURED",
            }
        ).encode("utf-8")
        bad_wh = client.post(
            "/api/v1/finance/webhooks/gateway",
            content=webhook_body,
            headers={"Content-Type": "application/json", "X-Gateway-Signature": "invalid"},
        )
        assert bad_wh.status_code == 401

        sig = hmac.new(
            settings.SECRET_KEY.encode("utf-8"), webhook_body, hashlib.sha256
        ).hexdigest()
        good_wh = client.post(
            "/api/v1/finance/webhooks/gateway",
            content=webhook_body,
            headers={"Content-Type": "application/json", "X-Gateway-Signature": sig},
        )
        assert good_wh.status_code == 200
        assert good_wh.json()["status"] == "CAPTURED"
        assert good_wh.json()["receipt_number"].startswith("RCPT-")

        # Reconciliation matches 50000.0
        recon = client.post(
            "/api/v1/finance/reconciliations",
            headers=hdr,
            json={
                "reconciliation_date": str(timezone.localdate()),
                "statement_reference": "HDFC-STMT-01",
                "expected_settlement_amount": 50000.0,
            },
        )
        assert recon.status_code == 201
        assert recon.json()["status"] == "COMPLETED"
        assert recon.json()["matched_count"] == 2

        # Refund restores balance due
        rf_req = client.post(
            "/api/v1/finance/refunds",
            headers=hdr,
            json={"payment_id": pay1.json()["id"], "amount": 5000.0, "reason": "Scholarship"},
        )
        assert rf_req.status_code == 201
        rf_proc = client.post(f"/api/v1/finance/refunds/{rf_req.json()['id']}/process", headers=hdr)
        assert rf_proc.status_code == 200
        assert rf_proc.json()["status"] == "PROCESSED"

        dues = client.get("/api/v1/finance/dues", headers=hdr)
        assert dues.status_code == 200
        assert dues.json()[0]["balance_due"] == 5000.0

        bgt = client.post(
            "/api/v1/finance/budgets",
            headers=hdr,
            json={"fiscal_year": "2026-27", "allocated_amount": 1500000.0},
        )
        assert bgt.status_code == 201
        bgt_id = bgt.json()["id"]

        # New end-to-end Finance GET/PATCH/waive/late-fee/cancel/journal/budget flows
        assert len(client.get("/api/v1/finance/fee-heads", headers=hdr).json()) == 1
        assert (
            client.patch(
                f"/api/v1/finance/fee-heads/{head.json()['id']}",
                headers=hdr,
                json={"name": "Tuition & Lab Fee", "is_refundable": True},
            ).json()["is_refundable"]
            is True
        )
        assert len(client.get("/api/v1/finance/fee-structures", headers=hdr).json()) == 1
        assert (
            client.get(f"/api/v1/finance/fee-structures/{fs.json()['id']}", headers=hdr).status_code
            == 200
        )
        assert client.get("/api/v1/finance/invoices", headers=hdr).json()["meta"]["total"] == 1
        assert client.get(f"/api/v1/finance/invoices/{inv_id}", headers=hdr).status_code == 200
        assert (
            len(client.get(f"/api/v1/finance/payments?invoice_id={inv_id}", headers=hdr).json())
            == 2
        )
        assert (
            len(client.get(f"/api/v1/finance/receipts?invoice_id={inv_id}", headers=hdr).json())
            == 2
        )
        assert (
            len(client.get(f"/api/v1/finance/refunds?invoice_id={inv_id}", headers=hdr).json()) == 1
        )
        assert len(client.get("/api/v1/finance/reconciliations", headers=hdr).json()) == 1

        # Second invoice: late fee, waiver, then separate invoice cancelled
        inv2 = client.post(
            "/api/v1/finance/invoices",
            headers=hdr,
            json={"account_ref": "stu002@fin01.edu", "total_amount": 10000.0},
        ).json()
        assert (
            client.post(
                f"/api/v1/finance/invoices/{inv2['id']}/late-fee",
                headers=hdr,
                json={"amount": 500.0, "reason": "Late submission"},
            ).json()["total_amount"]
            == 10500.0
        )
        assert (
            client.post(
                f"/api/v1/finance/invoices/{inv2['id']}/waive",
                headers=hdr,
                json={"amount": 1500.0, "reason": "Merit waiver"},
            ).json()["total_amount"]
            == 9000.0
        )

        inv3 = client.post(
            "/api/v1/finance/invoices",
            headers=hdr,
            json={"account_ref": "stu003@fin01.edu", "total_amount": 5000.0},
        ).json()
        assert (
            client.post(f"/api/v1/finance/invoices/{inv3['id']}/cancel", headers=hdr).json()[
                "status"
            ]
            == "CANCELLED"
        )

        # Manual journal + budget utilization + ledger inspection
        assert (
            client.post(
                "/api/v1/finance/journals",
                headers=hdr,
                json={
                    "description": "Audit adjustment",
                    "entry_date": str(timezone.localdate()),
                    "lines": [
                        {
                            "account_code": "5090-AUDIT",
                            "debit": 1000.0,
                            "credit": 0.0,
                            "account_type": "EXPENSE",
                        },
                        {
                            "account_code": "1010-CASH-BANK",
                            "debit": 0.0,
                            "credit": 1000.0,
                            "account_type": "ASSET",
                        },
                    ],
                },
            ).status_code
            == 201
        )
        assert (
            client.post(
                f"/api/v1/finance/budgets/{bgt_id}/utilize",
                headers=hdr,
                json={"amount": 50000.0, "description": "Lab servers"},
            ).json()["utilized_amount"]
            == 50000.0
        )
        assert (
            len(client.get("/api/v1/finance/budgets?fiscal_year=2026-27", headers=hdr).json()) == 1
        )
        assert len(client.get("/api/v1/finance/ledger-accounts", headers=hdr).json()) >= 3
        assert client.get("/api/v1/finance/journals", headers=hdr).json()["meta"]["total"] == 6

    with tenant_atomic(inst.id):
        entries = list(JournalEntry.objects.filter(institution_id=inst.id))
        assert len(entries) == 6
        for je in entries:
            assert je.total_debit == je.total_credit
