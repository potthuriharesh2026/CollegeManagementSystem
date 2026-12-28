from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class FeeHead(TenantScopedModel):
    """Fee line-item classification."""

    class Category(models.TextChoices):
        TUITION = "TUITION", "Tuition"
        EXAM = "EXAM", "Examination"
        HOSTEL = "HOSTEL", "Hostel"
        TRANSPORT = "TRANSPORT", "Transport"
        LIBRARY = "LIBRARY", "Library"
        LAB = "LAB", "Laboratory"
        MISC = "MISC", "Miscellaneous"

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=128)
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.TUITION)
    is_refundable = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "finance_fee_head"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_fin_head_inst_code")
        ]


class FeeStructure(TenantScopedModel):
    """Programme/year/semester fee template."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    programme_id = models.UUIDField(null=True, blank=True, db_index=True)
    academic_year_id = models.UUIDField(null=True, blank=True)
    semester_number = models.PositiveSmallIntegerField(null=True, blank=True)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    due_date = models.DateField(null=True, blank=True)
    line_items = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "finance_fee_structure"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_fin_struct_inst_code")
        ]


class StudentFeeAccount(TenantScopedModel):
    """Running fee ledger summary per student."""

    student_user_id = models.UUIDField(null=True, blank=True, db_index=True)
    student_id = models.UUIDField(null=True, blank=True, db_index=True)
    account_ref = models.CharField(max_length=128)
    total_billed = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_paid = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_refunded = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    balance_due = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        db_table = "finance_student_fee_account"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "account_ref"], name="uq_fin_acct_inst_ref"
            )
        ]


class FeeInvoice(TenantScopedModel):
    """Student fee demand invoice."""

    class Status(models.TextChoices):
        ISSUED = "ISSUED", "Issued"
        PARTIAL = "PARTIAL", "Partially Paid"
        PAID = "PAID", "Paid"
        CANCELLED = "CANCELLED", "Cancelled"

    invoice_number = models.CharField(max_length=64)
    fee_account = models.ForeignKey(
        StudentFeeAccount, on_delete=models.PROTECT, related_name="invoices"
    )
    fee_structure = models.ForeignKey(
        FeeStructure, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    student_user_id = models.UUIDField(null=True, blank=True, db_index=True)
    student_id = models.UUIDField(null=True, blank=True, db_index=True)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    refunded_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ISSUED, db_index=True
    )

    class Meta:
        db_table = "finance_fee_invoice"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "invoice_number"], name="uq_fin_inv_inst_num"
            )
        ]


class PaymentTransaction(TenantScopedModel):
    """Gateway or offline payment attempt/capture record."""

    class Gateway(models.TextChoices):
        RAZORPAY = "RAZORPAY", "Razorpay"
        STRIPE = "STRIPE", "Stripe"
        NEFT = "NEFT", "NEFT/RTGS"
        OFFLINE = "OFFLINE", "Offline Cash/DD"

    class Status(models.TextChoices):
        INITIATED = "INITIATED", "Initiated"
        CAPTURED = "CAPTURED", "Captured"
        FAILED = "FAILED", "Failed"
        REFUNDED = "REFUNDED", "Refunded"

    invoice = models.ForeignKey(FeeInvoice, on_delete=models.PROTECT, related_name="payments")
    gateway = models.CharField(max_length=16, choices=Gateway.choices, default=Gateway.RAZORPAY)
    gateway_order_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    gateway_payment_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=8, default="INR")
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.INITIATED, db_index=True
    )
    webhook_verified = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "finance_payment_transaction"
        ordering = ["-created_at"]


class FeeReceipt(TenantScopedModel):
    """Immutable official payment receipt."""

    receipt_number = models.CharField(max_length=64)
    payment = models.OneToOneField(
        PaymentTransaction, on_delete=models.PROTECT, related_name="receipt"
    )
    invoice = models.ForeignKey(FeeInvoice, on_delete=models.PROTECT, related_name="receipts")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    issued_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "finance_fee_receipt"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "receipt_number"], name="uq_fin_rcpt_inst_num"
            )
        ]


class RefundRequest(TenantScopedModel):
    """Student fee refund workflow."""

    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Requested"
        PROCESSED = "PROCESSED", "Processed"
        REJECTED = "REJECTED", "Rejected"

    payment = models.ForeignKey(
        PaymentTransaction, on_delete=models.PROTECT, related_name="refunds"
    )
    invoice = models.ForeignKey(FeeInvoice, on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.REQUESTED, db_index=True
    )
    gateway_refund_id = models.CharField(max_length=128, blank=True, default="")
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "finance_refund_request"


class LedgerAccount(TenantScopedModel):
    """Double-entry general ledger account."""

    class AccountType(models.TextChoices):
        ASSET = "ASSET", "Asset"
        LIABILITY = "LIABILITY", "Liability"
        INCOME = "INCOME", "Income"
        EXPENSE = "EXPENSE", "Expense"
        EQUITY = "EQUITY", "Equity"

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=128)
    account_type = models.CharField(max_length=16, choices=AccountType.choices)
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        db_table = "finance_ledger_account"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_fin_ledger_inst_code")
        ]


class JournalEntry(TenantScopedModel):
    """Balanced double-entry accounting journal entry."""

    entry_number = models.CharField(max_length=64)
    reference_type = models.CharField(max_length=64, blank=True, default="")
    reference_id = models.UUIDField(null=True, blank=True)
    description = models.CharField(max_length=255)
    entry_date = models.DateField()
    total_debit = models.DecimalField(max_digits=14, decimal_places=2)
    total_credit = models.DecimalField(max_digits=14, decimal_places=2)
    lines = models.JSONField(default=list)

    class Meta:
        db_table = "finance_journal_entry"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "entry_number"], name="uq_fin_je_inst_num"
            )
        ]


class DepartmentBudget(TenantScopedModel):
    """Annual budget allocation and utilization per department."""

    department_id = models.UUIDField(null=True, blank=True, db_index=True)
    fiscal_year = models.CharField(max_length=16)
    allocated_amount = models.DecimalField(max_digits=14, decimal_places=2)
    utilized_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        db_table = "finance_department_budget"


class BankReconciliation(TenantScopedModel):
    """Daily/periodic bank settlement reconciliation record."""

    reconciliation_date = models.DateField()
    statement_reference = models.CharField(max_length=128)
    matched_count = models.PositiveIntegerField(default=0)
    matched_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    unmatched_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    status = models.CharField(max_length=24, default="COMPLETED")

    class Meta:
        db_table = "finance_bank_reconciliation"


class Vendor(TenantScopedModel):
    """Registered supplier/vendor for institutional accounts payable."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    tax_id = models.CharField(max_length=64, blank=True, default="")
    contact_email = models.EmailField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "finance_vendor"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_fin_vendor_inst_code")
        ]


class VendorBill(TenantScopedModel):
    """Accounts payable invoice received from a vendor."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        PAID = "PAID", "Paid"
        REJECTED = "REJECTED", "Rejected"

    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT, related_name="bills")
    bill_number = models.CharField(max_length=64)
    bill_date = models.DateField()
    due_date = models.DateField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    description = models.CharField(max_length=255, blank=True, default="")
    po_id = models.UUIDField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "finance_vendor_bill"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "vendor", "bill_number"],
                name="uq_fin_vbill_inst_vendor_num",
            )
        ]
