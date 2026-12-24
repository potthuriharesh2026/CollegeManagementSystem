from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from django.conf import settings
from django.utils import timezone
from django_bolt.testing import TestClient

from apps.core.rls import tenant_atomic
from apps.finance.models import FeeInvoice, JournalEntry, LedgerAccount, StudentFeeAccount
from apps.system.models import Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api
from tests.audit.helpers import auth_headers, login, setup_two_tenants


@pytest.mark.django_db(transaction=True)
def test_tier4_money_decimal_precision_idempotency_and_webhook_security() -> None:
    inst_a, inst_b, admin_a, admin_b, _ = setup_two_tenants("MON4")

    with TestClient(api) as client:
        hdr_a = auth_headers(login(client, admin_a.email, "AuditPassword!123")["access_token"])

        inv = client.post(
            "/api/v1/finance/invoices",
            headers=hdr_a,
            json={"account_ref": "dec@mon4.edu", "total_amount": 100.10},
        ).json()
        inv_id = inv["id"]

        # Partial payments using Decimal precision (0.10 + 0.20 + 99.80 = 100.10 exact)
        p1 = client.post(
            "/api/v1/finance/payments/record",
            headers={**hdr_a, "Idempotency-Key": "dec-key-1"},
            json={"invoice_id": inv_id, "amount": 0.10, "gateway": "OFFLINE"},
        )
        assert p1.status_code == 201

        # Same Idempotency-Key with DIFFERENT payload must be rejected 409
        mismatch = client.post(
            "/api/v1/finance/payments/record",
            headers={**hdr_a, "Idempotency-Key": "dec-key-1"},
            json={"invoice_id": inv_id, "amount": 0.25, "gateway": "OFFLINE"},
        )
        assert mismatch.status_code == 409

        p2 = client.post(
            "/api/v1/finance/payments/record",
            headers=hdr_a,
            json={"invoice_id": inv_id, "amount": 0.20, "gateway": "NEFT"},
        )
        assert p2.status_code == 201

        # Forged webhook signature -> 401
        wh_payload = {
            "institution_id": str(inst_b.id),  # wrong tenant too
            "gateway_order_id": "ORD-NONE",
            "gateway_payment_id": "PAY-NONE",
            "amount": 50.0,
            "status": "CAPTURED",
        }
        raw = json.dumps(wh_payload).encode("utf-8")
        assert (
            client.post(
                "/api/v1/finance/webhooks/gateway",
                content=raw,
                headers={"Content-Type": "application/json", "X-Gateway-Signature": "deadbeef"},
            ).status_code
            == 401
        )

        # Signed webhook for non-existent order or wrong tenant -> 404
        sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), raw, hashlib.sha256).hexdigest()
        assert (
            client.post(
                "/api/v1/finance/webhooks/gateway",
                content=raw,
                headers={"Content-Type": "application/json", "X-Gateway-Signature": sig},
            ).status_code
            == 404
        )

        # Pay exact remainder 99.80 -> PAID with 0.00 floating drift
        p3 = client.post(
            "/api/v1/finance/payments/record",
            headers=hdr_a,
            json={"invoice_id": inv_id, "amount": 99.80, "gateway": "OFFLINE"},
        )
        assert p3.status_code == 201
        inv_after = client.get(f"/api/v1/finance/invoices/{inv_id}", headers=hdr_a).json()
        assert inv_after["status"] == "PAID"

        # Refund exceeding captured amount rejected 422
        assert (
            client.post(
                "/api/v1/finance/refunds",
                headers=hdr_a,
                json={"payment_id": p1.json()["id"], "amount": 5.0, "reason": "Over"},
            ).status_code
            == 422
        )

        # Balanced journals & exact Decimal ledger verification
        with tenant_atomic(inst_a.id):
            db_inv = FeeInvoice.objects.get(id=inv_id)
            db_acct = StudentFeeAccount.objects.get(id=db_inv.fee_account_id)
            assert db_inv.paid_amount == Decimal("100.10")
            assert db_acct.balance_due == Decimal("0.00")
            for je in JournalEntry.objects.filter(institution_id=inst_a.id):
                assert je.total_debit == je.total_credit


@pytest.mark.django_db(transaction=True)
def test_tier4_concurrent_invoice_overpayment_and_budget_overspend_guard() -> None:
    """Concurrent payments or budget spends must not double-pay or exceed budget allocation."""
    inst = Institution.objects.create(code="CONC4", name="Conc Finance", slug="conc-fin-4")
    role = seed_institution_default_roles(inst)
    admin = User.objects.create_user(
        email="concfin@c4.edu", password="AuditPassword!123", full_name="Fin", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=admin, role=role)

    with TestClient(api) as client:
        hdr = auth_headers(login(client, admin.email, "AuditPassword!123")["access_token"])
        inv = client.post(
            "/api/v1/finance/invoices",
            headers=hdr,
            json={"account_ref": "race@c4.edu", "total_amount": 1000.0},
        ).json()
        bgt = client.post(
            "/api/v1/finance/budgets",
            headers=hdr,
            json={"fiscal_year": "2026-27", "allocated_amount": 1000.0},
        ).json()

        def _pay():
            return client.post(
                "/api/v1/finance/payments/record",
                headers=hdr,
                json={"invoice_id": inv["id"], "amount": 1000.0, "gateway": "OFFLINE"},
            ).status_code

        def _spend():
            return client.post(
                f"/api/v1/finance/budgets/{bgt['id']}/utilize",
                headers=hdr,
                json={"amount": 600.0, "description": "Concurrent Spend"},
            ).status_code

        with ThreadPoolExecutor(max_workers=4) as pool:
            pay_codes = list(pool.map(lambda _: _pay(), range(4)))
            spend_codes = list(pool.map(lambda _: _spend(), range(4)))

        assert pay_codes.count(201) == 1, f"Expected 1 payment capture, got {pay_codes}"
        assert pay_codes.count(409) == 3, f"Expected 3 conflicts, got {pay_codes}"
        assert spend_codes.count(200) == 1, f"Expected 1 budget spend, got {spend_codes}"
        assert spend_codes.count(409) == 3, f"Expected 3 budget conflicts, got {spend_codes}"
