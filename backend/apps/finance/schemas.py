from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

import msgspec

from apps.core.pagination import PageMeta


class FeeHeadCreateIn(msgspec.Struct):
    code: str
    name: str
    category: str = "TUITION"
    is_refundable: bool = False


class FeeHeadUpdateIn(msgspec.Struct):
    name: str | None = None
    is_refundable: bool | None = None
    is_active: bool | None = None


class FeeHeadOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    category: str
    is_refundable: bool
    is_active: bool = True


class FeeStructureCreateIn(msgspec.Struct):
    code: str
    name: str
    line_items: list[dict[str, Any]]
    programme_id: UUID | None = None
    academic_year_id: UUID | None = None
    semester_number: int | None = None
    due_date: date | None = None


class FeeStructureOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    programme_id: UUID | None
    semester_number: int | None
    total_amount: float
    due_date: date | None
    line_items: list[dict[str, Any]]
    is_active: bool = True


class InvoiceCreateIn(msgspec.Struct):
    account_ref: str
    total_amount: float = 0.0
    fee_structure_id: UUID | None = None
    student_user_id: UUID | None = None
    student_id: UUID | None = None
    due_date: date | None = None


class InvoiceAdjustIn(msgspec.Struct):
    amount: float
    reason: str = ""


class InvoiceOut(msgspec.Struct):
    id: UUID
    invoice_number: str
    fee_account_id: UUID
    fee_structure_id: UUID | None
    student_user_id: UUID | None
    total_amount: float
    paid_amount: float
    refunded_amount: float
    due_date: date | None
    status: str


class InvoiceListOut(msgspec.Struct):
    items: list[InvoiceOut]
    meta: PageMeta


class PaymentRecordIn(msgspec.Struct):
    invoice_id: UUID
    amount: float
    gateway: str = "OFFLINE"
    gateway_order_id: str = ""
    gateway_payment_id: str = ""


class GatewayWebhookIn(msgspec.Struct):
    institution_id: UUID
    gateway_order_id: str
    gateway_payment_id: str
    amount: float
    status: str = "CAPTURED"


class PaymentOut(msgspec.Struct):
    id: UUID
    invoice_id: UUID
    gateway: str
    gateway_order_id: str
    gateway_payment_id: str
    amount: float
    status: str
    receipt_number: str = ""
    replayed: bool = False


class FeeReceiptOut(msgspec.Struct):
    id: UUID
    receipt_number: str
    payment_id: UUID
    invoice_id: UUID
    amount: float
    issued_at: datetime


class RefundCreateIn(msgspec.Struct):
    payment_id: UUID
    amount: float
    reason: str = ""


class RefundRejectIn(msgspec.Struct):
    reason: str = ""


class RefundOut(msgspec.Struct):
    id: UUID
    payment_id: UUID
    invoice_id: UUID
    amount: float
    status: str
    reason: str = ""
    processed_at: datetime | None = None


class LedgerAccountOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    account_type: str
    balance: float


class JournalLineIn(msgspec.Struct):
    account_code: str
    debit: float = 0.0
    credit: float = 0.0
    account_name: str = ""
    account_type: str = "EXPENSE"


class JournalCreateIn(msgspec.Struct):
    description: str
    entry_date: date
    lines: list[JournalLineIn]
    reference_type: str = "MANUAL"


class JournalEntryOut(msgspec.Struct):
    id: UUID
    entry_number: str
    reference_type: str
    description: str
    entry_date: date
    total_debit: float
    total_credit: float
    lines: list[dict[str, Any]]


class JournalListOut(msgspec.Struct):
    items: list[JournalEntryOut]
    meta: PageMeta


class BudgetCreateIn(msgspec.Struct):
    fiscal_year: str
    allocated_amount: float
    department_id: UUID | None = None


class BudgetUtilizeIn(msgspec.Struct):
    amount: float
    description: str = ""


class BudgetOut(msgspec.Struct):
    id: UUID
    fiscal_year: str
    department_id: UUID | None
    allocated_amount: float
    utilized_amount: float


class ReconRunIn(msgspec.Struct):
    reconciliation_date: date
    statement_reference: str
    expected_settlement_amount: float


class ReconOut(msgspec.Struct):
    id: UUID
    reconciliation_date: date
    statement_reference: str
    matched_count: int
    matched_amount: float
    unmatched_amount: float
    status: str


class DuesSummaryOut(msgspec.Struct):
    account_ref: str
    total_billed: float
    total_paid: float
    total_refunded: float
    balance_due: float
