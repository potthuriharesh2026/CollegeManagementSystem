from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django.utils import timezone
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.core.errors import NotFoundError
from apps.core.rls import tenant_atomic
from apps.finance.api import finance_router
from apps.finance.models import LedgerAccount, Vendor, VendorBill
from apps.system.auth import AuthActor, require_permission, resolve_target_institution


class VendorIn(msgspec.Struct):
    code: str
    name: str
    tax_id: str = ""
    contact_email: str = ""


class VendorOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    tax_id: str
    contact_email: str
    is_active: bool


class VendorBillIn(msgspec.Struct):
    vendor_id: UUID
    bill_number: str
    bill_date: date
    due_date: date
    amount: str
    description: str = ""
    po_id: UUID | None = None


class VendorBillOut(msgspec.Struct):
    id: UUID
    vendor_id: UUID
    bill_number: str
    bill_date: date
    due_date: date
    amount: str
    description: str
    po_id: UUID | None
    status: str


class TrialBalanceRowOut(msgspec.Struct):
    code: str
    name: str
    account_type: str
    balance: str


class FinancialSummaryOut(msgspec.Struct):
    total_assets: str
    total_liabilities: str
    total_equity: str
    total_income: str
    total_expense: str
    net_surplus: str
    accounts: list[TrialBalanceRowOut]


@finance_router.post("/vendors", status_code=201, guards=[AllowAny()])
async def create_vendor(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    payload: VendorIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> VendorOut:
    def _run() -> VendorOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            v = Vendor.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                tax_id=payload.tax_id.strip(),
                contact_email=payload.contact_email.strip(),
            )
            return VendorOut(
                id=v.id,
                code=v.code,
                name=v.name,
                tax_id=v.tax_id,
                contact_email=v.contact_email,
                is_active=v.is_active,
            )

    return await sync_to_async(_run)()


@finance_router.get("/vendors", guards=[AllowAny()])
async def list_vendors(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[VendorOut]:
    def _run() -> list[VendorOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                VendorOut(
                    id=v.id,
                    code=v.code,
                    name=v.name,
                    tax_id=v.tax_id,
                    contact_email=v.contact_email,
                    is_active=v.is_active,
                )
                for v in Vendor.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@finance_router.post("/vendor-bills", status_code=201, guards=[AllowAny()])
async def create_vendor_bill(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    payload: VendorBillIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> VendorBillOut:
    def _run() -> VendorBillOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            if not Vendor.objects.filter(institution_id=inst_id, id=payload.vendor_id).exists():
                raise NotFoundError("Vendor not found")
            b = VendorBill.objects.create(
                institution_id=inst_id,
                vendor_id=payload.vendor_id,
                bill_number=payload.bill_number.strip(),
                bill_date=payload.bill_date,
                due_date=payload.due_date,
                amount=Decimal(payload.amount),
                description=payload.description.strip(),
                po_id=payload.po_id,
            )
            return VendorBillOut(
                id=b.id,
                vendor_id=b.vendor_id,
                bill_number=b.bill_number,
                bill_date=b.bill_date,
                due_date=b.due_date,
                amount=f"{b.amount:.2f}",
                description=b.description,
                po_id=b.po_id,
                status=b.status,
            )

    return await sync_to_async(_run)()


@finance_router.get("/vendor-bills", guards=[AllowAny()])
async def list_vendor_bills(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[VendorBillOut]:
    def _run() -> list[VendorBillOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                VendorBillOut(
                    id=b.id,
                    vendor_id=b.vendor_id,
                    bill_number=b.bill_number,
                    bill_date=b.bill_date,
                    due_date=b.due_date,
                    amount=f"{b.amount:.2f}",
                    description=b.description,
                    po_id=b.po_id,
                    status=b.status,
                )
                for b in VendorBill.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@finance_router.post("/vendor-bills/{bill_id}/pay", guards=[AllowAny()])
async def pay_vendor_bill(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    bill_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> VendorBillOut:
    def _run() -> VendorBillOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            b = VendorBill.objects.select_for_update().filter(
                institution_id=inst_id, id=bill_id
            ).first()
            if b is None:
                raise NotFoundError("Vendor bill not found")
            b.status = VendorBill.Status.PAID
            b.paid_at = timezone.now()
            b.save(update_fields=["status", "paid_at", "updated_at"])
            return VendorBillOut(
                id=b.id,
                vendor_id=b.vendor_id,
                bill_number=b.bill_number,
                bill_date=b.bill_date,
                due_date=b.due_date,
                amount=f"{b.amount:.2f}",
                description=b.description,
                po_id=b.po_id,
                status=b.status,
            )

    return await sync_to_async(_run)()


@finance_router.get("/reports/statements", guards=[AllowAny()])
async def get_financial_statements(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> FinancialSummaryOut:
    def _run() -> FinancialSummaryOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            accts = list(LedgerAccount.objects.filter(institution_id=inst_id).order_by("code"))
            totals = {
                "ASSET": Decimal("0.00"),
                "LIABILITY": Decimal("0.00"),
                "EQUITY": Decimal("0.00"),
                "INCOME": Decimal("0.00"),
                "EXPENSE": Decimal("0.00"),
            }
            rows: list[TrialBalanceRowOut] = []
            for a in accts:
                totals[a.account_type] = totals.get(a.account_type, Decimal("0.00")) + a.balance
                rows.append(
                    TrialBalanceRowOut(
                        code=a.code,
                        name=a.name,
                        account_type=a.account_type,
                        balance=f"{a.balance:.2f}",
                    )
                )
            surplus = totals["INCOME"] - totals["EXPENSE"]
            return FinancialSummaryOut(
                total_assets=f"{totals['ASSET']:.2f}",
                total_liabilities=f"{totals['LIABILITY']:.2f}",
                total_equity=f"{totals['EQUITY']:.2f}",
                total_income=f"{totals['INCOME']:.2f}",
                total_expense=f"{totals['EXPENSE']:.2f}",
                net_surplus=f"{surplus:.2f}",
                accounts=rows,
            )

    return await sync_to_async(_run)()
