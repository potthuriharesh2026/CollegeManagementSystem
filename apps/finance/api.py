from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Header, Query
from django_bolt.types import Request

from apps.finance import services
from apps.finance.schemas import (
    BudgetCreateIn,
    BudgetOut,
    BudgetUtilizeIn,
    DuesSummaryOut,
    FeeHeadCreateIn,
    FeeHeadOut,
    FeeHeadUpdateIn,
    FeeReceiptOut,
    FeeStructureCreateIn,
    FeeStructureOut,
    GatewayWebhookIn,
    InvoiceAdjustIn,
    InvoiceCreateIn,
    InvoiceListOut,
    InvoiceOut,
    JournalCreateIn,
    JournalEntryOut,
    JournalListOut,
    LedgerAccountOut,
    PaymentOut,
    PaymentRecordIn,
    ReconOut,
    ReconRunIn,
    RefundCreateIn,
    RefundOut,
    RefundRejectIn,
)
from apps.system.auth import AuthActor, require_permission

finance_router = Router(prefix="/api/v1/finance", tags=["finance"])


@finance_router.post("/fee-heads", status_code=201, guards=[AllowAny()])
async def create_fee_head(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    payload: FeeHeadCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> FeeHeadOut:
    return await sync_to_async(services.create_fee_head)(
        actor, payload, institution_id=institution_id
    )


@finance_router.get("/fee-heads", guards=[AllowAny()])
async def list_fee_heads(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
) -> list[FeeHeadOut]:
    return await sync_to_async(services.list_fee_heads)(
        actor, institution_id=institution_id, category=category, is_active=is_active
    )


@finance_router.patch("/fee-heads/{head_id}", guards=[AllowAny()])
async def update_fee_head(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    head_id: UUID,
    payload: FeeHeadUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> FeeHeadOut:
    return await sync_to_async(services.update_fee_head)(
        actor, head_id, payload, institution_id=institution_id
    )


@finance_router.post("/fee-structures", status_code=201, guards=[AllowAny()])
async def create_fee_structure(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    payload: FeeStructureCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> FeeStructureOut:
    return await sync_to_async(services.create_fee_structure)(
        actor, payload, institution_id=institution_id
    )


@finance_router.get("/fee-structures", guards=[AllowAny()])
async def list_fee_structures(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    programme_id: Annotated[UUID | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
) -> list[FeeStructureOut]:
    return await sync_to_async(services.list_fee_structures)(
        actor, institution_id=institution_id, programme_id=programme_id, is_active=is_active
    )


@finance_router.get("/fee-structures/{structure_id}", guards=[AllowAny()])
async def get_fee_structure(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    structure_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> FeeStructureOut:
    return await sync_to_async(services.get_fee_structure)(
        actor, structure_id, institution_id=institution_id
    )


@finance_router.post("/invoices", status_code=201, guards=[AllowAny()])
async def create_invoice(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    payload: InvoiceCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> InvoiceOut:
    return await sync_to_async(services.create_invoice)(
        actor, payload, institution_id=institution_id
    )


@finance_router.get("/invoices", guards=[AllowAny()])
async def list_invoices(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    account_ref: Annotated[str | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    page: Annotated[int, Query()] = 1,
    page_size: Annotated[int, Query()] = 20,
) -> InvoiceListOut:
    return await sync_to_async(services.list_invoices)(
        actor,
        institution_id=institution_id,
        status=status,
        account_ref=account_ref,
        student_user_id=student_user_id,
        page=page,
        page_size=page_size,
    )


@finance_router.get("/invoices/{invoice_id}", guards=[AllowAny()])
async def get_invoice(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    invoice_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> InvoiceOut:
    return await sync_to_async(services.get_invoice)(
        actor, invoice_id, institution_id=institution_id
    )


@finance_router.post("/invoices/{invoice_id}/cancel", guards=[AllowAny()])
async def cancel_invoice(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    invoice_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> InvoiceOut:
    return await sync_to_async(services.cancel_invoice)(
        actor, invoice_id, institution_id=institution_id
    )


@finance_router.post("/invoices/{invoice_id}/waive", guards=[AllowAny()])
async def waive_invoice(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    invoice_id: UUID,
    payload: InvoiceAdjustIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> InvoiceOut:
    return await sync_to_async(services.waive_invoice)(
        actor, invoice_id, payload, institution_id=institution_id
    )


@finance_router.post("/invoices/{invoice_id}/late-fee", guards=[AllowAny()])
async def apply_late_fee(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    invoice_id: UUID,
    payload: InvoiceAdjustIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> InvoiceOut:
    return await sync_to_async(services.apply_late_fee)(
        actor, invoice_id, payload, institution_id=institution_id
    )


@finance_router.post("/payments/record", status_code=201, guards=[AllowAny()])
async def record_payment(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    payload: PaymentRecordIn,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PaymentOut:
    return await sync_to_async(services.record_payment)(
        actor, payload, idempotency_key=idempotency_key, institution_id=institution_id
    )


@finance_router.get("/payments", guards=[AllowAny()])
async def list_payments(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    invoice_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    gateway: Annotated[str | None, Query()] = None,
) -> list[PaymentOut]:
    return await sync_to_async(services.list_payments)(
        actor,
        institution_id=institution_id,
        invoice_id=invoice_id,
        status=status,
        gateway=gateway,
    )


@finance_router.get("/receipts", guards=[AllowAny()])
async def list_receipts(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    invoice_id: Annotated[UUID | None, Query()] = None,
    receipt_number: Annotated[str | None, Query()] = None,
) -> list[FeeReceiptOut]:
    return await sync_to_async(services.list_receipts)(
        actor,
        institution_id=institution_id,
        invoice_id=invoice_id,
        receipt_number=receipt_number,
    )


@finance_router.post("/webhooks/gateway", guards=[AllowAny()])
async def gateway_webhook(
    request: Request,
    payload: GatewayWebhookIn,
    signature: Annotated[str, Header(alias="X-Gateway-Signature")] = "",
) -> PaymentOut:
    services.verify_webhook_signature(request.body, signature)
    return await sync_to_async(services.process_gateway_webhook)(payload)


@finance_router.post("/refunds", status_code=201, guards=[AllowAny()])
async def request_refund(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    payload: RefundCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RefundOut:
    return await sync_to_async(services.request_refund)(
        actor, payload, institution_id=institution_id
    )


@finance_router.get("/refunds", guards=[AllowAny()])
async def list_refunds(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    invoice_id: Annotated[UUID | None, Query()] = None,
) -> list[RefundOut]:
    return await sync_to_async(services.list_refunds)(
        actor, institution_id=institution_id, status=status, invoice_id=invoice_id
    )


@finance_router.post("/refunds/{refund_id}/process", guards=[AllowAny()])
async def process_refund(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    refund_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RefundOut:
    return await sync_to_async(services.process_refund)(
        actor, refund_id, institution_id=institution_id
    )


@finance_router.post("/refunds/{refund_id}/reject", guards=[AllowAny()])
async def reject_refund(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    refund_id: UUID,
    payload: RefundRejectIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RefundOut:
    return await sync_to_async(services.reject_refund)(
        actor, refund_id, payload, institution_id=institution_id
    )


@finance_router.get("/dues", guards=[AllowAny()])
async def list_dues(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[DuesSummaryOut]:
    return await sync_to_async(services.list_dues)(actor, institution_id=institution_id)


@finance_router.get("/ledger-accounts", guards=[AllowAny()])
async def list_ledger_accounts(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    account_type: Annotated[str | None, Query()] = None,
) -> list[LedgerAccountOut]:
    return await sync_to_async(services.list_ledger_accounts)(
        actor, institution_id=institution_id, account_type=account_type
    )


@finance_router.post("/journals", status_code=201, guards=[AllowAny()])
async def create_journal_entry(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    payload: JournalCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> JournalEntryOut:
    return await sync_to_async(services.create_journal_entry)(
        actor, payload, institution_id=institution_id
    )


@finance_router.get("/journals", guards=[AllowAny()])
async def list_journals(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    reference_type: Annotated[str | None, Query()] = None,
    entry_date: Annotated[date | None, Query()] = None,
    page: Annotated[int, Query()] = 1,
    page_size: Annotated[int, Query()] = 20,
) -> JournalListOut:
    return await sync_to_async(services.list_journals)(
        actor,
        institution_id=institution_id,
        reference_type=reference_type,
        entry_date=entry_date,
        page=page,
        page_size=page_size,
    )


@finance_router.post("/budgets", status_code=201, guards=[AllowAny()])
async def create_budget(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    payload: BudgetCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> BudgetOut:
    return await sync_to_async(services.create_budget)(
        actor, payload, institution_id=institution_id
    )


@finance_router.get("/budgets", guards=[AllowAny()])
async def list_budgets(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    fiscal_year: Annotated[str | None, Query()] = None,
    department_id: Annotated[UUID | None, Query()] = None,
) -> list[BudgetOut]:
    return await sync_to_async(services.list_budgets)(
        actor, institution_id=institution_id, fiscal_year=fiscal_year, department_id=department_id
    )


@finance_router.post("/budgets/{budget_id}/utilize", guards=[AllowAny()])
async def utilize_budget(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    budget_id: UUID,
    payload: BudgetUtilizeIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> BudgetOut:
    return await sync_to_async(services.utilize_budget)(
        actor, budget_id, payload, institution_id=institution_id
    )


@finance_router.post("/reconciliations", status_code=201, guards=[AllowAny()])
async def run_reconciliation(
    actor: Annotated[AuthActor, Depends(require_permission("finance.manage"))],
    payload: ReconRunIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ReconOut:
    return await sync_to_async(services.run_reconciliation)(
        actor, payload, institution_id=institution_id
    )


@finance_router.get("/reconciliations", guards=[AllowAny()])
async def list_reconciliations(
    actor: Annotated[AuthActor, Depends(require_permission("finance.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    reconciliation_date: Annotated[date | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[ReconOut]:
    return await sync_to_async(services.list_reconciliations)(
        actor,
        institution_id=institution_id,
        reconciliation_date=reconciliation_date,
        status=status,
    )
