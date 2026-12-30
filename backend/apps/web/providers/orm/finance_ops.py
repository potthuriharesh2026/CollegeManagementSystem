"""ORM handlers for Accountant, Principal, NAAC, Library, Ops, Parent, Super Admin."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import transaction

from apps.academic.models import AcademicYear, Course, Programme
from apps.accreditation.models import (
    AccreditationCycle,
    AccreditationMetric,
    ActionTakenReport,
    EvidenceItem,
    IqacAuditReport,
)
from apps.admission.models import AdmissionApplication, SeatMatrix, StudentGuardian, StudentRecord
from apps.campus_ops.models import (
    Asset,
    Facility,
    FacilityBooking,
    HostelAllocation,
    HostelRoom,
    InventoryItem,
    LibraryBook,
    LibraryLoan,
    MaintenanceTicket,
    PurchaseOrder,
    TransportPass,
    TransportRoute,
    VisitorLog,
)
from apps.communication.models import Circular
from apps.examination.models import ExamSession, StudentSemesterResult
from apps.finance.models import (
    BankReconciliation,
    DepartmentBudget,
    FeeInvoice,
    FeeReceipt,
    FeeStructure,
    JournalEntry,
    LedgerAccount,
    PaymentTransaction,
    RefundRequest,
    StudentFeeAccount,
    Vendor,
    VendorBill,
)
from apps.graduation.models import DegreeCertificate, GraduationClearance
from apps.hr.models import (
    Employee,
    ExitRequest,
    JobApplication,
    JobPosting,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    PayrollRun,
    Payslip,
    PerformanceReview,
    StaffAttendance,
)
from apps.placement.models import PlacementDrive, PlacementOffer
from apps.student_dev.models import GrievanceTicket
from apps.system.models import (
    ApiKey,
    ApprovalRequest,
    ApprovalWorkflow,
    AuditLog,
    BackupJob,
    Department,
    DpdpConsent,
    DpdpDataRequest,
    Institution,
    Role,
    User,
    UserRoleAssignment,
)
from apps.teaching.models import StudentAttendance
from apps.web.providers.base import ActionResult
from apps.web.providers.orm.helpers import (
    create_workflow_request,
    fmt_date,
    fmt_money,
    form_spec,
    student_lookup,
    sync_graduation_clearance,
    table_spec,
    user_name_map,
)


def _split_opt(raw: Any) -> str:
    s = str(raw or "").strip()
    return s.split("|", 1)[0].strip() if "|" in s else s


def _safe_date(raw: Any, fallback: date) -> date:
    s = str(raw or "").strip()[:10]
    if not s:
        return fallback
    try:
        return date.fromisoformat(s)
    except ValueError:
        return fallback


def _safe_int(raw: Any, fallback: int = 0) -> int:
    try:
        return int(float(str(raw or fallback).strip()))
    except (TypeError, ValueError):
        return fallback


def _safe_dec(raw: Any, fallback: str = "0") -> Decimal:
    try:
        return Decimal(str(raw or fallback).strip())
    except Exception:
        return Decimal(fallback)


# ============================================================================
# ACCOUNTANT PORTAL (9 modules)
# ============================================================================


def accountant_section(inst_id: UUID, user_id: str, sec: str) -> dict[str, Any]:
    url = f"/accountant?section={sec}"
    slookup = student_lookup(inst_id)
    progs = {str(p.id): p for p in Programme.objects.filter(institution_id=inst_id)}
    years = {str(y.id): y for y in AcademicYear.objects.filter(institution_id=inst_id)}
    depts = {str(d.id): d for d in Department.objects.filter(institution_id=inst_id)}

    if sec == "fee-structure":
        structs = list(FeeStructure.objects.filter(institution_id=inst_id).order_by("code"))
        rows = [
            [
                fs.code,
                fs.name,
                progs[str(fs.programme_id)].code if str(fs.programme_id) in progs else "-",
                f"Sem {fs.semester_number}",
                fmt_money(fs.total_amount),
                fmt_date(fs.due_date),
                "Active" if fs.is_active else "Inactive",
            ]
            for fs in structs
        ]
        prog_opts = [f"{pid}|{p.code} — {p.name}" for pid, p in progs.items()]
        yr_opts = [f"{yid}|{y.code}" for yid, y in years.items()]
        return {
            "page_title": "Fee Structures",
            "subtitle": "Programme-wise semester fee schedules and line items.",
            "sections": [
                table_spec(
                    "Fee Structures",
                    ["Code", "Name", "Programme", "Semester", "Amount", "Due Date", "Status"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Create Fee Structure",
                    "acc-fee-struct",
                    url,
                    [
                        {
                            "name": "code",
                            "label": "Structure Code",
                            "type": "text",
                            "required": True,
                            "placeholder": "FS-BTECH-S2",
                        },
                        {"name": "name", "label": "Name", "type": "text", "required": True},
                        {
                            "name": "programme_id",
                            "label": "Programme",
                            "type": "select",
                            "required": True,
                            "options": prog_opts or ["NONE|No programme"],
                        },
                        {
                            "name": "academic_year_id",
                            "label": "Academic Year",
                            "type": "select",
                            "required": True,
                            "options": yr_opts or ["NONE|No year"],
                        },
                        {
                            "name": "semester_number",
                            "label": "Semester #",
                            "type": "number",
                            "required": True,
                            "default": "1",
                        },
                        {
                            "name": "total_amount",
                            "label": "Total Amount (INR)",
                            "type": "number",
                            "required": True,
                            "default": "45000",
                        },
                    ],
                    "Create Fee Structure",
                )
            ],
        }

    if sec == "student-fees":
        invs = list(
            FeeInvoice.objects.select_related("fee_structure")
            .filter(institution_id=inst_id)
            .order_by("-due_date")[:60]
        )
        rows = [
            [
                inv.invoice_number,
                slookup[str(inv.student_user_id)].roll_number
                if str(inv.student_user_id) in slookup
                else "-",
                slookup[str(inv.student_user_id)].full_name
                if str(inv.student_user_id) in slookup
                else "-",
                inv.fee_structure.name if inv.fee_structure else "-",
                fmt_money(inv.total_amount),
                fmt_money(inv.paid_amount),
                fmt_date(inv.due_date),
                inv.status,
            ]
            for inv in invs
        ]
        fs_opts = [
            f"{fs.id}|{fs.code} — {fmt_money(fs.total_amount)}"
            for fs in FeeStructure.objects.filter(institution_id=inst_id, is_active=True)
        ]
        stud_opts = [
            f"{s.user_id}|{s.roll_number or s.admission_number} — {s.full_name}"
            for s in StudentRecord.objects.filter(institution_id=inst_id, user__isnull=False)[:50]
        ]
        return {
            "page_title": "Student Fee Accounts & Invoices",
            "subtitle": "Outstanding dues, paid invoices, and direct invoice generation.",
            "sections": [
                table_spec(
                    "Student Fee Invoices",
                    [
                        "Invoice #",
                        "Roll #",
                        "Student",
                        "Structure",
                        "Total",
                        "Paid",
                        "Due Date",
                        "Status",
                    ],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Generate Student Invoice",
                    "acc-invoice",
                    url,
                    [
                        {
                            "name": "student_user_id",
                            "label": "Student",
                            "type": "select",
                            "required": True,
                            "options": stud_opts or ["NONE|No students"],
                        },
                        {
                            "name": "fee_structure_id",
                            "label": "Fee Structure",
                            "type": "select",
                            "required": True,
                            "options": fs_opts or ["NONE|No structures"],
                        },
                        {"name": "due_date", "label": "Due Date", "type": "date", "required": True},
                    ],
                    "Issue Invoice",
                ),
                form_spec(
                    "Approve Finance No-Dues Clearance",
                    "acc-clear-nodues",
                    url,
                    [
                        {
                            "name": "clearance_id",
                            "label": "Pending Finance Clearance",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{c.id}|"
                                + (
                                    slookup[str(c.student_user_id)].full_name
                                    if str(c.student_user_id) in slookup
                                    else str(c.student_user_id)[:8]
                                )
                                for c in GraduationClearance.objects.filter(
                                    institution_id=inst_id, finance_cleared=False
                                )[:40]
                            ]
                            or ["NONE|All students cleared"],
                        }
                    ],
                    "Clear Finance Dues",
                ),
            ],
        }

    if sec == "payments":
        txns = list(
            PaymentTransaction.objects.select_related("invoice")
            .filter(institution_id=inst_id)
            .order_by("-paid_at", "-created_at")[:60]
        )
        rows = [
            [
                t.gateway_payment_id or t.gateway_order_id,
                t.invoice.invoice_number if t.invoice else "-",
                t.gateway,
                fmt_money(t.amount),
                fmt_date(t.paid_at or t.created_at),
                t.status,
            ]
            for t in txns
        ]
        inv_opts = [
            f"{i.id}|{i.invoice_number} (Due: {fmt_money(i.total_amount - i.paid_amount)})"
            for i in FeeInvoice.objects.filter(institution_id=inst_id).exclude(status="PAID")[:50]
        ]
        return {
            "page_title": "Payment Collection & Receipts",
            "subtitle": "Gateway settlements, offline counter collections, and official receipts.",
            "sections": [
                table_spec(
                    "Payment Ledger",
                    ["Transaction Ref", "Invoice #", "Gateway / Mode", "Amount", "Date", "Status"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Record Counter Payment",
                    "acc-payment",
                    url,
                    [
                        {
                            "name": "invoice_id",
                            "label": "Pending Invoice",
                            "type": "select",
                            "required": True,
                            "options": inv_opts or ["NONE|All invoices paid"],
                        },
                        {
                            "name": "amount",
                            "label": "Amount Received (INR)",
                            "type": "number",
                            "required": True,
                        },
                        {
                            "name": "gateway",
                            "label": "Payment Mode",
                            "type": "select",
                            "required": True,
                            "options": ["UPI", "BANK_TRANSFER", "CARD", "CASH"],
                        },
                    ],
                    "Record Payment & Receipt",
                )
            ],
        }

    if sec == "reversals":
        refs = list(
            RefundRequest.objects.select_related("invoice", "payment").filter(
                institution_id=inst_id
            )
        )
        rows = [
            [
                r.invoice.invoice_number if r.invoice else "-",
                fmt_money(r.amount),
                r.reason,
                fmt_date(r.created_at),
                r.status,
            ]
            for r in refs
        ]
        ref_opts = [
            (
                f"{r.id}|{r.invoice.invoice_number if r.invoice else str(r.id)[:8]} "
                f"({fmt_money(r.amount)})"
            )
            for r in refs
            if r.status == "PENDING"
        ]
        return {
            "page_title": "Refunds & Reversals",
            "subtitle": "Process fee refund requests and payment reversals.",
            "sections": [
                table_spec(
                    "Refund Queue",
                    ["Invoice #", "Refund Amount", "Reason", "Requested On", "Status"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Process Refund Request",
                    "acc-refund",
                    url,
                    [
                        {
                            "name": "refund_id",
                            "label": "Pending Refund",
                            "type": "select",
                            "required": True,
                            "options": ref_opts or ["NONE|No pending refunds"],
                        },
                        {
                            "name": "decision",
                            "label": "Decision",
                            "type": "select",
                            "required": True,
                            "options": ["PROCESSED|Approve & Process", "REJECTED|Reject"],
                        },
                    ],
                    "Update Refund",
                )
            ],
        }

    if sec == "concessions":
        accts = list(StudentFeeAccount.objects.filter(institution_id=inst_id)[:50])
        rows = [
            [
                a.account_ref,
                slookup[str(a.student_user_id)].full_name
                if str(a.student_user_id) in slookup
                else "-",
                fmt_money(a.total_billed),
                fmt_money(a.total_paid),
                fmt_money(a.total_refunded),
                fmt_money(a.balance_due),
            ]
            for a in accts
        ]
        stud_opts = [
            f"{a.student_user_id}|"
            + (
                slookup[str(a.student_user_id)].full_name
                if str(a.student_user_id) in slookup
                else a.account_ref
            )
            + f" ({fmt_money(a.balance_due)})"
            for a in accts
        ]
        return {
            "page_title": "Concessions & Scholarships",
            "subtitle": "Apply fee waivers and merit concessions directly to student fee accounts.",
            "sections": [
                table_spec(
                    "Student Fee Accounts",
                    [
                        "Account Ref",
                        "Student",
                        "Total Billed",
                        "Paid",
                        "Waived / Refunded",
                        "Balance Due",
                    ],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Apply Fee Concession / Waiver",
                    "acc-concession",
                    url,
                    [
                        {
                            "name": "student_user_id",
                            "label": "Student Account",
                            "type": "select",
                            "required": True,
                            "options": stud_opts or ["NONE|No fee accounts"],
                        },
                        {
                            "name": "amount",
                            "label": "Concession Amount (INR)",
                            "type": "number",
                            "required": True,
                        },
                        {
                            "name": "reason",
                            "label": "Scholarship / Waiver Reason",
                            "type": "text",
                            "required": True,
                        },
                    ],
                    "Apply Concession",
                )
            ],
        }

    if sec == "expenses":
        bills = list(
            VendorBill.objects.select_related("vendor")
            .filter(institution_id=inst_id)
            .order_by("-bill_date")[:50]
        )
        rows = [
            [
                b.bill_number,
                b.vendor.name if b.vendor else "-",
                fmt_date(b.bill_date),
                fmt_date(b.due_date),
                fmt_money(b.amount),
                b.status,
            ]
            for b in bills
        ]
        v_opts = [
            f"{v.id}|{v.code} — {v.name}"
            for v in Vendor.objects.filter(institution_id=inst_id, is_active=True)
        ]
        return {
            "page_title": "Vendor Expenses & Bills",
            "subtitle": "Track vendor invoices, operational expenses, and bill disbursements.",
            "sections": [
                table_spec(
                    "Vendor Bills",
                    ["Bill #", "Vendor", "Bill Date", "Due Date", "Amount", "Status"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Record Vendor Bill",
                    "acc-expense",
                    url,
                    [
                        {
                            "name": "vendor_id",
                            "label": "Vendor",
                            "type": "select",
                            "required": True,
                            "options": v_opts or ["NONE|No active vendors"],
                        },
                        {
                            "name": "bill_number",
                            "label": "Bill Number",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "amount",
                            "label": "Amount (INR)",
                            "type": "number",
                            "required": True,
                        },
                        {
                            "name": "description",
                            "label": "Description",
                            "type": "text",
                            "required": True,
                        },
                    ],
                    "Post Vendor Bill",
                )
            ],
        }

    if sec == "budgets":
        budgets = list(DepartmentBudget.objects.filter(institution_id=inst_id))
        rows = [
            [
                depts[str(b.department_id)].name
                if str(b.department_id) in depts
                else str(b.department_id)[:8],
                b.fiscal_year,
                fmt_money(b.allocated_amount),
                fmt_money(b.utilized_amount),
                fmt_money(b.allocated_amount - b.utilized_amount),
            ]
            for b in budgets
        ]
        dept_opts = [f"{did}|{d.code} — {d.name}" for did, d in depts.items()]
        return {
            "page_title": "Department Budgets",
            "subtitle": "Annual department budget allocation vs expenditure utilization.",
            "sections": [
                table_spec(
                    "Department Budgets",
                    ["Department", "Fiscal Year", "Allocated", "Utilized", "Remaining"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Allocate / Update Department Budget",
                    "acc-budget",
                    url,
                    [
                        {
                            "name": "department_id",
                            "label": "Department",
                            "type": "select",
                            "required": True,
                            "options": dept_opts or ["NONE|No departments"],
                        },
                        {
                            "name": "fiscal_year",
                            "label": "Fiscal Year",
                            "type": "text",
                            "required": True,
                            "default": "2026-27",
                        },
                        {
                            "name": "allocated_amount",
                            "label": "Allocated Amount (INR)",
                            "type": "number",
                            "required": True,
                        },
                    ],
                    "Save Budget",
                )
            ],
        }

    if sec == "ledger":
        accts = list(LedgerAccount.objects.filter(institution_id=inst_id).order_by("code"))
        journals = list(
            JournalEntry.objects.filter(institution_id=inst_id).order_by("-entry_date")[:40]
        )
        recons = list(
            BankReconciliation.objects.filter(institution_id=inst_id).order_by(
                "-reconciliation_date"
            )[:25]
        )
        return {
            "page_title": "General Ledger & Bank Reconciliation",
            "subtitle": "Chart of accounts, double-entry journal postings, and bank statements.",
            "sections": [
                table_spec(
                    "Chart of Accounts",
                    ["Code", "Account Name", "Type", "Balance"],
                    [[a.code, a.name, a.account_type, fmt_money(a.balance)] for a in accts],
                ),
                table_spec(
                    "Journal Entries",
                    ["Entry #", "Date", "Reference", "Description", "Debit", "Credit"],
                    [
                        [
                            j.entry_number,
                            fmt_date(j.entry_date),
                            j.reference_type or "-",
                            j.description[:50],
                            fmt_money(j.total_debit),
                            fmt_money(j.total_credit),
                        ]
                        for j in journals
                    ],
                ),
                table_spec(
                    "Bank Reconciliations",
                    ["Date", "Statement Ref", "Matched", "Unmatched", "Status"],
                    [
                        [
                            fmt_date(r.reconciliation_date),
                            r.statement_reference,
                            f"{r.matched_count} ({fmt_money(r.matched_amount)})",
                            fmt_money(r.unmatched_amount),
                            r.status,
                        ]
                        for r in recons
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Post Journal Entry",
                    "acc-journal",
                    url,
                    [
                        {
                            "name": "description",
                            "label": "Description",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "amount",
                            "label": "Amount (INR)",
                            "type": "number",
                            "required": True,
                        },
                        {
                            "name": "reference_type",
                            "label": "Category",
                            "type": "select",
                            "required": True,
                            "options": ["TUITION", "GRANT", "PAYROLL", "VENDOR", "ADJUSTMENT"],
                        },
                    ],
                    "Post Entry",
                ),
                form_spec(
                    "Record Bank Reconciliation",
                    "acc-reconcile",
                    url,
                    [
                        {
                            "name": "statement_reference",
                            "label": "Statement Ref",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "matched_amount",
                            "label": "Matched Amount (INR)",
                            "type": "number",
                            "required": True,
                        },
                    ],
                    "Save Reconciliation",
                ),
            ],
        }

    if sec == "procurement":
        pos = list(
            PurchaseOrder.objects.filter(institution_id=inst_id).order_by("-created_at")[:50]
        )
        vmap = {str(v.id): v for v in Vendor.objects.filter(institution_id=inst_id)}
        v_opts = [f"{vid}|{v.code} — {v.name}" for vid, v in vmap.items() if v.is_active]
        dept_opts = [f"{did}|{d.code} — {d.name}" for did, d in depts.items()]
        return {
            "page_title": "Purchase Orders & Procurement",
            "subtitle": "Departmental procurement orders, vendor commitments, and approvals.",
            "sections": [
                table_spec(
                    "Purchase Orders",
                    ["PO #", "Vendor", "Department", "Total Amount", "Status", "Received"],
                    [
                        [
                            p.po_number,
                            vmap[str(p.vendor_id)].name if str(p.vendor_id) in vmap else "-",
                            depts[str(p.department_id)].code
                            if p.department_id and str(p.department_id) in depts
                            else "-",
                            fmt_money(p.total_amount),
                            p.status,
                            fmt_date(p.received_at),
                        ]
                        for p in pos
                    ],
                )
            ],
            "forms": [
                form_spec(
                    "Issue Purchase Order",
                    "acc-po",
                    url,
                    [
                        {
                            "name": "vendor_id",
                            "label": "Vendor",
                            "type": "select",
                            "required": True,
                            "options": v_opts or ["NONE|No active vendors"],
                        },
                        {
                            "name": "department_id",
                            "label": "Department",
                            "type": "select",
                            "required": True,
                            "options": dept_opts or ["NONE|No departments"],
                        },
                        {
                            "name": "total_amount",
                            "label": "Order Total (INR)",
                            "type": "number",
                            "required": True,
                        },
                    ],
                    "Create PO",
                )
            ],
        }

    if sec == "payroll":
        runs = list(PayrollRun.objects.filter(institution_id=inst_id).order_by("-year", "-month"))
        slips = list(
            Payslip.objects.select_related("payroll_run", "employee")
            .filter(institution_id=inst_id)
            .order_by("-payroll_run__year", "-payroll_run__month")[:40]
        )
        run_rows = [
            [
                f"{r.year}-{r.month:02d}",
                r.status,
                fmt_money(r.total_gross),
                fmt_money(r.total_deductions),
                fmt_money(r.total_net),
                fmt_date(r.processed_at),
            ]
            for r in runs
        ]
        slip_rows = [
            [
                s.employee.full_name,
                f"{s.payroll_run.year}-{s.payroll_run.month:02d}",
                fmt_money(s.basic_pay + s.allowances),
                fmt_money(s.deductions),
                fmt_money(s.net_pay),
                str(s.payable_days),
            ]
            for s in slips
        ]
        return {
            "page_title": "Payroll Processing",
            "subtitle": "Monthly payroll cycles, gross salary runs, and staff payslips.",
            "sections": [
                table_spec(
                    "Payroll Runs",
                    ["Period", "Status", "Gross", "Deductions", "Net Pay", "Processed At"],
                    run_rows,
                ),
                table_spec(
                    "Employee Payslips",
                    ["Employee", "Period", "Gross (Basic+Allow)", "Deductions", "Net Pay", "Days"],
                    slip_rows,
                ),
            ],
            "forms": [
                form_spec(
                    "Run Monthly Payroll",
                    "acc-payroll",
                    url,
                    [
                        {
                            "name": "year",
                            "label": "Year",
                            "type": "number",
                            "required": True,
                            "default": "2026",
                        },
                        {
                            "name": "month",
                            "label": "Month (1-12)",
                            "type": "number",
                            "required": True,
                            "default": "12",
                        },
                    ],
                    "Process Payroll Run",
                )
            ],
        }

    # overview
    accts = list(StudentFeeAccount.objects.filter(institution_id=inst_id))
    billed = sum((a.total_billed for a in accts), Decimal("0"))
    collected = sum((a.total_paid for a in accts), Decimal("0"))
    due = sum((a.balance_due for a in accts), Decimal("0"))
    return {
        "page_title": "Finance & Accounts Dashboard",
        "subtitle": "Institutional fee collections, refunds, budgets, and payroll.",
        "kpis": [
            {
                "label": "Total Billed",
                "value": fmt_money(billed),
                "sub": f"{len(accts)} student accounts",
            },
            {
                "label": "Total Collected",
                "value": fmt_money(collected),
                "sub": "Verified collections",
            },
            {"label": "Outstanding Dues", "value": fmt_money(due), "sub": "Pending invoices"},
            {
                "label": "Open Refunds",
                "value": str(
                    RefundRequest.objects.filter(institution_id=inst_id, status="PENDING").count()
                ),
                "sub": "Awaiting action",
            },
        ],
        "sections": [
            table_spec(
                "Recent Payments",
                ["Reference", "Invoice", "Mode", "Amount", "Status"],
                [
                    [
                        t.gateway_payment_id or t.gateway_order_id,
                        t.invoice.invoice_number if t.invoice else "-",
                        t.gateway,
                        fmt_money(t.amount),
                        t.status,
                    ]
                    for t in PaymentTransaction.objects.select_related("invoice")
                    .filter(institution_id=inst_id)
                    .order_by("-created_at")[:8]
                ],
            )
        ],
    }


def accountant_action(
    inst_id: UUID, user_id: str, action: str, payload: dict[str, Any]
) -> ActionResult:
    if action == "acc-fee-struct":
        code = str(payload.get("code") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        prog_id = _split_opt(payload.get("programme_id"))
        yr_id = _split_opt(payload.get("academic_year_id"))
        amt = _safe_dec(payload.get("total_amount"))
        if not code or not name or prog_id in ("", "NONE") or yr_id in ("", "NONE") or amt <= 0:
            return ActionResult(
                False, "Code, name, programme, year, and positive amount are required."
            )
        if FeeStructure.objects.filter(institution_id=inst_id, code=code).exists():
            return ActionResult(False, f"Fee structure {code} already exists.")
        obj = FeeStructure.objects.create(
            institution_id=inst_id,
            code=code,
            name=name,
            programme_id=prog_id,
            academic_year_id=yr_id,
            semester_number=max(1, _safe_int(payload.get("semester_number"), 1)),
            total_amount=amt,
            due_date=date.today() + timedelta(days=30),
        )
        return ActionResult(True, f"Fee structure {code} created.", str(obj.id))

    if action == "acc-invoice":
        stu_uid = _split_opt(payload.get("student_user_id"))
        fs_id = _split_opt(payload.get("fee_structure_id"))
        due = _safe_date(payload.get("due_date"), date.today() + timedelta(days=15))
        fs = FeeStructure.objects.filter(institution_id=inst_id, id=fs_id).first()
        if not fs or stu_uid in ("", "NONE"):
            return ActionResult(False, "Valid student and fee structure are required.")
        with transaction.atomic():
            acct, _ = StudentFeeAccount.objects.get_or_create(
                institution_id=inst_id,
                student_user_id=stu_uid,
                defaults={"account_ref": f"FA-{stu_uid[:8].upper()}"},
            )
            num = f"INV-{FeeInvoice.objects.filter(institution_id=inst_id).count() + 1:05d}"
            inv = FeeInvoice.objects.create(
                institution_id=inst_id,
                invoice_number=num,
                fee_account=acct,
                fee_structure=fs,
                student_user_id=stu_uid,
                total_amount=fs.total_amount,
                due_date=due,
                status="ISSUED",
            )
            acct.total_billed += fs.total_amount
            acct.balance_due += fs.total_amount
            acct.save(update_fields=["total_billed", "balance_due", "updated_at"])
        return ActionResult(True, f"Invoice {inv.invoice_number} issued.", str(inv.id))

    if action == "acc-payment":
        inv_id = _split_opt(payload.get("invoice_id"))
        amt = _safe_dec(payload.get("amount"))
        inv = (
            FeeInvoice.objects.select_related("fee_account")
            .filter(institution_id=inst_id, id=inv_id)
            .first()
        )
        if not inv or amt <= 0:
            return ActionResult(False, "Valid invoice and positive payment amount are required.")
        with transaction.atomic():
            cnt = PaymentTransaction.objects.filter(institution_id=inst_id).count() + 1
            txn = PaymentTransaction.objects.create(
                institution_id=inst_id,
                invoice=inv,
                gateway=str(payload.get("gateway") or "UPI"),
                gateway_order_id=f"ORD-{cnt:05d}",
                gateway_payment_id=f"PAY-{cnt:05d}",
                amount=amt,
                status="CAPTURED",
                webhook_verified=True,
                paid_at=datetime.now(UTC),
            )
            FeeReceipt.objects.create(
                institution_id=inst_id,
                receipt_number=f"RCPT-{cnt:05d}",
                payment=txn,
                invoice=inv,
                amount=amt,
            )
            inv.paid_amount += amt
            inv.status = "PAID" if inv.paid_amount >= inv.total_amount else "PARTIAL"
            inv.save(update_fields=["paid_amount", "status", "updated_at"])
            if inv.fee_account:
                inv.fee_account.total_paid += amt
                inv.fee_account.balance_due = max(Decimal("0"), inv.fee_account.balance_due - amt)
                inv.fee_account.save(update_fields=["total_paid", "balance_due", "updated_at"])
        return ActionResult(
            True, f"Recorded payment of {fmt_money(amt)} against {inv.invoice_number}.", str(txn.id)
        )

    if action == "acc-refund":
        ref_id = _split_opt(payload.get("refund_id"))
        ref = RefundRequest.objects.filter(institution_id=inst_id, id=ref_id).first()
        if not ref:
            return ActionResult(False, "Refund request not found.")
        ref.status = _split_opt(payload.get("decision")) or "PROCESSED"
        ref.processed_at = datetime.now(UTC)
        ref.save(update_fields=["status", "processed_at", "updated_at"])
        return ActionResult(True, f"Refund updated to {ref.status}.", str(ref.id))

    if action == "acc-concession":
        stu_uid = _split_opt(payload.get("student_user_id"))
        amt = _safe_dec(payload.get("amount"))
        acct = StudentFeeAccount.objects.filter(
            institution_id=inst_id, student_user_id=stu_uid
        ).first()
        if not acct or amt <= 0:
            return ActionResult(
                False, "Valid student fee account and positive amount are required."
            )
        acct.total_refunded += amt
        acct.balance_due = max(Decimal("0"), acct.balance_due - amt)
        acct.save(update_fields=["total_refunded", "balance_due", "updated_at"])
        return ActionResult(True, f"Applied concession of {fmt_money(amt)}.", str(acct.id))

    if action == "acc-expense":
        vid = _split_opt(payload.get("vendor_id"))
        bill_no = str(payload.get("bill_number") or "").strip().upper()
        amt = _safe_dec(payload.get("amount"))
        if vid in ("", "NONE") or not bill_no or amt <= 0:
            return ActionResult(False, "Vendor, bill number, and positive amount are required.")
        obj = VendorBill.objects.create(
            institution_id=inst_id,
            vendor_id=vid,
            bill_number=bill_no,
            bill_date=date.today(),
            due_date=date.today() + timedelta(days=30),
            amount=amt,
            description=str(payload.get("description") or "").strip(),
            status="APPROVED",
        )
        return ActionResult(True, f"Vendor bill {bill_no} recorded.", str(obj.id))

    if action == "acc-budget":
        did = _split_opt(payload.get("department_id"))
        fy = str(payload.get("fiscal_year") or "2026-27").strip()
        amt = _safe_dec(payload.get("allocated_amount"))
        if did in ("", "NONE") or amt <= 0:
            return ActionResult(False, "Department and positive allocation amount are required.")
        obj, _ = DepartmentBudget.objects.update_or_create(
            institution_id=inst_id,
            department_id=did,
            fiscal_year=fy,
            defaults={"allocated_amount": amt},
        )
        return ActionResult(True, f"Saved budget {fmt_money(amt)} for FY {fy}.", str(obj.id))

    if action == "acc-payroll":
        yr = _safe_int(payload.get("year"), 2026)
        mo = max(1, min(12, _safe_int(payload.get("month"), 12)))
        emps = list(Employee.objects.filter(institution_id=inst_id, status="ACTIVE"))
        if not emps:
            emps = list(Employee.objects.filter(institution_id=inst_id))
        with transaction.atomic():
            run, _ = PayrollRun.objects.get_or_create(
                institution_id=inst_id,
                year=yr,
                month=mo,
                defaults={"status": "PROCESSED", "processed_at": datetime.now(UTC)},
            )
            gross_sum, ded_sum, net_sum = Decimal("0"), Decimal("0"), Decimal("0")
            for emp in emps:
                basic = emp.base_salary or Decimal("50000")
                allow = (basic * Decimal("0.20")).quantize(Decimal("0.01"))
                ded = (basic * Decimal("0.10")).quantize(Decimal("0.01"))
                net = basic + allow - ded
                Payslip.objects.update_or_create(
                    institution_id=inst_id,
                    payroll_run=run,
                    employee=emp,
                    defaults={
                        "basic_pay": basic,
                        "allowances": allow,
                        "deductions": ded,
                        "net_pay": net,
                        "payable_days": 30,
                    },
                )
                gross_sum += basic + allow
                ded_sum += ded
                net_sum += net
            run.total_gross = gross_sum
            run.total_deductions = ded_sum
            run.total_net = net_sum
            run.status = "PROCESSED"
            run.processed_at = datetime.now(UTC)
            run.save()
        return ActionResult(
            True, f"Processed payroll {yr}-{mo:02d} for {len(emps)} employees.", str(run.id)
        )

    if action == "acc-journal":
        desc = str(payload.get("description") or "").strip()
        amt = _safe_dec(payload.get("amount"))
        if not desc or amt <= 0:
            return ActionResult(False, "Description and positive amount are required.")
        cnt = JournalEntry.objects.filter(institution_id=inst_id).count() + 1
        obj = JournalEntry.objects.create(
            institution_id=inst_id,
            entry_number=f"JE-{cnt:05d}",
            reference_type=str(payload.get("reference_type") or "ADJUSTMENT"),
            description=desc,
            entry_date=date.today(),
            total_debit=amt,
            total_credit=amt,
        )
        return ActionResult(True, f"Posted journal entry {obj.entry_number}.", str(obj.id))

    if action == "acc-reconcile":
        ref = str(payload.get("statement_reference") or "").strip()
        amt = _safe_dec(payload.get("matched_amount"))
        if not ref or amt <= 0:
            return ActionResult(False, "Statement reference and positive amount are required.")
        obj = BankReconciliation.objects.create(
            institution_id=inst_id,
            reconciliation_date=date.today(),
            statement_reference=ref,
            matched_count=1,
            matched_amount=amt,
            unmatched_amount=Decimal("0"),
            status="RECONCILED",
        )
        return ActionResult(True, f"Bank statement '{ref}' reconciled.", str(obj.id))

    if action == "acc-po":
        vid = _split_opt(payload.get("vendor_id"))
        did = _split_opt(payload.get("department_id"))
        amt = _safe_dec(payload.get("total_amount"))
        if vid in ("", "NONE") or did in ("", "NONE") or amt <= 0:
            return ActionResult(False, "Vendor, department, and positive amount are required.")
        cnt = PurchaseOrder.objects.filter(institution_id=inst_id).count() + 1
        obj = PurchaseOrder.objects.create(
            institution_id=inst_id,
            po_number=f"PO-{date.today().year}-{cnt:04d}",
            vendor_id=vid,
            department_id=did,
            total_amount=amt,
            status="APPROVED",
            approved_by_id=UUID(user_id),
        )
        return ActionResult(True, f"Purchase order {obj.po_number} approved.", str(obj.id))

    if action == "acc-clear-nodues":
        cid = _split_opt(payload.get("clearance_id"))
        clr = GraduationClearance.objects.filter(institution_id=inst_id, id=cid).first()
        if not clr:
            return ActionResult(False, "Clearance record not found.")
        clr.finance_cleared = True
        sync_graduation_clearance(inst_id, clr)
        return ActionResult(True, "Finance no-dues clearance granted.", str(clr.id))

    return ActionResult(False, f"Unsupported accountant action: {action}")


# ============================================================================
# PRINCIPAL PORTAL (7 modules)
# ============================================================================


def principal_section(inst_id: UUID, user_id: str, sec: str) -> dict[str, Any]:
    url = f"/principal?section={sec}"
    names = user_name_map(inst_id)
    depts = list(Department.objects.filter(institution_id=inst_id, is_active=True))

    if sec == "approvals":
        apvs = list(
            ApprovalRequest.objects.filter(institution_id=inst_id).order_by("-created_at")[:50]
        )
        rows = [
            [
                str(a.id)[:8],
                a.entity_type,
                a.title,
                names.get(str(a.requested_by_id), "-"),
                fmt_date(a.created_at),
                a.status,
            ]
            for a in apvs
        ]
        pending_opts = [
            f"{a.id}|{a.title} ({a.entity_type})" for a in apvs if a.status == "PENDING"
        ]
        return {
            "page_title": "Institutional Approvals",
            "subtitle": "Executive sign-off on faculty leaves, expenditures, and escalations.",
            "sections": [
                table_spec(
                    "Approval Requests",
                    ["Ref", "Category", "Title", "Requested By", "Date", "Status"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Decide Pending Approval",
                    "prin-decide",
                    url,
                    [
                        {
                            "name": "approval_id",
                            "label": "Pending Request",
                            "type": "select",
                            "required": True,
                            "options": pending_opts or ["NONE|No pending requests"],
                        },
                        {
                            "name": "decision",
                            "label": "Decision",
                            "type": "select",
                            "required": True,
                            "options": ["APPROVED|Approve", "REJECTED|Reject"],
                        },
                    ],
                    "Submit Decision",
                )
            ],
        }

    if sec == "results":
        sessions = list(ExamSession.objects.filter(institution_id=inst_id).order_by("-start_date"))
        rows = []
        for s in sessions:
            cnt = StudentSemesterResult.objects.filter(
                institution_id=inst_id, exam_session=s
            ).count()
            passed = StudentSemesterResult.objects.filter(
                institution_id=inst_id, exam_session=s, result_status="PASS"
            ).count()
            pct = f"{(passed * 100 / cnt):.1f}%" if cnt else "-"
            rows.append(
                [
                    s.code,
                    s.name,
                    s.exam_type,
                    str(cnt),
                    pct,
                    "Published" if s.results_published else "Pending",
                ]
            )
        return {
            "page_title": "Institution Results & Pass Analytics",
            "subtitle": "Cohort-wide pass percentages across examination sessions.",
            "sections": [
                table_spec(
                    "Examination Results Summary",
                    ["Code", "Session", "Type", "Candidates", "Pass Rate", "State"],
                    rows,
                )
            ],
        }

    if sec == "departments":
        rows = []
        for d in depts:
            fac_c = Employee.objects.filter(institution_id=inst_id, department=d).count()
            stu_c = StudentRecord.objects.filter(institution_id=inst_id, department_id=d.id).count()
            rows.append(
                [
                    d.code,
                    d.name,
                    names.get(str(d.head_user_id), "Vacant") if d.head_user_id else "Vacant",
                    str(fac_c),
                    str(stu_c),
                ]
            )
        return {
            "page_title": "Departments Performance",
            "subtitle": "Department leadership, faculty staffing, and student strength.",
            "sections": [
                table_spec(
                    "Departments", ["Code", "Department", "HOD", "Faculty", "Students"], rows
                )
            ],
        }

    if sec == "accreditation":
        cycles = list(AccreditationCycle.objects.filter(institution_id=inst_id))
        metrics = list(
            AccreditationMetric.objects.select_related("cycle").filter(institution_id=inst_id)[:50]
        )
        return {
            "page_title": "NAAC / NBA Accreditation Readiness",
            "subtitle": "Monitor institutional accreditation cycles and criterion targets.",
            "sections": [
                table_spec(
                    "Accreditation Cycles",
                    ["Code", "Framework", "Title", "Year", "Status"],
                    [
                        [c.code, c.framework, c.title, c.academic_year_code, c.status]
                        for c in cycles
                    ],
                ),
                table_spec(
                    "Criterion Metrics",
                    ["Criterion", "Title", "Target", "Achieved", "Cycle"],
                    [
                        [
                            m.criterion_code,
                            m.title,
                            m.target_value,
                            m.achieved_value,
                            m.cycle.code if m.cycle else "-",
                        ]
                        for m in metrics
                    ],
                ),
            ],
        }

    if sec == "admissions-placements":
        seats = list(SeatMatrix.objects.filter(institution_id=inst_id))
        total_seats = sum(s.total_seats for s in seats)
        filled_seats = sum(s.filled_seats for s in seats)
        apps_cnt = AdmissionApplication.objects.filter(institution_id=inst_id).count()
        drives = list(
            PlacementDrive.objects.select_related("employer").filter(institution_id=inst_id)
        )
        offers = list(
            PlacementOffer.objects.select_related("application__drive__employer").filter(
                institution_id=inst_id
            )
        )
        certs_cnt = DegreeCertificate.objects.filter(institution_id=inst_id).count()
        return {
            "page_title": "Admissions, Placements & Outcomes",
            "subtitle": "Executive oversight of student intake, campus offers, and graduation.",
            "kpis": [
                {
                    "label": "Seat Intake Fill",
                    "value": f"{filled_seats}/{total_seats}",
                    "sub": f"{apps_cnt} applications",
                },
                {
                    "label": "Placement Drives",
                    "value": str(len(drives)),
                    "sub": f"{sum(1 for d in drives if d.is_open)} open",
                },
                {
                    "label": "Job Offers",
                    "value": str(len(offers)),
                    "sub": f"{sum(1 for o in offers if o.accepted)} accepted",
                },
                {
                    "label": "Degrees Awarded",
                    "value": str(certs_cnt),
                    "sub": "Verified certificates",
                },
            ],
            "sections": [
                table_spec(
                    "Seat Matrix Utilization",
                    ["Category", "Filled", "Total Seats"],
                    [[s.category, str(s.filled_seats), str(s.total_seats)] for s in seats],
                ),
                table_spec(
                    "Recent Placement Offers",
                    ["Employer", "Role", "CTC (LPA)", "Status"],
                    [
                        [
                            o.application.drive.employer.name,
                            o.role_title,
                            str(o.ctc_lpa),
                            "Accepted" if o.accepted else "Offered",
                        ]
                        for o in offers[:15]
                    ],
                ),
            ],
        }

    if sec == "circulars":
        circs = list(
            Circular.objects.filter(institution_id=inst_id).order_by(
                "-published_at", "-created_at"
            )[:40]
        )
        rows = [
            [
                c.title,
                c.category,
                c.target_audience,
                fmt_date(c.published_at or c.created_at),
                c.status,
            ]
            for c in circs
        ]
        return {
            "page_title": "Official Institutional Circulars",
            "subtitle": "Broadcast official principal directives to campus.",
            "sections": [
                table_spec("Circulars", ["Title", "Category", "Audience", "Date", "Status"], rows)
            ],
            "forms": [
                form_spec(
                    "Publish Official Circular",
                    "prin-circular",
                    url,
                    [
                        {"name": "title", "label": "Title", "type": "text", "required": True},
                        {
                            "name": "target_audience",
                            "label": "Audience",
                            "type": "select",
                            "required": True,
                            "options": ["ALL", "FACULTY", "STUDENTS", "PARENTS"],
                        },
                        {
                            "name": "body",
                            "label": "Directive Content",
                            "type": "textarea",
                            "required": True,
                        },
                    ],
                    "Publish Circular",
                )
            ],
        }

    if sec == "analytics":
        stu_c = StudentRecord.objects.filter(institution_id=inst_id).count()
        emp_c = Employee.objects.filter(institution_id=inst_id).count()
        att_tot = StudentAttendance.objects.filter(institution_id=inst_id).count()
        att_pres = StudentAttendance.objects.filter(
            institution_id=inst_id, status="PRESENT"
        ).count()
        accts = list(StudentFeeAccount.objects.filter(institution_id=inst_id))
        paid = sum((a.total_paid for a in accts), Decimal("0"))
        billed = sum((a.total_billed for a in accts), Decimal("0"))
        return {
            "page_title": "Executive Institutional Analytics",
            "subtitle": "Cross-functional KPIs across academics, HR, attendance, and finance.",
            "kpis": [
                {
                    "label": "Students / Faculty",
                    "value": f"{stu_c} / {emp_c}",
                    "sub": f"{len(depts)} active departments",
                },
                {
                    "label": "Campus Attendance",
                    "value": f"{(att_pres * 100 / att_tot):.1f}%" if att_tot else "0%",
                    "sub": f"{att_tot} logs",
                },
                {
                    "label": "Fee Recovery",
                    "value": fmt_money(paid),
                    "sub": f"of {fmt_money(billed)} billed",
                },
                {
                    "label": "Active Courses",
                    "value": str(
                        Course.objects.filter(institution_id=inst_id, is_active=True).count()
                    ),
                    "sub": f"{Programme.objects.filter(institution_id=inst_id).count()} programmes",
                },
            ],
            "sections": [],
        }

    # overview
    return {
        "page_title": "Principal Dashboard",
        "subtitle": "Institution-wide academic, financial, and accreditation overview.",
        "kpis": [
            {"label": "Departments", "value": str(len(depts)), "sub": "Active academic units"},
            {
                "label": "Enrolled Students",
                "value": str(StudentRecord.objects.filter(institution_id=inst_id).count()),
                "sub": "Active student body",
            },
            {
                "label": "Faculty & Staff",
                "value": str(Employee.objects.filter(institution_id=inst_id).count()),
                "sub": "Active payroll headcount",
            },
            {
                "label": "Pending Approvals",
                "value": str(
                    ApprovalRequest.objects.filter(institution_id=inst_id, status="PENDING").count()
                ),
                "sub": "Requires principal review",
            },
        ],
        "sections": [
            table_spec(
                "Recent Circulars",
                ["Title", "Category", "Audience", "Date", "Status"],
                [
                    [
                        c.title,
                        c.category,
                        c.target_audience,
                        fmt_date(c.published_at or c.created_at),
                        c.status,
                    ]
                    for c in Circular.objects.filter(institution_id=inst_id).order_by(
                        "-created_at"
                    )[:6]
                ],
            )
        ],
    }


def principal_action(
    inst_id: UUID, user_id: str, action: str, payload: dict[str, Any]
) -> ActionResult:
    if action == "prin-decide":
        aid = _split_opt(payload.get("approval_id"))
        apv = ApprovalRequest.objects.filter(institution_id=inst_id, id=aid).first()
        if not apv:
            return ActionResult(False, "Approval request not found.")
        apv.status = _split_opt(payload.get("decision")) or "APPROVED"
        apv.decided_at = datetime.now(UTC)
        apv.save(update_fields=["status", "decided_at", "updated_at"])
        if apv.entity_type == "LeaveRequest" and apv.entity_id:
            LeaveRequest.objects.filter(institution_id=inst_id, id=apv.entity_id).update(
                status=apv.status, decided_by_id=UUID(user_id), decided_at=apv.decided_at
            )
        return ActionResult(True, f"Request marked {apv.status}.", str(apv.id))

    if action == "prin-circular":
        title = str(payload.get("title") or "").strip()
        body = str(payload.get("body") or "").strip()
        if not title or not body:
            return ActionResult(False, "Title and circular body are required.")
        obj = Circular.objects.create(
            institution_id=inst_id,
            title=title,
            body=body,
            category="EXECUTIVE",
            target_audience=str(payload.get("target_audience") or "ALL"),
            status="PUBLISHED",
            published_at=datetime.now(UTC),
            published_by_id=UUID(user_id),
        )
        return ActionResult(True, f"Circular '{title}' published.", str(obj.id))

    return ActionResult(False, f"Unsupported principal action: {action}")


# ============================================================================
# NAAC / IQAC PORTAL (5 modules)
# ============================================================================


def naac_section(inst_id: UUID, user_id: str, sec: str) -> dict[str, Any]:
    url = f"/naac?section={sec}"
    cycles = list(AccreditationCycle.objects.filter(institution_id=inst_id))
    metrics = list(
        AccreditationMetric.objects.select_related("cycle")
        .filter(institution_id=inst_id)
        .order_by("criterion_code")
    )
    cycle_opts = [f"{c.id}|{c.code} ({c.framework})" for c in cycles]
    metric_opts = [f"{m.id}|{m.criterion_code} — {m.title}" for m in metrics]

    if sec == "cycles":
        rows = [[c.code, c.framework, c.title, c.academic_year_code, c.status] for c in cycles]
        return {
            "page_title": "Accreditation Cycles",
            "subtitle": "Configure NAAC, NBA, and NIRF institutional assessment cycles.",
            "sections": [
                table_spec(
                    "Accreditation Cycles",
                    ["Code", "Framework", "Title", "Academic Year", "Status"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Create Accreditation Cycle",
                    "naac-cycle",
                    url,
                    [
                        {
                            "name": "framework",
                            "label": "Framework",
                            "type": "select",
                            "required": True,
                            "options": ["NAAC", "NBA", "NIRF", "ISO"],
                        },
                        {
                            "name": "code",
                            "label": "Cycle Code",
                            "type": "text",
                            "required": True,
                            "placeholder": "NAAC-2026",
                        },
                        {"name": "title", "label": "Title", "type": "text", "required": True},
                        {
                            "name": "academic_year_code",
                            "label": "Academic Year",
                            "type": "text",
                            "required": True,
                            "default": "AY2026-27",
                        },
                    ],
                    "Create Cycle",
                )
            ],
        }

    if sec == "criteria":
        rows = [
            [
                m.cycle.code if m.cycle else "-",
                m.criterion_code,
                m.title,
                m.target_value,
                m.achieved_value,
                m.narrative[:60],
            ]
            for m in metrics
        ]
        return {
            "page_title": "Criteria & Metrics",
            "subtitle": "NAAC Criteria I-VII quantitative and qualitative targets.",
            "sections": [
                table_spec(
                    "Criterion Metrics",
                    ["Cycle", "Criterion", "Metric", "Target", "Achieved", "Narrative"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Add / Update Criterion Metric",
                    "naac-metric",
                    url,
                    [
                        {
                            "name": "cycle_id",
                            "label": "Cycle",
                            "type": "select",
                            "required": True,
                            "options": cycle_opts or ["NONE|Create Cycle first"],
                        },
                        {
                            "name": "criterion_code",
                            "label": "Criterion Code",
                            "type": "text",
                            "required": True,
                            "placeholder": "C3.1",
                        },
                        {
                            "name": "title",
                            "label": "Metric Title",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "target_value",
                            "label": "Target",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "achieved_value",
                            "label": "Achieved",
                            "type": "text",
                            "required": True,
                        },
                    ],
                    "Save Metric",
                )
            ],
        }

    if sec == "evidence":
        items = list(EvidenceItem.objects.select_related("metric").filter(institution_id=inst_id))
        rows = [
            [
                e.metric.criterion_code if e.metric else "-",
                e.title,
                "Verified" if e.verified else "Pending",
                fmt_date(e.created_at),
            ]
            for e in items
        ]
        pending_opts = [f"{e.id}|{e.title}" for e in items if not e.verified]
        return {
            "page_title": "Evidence Verification",
            "subtitle": "Verify department-submitted IQAC supporting evidence items.",
            "sections": [
                table_spec(
                    "Evidence Submissions",
                    ["Criterion", "Evidence Title", "Verification", "Uploaded"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Verify Evidence Item",
                    "naac-verify",
                    url,
                    [
                        {
                            "name": "evidence_id",
                            "label": "Pending Evidence",
                            "type": "select",
                            "required": True,
                            "options": pending_opts or ["NONE|All evidence verified"],
                        },
                        {
                            "name": "verified",
                            "label": "Action",
                            "type": "select",
                            "required": True,
                            "options": ["YES|Verify & Accept", "NO|Keep Pending"],
                        },
                    ],
                    "Verify Evidence",
                ),
                form_spec(
                    "Log Direct IQAC Evidence",
                    "naac-evidence",
                    url,
                    [
                        {
                            "name": "metric_id",
                            "label": "Criterion Metric",
                            "type": "select",
                            "required": True,
                            "options": metric_opts or ["NONE|No metrics"],
                        },
                        {
                            "name": "title",
                            "label": "Evidence Description",
                            "type": "text",
                            "required": True,
                        },
                    ],
                    "Add Evidence",
                ),
            ],
        }

    if sec == "reports":
        audits = list(
            IqacAuditReport.objects.select_related("cycle").filter(institution_id=inst_id)
        )
        atrs = list(
            ActionTakenReport.objects.select_related("cycle").filter(institution_id=inst_id)
        )
        return {
            "page_title": "IQAC & SSR Reports",
            "subtitle": "Self-Study Report summaries, IQAC audits, and Action Taken Reports.",
            "sections": [
                table_spec(
                    "IQAC Audit Reports",
                    ["Report #", "Cycle", "Score", "Summary", "Generated"],
                    [
                        [
                            a.report_number,
                            a.cycle.code if a.cycle else "-",
                            str(a.overall_score),
                            a.summary[:60],
                            fmt_date(a.generated_at),
                        ]
                        for a in audits
                    ],
                ),
                table_spec(
                    "Action Taken Reports",
                    ["Cycle", "Source", "Finding", "Action Taken", "Status"],
                    [
                        [
                            r.cycle.code if r.cycle else "-",
                            r.source,
                            r.finding_summary[:40],
                            r.action_taken[:40],
                            r.status,
                        ]
                        for r in atrs
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Generate IQAC Audit Report",
                    "naac-report",
                    url,
                    [
                        {
                            "name": "cycle_id",
                            "label": "Cycle",
                            "type": "select",
                            "required": True,
                            "options": cycle_opts or ["NONE|No cycle"],
                        },
                        {
                            "name": "overall_score",
                            "label": "Overall CGPA / Score",
                            "type": "number",
                            "required": True,
                            "default": "3.45",
                        },
                        {
                            "name": "summary",
                            "label": "Audit Summary",
                            "type": "textarea",
                            "required": True,
                        },
                    ],
                    "Generate Report",
                )
            ],
        }

    # overview
    return {
        "page_title": "NAAC / IQAC Dashboard",
        "subtitle": "Quality assurance metrics, evidence audits, and institutional readiness.",
        "kpis": [
            {
                "label": "Accreditation Cycles",
                "value": str(len(cycles)),
                "sub": "Configured cycles",
            },
            {"label": "Criterion Metrics", "value": str(len(metrics)), "sub": "Tracked KPIs"},
            {
                "label": "Verified Evidence",
                "value": str(
                    EvidenceItem.objects.filter(institution_id=inst_id, verified=True).count()
                ),
                "sub": "Approved records",
            },
            {
                "label": "IQAC Reports",
                "value": str(IqacAuditReport.objects.filter(institution_id=inst_id).count()),
                "sub": "Audit reports",
            },
        ],
        "sections": [
            table_spec(
                "Active Cycles",
                ["Code", "Framework", "Title", "Year", "Status"],
                [[c.code, c.framework, c.title, c.academic_year_code, c.status] for c in cycles],
            ),
        ],
    }


def naac_action(inst_id: UUID, user_id: str, action: str, payload: dict[str, Any]) -> ActionResult:
    if action == "naac-cycle":
        code = str(payload.get("code") or "").strip().upper()
        title = str(payload.get("title") or "").strip()
        if not code or not title:
            return ActionResult(False, "Cycle code and title are required.")
        if AccreditationCycle.objects.filter(institution_id=inst_id, code=code).exists():
            return ActionResult(False, f"Cycle {code} already exists.")
        obj = AccreditationCycle.objects.create(
            institution_id=inst_id,
            framework=str(payload.get("framework") or "NAAC"),
            code=code,
            title=title,
            academic_year_code=str(payload.get("academic_year_code") or "AY2026-27"),
            status="IN_PROGRESS",
        )
        return ActionResult(True, f"Cycle {code} created.", str(obj.id))

    if action == "naac-metric":
        cid = _split_opt(payload.get("cycle_id"))
        ccode = str(payload.get("criterion_code") or "").strip().upper()
        title = str(payload.get("title") or "").strip()
        if cid in ("", "NONE") or not ccode or not title:
            return ActionResult(False, "Cycle, criterion code, and title are required.")
        obj = AccreditationMetric.objects.create(
            institution_id=inst_id,
            cycle_id=cid,
            criterion_code=ccode,
            title=title,
            target_value=str(payload.get("target_value") or ""),
            achieved_value=str(payload.get("achieved_value") or ""),
        )
        return ActionResult(True, f"Metric {ccode} recorded.", str(obj.id))

    if action == "naac-verify":
        eid = _split_opt(payload.get("evidence_id"))
        ev = EvidenceItem.objects.filter(institution_id=inst_id, id=eid).first()
        if not ev:
            return ActionResult(False, "Evidence item not found.")
        ev.verified = _split_opt(payload.get("verified")) == "YES"
        ev.save(update_fields=["verified", "updated_at"])
        return ActionResult(
            True,
            f"Evidence '{ev.title}' {'verified' if ev.verified else 'unverified'}.",
            str(ev.id),
        )

    if action == "naac-evidence":
        mid = _split_opt(payload.get("metric_id"))
        title = str(payload.get("title") or "").strip()
        if mid in ("", "NONE") or not title:
            return ActionResult(False, "Metric and title are required.")
        obj = EvidenceItem.objects.create(
            institution_id=inst_id, metric_id=mid, title=title, verified=True
        )
        return ActionResult(True, f"Evidence '{title}' logged.", str(obj.id))

    if action == "naac-report":
        cid = _split_opt(payload.get("cycle_id"))
        summary = str(payload.get("summary") or "").strip()
        if cid in ("", "NONE") or not summary:
            return ActionResult(False, "Cycle and summary are required.")
        cnt = IqacAuditReport.objects.filter(institution_id=inst_id).count() + 1
        obj = IqacAuditReport.objects.create(
            institution_id=inst_id,
            cycle_id=cid,
            report_number=f"IQAC-{cnt:04d}",
            summary=summary,
            overall_score=_safe_dec(payload.get("overall_score"), "3.4"),
        )
        return ActionResult(True, f"Generated {obj.report_number}.", str(obj.id))

    return ActionResult(False, f"Unsupported NAAC action: {action}")


# ============================================================================
# LIBRARY PORTAL (6 modules)
# ============================================================================


def library_section(inst_id: UUID, user_id: str, sec: str) -> dict[str, Any]:
    url = f"/library?section={sec}"
    books = list(LibraryBook.objects.filter(institution_id=inst_id).order_by("title"))
    loans = list(
        LibraryLoan.objects.select_related("book")
        .filter(institution_id=inst_id)
        .order_by("-issued_at")[:60]
    )
    names = user_name_map(inst_id)
    slookup = student_lookup(inst_id)

    book_opts = [f"{b.id}|{b.title} ({b.available_copies}/{b.total_copies} avail)" for b in books]
    borrower_opts = [
        f"{u.id}|{u.full_name or u.email}"
        for u in User.objects.filter(institution_id=inst_id, is_active=True)[:50]
    ]

    if sec == "catalogue":
        rows = [
            [b.isbn, b.title, b.author, str(b.total_copies), str(b.available_copies)] for b in books
        ]
        return {
            "page_title": "Library Catalogue",
            "subtitle": "Manage physical book stock, ISBN index, and copy availability.",
            "sections": [
                table_spec(
                    "Book Holdings", ["ISBN", "Title", "Author", "Total Copies", "Available"], rows
                )
            ],
            "forms": [
                form_spec(
                    "Add Book to Catalogue",
                    "lib-add-book",
                    url,
                    [
                        {"name": "isbn", "label": "ISBN", "type": "text", "required": True},
                        {"name": "title", "label": "Book Title", "type": "text", "required": True},
                        {"name": "author", "label": "Author", "type": "text", "required": True},
                        {
                            "name": "total_copies",
                            "label": "Copies",
                            "type": "number",
                            "required": True,
                            "default": "5",
                        },
                    ],
                    "Add Book",
                )
            ],
        }

    if sec == "circulation":
        rows = [
            [
                loan.book.title if loan.book else "-",
                slookup[str(loan.borrower_user_id)].full_name
                if str(loan.borrower_user_id) in slookup
                else names.get(str(loan.borrower_user_id), "-"),
                fmt_date(loan.issued_at),
                fmt_date(loan.due_date),
                fmt_date(loan.returned_at),
                loan.status,
            ]
            for loan in loans
        ]
        active_opts = [
            f"{loan.id}|{loan.book.title} -> {names.get(str(loan.borrower_user_id), 'Member')}"
            for loan in loans
            if loan.status == "ISSUED"
        ]
        return {
            "page_title": "Issue & Return Circulation",
            "subtitle": "Issue books to members and record counter returns.",
            "sections": [
                table_spec(
                    "Active & Recent Loans",
                    ["Book", "Borrower", "Issued", "Due Date", "Returned", "Status"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Issue Book",
                    "lib-issue",
                    url,
                    [
                        {
                            "name": "book_id",
                            "label": "Book",
                            "type": "select",
                            "required": True,
                            "options": book_opts or ["NONE|No books"],
                        },
                        {
                            "name": "borrower_user_id",
                            "label": "Borrower",
                            "type": "select",
                            "required": True,
                            "options": borrower_opts or ["NONE|No users"],
                        },
                        {
                            "name": "days",
                            "label": "Loan Days",
                            "type": "number",
                            "required": True,
                            "default": "14",
                        },
                    ],
                    "Issue Book",
                ),
                form_spec(
                    "Return Issued Book",
                    "lib-return",
                    url,
                    [
                        {
                            "name": "loan_id",
                            "label": "Active Loan",
                            "type": "select",
                            "required": True,
                            "options": active_opts or ["NONE|No open loans"],
                        }
                    ],
                    "Record Return",
                ),
            ],
        }

    if sec == "reservations":
        reserved = [loan for loan in loans if loan.status in ("RESERVED", "HOLD")]
        rows = [
            [
                loan.book.title if loan.book else "-",
                names.get(str(loan.borrower_user_id), "-"),
                fmt_date(loan.issued_at),
                loan.status,
            ]
            for loan in reserved
        ]
        return {
            "page_title": "Book Reservations",
            "subtitle": "Active book hold requests awaiting member pickup.",
            "sections": [
                table_spec(
                    "Reservations Queue", ["Book", "Member", "Requested Date", "Status"], rows
                )
            ],
        }

    if sec == "fines":
        fined = [
            loan
            for loan in loans
            if (loan.fine_amount or 0) > 0
            or (loan.status == "ISSUED" and loan.due_date < date.today())
        ]
        rows = [
            [
                loan.book.title if loan.book else "-",
                names.get(str(loan.borrower_user_id), "-"),
                fmt_date(loan.due_date),
                fmt_money(loan.fine_amount),
                loan.status,
            ]
            for loan in fined
        ]
        return {
            "page_title": "Overdue Fines",
            "subtitle": "Overdue loans and late-return fine ledger.",
            "sections": [
                table_spec(
                    "Fine Ledger",
                    ["Book", "Member", "Due Date", "Fine Amount", "Loan Status"],
                    rows,
                )
            ],
        }

    if sec == "no-dues":
        clrs = list(GraduationClearance.objects.filter(institution_id=inst_id)[:50])
        rows = [
            [
                slookup[str(c.student_user_id)].roll_number
                if str(c.student_user_id) in slookup
                else "-",
                slookup[str(c.student_user_id)].full_name
                if str(c.student_user_id) in slookup
                else names.get(str(c.student_user_id), "-"),
                "Cleared" if c.library_cleared else "Pending",
                "Cleared" if c.all_cleared else "In Progress",
            ]
            for c in clrs
        ]
        pend_opts = [
            f"{c.id}|"
            + (
                slookup[str(c.student_user_id)].full_name
                if str(c.student_user_id) in slookup
                else str(c.student_user_id)[:8]
            )
            for c in clrs
            if not c.library_cleared
        ]
        return {
            "page_title": "Library No-Dues Clearance",
            "subtitle": "Verify zero pending loans or fines and approve graduation clearance.",
            "sections": [
                table_spec(
                    "Student Clearances",
                    ["Roll #", "Student", "Library Status", "Overall Clearance"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Approve Library No-Dues",
                    "lib-nodues",
                    url,
                    [
                        {
                            "name": "clearance_id",
                            "label": "Pending Student Clearance",
                            "type": "select",
                            "required": True,
                            "options": pend_opts or ["NONE|All students cleared"],
                        }
                    ],
                    "Grant Library Clearance",
                )
            ],
        }

    # overview
    total_copies = sum(b.total_copies for b in books)
    avail_copies = sum(b.available_copies for b in books)
    return {
        "page_title": "Central Library Dashboard",
        "subtitle": "Book holdings, active circulation, and no-dues clearance.",
        "kpis": [
            {
                "label": "Book Titles",
                "value": str(len(books)),
                "sub": f"{total_copies} total copies",
            },
            {"label": "Available Stock", "value": str(avail_copies), "sub": "Ready on shelf"},
            {
                "label": "Active Loans",
                "value": str(sum(1 for loan in loans if loan.status == "ISSUED")),
                "sub": "Currently issued",
            },
            {
                "label": "Pending No-Dues",
                "value": str(
                    GraduationClearance.objects.filter(
                        institution_id=inst_id, library_cleared=False
                    ).count()
                ),
                "sub": "Awaiting sign-off",
            },
        ],
        "sections": [
            table_spec(
                "Recent Circulation",
                ["Book", "Member", "Issued", "Due Date", "Status"],
                [
                    [
                        loan.book.title if loan.book else "-",
                        names.get(str(loan.borrower_user_id), "-"),
                        fmt_date(loan.issued_at),
                        fmt_date(loan.due_date),
                        loan.status,
                    ]
                    for loan in loans[:8]
                ],
            )
        ],
    }


def library_action(
    inst_id: UUID, user_id: str, action: str, payload: dict[str, Any]
) -> ActionResult:
    if action == "lib-add-book":
        isbn = str(payload.get("isbn") or "").strip()
        title = str(payload.get("title") or "").strip()
        author = str(payload.get("author") or "").strip()
        copies = max(1, _safe_int(payload.get("total_copies"), 1))
        if not isbn or not title or not author:
            return ActionResult(False, "ISBN, title, and author are required.")
        obj = LibraryBook.objects.create(
            institution_id=inst_id,
            isbn=isbn,
            title=title,
            author=author,
            total_copies=copies,
            available_copies=copies,
        )
        return ActionResult(True, f"Added '{title}' ({copies} copies).", str(obj.id))

    if action == "lib-issue":
        bid = _split_opt(payload.get("book_id"))
        buid = _split_opt(payload.get("borrower_user_id"))
        days = max(1, _safe_int(payload.get("days"), 14))
        with transaction.atomic():
            book = (
                LibraryBook.objects.select_for_update()
                .filter(institution_id=inst_id, id=bid)
                .first()
            )
            if not book or buid in ("", "NONE"):
                return ActionResult(False, "Valid book and borrower are required.")
            if book.available_copies < 1:
                return ActionResult(False, "No available copies on shelf.")
            book.available_copies -= 1
            book.save(update_fields=["available_copies", "updated_at"])
            loan = LibraryLoan.objects.create(
                institution_id=inst_id,
                book=book,
                borrower_user_id=buid,
                due_date=date.today() + timedelta(days=days),
                status="ISSUED",
            )
        return ActionResult(
            True, f"Issued '{book.title}' until {loan.due_date.isoformat()}.", str(loan.id)
        )

    if action == "lib-return":
        lid = _split_opt(payload.get("loan_id"))
        with transaction.atomic():
            loan = (
                LibraryLoan.objects.select_related("book")
                .filter(institution_id=inst_id, id=lid)
                .first()
            )
            if not loan or loan.status != "ISSUED":
                return ActionResult(False, "Active loan not found.")
            overdue = max(0, (date.today() - loan.due_date).days)
            loan.returned_at = datetime.now(UTC)
            loan.fine_amount = Decimal(overdue * 10)
            loan.status = "RETURNED"
            loan.save(update_fields=["returned_at", "fine_amount", "status", "updated_at"])
            loan.book.available_copies += 1
            loan.book.save(update_fields=["available_copies", "updated_at"])
        return ActionResult(
            True, f"Book returned (fine: {fmt_money(loan.fine_amount)}).", str(loan.id)
        )

    if action == "lib-nodues":
        cid = _split_opt(payload.get("clearance_id"))
        clr = GraduationClearance.objects.filter(institution_id=inst_id, id=cid).first()
        if not clr:
            return ActionResult(False, "Clearance record not found.")
        clr.library_cleared = True
        sync_graduation_clearance(inst_id, clr)
        return ActionResult(True, "Library no-dues clearance granted.", str(clr.id))

    return ActionResult(False, f"Unsupported library action: {action}")


# ============================================================================
# NON-TEACHING STAFF PORTAL (7 modules)
# ============================================================================


def non_teaching_section(inst_id: UUID, user_id: str, sec: str) -> dict[str, Any]:
    url = f"/non-teaching?section={sec}"
    names = user_name_map(inst_id)
    slookup = student_lookup(inst_id)
    uid = UUID(user_id)

    if sec == "tasks":
        tix = list(
            MaintenanceTicket.objects.select_related("facility")
            .filter(institution_id=inst_id)
            .order_by("-created_at")[:50]
        )
        rows = [
            [
                str(t.id)[:8],
                t.facility.name if t.facility else "-",
                t.title,
                t.priority,
                fmt_date(t.created_at),
                t.status,
            ]
            for t in tix
        ]
        return {
            "page_title": "Assigned Campus Tasks",
            "subtitle": "Daily facility inspections, operational tickets, and service logs.",
            "sections": [
                table_spec(
                    "Operational Work Queue",
                    ["Ref", "Facility", "Task", "Priority", "Logged", "Status"],
                    rows,
                )
            ],
        }

    if sec == "transport":
        routes = list(TransportRoute.objects.filter(institution_id=inst_id))
        passes = list(
            TransportPass.objects.select_related("route").filter(institution_id=inst_id)[:50]
        )
        r_rows = [
            [r.route_code, r.name, r.vehicle_number, f"{r.occupied_seats}/{r.capacity}"]
            for r in routes
        ]
        p_rows = [
            [
                slookup[str(p.student_user_id)].full_name
                if str(p.student_user_id) in slookup
                else names.get(str(p.student_user_id), "-"),
                p.route.route_code if p.route else "-",
                fmt_date(p.valid_until),
                p.status,
            ]
            for p in passes
        ]
        r_opts = [f"{r.id}|{r.route_code} — {r.name}" for r in routes]
        s_opts = [
            f"{s.user_id}|{s.roll_number or s.admission_number} — {s.full_name}"
            for s in StudentRecord.objects.filter(institution_id=inst_id, user__isnull=False)[:50]
        ]
        return {
            "page_title": "Transport Desk",
            "subtitle": "Bus routes, vehicle capacity utilization, and student pass issuance.",
            "sections": [
                table_spec("Bus Routes", ["Code", "Route", "Vehicle #", "Seats Used"], r_rows),
                table_spec(
                    "Student Transport Passes",
                    ["Student", "Route", "Valid Until", "Status"],
                    p_rows,
                ),
            ],
            "forms": [
                form_spec(
                    "Issue Transport Pass",
                    "nts-transport",
                    url,
                    [
                        {
                            "name": "route_id",
                            "label": "Route",
                            "type": "select",
                            "required": True,
                            "options": r_opts or ["NONE|No routes"],
                        },
                        {
                            "name": "student_user_id",
                            "label": "Student",
                            "type": "select",
                            "required": True,
                            "options": s_opts or ["NONE|No students"],
                        },
                        {
                            "name": "valid_until",
                            "label": "Valid Until",
                            "type": "date",
                            "required": True,
                        },
                    ],
                    "Issue Pass",
                )
            ],
        }

    if sec == "hostel":
        rooms = list(HostelRoom.objects.filter(institution_id=inst_id))
        allocs = list(
            HostelAllocation.objects.select_related("room").filter(institution_id=inst_id)[:50]
        )
        r_rows = [[r.hostel_name, r.room_number, f"{r.occupied_count}/{r.capacity}"] for r in rooms]
        a_rows = [
            [
                slookup[str(a.student_user_id)].full_name
                if str(a.student_user_id) in slookup
                else names.get(str(a.student_user_id), "-"),
                f"{a.room.hostel_name} {a.room.room_number}" if a.room else "-",
                fmt_date(a.allocated_at),
                a.status,
            ]
            for a in allocs
        ]
        rm_opts = [
            f"{r.id}|{r.hostel_name} - {r.room_number} ({r.occupied_count}/{r.capacity})"
            for r in rooms
            if r.occupied_count < r.capacity
        ]
        s_opts = [
            f"{s.user_id}|{s.roll_number or s.admission_number} — {s.full_name}"
            for s in StudentRecord.objects.filter(institution_id=inst_id, user__isnull=False)[:50]
        ]
        return {
            "page_title": "Hostel Operations",
            "subtitle": "Room occupancy tracking and student hostel allocation.",
            "sections": [
                table_spec("Hostel Rooms", ["Hostel", "Room #", "Occupied / Cap"], r_rows),
                table_spec("Allocations", ["Student", "Room", "Allocated On", "Status"], a_rows),
            ],
            "forms": [
                form_spec(
                    "Allocate Hostel Room",
                    "nts-hostel",
                    url,
                    [
                        {
                            "name": "room_id",
                            "label": "Available Room",
                            "type": "select",
                            "required": True,
                            "options": rm_opts or ["NONE|No vacant rooms"],
                        },
                        {
                            "name": "student_user_id",
                            "label": "Student",
                            "type": "select",
                            "required": True,
                            "options": s_opts or ["NONE|No students"],
                        },
                    ],
                    "Allocate Room",
                ),
                form_spec(
                    "Approve Hostel No-Dues Clearance",
                    "nts-hostel-nodues",
                    url,
                    [
                        {
                            "name": "clearance_id",
                            "label": "Pending Hostel Clearance",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{c.id}|"
                                + (
                                    slookup[str(c.student_user_id)].full_name
                                    if str(c.student_user_id) in slookup
                                    else str(c.student_user_id)[:8]
                                )
                                for c in GraduationClearance.objects.filter(
                                    institution_id=inst_id, hostel_cleared=False
                                )[:40]
                            ]
                            or ["NONE|All students cleared"],
                        }
                    ],
                    "Grant Hostel Clearance",
                ),
            ],
        }

    if sec == "maintenance":
        tix = list(
            MaintenanceTicket.objects.select_related("facility")
            .filter(institution_id=inst_id)
            .order_by("-created_at")[:50]
        )
        rows = [
            [
                t.facility.code if t.facility else "-",
                t.title,
                t.priority,
                names.get(str(t.reported_by_id), "-"),
                t.status,
            ]
            for t in tix
        ]
        fac_opts = [
            f"{f.id}|{f.code} — {f.name}" for f in Facility.objects.filter(institution_id=inst_id)
        ]
        t_opts = [f"{t.id}|{t.title} ({t.priority})" for t in tix if t.status != "RESOLVED"]
        return {
            "page_title": "Facility Maintenance",
            "subtitle": "Report repairs and close resolved infrastructure tickets.",
            "sections": [
                table_spec(
                    "Maintenance Tickets",
                    ["Facility", "Issue", "Priority", "Reported By", "Status"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Log Maintenance Ticket",
                    "nts-ticket",
                    url,
                    [
                        {
                            "name": "facility_id",
                            "label": "Facility",
                            "type": "select",
                            "required": True,
                            "options": fac_opts or ["NONE|No facilities"],
                        },
                        {
                            "name": "title",
                            "label": "Issue Summary",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "priority",
                            "label": "Priority",
                            "type": "select",
                            "required": True,
                            "options": ["LOW", "MEDIUM", "HIGH", "URGENT"],
                        },
                        {
                            "name": "description",
                            "label": "Details",
                            "type": "textarea",
                            "required": True,
                        },
                    ],
                    "Create Ticket",
                ),
                form_spec(
                    "Mark Ticket Resolved",
                    "nts-resolve",
                    url,
                    [
                        {
                            "name": "ticket_id",
                            "label": "Open Ticket",
                            "type": "select",
                            "required": True,
                            "options": t_opts or ["NONE|All resolved"],
                        }
                    ],
                    "Mark Resolved",
                ),
            ],
        }

    if sec == "reports":
        tot = MaintenanceTicket.objects.filter(institution_id=inst_id).count()
        res = MaintenanceTicket.objects.filter(institution_id=inst_id, status="RESOLVED").count()
        return {
            "page_title": "Shift & Facility Reports",
            "subtitle": "Summary of transport, hostel, and maintenance SLAs.",
            "kpis": [
                {"label": "Tickets Resolved", "value": f"{res}/{tot}", "sub": "Maintenance SLA"},
                {
                    "label": "Active Transport Passes",
                    "value": str(
                        TransportPass.objects.filter(
                            institution_id=inst_id, status="ACTIVE"
                        ).count()
                    ),
                    "sub": "Across routes",
                },
                {
                    "label": "Hostel Residents",
                    "value": str(
                        HostelAllocation.objects.filter(
                            institution_id=inst_id, status="ACTIVE"
                        ).count()
                    ),
                    "sub": "Occupied beds",
                },
                {
                    "label": "Facilities",
                    "value": str(
                        Facility.objects.filter(institution_id=inst_id, is_active=True).count()
                    ),
                    "sub": "Monitored blocks",
                },
            ],
            "sections": [],
        }

    if sec == "leaves":
        emp = Employee.objects.filter(institution_id=inst_id, user_id=uid).first()
        reqs = (
            list(
                LeaveRequest.objects.select_related("leave_type").filter(
                    institution_id=inst_id, employee=emp
                )
            )
            if emp
            else []
        )
        bals = (
            list(
                LeaveBalance.objects.select_related("leave_type").filter(
                    institution_id=inst_id, employee=emp
                )
            )
            if emp
            else []
        )
        ltypes = [f"{lt.id}|{lt.name}" for lt in LeaveType.objects.filter(institution_id=inst_id)]
        return {
            "page_title": "My Leave Requests",
            "subtitle": "Leave balances and time-off applications.",
            "sections": [
                table_spec(
                    "Leave Balances",
                    ["Type", "Allocated", "Used", "Remaining"],
                    [
                        [
                            b.leave_type.name,
                            str(b.allocated_days),
                            str(b.used_days),
                            str(b.allocated_days - b.used_days),
                        ]
                        for b in bals
                    ],
                ),
                table_spec(
                    "Leave Applications",
                    ["Type", "From", "To", "Days", "Status"],
                    [
                        [
                            r.leave_type.name,
                            fmt_date(r.start_date),
                            fmt_date(r.end_date),
                            str(r.days_count),
                            r.status,
                        ]
                        for r in reqs
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Apply for Leave",
                    "nts-leave",
                    url,
                    [
                        {
                            "name": "leave_type_id",
                            "label": "Leave Type",
                            "type": "select",
                            "required": True,
                            "options": ltypes or ["NONE|No leave types"],
                        },
                        {
                            "name": "start_date",
                            "label": "From Date",
                            "type": "date",
                            "required": True,
                        },
                        {"name": "end_date", "label": "To Date", "type": "date", "required": True},
                        {"name": "reason", "label": "Reason", "type": "textarea", "required": True},
                    ],
                    "Submit Leave",
                )
            ],
        }

    if sec == "bookings":
        bks = list(
            FacilityBooking.objects.select_related("facility")
            .filter(institution_id=inst_id)
            .order_by("-start_at")[:40]
        )
        assets = list(Asset.objects.filter(institution_id=inst_id).order_by("asset_tag")[:40])
        invs = list(InventoryItem.objects.filter(institution_id=inst_id).order_by("sku")[:40])
        fac_opts = [
            f"{f.id}|{f.code} — {f.name}" for f in Facility.objects.filter(institution_id=inst_id)
        ]
        return {
            "page_title": "Facility Bookings, Assets & Inventory",
            "subtitle": "Room reservations, institutional asset register, and lab inventory.",
            "sections": [
                table_spec(
                    "Facility Bookings",
                    ["Facility", "Booked By", "Purpose", "Start", "Status"],
                    [
                        [
                            b.facility.code if b.facility else "-",
                            names.get(str(b.booked_by_user_id), "-"),
                            b.purpose,
                            fmt_date(b.start_at),
                            b.status,
                        ]
                        for b in bks
                    ],
                ),
                table_spec(
                    "Campus Assets",
                    ["Tag", "Asset", "Category", "Cost", "Status"],
                    [
                        [a.asset_tag, a.name, a.category, fmt_money(a.purchase_cost), a.status]
                        for a in assets
                    ],
                ),
                table_spec(
                    "Consumable Inventory",
                    ["SKU", "Item", "Lab", "Qty On Hand", "Reorder Level"],
                    [
                        [i.sku, i.name, i.lab_name, str(i.quantity_on_hand), str(i.reorder_level)]
                        for i in invs
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Book Campus Facility",
                    "nts-booking",
                    url,
                    [
                        {
                            "name": "facility_id",
                            "label": "Facility",
                            "type": "select",
                            "required": True,
                            "options": fac_opts or ["NONE|No facilities"],
                        },
                        {"name": "purpose", "label": "Purpose", "type": "text", "required": True},
                        {"name": "date", "label": "Booking Date", "type": "date", "required": True},
                    ],
                    "Confirm Booking",
                )
            ],
        }

    if sec == "visitors":
        vlogs = list(
            VisitorLog.objects.filter(institution_id=inst_id).order_by("-checked_in_at")[:50]
        )
        active_opts = [
            f"{v.id}|{v.visitor_name} ({v.host_name})" for v in vlogs if v.checked_out_at is None
        ]
        return {
            "page_title": "Gate & Visitor Log",
            "subtitle": "Campus security check-in and check-out registry.",
            "sections": [
                table_spec(
                    "Visitor Registry",
                    ["Visitor", "Phone", "Host", "Purpose", "Checked In", "Checked Out"],
                    [
                        [
                            v.visitor_name,
                            v.phone or "-",
                            v.host_name,
                            v.purpose,
                            fmt_date(v.checked_in_at),
                            fmt_date(v.checked_out_at),
                        ]
                        for v in vlogs
                    ],
                )
            ],
            "forms": [
                form_spec(
                    "Check In Visitor",
                    "nts-visitor",
                    url,
                    [
                        {
                            "name": "visitor_name",
                            "label": "Visitor Name",
                            "type": "text",
                            "required": True,
                        },
                        {"name": "phone", "label": "Phone", "type": "text", "required": False},
                        {
                            "name": "host_name",
                            "label": "Meeting Host",
                            "type": "text",
                            "required": True,
                        },
                        {"name": "purpose", "label": "Purpose", "type": "text", "required": True},
                    ],
                    "Check In",
                ),
                form_spec(
                    "Check Out Visitor",
                    "nts-visitor-out",
                    url,
                    [
                        {
                            "name": "visitor_id",
                            "label": "Active Visitor",
                            "type": "select",
                            "required": True,
                            "options": active_opts or ["NONE|No active visitors"],
                        }
                    ],
                    "Check Out",
                ),
            ],
        }

    if sec == "payslips":
        emp = Employee.objects.filter(institution_id=inst_id, user_id=uid).first()
        slips = (
            list(
                Payslip.objects.select_related("payroll_run")
                .filter(institution_id=inst_id, employee=emp)
                .order_by("-payroll_run__year", "-payroll_run__month")[:24]
            )
            if emp
            else []
        )
        return {
            "page_title": "My Payslips",
            "subtitle": f"Monthly salary statements for {emp.full_name} ({emp.employee_code})"
            if emp
            else "No linked employee payroll record found.",
            "sections": [
                table_spec(
                    "Salary Statements",
                    ["Period", "Basic", "Allowances", "Deductions", "Net Pay", "Days"],
                    [
                        [
                            f"{s.payroll_run.year}-{s.payroll_run.month:02d}",
                            fmt_money(s.basic_pay),
                            fmt_money(s.allowances),
                            fmt_money(s.deductions),
                            fmt_money(s.net_pay),
                            str(s.payable_days),
                        ]
                        for s in slips
                    ],
                )
            ],
        }

    # overview
    return {
        "page_title": "Non-Teaching Staff Dashboard",
        "subtitle": "Campus transport, hostel operations, and facility maintenance desk.",
        "kpis": [
            {
                "label": "Open Maintenance",
                "value": str(
                    MaintenanceTicket.objects.filter(institution_id=inst_id)
                    .exclude(status="RESOLVED")
                    .count()
                ),
                "sub": "Pending work",
            },
            {
                "label": "Bus Routes",
                "value": str(TransportRoute.objects.filter(institution_id=inst_id).count()),
                "sub": "Daily shuttles",
            },
            {
                "label": "Hostel Rooms",
                "value": str(HostelRoom.objects.filter(institution_id=inst_id).count()),
                "sub": "Blocks tracked",
            },
            {
                "label": "Campus Facilities",
                "value": str(
                    Facility.objects.filter(institution_id=inst_id, is_active=True).count()
                ),
                "sub": "Active facilities",
            },
        ],
        "sections": [
            table_spec(
                "Priority Maintenance Queue",
                ["Facility", "Title", "Priority", "Status"],
                [
                    [t.facility.code if t.facility else "-", t.title, t.priority, t.status]
                    for t in MaintenanceTicket.objects.select_related("facility")
                    .filter(institution_id=inst_id)
                    .order_by("-created_at")[:6]
                ],
            )
        ],
    }


def non_teaching_action(
    inst_id: UUID, user_id: str, action: str, payload: dict[str, Any]
) -> ActionResult:
    if action == "nts-transport":
        rid = _split_opt(payload.get("route_id"))
        suid = _split_opt(payload.get("student_user_id"))
        vu = _safe_date(payload.get("valid_until"), date.today() + timedelta(days=180))
        with transaction.atomic():
            route = (
                TransportRoute.objects.select_for_update()
                .filter(institution_id=inst_id, id=rid)
                .first()
            )
            if not route or suid in ("", "NONE"):
                return ActionResult(False, "Valid route and student are required.")
            obj = TransportPass.objects.create(
                institution_id=inst_id,
                route=route,
                student_user_id=suid,
                valid_until=vu,
                status="ACTIVE",
            )
            route.occupied_seats += 1
            route.save(update_fields=["occupied_seats", "updated_at"])
        return ActionResult(True, f"Transport pass issued on {route.route_code}.", str(obj.id))

    if action == "nts-hostel":
        rm_id = _split_opt(payload.get("room_id"))
        suid = _split_opt(payload.get("student_user_id"))
        with transaction.atomic():
            room = (
                HostelRoom.objects.select_for_update()
                .filter(institution_id=inst_id, id=rm_id)
                .first()
            )
            if not room or suid in ("", "NONE"):
                return ActionResult(False, "Valid room and student are required.")
            if room.occupied_count >= room.capacity:
                return ActionResult(False, "Room is at full capacity.")
            obj = HostelAllocation.objects.create(
                institution_id=inst_id,
                room=room,
                student_user_id=suid,
                allocated_at=date.today(),
                status="ACTIVE",
            )
            room.occupied_count += 1
            room.save(update_fields=["occupied_count", "updated_at"])
        return ActionResult(True, f"Allocated {room.hostel_name} {room.room_number}.", str(obj.id))

    if action == "nts-ticket":
        fid = _split_opt(payload.get("facility_id"))
        title = str(payload.get("title") or "").strip()
        if fid in ("", "NONE") or not title:
            return ActionResult(False, "Facility and title are required.")
        obj = MaintenanceTicket.objects.create(
            institution_id=inst_id,
            facility_id=fid,
            title=title,
            description=str(payload.get("description") or "").strip(),
            priority=str(payload.get("priority") or "MEDIUM"),
            reported_by_id=UUID(user_id),
            status="OPEN",
        )
        return ActionResult(True, f"Maintenance ticket '{title}' created.", str(obj.id))

    if action == "nts-resolve":
        tid = _split_opt(payload.get("ticket_id"))
        t = MaintenanceTicket.objects.filter(institution_id=inst_id, id=tid).first()
        if not t:
            return ActionResult(False, "Ticket not found.")
        t.status = "RESOLVED"
        t.resolved_at = datetime.now(UTC)
        t.save(update_fields=["status", "resolved_at", "updated_at"])
        return ActionResult(True, f"Ticket '{t.title}' marked resolved.", str(t.id))

    if action == "nts-leave":
        lt_id = _split_opt(payload.get("leave_type_id"))
        sd = _safe_date(payload.get("start_date"), date.today())
        ed = _safe_date(payload.get("end_date"), sd)
        reason = str(payload.get("reason") or "").strip()
        emp = Employee.objects.filter(institution_id=inst_id, user_id=UUID(user_id)).first()
        if not emp or lt_id in ("", "NONE") or not reason:
            return ActionResult(False, "Employee profile, leave type, and reason are required.")
        days = max(1, (ed - sd).days + 1)
        obj = LeaveRequest.objects.create(
            institution_id=inst_id,
            employee=emp,
            leave_type_id=lt_id,
            start_date=sd,
            end_date=ed,
            days_count=days,
            reason=reason,
            status="PENDING",
        )
        create_workflow_request(
            inst_id=inst_id,
            requested_by_id=UUID(user_id),
            code="LEAVE-APR",
            name="Staff & Faculty Leave Approval",
            entity_type="LeaveRequest",
            entity_id=obj.id,
            title=f"Leave Request: {emp.full_name} ({days} days)",
            payload={"start_date": sd.isoformat(), "end_date": ed.isoformat(), "reason": reason},
        )
        return ActionResult(True, f"Leave request submitted ({days} days).", str(obj.id))

    if action == "nts-hostel-nodues":
        cid = _split_opt(payload.get("clearance_id"))
        clr = GraduationClearance.objects.filter(institution_id=inst_id, id=cid).first()
        if not clr:
            return ActionResult(False, "Clearance record not found.")
        clr.hostel_cleared = True
        sync_graduation_clearance(inst_id, clr)
        return ActionResult(True, "Hostel no-dues clearance granted.", str(clr.id))

    if action == "nts-booking":
        fid = _split_opt(payload.get("facility_id"))
        purpose = str(payload.get("purpose") or "").strip()
        bdate = _safe_date(payload.get("date"), date.today())
        if fid in ("", "NONE") or not purpose:
            return ActionResult(False, "Facility and purpose are required.")
        start_dt = datetime.combine(bdate, datetime.min.time(), tzinfo=UTC).replace(hour=10)
        obj = FacilityBooking.objects.create(
            institution_id=inst_id,
            facility_id=fid,
            booked_by_user_id=UUID(user_id),
            purpose=purpose,
            start_at=start_dt,
            end_at=start_dt + timedelta(hours=2),
            status="CONFIRMED",
        )
        return ActionResult(True, f"Booked facility for '{purpose}'.", str(obj.id))

    if action == "nts-visitor":
        vname = str(payload.get("visitor_name") or "").strip()
        host = str(payload.get("host_name") or "").strip()
        purpose = str(payload.get("purpose") or "").strip()
        if not vname or not host or not purpose:
            return ActionResult(False, "Visitor name, host, and purpose are required.")
        obj = VisitorLog.objects.create(
            institution_id=inst_id,
            visitor_name=vname,
            phone=str(payload.get("phone") or "").strip(),
            host_name=host,
            purpose=purpose,
        )
        return ActionResult(True, f"Checked in visitor {vname}.", str(obj.id))

    if action == "nts-visitor-out":
        vid = _split_opt(payload.get("visitor_id"))
        vlog = VisitorLog.objects.filter(institution_id=inst_id, id=vid).first()
        if not vlog:
            return ActionResult(False, "Active visitor log not found.")
        vlog.checked_out_at = datetime.now(UTC)
        vlog.save(update_fields=["checked_out_at", "updated_at"])
        return ActionResult(True, f"Checked out visitor {vlog.visitor_name}.", str(vlog.id))

    return ActionResult(False, f"Unsupported staff action: {action}")


# ============================================================================
# PARENT PORTAL (8 modules)
# ============================================================================


def _resolve_ward(inst_id: UUID, user_id: str) -> StudentRecord | None:
    u = User.objects.filter(id=user_id).first()
    if u:
        g = (
            StudentGuardian.objects.select_related("student")
            .filter(institution_id=inst_id, email__iexact=u.email)
            .first()
        )
        if g:
            return g.student
    return StudentRecord.objects.filter(institution_id=inst_id, user__isnull=False).first()


def parent_section(inst_id: UUID, user_id: str, sec: str) -> dict[str, Any]:
    url = f"/parent?section={sec}"
    ward = _resolve_ward(inst_id, user_id)
    ward_uid = ward.user_id if ward else None

    if sec == "ward-profile":
        if not ward:
            return {
                "page_title": "Ward Profile",
                "subtitle": "No student ward linked yet.",
                "sections": [],
            }
        prog = Programme.objects.filter(id=ward.programme_id).first() if ward.programme_id else None
        dept = (
            Department.objects.filter(id=ward.department_id).first() if ward.department_id else None
        )
        guards = list(StudentGuardian.objects.filter(institution_id=inst_id, student=ward))
        return {
            "page_title": "Ward Profile",
            "subtitle": f"Registered ward details for {ward.full_name}",
            "sections": [
                table_spec(
                    "Student Record",
                    ["Roll #", "Admission #", "Programme", "Department", "Semester", "Status"],
                    [
                        [
                            ward.roll_number or "-",
                            ward.admission_number,
                            prog.name if prog else "-",
                            dept.name if dept else "-",
                            f"Sem {ward.current_semester}",
                            ward.status,
                        ]
                    ],
                ),
                table_spec(
                    "Registered Guardians",
                    ["Name", "Relation", "Phone", "Email", "Primary"],
                    [
                        [g.name, g.relation, g.phone, g.email, "Yes" if g.is_primary else "No"]
                        for g in guards
                    ],
                ),
            ],
        }

    if sec == "attendance":
        logs = (
            list(
                StudentAttendance.objects.select_related("class_session").filter(
                    institution_id=inst_id, student_user_id=ward_uid
                )[:50]
            )
            if ward_uid
            else []
        )
        pres = sum(1 for log in logs if log.status == "PRESENT")
        pct = f"{(pres * 100 / len(logs)):.1f}%" if logs else "0%"
        rows = [
            [
                fmt_date(log.class_session.session_date) if log.class_session else "-",
                log.class_session.topic if log.class_session else "-",
                log.status,
            ]
            for log in logs
        ]
        return {
            "page_title": "Ward Attendance",
            "subtitle": f"Overall attendance: {pct} ({pres}/{len(logs)} sessions)",
            "sections": [table_spec("Session Attendance Log", ["Date", "Topic", "Status"], rows)],
        }

    if sec == "results":
        res = (
            list(
                StudentSemesterResult.objects.select_related("exam_session").filter(
                    institution_id=inst_id, student_user_id=ward_uid
                )
            )
            if ward_uid
            else []
        )
        rows = [
            [
                r.exam_session.code if r.exam_session else "-",
                r.exam_session.name if r.exam_session else "-",
                f"{r.earned_credits}/{r.total_credits}",
                str(r.sgpa),
                str(r.cgpa),
                r.result_status,
            ]
            for r in res
        ]
        return {
            "page_title": "Ward Exam Results",
            "subtitle": "Published semester GPA and credit status.",
            "sections": [
                table_spec(
                    "Semester Results",
                    ["Session", "Exam Name", "Credits", "SGPA", "CGPA", "Result"],
                    rows,
                )
            ],
        }

    if sec == "fees":
        invs = (
            list(
                FeeInvoice.objects.select_related("fee_structure").filter(
                    institution_id=inst_id, student_user_id=ward_uid
                )
            )
            if ward_uid
            else []
        )
        rows = [
            [
                i.invoice_number,
                i.fee_structure.name if i.fee_structure else "-",
                fmt_money(i.total_amount),
                fmt_money(i.paid_amount),
                fmt_date(i.due_date),
                i.status,
            ]
            for i in invs
        ]
        return {
            "page_title": "Ward Fee Dues & Payments",
            "subtitle": "Tuition fee invoices and payment status.",
            "sections": [
                table_spec(
                    "Fee Invoices",
                    ["Invoice #", "Description", "Total", "Paid", "Due Date", "Status"],
                    rows,
                )
            ],
        }

    if sec == "transport":
        passes = (
            list(
                TransportPass.objects.select_related("route").filter(
                    institution_id=inst_id, student_user_id=ward_uid
                )
            )
            if ward_uid
            else []
        )
        rows = [
            [
                p.route.route_code if p.route else "-",
                p.route.name if p.route else "-",
                p.route.vehicle_number if p.route else "-",
                fmt_date(p.valid_until),
                p.status,
            ]
            for p in passes
        ]
        return {
            "page_title": "Ward Transport Status",
            "subtitle": "Assigned bus route and active transport pass.",
            "sections": [
                table_spec(
                    "Transport Passes",
                    ["Route Code", "Route Name", "Vehicle #", "Valid Until", "Status"],
                    rows,
                )
            ],
        }

    if sec == "hostel":
        allocs = (
            list(
                HostelAllocation.objects.select_related("room").filter(
                    institution_id=inst_id, student_user_id=ward_uid
                )
            )
            if ward_uid
            else []
        )
        rows = [
            [
                a.room.hostel_name if a.room else "-",
                a.room.room_number if a.room else "-",
                fmt_date(a.allocated_at),
                fmt_date(a.vacated_at),
                a.status,
            ]
            for a in allocs
        ]
        return {
            "page_title": "Ward Hostel Status",
            "subtitle": "Current campus residence block and room allocation.",
            "sections": [
                table_spec(
                    "Hostel Allocations",
                    ["Hostel", "Room #", "Allocated On", "Vacated", "Status"],
                    rows,
                )
            ],
        }

    if sec == "enquiries":
        tix = list(
            GrievanceTicket.objects.filter(
                institution_id=inst_id, submitted_by_user_id=UUID(user_id)
            ).order_by("-created_at")
        )
        rows = [
            [
                t.ticket_number,
                t.category,
                t.subject,
                fmt_date(t.created_at),
                t.status,
                t.resolution_notes or "-",
            ]
            for t in tix
        ]
        return {
            "page_title": "Parent Enquiries & Support",
            "subtitle": "Raise academic, fee, or transport queries directly to administration.",
            "sections": [
                table_spec(
                    "My Submitted Enquiries",
                    ["Ticket #", "Category", "Subject", "Date", "Status", "Reply"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Submit Parent Enquiry",
                    "par-enquiry",
                    url,
                    [
                        {
                            "name": "category",
                            "label": "Category",
                            "type": "select",
                            "required": True,
                            "options": ["ACADEMIC", "FEES", "HOSTEL", "TRANSPORT", "OTHER"],
                        },
                        {"name": "subject", "label": "Subject", "type": "text", "required": True},
                        {
                            "name": "description",
                            "label": "Details",
                            "type": "textarea",
                            "required": True,
                        },
                    ],
                    "Send Enquiry",
                )
            ],
        }

    # overview
    att = (
        StudentAttendance.objects.filter(institution_id=inst_id, student_user_id=ward_uid)
        if ward_uid
        else StudentAttendance.objects.none()
    )
    tot = att.count()
    pres = att.filter(status="PRESENT").count()
    acct = (
        StudentFeeAccount.objects.filter(institution_id=inst_id, student_user_id=ward_uid).first()
        if ward_uid
        else None
    )
    latest_res = (
        StudentSemesterResult.objects.filter(institution_id=inst_id, student_user_id=ward_uid)
        .order_by("-published_at")
        .first()
        if ward_uid
        else None
    )
    return {
        "page_title": "Parent Portal",
        "subtitle": f"Ward: {ward.full_name} ({ward.roll_number or ward.admission_number})"
        if ward
        else "No ward linked",
        "kpis": [
            {
                "label": "Attendance",
                "value": f"{(pres * 100 / tot):.1f}%" if tot else "N/A",
                "sub": f"{pres}/{tot} sessions",
            },
            {
                "label": "Latest CGPA",
                "value": str(latest_res.cgpa) if latest_res else "N/A",
                "sub": f"Sem {ward.current_semester}" if ward else "-",
            },
            {
                "label": "Fee Balance Due",
                "value": fmt_money(acct.balance_due) if acct else "₹0.00",
                "sub": "Student fee ledger",
            },
            {
                "label": "Open Enquiries",
                "value": str(
                    GrievanceTicket.objects.filter(
                        institution_id=inst_id, submitted_by_user_id=UUID(user_id)
                    )
                    .exclude(status="RESOLVED")
                    .count()
                ),
                "sub": "Parent helpdesk",
            },
        ],
        "sections": [
            table_spec(
                "Recent Attendance",
                ["Topic", "Date", "Status"],
                [
                    [
                        log.class_session.topic if log.class_session else "-",
                        fmt_date(log.class_session.session_date) if log.class_session else "-",
                        log.status,
                    ]
                    for log in att.select_related("class_session")[:6]
                ],
            ),
        ],
    }


def parent_action(
    inst_id: UUID, user_id: str, action: str, payload: dict[str, Any]
) -> ActionResult:
    if action == "par-enquiry":
        subj = str(payload.get("subject") or "").strip()
        desc = str(payload.get("description") or "").strip()
        if not subj or not desc:
            return ActionResult(False, "Subject and details are required.")
        cnt = GrievanceTicket.objects.filter(institution_id=inst_id).count() + 1
        obj = GrievanceTicket.objects.create(
            institution_id=inst_id,
            ticket_number=f"PAR-{cnt:04d}",
            submitted_by_user_id=UUID(user_id),
            category=str(payload.get("category") or "ACADEMIC"),
            subject=subj,
            description=desc,
            status="OPEN",
        )
        return ActionResult(True, f"Enquiry {obj.ticket_number} submitted.", str(obj.id))
    return ActionResult(False, f"Unsupported parent action: {action}")


# ============================================================================
# SUPER ADMIN PORTAL (8 modules)
# ============================================================================


def super_admin_section(inst_id: UUID, user_id: str, sec: str) -> dict[str, Any]:
    inst = Institution.objects.filter(id=inst_id).first()
    depts = list(
        Department.objects.select_related("head_user")
        .filter(institution_id=inst_id)
        .order_by("code")
    )
    roles = list(Role.objects.filter(institution_id=inst_id))
    names = user_name_map(inst_id)

    if sec == "institution":
        return {
            "page_title": "Institution Profile & Settings",
            "subtitle": "Read-only monitoring of tenant configuration, timezone, and DPDP status.",
            "sections": [
                table_spec(
                    "Tenant Profile",
                    [
                        "Code",
                        "Institution Name",
                        "Timezone",
                        "DPO Email",
                        "Retention (Days)",
                        "Status",
                    ],
                    [
                        [
                            inst.code,
                            inst.name,
                            inst.timezone,
                            inst.dpdp_dpo_email,
                            str(inst.data_retention_days),
                            inst.status,
                        ]
                    ]
                    if inst
                    else [],
                )
            ],
        }

    if sec == "departments":
        rows = [
            [
                d.code,
                d.name,
                d.department_type,
                d.head_user.full_name if d.head_user else "Unassigned",
                "Active" if d.is_active else "Inactive",
            ]
            for d in depts
        ]
        return {
            "page_title": "Departments Registry",
            "subtitle": "Read-only overview of academic and administrative departments.",
            "sections": [
                table_spec("Departments", ["Code", "Name", "Type", "Head", "Status"], rows)
            ],
        }

    if sec == "staff":
        emps = list(
            Employee.objects.select_related("department")
            .filter(institution_id=inst_id)
            .order_by("employee_code")[:60]
        )
        rows = [
            [
                e.employee_code,
                e.full_name,
                e.email,
                e.department.code if e.department else "-",
                e.designation,
                e.status,
            ]
            for e in emps
        ]
        return {
            "page_title": "Staff Directory & Accounts",
            "subtitle": "Read-only monitoring of faculty and staff accounts and departments.",
            "sections": [
                table_spec(
                    "Staff Accounts",
                    ["Emp Code", "Name", "Email", "Dept", "Designation", "Status"],
                    rows,
                )
            ],
        }

    if sec == "students":
        studs = list(
            StudentRecord.objects.filter(institution_id=inst_id).order_by("roll_number")[:60]
        )
        dmap = {str(d.id): d for d in depts}
        rows = [
            [
                s.roll_number or s.admission_number,
                s.full_name,
                s.email,
                dmap[str(s.department_id)].code
                if s.department_id and str(s.department_id) in dmap
                else "-",
                f"Sem {s.current_semester}",
                s.status,
            ]
            for s in studs
        ]
        return {
            "page_title": "Student Accounts",
            "subtitle": "Read-only monitoring of student portal accounts and roll numbers.",
            "sections": [
                table_spec(
                    "Student Accounts",
                    ["Roll #", "Full Name", "Email", "Department", "Semester", "Status"],
                    rows,
                )
            ],
        }

    if sec == "rbac":
        ras = list(
            UserRoleAssignment.objects.select_related("user", "role", "department").filter(
                institution_id=inst_id, is_active=True
            )[:60]
        )
        r_rows = [
            [
                r.code,
                r.name,
                "System" if r.is_system_role else "Custom",
                "Active" if r.is_active else "Inactive",
            ]
            for r in roles
        ]
        u_rows = [
            [
                ra.user.full_name or ra.user.email,
                ra.user.email,
                ra.role.code,
                ra.department.code if ra.department else "All",
            ]
            for ra in ras
        ]
        return {
            "page_title": "Roles & RBAC Permissions",
            "subtitle": "Institution role definitions and active user-role assignments.",
            "sections": [
                table_spec("Defined Roles", ["Code", "Name", "Type", "Status"], r_rows),
                table_spec(
                    "User Role Assignments", ["User", "Email", "Role", "Scope Dept"], u_rows
                ),
            ],
        }

    if sec == "workflows":
        wfs = list(ApprovalWorkflow.objects.filter(institution_id=inst_id))
        apvs = list(
            ApprovalRequest.objects.filter(institution_id=inst_id).order_by("-created_at")[:40]
        )
        return {
            "page_title": "Approval Workflows",
            "subtitle": "Configured multi-step institutional workflows and request queue.",
            "sections": [
                table_spec(
                    "Workflow Definitions",
                    ["Code", "Name", "Entity Type", "Active"],
                    [[w.code, w.name, w.entity_type, "Yes" if w.is_active else "No"] for w in wfs],
                ),
                table_spec(
                    "Recent Requests",
                    ["Ref", "Title", "Requested By", "Date", "Status"],
                    [
                        [
                            str(a.id)[:8],
                            a.title,
                            names.get(str(a.requested_by_id), "-"),
                            fmt_date(a.created_at),
                            a.status,
                        ]
                        for a in apvs
                    ],
                ),
            ],
        }

    if sec == "hr-ops":
        jobs = list(JobPosting.objects.select_related("department").filter(institution_id=inst_id))
        japps = list(
            JobApplication.objects.select_related("posting").filter(institution_id=inst_id)[:30]
        )
        satt = list(
            StaffAttendance.objects.select_related("employee")
            .filter(institution_id=inst_id)
            .order_by("-attendance_date")[:30]
        )
        revs = list(
            PerformanceReview.objects.select_related("employee")
            .filter(institution_id=inst_id)
            .order_by("-reviewed_at")[:25]
        )
        exits = list(
            ExitRequest.objects.select_related("employee")
            .filter(institution_id=inst_id)
            .order_by("-resignation_date")[:25]
        )
        return {
            "page_title": "HR Operations, Hiring & Exits",
            "subtitle": "Read-only monitoring of job postings, staff attendance, and exits.",
            "sections": [
                table_spec(
                    "Open Job Postings",
                    ["Code", "Title", "Department", "Type", "Vacancies", "Status"],
                    [
                        [
                            j.code,
                            j.title,
                            j.department.code if j.department else "-",
                            j.employment_type,
                            str(j.vacancies),
                            j.status,
                        ]
                        for j in jobs
                    ],
                ),
                table_spec(
                    "Candidate Applications",
                    ["Candidate", "Posting", "Email", "Status"],
                    [
                        [a.candidate_name, a.posting.title, a.candidate_email, a.status]
                        for a in japps
                    ],
                ),
                table_spec(
                    "Recent Staff Attendance",
                    ["Date", "Employee", "Status"],
                    [[fmt_date(s.attendance_date), s.employee.full_name, s.status] for s in satt],
                ),
                table_spec(
                    "Performance Reviews & Exit Clearance",
                    ["Employee", "Record Type", "Detail", "Status"],
                    [
                        *[
                            [r.employee.full_name, "Appraisal", r.review_period, str(r.rating)]
                            for r in revs
                        ],
                        *[
                            [
                                ex.employee.full_name,
                                "Exit",
                                fmt_date(ex.last_working_date),
                                ex.status,
                            ]
                            for ex in exits
                        ],
                    ],
                ),
            ],
        }

    if sec == "governance":
        backups = list(
            BackupJob.objects.filter(institution_id=inst_id).order_by("-created_at")[:30]
        )
        keys = list(ApiKey.objects.filter(institution_id=inst_id).order_by("-created_at")[:30])
        return {
            "page_title": "Backups & API Keys",
            "subtitle": "Read-only snapshot of tenant export jobs and active integration keys.",
            "sections": [
                table_spec(
                    "Backup & Export Jobs",
                    ["Type", "Status", "Started", "Completed", "Size (Bytes)"],
                    [
                        [
                            b.backup_type,
                            b.status,
                            fmt_date(b.started_at or b.created_at),
                            fmt_date(b.completed_at),
                            str(b.size_bytes or "-"),
                        ]
                        for b in backups
                    ],
                ),
                table_spec(
                    "API Keys",
                    ["Prefix", "Name", "Active", "Last Used", "Expires"],
                    [
                        [
                            k.prefix,
                            k.name,
                            "Active" if k.is_active else "Revoked",
                            fmt_date(k.last_used_at),
                            fmt_date(k.expires_at),
                        ]
                        for k in keys
                    ],
                ),
            ],
        }

    if sec == "privacy":
        consents = list(
            DpdpConsent.objects.filter(institution_id=inst_id).order_by("-granted_at")[:30]
        )
        reqs = list(
            DpdpDataRequest.objects.filter(institution_id=inst_id).order_by("-created_at")[:30]
        )
        return {
            "page_title": "DPDP Privacy Compliance",
            "subtitle": "Read-only audit of subject consent records and data privacy requests.",
            "sections": [
                table_spec(
                    "DPDP Data Requests",
                    ["Type", "Subject Email", "Status", "Requested", "Completed"],
                    [
                        [
                            r.request_type,
                            r.subject_email,
                            r.status,
                            fmt_date(r.created_at),
                            fmt_date(r.completed_at),
                        ]
                        for r in reqs
                    ],
                ),
                table_spec(
                    "Consent Ledger",
                    ["Subject Email", "Purpose", "Version", "Granted", "Granted On"],
                    [
                        [
                            c.subject_email,
                            c.purpose,
                            c.version,
                            "Yes" if c.granted else "Withdrawn",
                            fmt_date(c.granted_at),
                        ]
                        for c in consents
                    ],
                ),
            ],
        }

    if sec == "audit":
        logs = list(AuditLog.objects.filter(institution_id=inst_id).order_by("-created_at")[:60])
        rows = [
            [
                fmt_date(log.created_at),
                log.actor_email or "-",
                log.action,
                log.resource_type,
                log.resource_id or "-",
                log.ip_address or "-",
            ]
            for log in logs
        ]
        return {
            "page_title": "Audit Logs",
            "subtitle": "Immutable compliance and security audit trail.",
            "sections": [
                table_spec(
                    "Security & Data Audit Logs",
                    ["Date", "Actor", "Action", "Resource", "Target ID", "IP"],
                    rows,
                )
            ],
        }

    # overview
    return {
        "page_title": "Super Admin Dashboard",
        "subtitle": f"Institution: {inst.name if inst else 'Default Tenant'}",
        "kpis": [
            {"label": "Departments", "value": str(len(depts)), "sub": "Academic & ops"},
            {
                "label": "Active Users",
                "value": str(User.objects.filter(institution_id=inst_id, is_active=True).count()),
                "sub": f"{len(roles)} RBAC roles",
            },
            {
                "label": "Students",
                "value": str(StudentRecord.objects.filter(institution_id=inst_id).count()),
                "sub": "Active records",
            },
            {
                "label": "Audit Events",
                "value": str(AuditLog.objects.filter(institution_id=inst_id).count()),
                "sub": "Recorded logs",
            },
        ],
        "sections": [
            table_spec(
                "Recent Audit Events",
                ["Date", "Actor", "Action", "Resource"],
                [
                    [
                        fmt_date(log.created_at),
                        log.actor_email or "-",
                        log.action,
                        log.resource_type,
                    ]
                    for log in AuditLog.objects.filter(institution_id=inst_id).order_by(
                        "-created_at"
                    )[:8]
                ],
            ),
        ],
    }


def super_admin_action(
    inst_id: UUID, user_id: str, action: str, payload: dict[str, Any]
) -> ActionResult:
    """Super Admin is strictly read-only monitoring (no operational write authority)."""
    _ = inst_id, user_id, action, payload
    return ActionResult(
        False,
        "Super Admin has read-only monitoring access and cannot modify records.",
    )
