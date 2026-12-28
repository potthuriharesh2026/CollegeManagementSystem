from __future__ import annotations

import hashlib
import hmac
import uuid
from datetime import date
from decimal import Decimal
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError
from django.db.models import Sum
from django.utils import timezone

from apps.core.errors import (
    ConflictError,
    NotFoundError,
    UnauthorizedError,
    ValidationDomainError,
)
from apps.core.idempotency import execute_idempotent
from apps.core.outbox import enqueue_outbox_event
from apps.core.pagination import build_page_meta
from apps.core.rls import tenant_atomic
from apps.finance.models import (
    BankReconciliation,
    DepartmentBudget,
    FeeHead,
    FeeInvoice,
    FeeReceipt,
    FeeStructure,
    JournalEntry,
    LedgerAccount,
    PaymentTransaction,
    RefundRequest,
    StudentFeeAccount,
)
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
from apps.system.audit import record_audit
from apps.system.auth import AuthActor, resolve_target_institution


def _fee_head_out(head: FeeHead) -> FeeHeadOut:
    return FeeHeadOut(
        id=head.id,
        code=head.code,
        name=head.name,
        category=head.category,
        is_refundable=head.is_refundable,
        is_active=head.is_active,
    )


def _fee_structure_out(fs: FeeStructure) -> FeeStructureOut:
    return FeeStructureOut(
        id=fs.id,
        code=fs.code,
        name=fs.name,
        programme_id=fs.programme_id,
        semester_number=fs.semester_number,
        total_amount=float(fs.total_amount),
        due_date=fs.due_date,
        line_items=list(fs.line_items),
        is_active=fs.is_active,
    )


def _invoice_out(inv: FeeInvoice) -> InvoiceOut:
    return InvoiceOut(
        id=inv.id,
        invoice_number=inv.invoice_number,
        fee_account_id=inv.fee_account_id,
        fee_structure_id=inv.fee_structure_id,
        student_user_id=inv.student_user_id,
        total_amount=float(inv.total_amount),
        paid_amount=float(inv.paid_amount),
        refunded_amount=float(inv.refunded_amount),
        due_date=inv.due_date,
        status=inv.status,
    )


def _refund_out(refund: RefundRequest) -> RefundOut:
    return RefundOut(
        id=refund.id,
        payment_id=refund.payment_id,
        invoice_id=refund.invoice_id,
        amount=float(refund.amount),
        status=refund.status,
        reason=refund.reason,
        processed_at=refund.processed_at,
    )


def _journal_out(je: JournalEntry) -> JournalEntryOut:
    return JournalEntryOut(
        id=je.id,
        entry_number=je.entry_number,
        reference_type=je.reference_type,
        description=je.description,
        entry_date=je.entry_date,
        total_debit=float(je.total_debit),
        total_credit=float(je.total_credit),
        lines=list(je.lines),
    )


def _budget_out(b: DepartmentBudget) -> BudgetOut:
    return BudgetOut(
        id=b.id,
        fiscal_year=b.fiscal_year,
        department_id=b.department_id,
        allocated_amount=float(b.allocated_amount),
        utilized_amount=float(b.utilized_amount),
    )


def _recon_out(recon: BankReconciliation) -> ReconOut:
    return ReconOut(
        id=recon.id,
        reconciliation_date=recon.reconciliation_date,
        statement_reference=recon.statement_reference,
        matched_count=recon.matched_count,
        matched_amount=float(recon.matched_amount),
        unmatched_amount=float(recon.unmatched_amount),
        status=recon.status,
    )


def _post_balanced_journal(
    *,
    institution_id: UUID,
    reference_type: str,
    reference_id: UUID,
    description: str,
    debit_code: str,
    debit_name: str,
    debit_type: str,
    credit_code: str,
    credit_name: str,
    credit_type: str,
    amount: Decimal,
) -> JournalEntry:
    debit_acc, _ = LedgerAccount.objects.get_or_create(
        institution_id=institution_id,
        code=debit_code,
        defaults={"name": debit_name, "account_type": debit_type},
    )
    credit_acc, _ = LedgerAccount.objects.get_or_create(
        institution_id=institution_id,
        code=credit_code,
        defaults={"name": credit_name, "account_type": credit_type},
    )
    debit_acc.balance += amount
    debit_acc.save(update_fields=["balance", "updated_at"])
    credit_acc.balance += amount
    credit_acc.save(update_fields=["balance", "updated_at"])
    return JournalEntry.objects.create(
        institution_id=institution_id,
        entry_number=f"JE-{uuid.uuid4().hex[:10].upper()}",
        reference_type=reference_type,
        reference_id=reference_id,
        description=description,
        entry_date=timezone.localdate(),
        total_debit=amount,
        total_credit=amount,
        lines=[
            {"account_code": debit_code, "debit": str(amount), "credit": "0.00"},
            {"account_code": credit_code, "debit": "0.00", "credit": str(amount)},
        ],
    )


def create_fee_head(
    actor: AuthActor, payload: FeeHeadCreateIn, *, institution_id: UUID | None = None
) -> FeeHeadOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.category not in FeeHead.Category.values:
        raise ValidationDomainError(f"Invalid category: {payload.category}")
    try:
        with tenant_atomic(inst_id):
            head = FeeHead.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                category=payload.category,
                is_refundable=payload.is_refundable,
            )
            return _fee_head_out(head)
    except IntegrityError as exc:
        raise ConflictError("Fee head code already exists") from exc


def list_fee_heads(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    category: str | None = None,
    is_active: bool | None = None,
) -> list[FeeHeadOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = FeeHead.objects.filter(institution_id=inst_id).order_by("code")
        if category is not None:
            qs = qs.filter(category=category)
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return [_fee_head_out(h) for h in qs]


def update_fee_head(
    actor: AuthActor,
    head_id: UUID,
    payload: FeeHeadUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> FeeHeadOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        head = (
            FeeHead.objects.select_for_update().filter(institution_id=inst_id, id=head_id).first()
        )
        if head is None:
            raise NotFoundError("Fee head not found")
        if payload.name is not None:
            head.name = payload.name.strip()
        if payload.is_refundable is not None:
            head.is_refundable = payload.is_refundable
        if payload.is_active is not None:
            head.is_active = payload.is_active
        head.save(update_fields=["name", "is_refundable", "is_active", "updated_at"])
        return _fee_head_out(head)


def create_fee_structure(
    actor: AuthActor, payload: FeeStructureCreateIn, *, institution_id: UUID | None = None
) -> FeeStructureOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if not payload.line_items:
        raise ValidationDomainError("line_items cannot be empty")
    total = sum(Decimal(str(item.get("amount", 0))) for item in payload.line_items)
    if total <= 0:
        raise ValidationDomainError("Fee structure total must be positive")
    try:
        with tenant_atomic(inst_id):
            fs = FeeStructure.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                programme_id=payload.programme_id,
                academic_year_id=payload.academic_year_id,
                semester_number=payload.semester_number,
                total_amount=total,
                due_date=payload.due_date,
                line_items=payload.line_items,
            )
            return _fee_structure_out(fs)
    except IntegrityError as exc:
        raise ConflictError("Fee structure code already exists") from exc


def list_fee_structures(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    programme_id: UUID | None = None,
    is_active: bool | None = None,
) -> list[FeeStructureOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = FeeStructure.objects.filter(institution_id=inst_id).order_by("code")
        if programme_id is not None:
            qs = qs.filter(programme_id=programme_id)
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return [_fee_structure_out(fs) for fs in qs]


def get_fee_structure(
    actor: AuthActor, structure_id: UUID, *, institution_id: UUID | None = None
) -> FeeStructureOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        fs = FeeStructure.objects.filter(institution_id=inst_id, id=structure_id).first()
        if fs is None:
            raise NotFoundError("Fee structure not found")
        return _fee_structure_out(fs)


def create_invoice(
    actor: AuthActor, payload: InvoiceCreateIn, *, institution_id: UUID | None = None
) -> InvoiceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        amount = Decimal(str(payload.total_amount))
        fs = None
        if payload.fee_structure_id is not None:
            fs = FeeStructure.objects.filter(
                institution_id=inst_id, id=payload.fee_structure_id
            ).first()
            if fs is None:
                raise NotFoundError("Fee structure not found")
            if amount <= 0:
                amount = fs.total_amount
        if amount <= 0:
            raise ValidationDomainError("Invoice total_amount must be positive")

        acct, _ = StudentFeeAccount.objects.get_or_create(
            institution_id=inst_id,
            account_ref=payload.account_ref.strip().lower(),
            defaults={
                "student_user_id": payload.student_user_id,
                "student_id": payload.student_id,
            },
        )
        inv = FeeInvoice.objects.create(
            institution_id=inst_id,
            invoice_number=f"INV-{uuid.uuid4().hex[:10].upper()}",
            fee_account=acct,
            fee_structure=fs,
            student_user_id=payload.student_user_id,
            student_id=payload.student_id,
            total_amount=amount,
            due_date=payload.due_date,
        )
        acct.total_billed += amount
        acct.balance_due += amount
        acct.save(update_fields=["total_billed", "balance_due", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="finance.invoice_created",
            resource_type="FeeInvoice",
            resource_id=inv.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"invoice_number": inv.invoice_number, "total_amount": str(amount)},
        )
        return _invoice_out(inv)


def list_invoices(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    status: str | None = None,
    account_ref: str | None = None,
    student_user_id: UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> InvoiceListOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = FeeInvoice.objects.filter(institution_id=inst_id).order_by("-created_at")
        if status is not None:
            qs = qs.filter(status=status)
        if account_ref is not None:
            qs = qs.filter(fee_account__account_ref__iexact=account_ref.strip())
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        total = qs.count()
        offset = (page - 1) * page_size
        items = [_invoice_out(inv) for inv in qs[offset : offset + page_size]]
        return InvoiceListOut(
            items=items, meta=build_page_meta(page=page, page_size=page_size, total=total)
        )


def get_invoice(
    actor: AuthActor, invoice_id: UUID, *, institution_id: UUID | None = None
) -> InvoiceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        inv = FeeInvoice.objects.filter(institution_id=inst_id, id=invoice_id).first()
        if inv is None:
            raise NotFoundError("Invoice not found")
        return _invoice_out(inv)


def cancel_invoice(
    actor: AuthActor, invoice_id: UUID, *, institution_id: UUID | None = None
) -> InvoiceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        inv = (
            FeeInvoice.objects.select_for_update(of=("self",))
            .filter(institution_id=inst_id, id=invoice_id)
            .first()
        )
        if inv is None:
            raise NotFoundError("Invoice not found")
        if inv.status == FeeInvoice.Status.CANCELLED:
            raise ConflictError("Invoice is already cancelled")
        if inv.paid_amount > 0:
            raise ConflictError("Cannot cancel invoice with captured payments")
        acct = StudentFeeAccount.objects.select_for_update().get(id=inv.fee_account_id)
        acct.total_billed = max(Decimal("0.00"), acct.total_billed - inv.total_amount)
        acct.balance_due = max(
            Decimal("0.00"), acct.total_billed - acct.total_paid + acct.total_refunded
        )
        acct.save(update_fields=["total_billed", "balance_due", "updated_at"])
        inv.status = FeeInvoice.Status.CANCELLED
        inv.save(update_fields=["status", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="finance.invoice_cancelled",
            resource_type="FeeInvoice",
            resource_id=inv.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"invoice_number": inv.invoice_number, "total_amount": str(inv.total_amount)},
        )
        return _invoice_out(inv)


def waive_invoice(
    actor: AuthActor,
    invoice_id: UUID,
    payload: InvoiceAdjustIn,
    *,
    institution_id: UUID | None = None,
) -> InvoiceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    waiver = Decimal(str(payload.amount))
    if waiver <= 0:
        raise ValidationDomainError("Waiver amount must be positive")
    with tenant_atomic(inst_id):
        inv = (
            FeeInvoice.objects.select_for_update(of=("self",))
            .filter(institution_id=inst_id, id=invoice_id)
            .first()
        )
        if inv is None:
            raise NotFoundError("Invoice not found")
        if inv.status in (FeeInvoice.Status.PAID, FeeInvoice.Status.CANCELLED):
            raise ConflictError(f"Cannot apply waiver on {inv.status} invoice")
        remaining = inv.total_amount - inv.paid_amount
        if waiver > remaining:
            raise ValidationDomainError("Waiver amount exceeds remaining invoice balance")

        inv.total_amount -= waiver
        if inv.paid_amount >= inv.total_amount:
            inv.status = FeeInvoice.Status.PAID
        inv.save(update_fields=["total_amount", "status", "updated_at"])

        acct = StudentFeeAccount.objects.select_for_update().get(id=inv.fee_account_id)
        acct.total_billed = max(Decimal("0.00"), acct.total_billed - waiver)
        acct.balance_due = max(
            Decimal("0.00"), acct.total_billed - acct.total_paid + acct.total_refunded
        )
        acct.save(update_fields=["total_billed", "balance_due", "updated_at"])

        _post_balanced_journal(
            institution_id=inst_id,
            reference_type="FeeWaiver",
            reference_id=inv.id,
            description=f"Fee concession on {inv.invoice_number}: {payload.reason}",
            debit_code="5010-FEE-CONCESSION",
            debit_name="Fee Concessions & Scholarships",
            debit_type="EXPENSE",
            credit_code="4010-FEE-INCOME",
            credit_name="Tuition & Fee Income",
            credit_type="INCOME",
            amount=waiver,
        )
        record_audit(
            institution_id=inst_id,
            action="finance.invoice_waived",
            resource_type="FeeInvoice",
            resource_id=inv.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"invoice_number": inv.invoice_number, "waiver_amount": str(waiver)},
        )
        return _invoice_out(inv)


def apply_late_fee(
    actor: AuthActor,
    invoice_id: UUID,
    payload: InvoiceAdjustIn,
    *,
    institution_id: UUID | None = None,
) -> InvoiceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    fee = Decimal(str(payload.amount))
    if fee <= 0:
        raise ValidationDomainError("Late fee amount must be positive")
    with tenant_atomic(inst_id):
        inv = (
            FeeInvoice.objects.select_for_update(of=("self",))
            .filter(institution_id=inst_id, id=invoice_id)
            .first()
        )
        if inv is None:
            raise NotFoundError("Invoice not found")
        if inv.status == FeeInvoice.Status.CANCELLED:
            raise ConflictError("Cannot add late fee to cancelled invoice")
        inv.total_amount += fee
        inv.status = FeeInvoice.Status.PARTIAL if inv.paid_amount > 0 else FeeInvoice.Status.ISSUED
        inv.save(update_fields=["total_amount", "status", "updated_at"])

        acct = StudentFeeAccount.objects.select_for_update().get(id=inv.fee_account_id)
        acct.total_billed += fee
        acct.balance_due = max(
            Decimal("0.00"), acct.total_billed - acct.total_paid + acct.total_refunded
        )
        acct.save(update_fields=["total_billed", "balance_due", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="finance.late_fee_applied",
            resource_type="FeeInvoice",
            resource_id=inv.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"invoice_number": inv.invoice_number, "late_fee": str(fee)},
        )
        return _invoice_out(inv)


def _apply_captured_payment(
    *,
    institution_id: UUID,
    invoice: FeeInvoice,
    tx: PaymentTransaction,
    actor_user_id: UUID | None = None,
    actor_email: str = "gateway-webhook",
) -> FeeReceipt:
    tx.status = PaymentTransaction.Status.CAPTURED
    tx.paid_at = timezone.now()
    tx.save(
        update_fields=["status", "paid_at", "webhook_verified", "gateway_payment_id", "updated_at"]
    )

    receipt = FeeReceipt.objects.create(
        institution_id=institution_id,
        receipt_number=f"RCPT-{uuid.uuid4().hex[:10].upper()}",
        payment=tx,
        invoice=invoice,
        amount=tx.amount,
    )
    invoice.paid_amount += tx.amount
    invoice.status = (
        FeeInvoice.Status.PAID
        if invoice.paid_amount >= invoice.total_amount
        else FeeInvoice.Status.PARTIAL
    )
    invoice.save(update_fields=["paid_amount", "status", "updated_at"])

    acct = StudentFeeAccount.objects.select_for_update().get(id=invoice.fee_account_id)
    acct.total_paid += tx.amount
    acct.balance_due = max(
        Decimal("0.00"), acct.total_billed - acct.total_paid + acct.total_refunded
    )
    acct.save(update_fields=["total_paid", "balance_due", "updated_at"])

    _post_balanced_journal(
        institution_id=institution_id,
        reference_type="FeeReceipt",
        reference_id=receipt.id,
        description=f"Fee payment {receipt.receipt_number} for {invoice.invoice_number}",
        debit_code="1010-CASH-BANK",
        debit_name="Cash & Bank",
        debit_type="ASSET",
        credit_code="4010-FEE-INCOME",
        credit_name="Tuition & Fee Income",
        credit_type="INCOME",
        amount=tx.amount,
    )
    enqueue_outbox_event(
        institution_id=institution_id,
        event_type="finance.payment.captured",
        aggregate_type="FeeReceipt",
        aggregate_id=receipt.id,
        payload={
            "invoice_id": str(invoice.id),
            "receipt_number": receipt.receipt_number,
            "amount": str(tx.amount),
        },
    )
    record_audit(
        institution_id=institution_id,
        action="finance.payment_captured",
        resource_type="PaymentTransaction",
        resource_id=tx.id,
        actor_user_id=actor_user_id,
        actor_email=actor_email,
        metadata={"receipt_number": receipt.receipt_number, "amount": str(tx.amount)},
    )
    return receipt


def record_payment(
    actor: AuthActor,
    payload: PaymentRecordIn,
    *,
    idempotency_key: str | None = None,
    institution_id: UUID | None = None,
) -> PaymentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.gateway not in PaymentTransaction.Gateway.values:
        raise ValidationDomainError(f"Invalid gateway: {payload.gateway}")
    amt = Decimal(str(payload.amount))
    if amt <= 0:
        raise ValidationDomainError("Payment amount must be positive")

    def _op() -> dict:
        inv = (
            FeeInvoice.objects.select_for_update(of=("self",))
            .filter(institution_id=inst_id, id=payload.invoice_id)
            .first()
        )
        if inv is None:
            raise NotFoundError("Invoice not found")
        if inv.status in (FeeInvoice.Status.PAID, FeeInvoice.Status.CANCELLED):
            raise ConflictError(f"Cannot accept payment for {inv.status} invoice")

        order_id = payload.gateway_order_id or f"ORD-{uuid.uuid4().hex[:12].upper()}"
        is_immediate = payload.gateway in (
            PaymentTransaction.Gateway.OFFLINE,
            PaymentTransaction.Gateway.NEFT,
        )
        tx = PaymentTransaction.objects.create(
            institution_id=inst_id,
            invoice=inv,
            gateway=payload.gateway,
            gateway_order_id=order_id,
            gateway_payment_id=payload.gateway_payment_id
            or (f"PAY-{uuid.uuid4().hex[:10].upper()}" if is_immediate else ""),
            amount=amt,
            status=PaymentTransaction.Status.INITIATED,
        )
        receipt_num = ""
        if is_immediate:
            rcpt = _apply_captured_payment(
                institution_id=inst_id,
                invoice=inv,
                tx=tx,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
            )
            receipt_num = rcpt.receipt_number

        return {
            "id": str(tx.id),
            "invoice_id": str(inv.id),
            "gateway": tx.gateway,
            "gateway_order_id": tx.gateway_order_id,
            "gateway_payment_id": tx.gateway_payment_id,
            "amount": float(tx.amount),
            "status": tx.status,
            "receipt_number": receipt_num,
        }

    _, body, replayed = execute_idempotent(
        institution_id=inst_id,
        scope_key="finance.payment.record",
        idempotency_key=idempotency_key,
        payload={
            "invoice_id": str(payload.invoice_id),
            "amount": payload.amount,
            "gateway": payload.gateway,
        },
        status_code=201,
        fn=_op,
    )
    return PaymentOut(
        id=UUID(body["id"]),
        invoice_id=UUID(body["invoice_id"]),
        gateway=body["gateway"],
        gateway_order_id=body["gateway_order_id"],
        gateway_payment_id=body["gateway_payment_id"],
        amount=body["amount"],
        status=body["status"],
        receipt_number=body["receipt_number"],
        replayed=replayed,
    )


def list_payments(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    invoice_id: UUID | None = None,
    status: str | None = None,
    gateway: str | None = None,
) -> list[PaymentOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = PaymentTransaction.objects.filter(institution_id=inst_id).order_by("-created_at")
        if invoice_id is not None:
            qs = qs.filter(invoice_id=invoice_id)
        if status is not None:
            qs = qs.filter(status=status)
        if gateway is not None:
            qs = qs.filter(gateway=gateway)
        txs = list(qs)
        receipts = {
            r.payment_id: r.receipt_number
            for r in FeeReceipt.objects.filter(
                institution_id=inst_id, payment_id__in=[t.id for t in txs]
            )
        }
        return [
            PaymentOut(
                id=t.id,
                invoice_id=t.invoice_id,
                gateway=t.gateway,
                gateway_order_id=t.gateway_order_id,
                gateway_payment_id=t.gateway_payment_id,
                amount=float(t.amount),
                status=t.status,
                receipt_number=receipts.get(t.id, ""),
            )
            for t in txs
        ]


def list_receipts(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    invoice_id: UUID | None = None,
    receipt_number: str | None = None,
) -> list[FeeReceiptOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = FeeReceipt.objects.filter(institution_id=inst_id).order_by("-issued_at")
        if invoice_id is not None:
            qs = qs.filter(invoice_id=invoice_id)
        if receipt_number is not None:
            qs = qs.filter(receipt_number__iexact=receipt_number.strip())
        return [
            FeeReceiptOut(
                id=r.id,
                receipt_number=r.receipt_number,
                payment_id=r.payment_id,
                invoice_id=r.invoice_id,
                amount=float(r.amount),
                issued_at=r.issued_at,
            )
            for r in qs
        ]


def verify_webhook_signature(raw_body: bytes, signature: str) -> None:
    secret_val = getattr(settings, "FINANCE_WEBHOOK_SECRET", "")
    if not secret_val:
        if getattr(settings, "DEBUG", False) or getattr(settings, "TESTING", False):
            secret_val = settings.SECRET_KEY
        else:
            raise ImproperlyConfigured("FINANCE_WEBHOOK_SECRET must be configured")
    secret = secret_val.encode("utf-8")
    expected = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
    if not signature or not hmac.compare_digest(expected, signature.strip()):
        raise UnauthorizedError("Invalid payment gateway webhook signature")


def process_gateway_webhook(payload: GatewayWebhookIn) -> PaymentOut:
    inst_id = payload.institution_id
    with tenant_atomic(inst_id):
        tx = (
            PaymentTransaction.objects.select_for_update(of=("self",))
            .select_related("invoice")
            .filter(institution_id=inst_id, gateway_order_id=payload.gateway_order_id)
            .first()
        )
        if tx is None:
            raise NotFoundError("Payment transaction not found for gateway_order_id")
        if tx.status == PaymentTransaction.Status.CAPTURED:
            rcpt = FeeReceipt.objects.filter(payment=tx).first()
            return PaymentOut(
                id=tx.id,
                invoice_id=tx.invoice_id,
                gateway=tx.gateway,
                gateway_order_id=tx.gateway_order_id,
                gateway_payment_id=tx.gateway_payment_id,
                amount=float(tx.amount),
                status=tx.status,
                receipt_number=rcpt.receipt_number if rcpt else "",
                replayed=True,
            )

        tx.gateway_payment_id = payload.gateway_payment_id
        tx.webhook_verified = True
        if payload.status == PaymentTransaction.Status.CAPTURED:
            rcpt = _apply_captured_payment(institution_id=inst_id, invoice=tx.invoice, tx=tx)
            receipt_num = rcpt.receipt_number
        else:
            tx.status = PaymentTransaction.Status.FAILED
            tx.save(
                update_fields=["status", "webhook_verified", "gateway_payment_id", "updated_at"]
            )
            receipt_num = ""

        return PaymentOut(
            id=tx.id,
            invoice_id=tx.invoice_id,
            gateway=tx.gateway,
            gateway_order_id=tx.gateway_order_id,
            gateway_payment_id=tx.gateway_payment_id,
            amount=float(tx.amount),
            status=tx.status,
            receipt_number=receipt_num,
        )


def request_refund(
    actor: AuthActor, payload: RefundCreateIn, *, institution_id: UUID | None = None
) -> RefundOut:
    inst_id = resolve_target_institution(actor, institution_id)
    amt = Decimal(str(payload.amount))
    if amt <= 0:
        raise ValidationDomainError("Refund amount must be positive")
    with tenant_atomic(inst_id):
        tx = (
            PaymentTransaction.objects.select_for_update(of=("self",))
            .select_related("invoice")
            .filter(institution_id=inst_id, id=payload.payment_id)
            .first()
        )
        if tx is None:
            raise NotFoundError("Payment transaction not found")
        if tx.status != PaymentTransaction.Status.CAPTURED:
            raise ConflictError("Only captured payments can be refunded")
        if amt > tx.amount:
            raise ValidationDomainError("Refund amount exceeds payment amount")

        refund = RefundRequest.objects.create(
            institution_id=inst_id,
            payment=tx,
            invoice=tx.invoice,
            amount=amt,
            reason=payload.reason,
        )
        return _refund_out(refund)


def list_refunds(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    status: str | None = None,
    invoice_id: UUID | None = None,
) -> list[RefundOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = RefundRequest.objects.filter(institution_id=inst_id).order_by("-created_at")
        if status is not None:
            qs = qs.filter(status=status)
        if invoice_id is not None:
            qs = qs.filter(invoice_id=invoice_id)
        return [_refund_out(r) for r in qs]


def process_refund(
    actor: AuthActor, refund_id: UUID, *, institution_id: UUID | None = None
) -> RefundOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        refund = (
            RefundRequest.objects.select_for_update(of=("self",))
            .select_related("invoice", "payment")
            .filter(institution_id=inst_id, id=refund_id)
            .first()
        )
        if refund is None:
            raise NotFoundError("Refund request not found")
        if refund.status != RefundRequest.Status.REQUESTED:
            raise ConflictError(f"Refund is already {refund.status}")

        refund.status = RefundRequest.Status.PROCESSED
        refund.gateway_refund_id = f"RFND-{uuid.uuid4().hex[:10].upper()}"
        refund.processed_at = timezone.now()
        refund.save(update_fields=["status", "gateway_refund_id", "processed_at", "updated_at"])

        inv = refund.invoice
        inv.refunded_amount += refund.amount
        inv.save(update_fields=["refunded_amount", "updated_at"])

        acct = StudentFeeAccount.objects.select_for_update().get(id=inv.fee_account_id)
        acct.total_refunded += refund.amount
        acct.balance_due = max(
            Decimal("0.00"), acct.total_billed - acct.total_paid + acct.total_refunded
        )
        acct.save(update_fields=["total_refunded", "balance_due", "updated_at"])

        _post_balanced_journal(
            institution_id=inst_id,
            reference_type="RefundRequest",
            reference_id=refund.id,
            description=f"Fee refund {refund.gateway_refund_id}",
            debit_code="4010-FEE-INCOME",
            debit_name="Tuition & Fee Income",
            debit_type="INCOME",
            credit_code="1010-CASH-BANK",
            credit_name="Cash & Bank",
            credit_type="ASSET",
            amount=refund.amount,
        )
        record_audit(
            institution_id=inst_id,
            action="finance.refund_processed",
            resource_type="RefundRequest",
            resource_id=refund.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"gateway_refund_id": refund.gateway_refund_id, "amount": str(refund.amount)},
        )
        return _refund_out(refund)


def reject_refund(
    actor: AuthActor,
    refund_id: UUID,
    payload: RefundRejectIn,
    *,
    institution_id: UUID | None = None,
) -> RefundOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        refund = (
            RefundRequest.objects.select_for_update()
            .filter(institution_id=inst_id, id=refund_id)
            .first()
        )
        if refund is None:
            raise NotFoundError("Refund request not found")
        if refund.status != RefundRequest.Status.REQUESTED:
            raise ConflictError(f"Refund is already {refund.status}")
        refund.status = RefundRequest.Status.REJECTED
        if payload.reason:
            refund.reason = payload.reason.strip()
        refund.processed_at = timezone.now()
        refund.save(update_fields=["status", "reason", "processed_at", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="finance.refund_rejected",
            resource_type="RefundRequest",
            resource_id=refund.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"reason": refund.reason},
        )
        return _refund_out(refund)


def list_dues(actor: AuthActor, *, institution_id: UUID | None = None) -> list[DuesSummaryOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        accts = StudentFeeAccount.objects.filter(institution_id=inst_id, balance_due__gt=0)
        return [
            DuesSummaryOut(
                account_ref=a.account_ref,
                total_billed=float(a.total_billed),
                total_paid=float(a.total_paid),
                total_refunded=float(a.total_refunded),
                balance_due=float(a.balance_due),
            )
            for a in accts
        ]


def list_ledger_accounts(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    account_type: str | None = None,
) -> list[LedgerAccountOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = LedgerAccount.objects.filter(institution_id=inst_id).order_by("code")
        if account_type is not None:
            qs = qs.filter(account_type=account_type)
        return [
            LedgerAccountOut(
                id=a.id,
                code=a.code,
                name=a.name,
                account_type=a.account_type,
                balance=float(a.balance),
            )
            for a in qs
        ]


def create_journal_entry(
    actor: AuthActor, payload: JournalCreateIn, *, institution_id: UUID | None = None
) -> JournalEntryOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if not payload.lines:
        raise ValidationDomainError("Journal entry lines cannot be empty")
    total_debit = sum((Decimal(str(ln.debit)) for ln in payload.lines), Decimal("0.00"))
    total_credit = sum((Decimal(str(ln.credit)) for ln in payload.lines), Decimal("0.00"))
    if total_debit <= 0 or total_debit != total_credit:
        raise ValidationDomainError("Journal entry must have equal positive debits and credits")

    with tenant_atomic(inst_id):
        serialized_lines: list[dict[str, str]] = []
        for ln in payload.lines:
            if ln.account_type not in LedgerAccount.AccountType.values:
                raise ValidationDomainError(f"Invalid account_type: {ln.account_type}")
            acct, _ = LedgerAccount.objects.select_for_update().get_or_create(
                institution_id=inst_id,
                code=ln.account_code.strip().upper(),
                defaults={
                    "name": ln.account_name or ln.account_code.strip().upper(),
                    "account_type": ln.account_type,
                },
            )
            d = Decimal(str(ln.debit))
            c = Decimal(str(ln.credit))
            acct.balance += d - c
            acct.save(update_fields=["balance", "updated_at"])
            serialized_lines.append({"account_code": acct.code, "debit": str(d), "credit": str(c)})
        je = JournalEntry.objects.create(
            institution_id=inst_id,
            entry_number=f"JE-{uuid.uuid4().hex[:10].upper()}",
            reference_type=payload.reference_type,
            description=payload.description.strip(),
            entry_date=payload.entry_date,
            total_debit=total_debit,
            total_credit=total_credit,
            lines=serialized_lines,
        )
        return _journal_out(je)


def list_journals(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    reference_type: str | None = None,
    entry_date: date | None = None,
    page: int = 1,
    page_size: int = 20,
) -> JournalListOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = JournalEntry.objects.filter(institution_id=inst_id).order_by(
            "-entry_date", "-created_at"
        )
        if reference_type is not None:
            qs = qs.filter(reference_type=reference_type)
        if entry_date is not None:
            qs = qs.filter(entry_date=entry_date)
        total = qs.count()
        offset = (page - 1) * page_size
        items = [_journal_out(j) for j in qs[offset : offset + page_size]]
        return JournalListOut(
            items=items, meta=build_page_meta(page=page, page_size=page_size, total=total)
        )


def create_budget(
    actor: AuthActor, payload: BudgetCreateIn, *, institution_id: UUID | None = None
) -> BudgetOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        b = DepartmentBudget.objects.create(
            institution_id=inst_id,
            department_id=payload.department_id,
            fiscal_year=payload.fiscal_year,
            allocated_amount=Decimal(str(payload.allocated_amount)),
        )
        return _budget_out(b)


def list_budgets(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    fiscal_year: str | None = None,
    department_id: UUID | None = None,
) -> list[BudgetOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = DepartmentBudget.objects.filter(institution_id=inst_id).order_by("-fiscal_year")
        if fiscal_year is not None:
            qs = qs.filter(fiscal_year=fiscal_year)
        if department_id is not None:
            qs = qs.filter(department_id=department_id)
        return [_budget_out(b) for b in qs]


def utilize_budget(
    actor: AuthActor,
    budget_id: UUID,
    payload: BudgetUtilizeIn,
    *,
    institution_id: UUID | None = None,
) -> BudgetOut:
    inst_id = resolve_target_institution(actor, institution_id)
    amt = Decimal(str(payload.amount))
    if amt <= 0:
        raise ValidationDomainError("Utilization amount must be positive")
    with tenant_atomic(inst_id):
        b = (
            DepartmentBudget.objects.select_for_update()
            .filter(institution_id=inst_id, id=budget_id)
            .first()
        )
        if b is None:
            raise NotFoundError("Department budget not found")
        if b.utilized_amount + amt > b.allocated_amount:
            raise ConflictError("Utilization exceeds allocated department budget")
        b.utilized_amount += amt
        b.save(update_fields=["utilized_amount", "updated_at"])
        _post_balanced_journal(
            institution_id=inst_id,
            reference_type="DepartmentBudget",
            reference_id=b.id,
            description=payload.description or f"Budget spend {b.fiscal_year}",
            debit_code="5020-DEPT-EXPENSE",
            debit_name="Department Expense",
            debit_type="EXPENSE",
            credit_code="1010-CASH-BANK",
            credit_name="Cash & Bank",
            credit_type="ASSET",
            amount=amt,
        )
        record_audit(
            institution_id=inst_id,
            action="finance.budget_utilized",
            resource_type="DepartmentBudget",
            resource_id=b.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"fiscal_year": b.fiscal_year, "amount": str(amt)},
        )
        return _budget_out(b)


def run_reconciliation(
    actor: AuthActor, payload: ReconRunIn, *, institution_id: UUID | None = None
) -> ReconOut:
    inst_id = resolve_target_institution(actor, institution_id)
    expected = Decimal(str(payload.expected_settlement_amount))
    with tenant_atomic(inst_id):
        qs = PaymentTransaction.objects.filter(
            institution_id=inst_id,
            status=PaymentTransaction.Status.CAPTURED,
            paid_at__date=payload.reconciliation_date,
        )
        matched_count = qs.count()
        matched_sum = qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        unmatched = abs(expected - matched_sum)
        recon = BankReconciliation.objects.create(
            institution_id=inst_id,
            reconciliation_date=payload.reconciliation_date,
            statement_reference=payload.statement_reference,
            matched_count=matched_count,
            matched_amount=matched_sum,
            unmatched_amount=unmatched,
            status="COMPLETED" if unmatched == Decimal("0.00") else "DISCREPANCY",
        )
        return _recon_out(recon)


def list_reconciliations(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    reconciliation_date: date | None = None,
    status: str | None = None,
) -> list[ReconOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = BankReconciliation.objects.filter(institution_id=inst_id).order_by(
            "-reconciliation_date"
        )
        if reconciliation_date is not None:
            qs = qs.filter(reconciliation_date=reconciliation_date)
        if status is not None:
            qs = qs.filter(status=status)
        return [_recon_out(r) for r in qs]
