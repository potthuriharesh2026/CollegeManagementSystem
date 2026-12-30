"""Fixture data and validated actions for remaining 9 roles, workflows, and v1 modules."""

from __future__ import annotations

from datetime import date
from typing import Any

from apps.web.nav import V1_MODULES_BY_SLUG, role_label
from apps.web.providers.base import ActionResult
from apps.web.providers.fixtures.store import (
    append_tenant_item,
    get_tenant_bucket,
    update_tenant_item,
)

DEFAULT_WORKFLOWS = [
    {
        "id": "WFL-01",
        "type": "Leave Approval",
        "initiator": "USR-STU-1",
        "stage": "HOD Review",
        "status": "Pending",
    },
    {
        "id": "WFL-02",
        "type": "NAAC Evidence Sign-off",
        "initiator": "USR-FAC-1",
        "stage": "NAAC Cell",
        "status": "In Review",
    },
    {
        "id": "WFL-03",
        "type": "Result Publication",
        "initiator": "USR-EXM-1",
        "stage": "Principal Approval",
        "status": "Pending",
    },
]

ROLE_OVERVIEW_FIXTURES: dict[str, dict[str, Any]] = {
    "academic_admin": {
        "page_title": "Academic Admin Dashboard",
        "subtitle": "Courses, subjects, batches, faculty allocations, and master timetable.",
        "kpis": [
            {"label": "Programmes", "value": "8", "sub": "UG & PG active"},
            {"label": "Subjects", "value": "142", "sub": "Across 6 departments"},
            {"label": "Active Batches", "value": "32", "sub": "2026-2027"},
        ],
        "sections": [
            {
                "title": "Recent Curriculum Updates",
                "columns": ["Code", "Course", "Credits", "Regulation", "Status"],
                "rows": [
                    ["CS301", "Database Management Systems", "4", "R24", "Active"],
                    ["CS302", "Operating Systems", "4", "R24", "Active"],
                    ["EC304", "Embedded Systems", "3", "R24", "Active"],
                ],
            }
        ],
    },
    "accountant": {
        "page_title": "Accountant Dashboard",
        "subtitle": "Fee collection, payment verification, reversals, expenses, and payroll.",
        "kpis": [
            {"label": "Collected (Term)", "value": "₹2.48 Cr", "sub": "94.2% of billed"},
            {"label": "Pending Verification", "value": "12", "sub": "Bank transfer receipts"},
            {"label": "Payroll Status", "value": "Ready", "sub": "December 2026 run"},
        ],
        "sections": [
            {
                "title": "Recent Transactions",
                "columns": ["Ref", "Account", "Amount", "Method", "Status"],
                "rows": [
                    ["PAY-9012", "24CSE042 Aarav Sharma", "₹60,000", "UPI", "Verified"],
                    ["PAY-9013", "24ECE019 Diya Patel", "₹60,000", "NEFT", "Pending"],
                ],
            }
        ],
    },
    "exam_controller": {
        "page_title": "Examination Controller Dashboard",
        "subtitle": "Exam sessions, registration windows, hall tickets, seating, and results.",
        "kpis": [
            {"label": "Active Session", "value": "Dec 2026", "sub": "Regular Semester V"},
            {"label": "Hall Tickets", "value": "1,420", "sub": "Released"},
            {"label": "Incidents", "value": "0", "sub": "Open malpractice cases"},
        ],
        "sections": [
            {
                "title": "Upcoming Examinations",
                "columns": ["Code", "Subject", "Date", "Rooms", "Status"],
                "rows": [
                    ["CS301", "Database Systems", "2027-01-05", "6 Halls", "Scheduled"],
                    ["CS302", "Operating Systems", "2027-01-08", "6 Halls", "Scheduled"],
                ],
            }
        ],
    },
    "library": {
        "page_title": "Library Dashboard",
        "subtitle": "Book catalogue, circulation, fines, and no-dues clearance.",
        "kpis": [
            {"label": "Total Titles", "value": "18,450", "sub": "Print + digital"},
            {"label": "Issued Today", "value": "34", "sub": "12 returned"},
            {"label": "Pending Fines", "value": "₹4,250", "sub": "Across 19 accounts"},
        ],
        "sections": [
            {
                "title": "Recent Circulation",
                "columns": ["Loan ID", "Student", "Book", "Due Date", "Status"],
                "rows": [
                    ["LN-8801", "24CSE042", "Operating System Concepts", "2026-12-31", "Issued"],
                    ["LN-8802", "24CSE011", "Database System Concepts", "2026-12-20", "Returned"],
                ],
            }
        ],
    },
    "naac": {
        "page_title": "NAAC / IQAC Dashboard",
        "subtitle": "Accreditation cycles, criterion evidence vault, and audit reports.",
        "kpis": [
            {"label": "Active Cycle", "value": "NAAC-C3", "sub": "Criterion I-VII"},
            {"label": "Evidence Submitted", "value": "184", "sub": "142 verified"},
            {"label": "Readiness Score", "value": "82%", "sub": "Self-assessment"},
        ],
        "sections": [
            {
                "title": "Evidence Verification Queue",
                "columns": ["Ref", "Criterion", "Title", "Department", "Status"],
                "rows": [
                    ["NEV-401", "Criterion II", "Outcome Attainment Sheet CS301", "CSE", "Pending"],
                    ["NEV-398", "Criterion III", "Patent Filing Summary 2026", "ECE", "Verified"],
                ],
            }
        ],
    },
    "non_teaching_staff": {
        "page_title": "Non-Teaching Staff Dashboard",
        "subtitle": "Transport operations, hostel operations, maintenance, and work reports.",
        "kpis": [
            {"label": "Active Buses", "value": "16", "sub": "All routes operational"},
            {"label": "Open Tickets", "value": "7", "sub": "Maintenance & IT"},
        ],
        "sections": [
            {
                "title": "Assigned Operational Tasks",
                "columns": ["Ref", "Unit", "Task", "Priority", "Status"],
                "rows": [
                    [
                        "MNT-302",
                        "Block B",
                        "Water cooler filter replacement",
                        "High",
                        "In Progress",
                    ],
                    ["TRN-114", "Route R-04", "Routine brake inspection", "Medium", "Scheduled"],
                ],
            }
        ],
    },
    "parent": {
        "page_title": "Parent Dashboard",
        "subtitle": "Linked ward: Aarav Sharma (24CSE042 · B.Tech CSE Sem V).",
        "kpis": [
            {"label": "Ward Attendance", "value": "88.4%", "sub": "Eligible for exams"},
            {"label": "Latest SGPA", "value": "8.75", "sub": "Semester IV"},
            {"label": "Pending Fees", "value": "₹0", "sub": "Paid in full"},
        ],
        "sections": [
            {
                "title": "Academic Snapshot",
                "columns": ["Course", "Attendance", "Internal Marks", "Status"],
                "rows": [
                    ["CS301 Database Systems", "89.5%", "26 / 30", "Good"],
                    ["CS302 Operating Systems", "88.9%", "24 / 30", "Good"],
                    ["CS303 Computer Networks", "82.4%", "23 / 30", "On Track"],
                ],
            }
        ],
    },
    "principal": {
        "page_title": "Principal Dashboard",
        "subtitle": "Executive oversight, approvals, result publication, and circulars.",
        "kpis": [
            {"label": "Total Students", "value": "2,840", "sub": "All programmes"},
            {"label": "Total Staff", "value": "196", "sub": "Teaching & non-teaching"},
            {"label": "Pending Approvals", "value": "4", "sub": "Requires signature"},
            {"label": "Fee Realization", "value": "94.2%", "sub": "Academic Year 2026-27"},
        ],
        "sections": [
            {
                "title": "Executive Approval Queue",
                "columns": ["Ref", "Category", "Requested By", "Date", "Status"],
                "rows": [
                    ["EXA-204", "Result Publication", "Exam Controller", "2026-12-28", "Pending"],
                    ["BUD-118", "Lab Equipment CapEx", "HOD CSE", "2026-12-26", "Pending"],
                ],
            }
        ],
    },
    "super_admin": {
        "page_title": "Super Admin Dashboard",
        "subtitle": "Institution configuration, departments, user accounts, RBAC, and audit logs.",
        "kpis": [
            {"label": "Departments", "value": "6", "sub": "Academic & administrative"},
            {"label": "Active Users", "value": "3,036", "sub": "Students + staff"},
            {"label": "Role Definitions", "value": "12", "sub": "RBAC enforced"},
        ],
        "sections": [
            {
                "title": "Institution Departments",
                "columns": ["Code", "Name", "Category", "Head", "Status"],
                "rows": [
                    [
                        "DEPT-CSE",
                        "Computer Science & Engineering",
                        "Academic",
                        "Dr. Rajesh Verma",
                        "Active",
                    ],
                    [
                        "DEPT-ECE",
                        "Electronics & Communication",
                        "Academic",
                        "Dr. Mohan Das",
                        "Active",
                    ],
                    [
                        "DEPT-ADM",
                        "Central Administration",
                        "Administrative",
                        "Meera Krishnan",
                        "Active",
                    ],
                    ["DEPT-LIB", "Central Library", "Non-Administrative", "Anil Kumar", "Active"],
                ],
            }
        ],
    },
}


def _generic_record_form(
    title: str,
    action: str,
    action_url: str,
    fields: list[dict[str, Any]],
    submit_label: str = "Save",
) -> dict[str, Any]:
    return {
        "title": title,
        "action": action,
        "action_url": action_url,
        "submit_label": submit_label,
        "fields": fields,
    }


def _bucket_section(
    tenant_id: str,
    bucket: str,
    title: str,
    columns: list[str],
    keys: list[str],
    defaults: list[dict[str, Any]],
) -> dict[str, Any]:
    items = get_tenant_bucket(tenant_id, bucket, defaults)
    return {
        "title": title,
        "columns": columns,
        "rows": [[str(row.get(k, "-")) for k in keys] for row in items],
    }


# Declarative per-role secondary tab definitions (table + validated form).
_TAB_SPECS: dict[tuple[str, str], dict[str, Any]] = {
    ("academic_admin", "courses"): {
        "title": "Courses & Branches",
        "subtitle": "Configure degree programmes, branches, and regulations.",
        "bucket": "aa_courses",
        "columns": ["Ref", "Course", "Branch", "Regulation", "Duration"],
        "keys": ["id", "course", "branch", "regulation", "duration_years"],
        "defaults": [
            {
                "id": "CRS-01",
                "course": "B.Tech",
                "branch": "CSE",
                "regulation": "R24",
                "duration_years": "4",
            }
        ],
        "form_title": "Add Course / Branch",
        "action": "aa-course",
        "fields": [
            {"name": "course", "label": "Course", "type": "text", "required": True},
            {"name": "branch", "label": "Branch", "type": "text", "required": True},
            {
                "name": "regulation",
                "label": "Regulation",
                "type": "text",
                "required": True,
                "default": "R24",
            },
            {
                "name": "duration_years",
                "label": "Duration (years)",
                "type": "number",
                "required": True,
                "default": "4",
            },
        ],
    },
    ("academic_admin", "subjects"): {
        "title": "Subjects",
        "subtitle": "Manage curriculum subjects and credits.",
        "bucket": "aa_subjects",
        "columns": ["Code", "Subject Name", "Credits", "Type", "Semester"],
        "keys": ["code", "name", "credits", "kind", "semester"],
        "defaults": [
            {
                "id": "SUB-01",
                "code": "CS301",
                "name": "Database Management Systems",
                "credits": "4",
                "kind": "Theory",
                "semester": "5",
            }
        ],
        "form_title": "Add Subject",
        "action": "aa-subject",
        "fields": [
            {"name": "code", "label": "Subject Code", "type": "text", "required": True},
            {"name": "name", "label": "Subject Name", "type": "text", "required": True},
            {
                "name": "credits",
                "label": "Credits",
                "type": "number",
                "required": True,
                "default": "3",
            },
            {
                "name": "kind",
                "label": "Type",
                "type": "select",
                "required": True,
                "options": ["Theory", "Laboratory", "Elective", "Project"],
            },
            {
                "name": "semester",
                "label": "Semester",
                "type": "number",
                "required": True,
                "default": "5",
            },
        ],
    },
    ("academic_admin", "batches"): {
        "title": "Batch Management",
        "subtitle": "Create and monitor academic batches and sections.",
        "bucket": "aa_batches",
        "columns": ["Ref", "Batch", "Branch", "Semester", "Section", "Strength"],
        "keys": ["id", "name", "branch", "semester", "section", "strength"],
        "defaults": [
            {
                "id": "BAT-01",
                "name": "2024-28 CSE-A",
                "branch": "CSE",
                "semester": "5",
                "section": "A",
                "strength": "60",
            }
        ],
        "form_title": "Create Batch",
        "action": "aa-batch",
        "fields": [
            {"name": "name", "label": "Batch Name", "type": "text", "required": True},
            {
                "name": "branch",
                "label": "Branch",
                "type": "text",
                "required": True,
                "default": "CSE",
            },
            {
                "name": "semester",
                "label": "Semester",
                "type": "number",
                "required": True,
                "default": "5",
            },
            {
                "name": "section",
                "label": "Section",
                "type": "text",
                "required": True,
                "default": "A",
            },
            {
                "name": "strength",
                "label": "Strength",
                "type": "number",
                "required": True,
                "default": "60",
            },
        ],
    },
    ("academic_admin", "allocations"): {
        "title": "Faculty Allocations",
        "subtitle": "Assign faculty members to subjects and sections.",
        "bucket": "aa_allocations",
        "columns": ["Ref", "Subject Code", "Faculty", "Section", "Semester"],
        "keys": ["id", "subject_code", "faculty_id", "section", "semester"],
        "defaults": [
            {
                "id": "ALC-01",
                "subject_code": "CS301",
                "faculty_id": "USR-FAC-1",
                "section": "A",
                "semester": "5",
            }
        ],
        "form_title": "Assign Faculty",
        "action": "aa-alloc",
        "fields": [
            {"name": "subject_code", "label": "Subject Code", "type": "text", "required": True},
            {
                "name": "faculty_id",
                "label": "Faculty ID",
                "type": "text",
                "required": True,
                "default": "USR-FAC-1",
            },
            {
                "name": "section",
                "label": "Section",
                "type": "text",
                "required": True,
                "default": "A",
            },
            {
                "name": "semester",
                "label": "Semester",
                "type": "number",
                "required": True,
                "default": "5",
            },
        ],
    },
    ("academic_admin", "timetable"): {
        "title": "Master Timetable",
        "subtitle": "Institution-wide room and period scheduling.",
        "bucket": "aa_timetable",
        "columns": ["Day", "Slot", "Course", "Room", "Faculty"],
        "keys": ["day", "slot", "course", "room", "faculty"],
        "defaults": [
            {
                "id": "TT-01",
                "day": "Monday",
                "slot": "09:00-10:00",
                "course": "CS301",
                "room": "CS-201",
                "faculty": "Dr. Priya Nair",
            }
        ],
        "form_title": "Add Timetable Slot",
        "action": "aa-slot",
        "fields": [
            {
                "name": "day",
                "label": "Day",
                "type": "select",
                "required": True,
                "options": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
            },
            {
                "name": "slot",
                "label": "Time Slot",
                "type": "text",
                "required": True,
                "default": "10:15-11:15",
            },
            {"name": "course", "label": "Course", "type": "text", "required": True},
            {"name": "room", "label": "Room", "type": "text", "required": True},
            {"name": "faculty", "label": "Faculty", "type": "text", "required": True},
        ],
    },
    ("academic_admin", "notices"): {
        "title": "Academic Notices",
        "subtitle": "Publish academic calendar and examination notices.",
        "bucket": "aa_notices",
        "columns": ["Ref", "Title", "Audience", "Date"],
        "keys": ["id", "title", "audience", "date"],
        "defaults": [
            {
                "id": "AN-01",
                "title": "Semester V Academic Calendar Published",
                "audience": "All",
                "date": "2026-12-20",
            }
        ],
        "form_title": "Publish Notice",
        "action": "aa-notice",
        "fields": [
            {"name": "title", "label": "Title", "type": "text", "required": True},
            {
                "name": "audience",
                "label": "Audience",
                "type": "select",
                "required": True,
                "options": ["All", "Faculty", "Students"],
            },
        ],
    },
    ("accountant", "fee-structure"): {
        "title": "Fee Structure",
        "subtitle": "Configure tuition, exam, transport, hostel, and late fees.",
        "bucket": "acc_feestruct",
        "columns": ["Ref", "Head", "Amount (₹)", "Cycle"],
        "keys": ["id", "head", "amount", "cycle"],
        "defaults": [
            {"id": "FS-01", "head": "Tuition Fee", "amount": "60000", "cycle": "Semester"},
            {"id": "FS-02", "head": "Examination Fee", "amount": "5000", "cycle": "Semester"},
        ],
        "form_title": "Update Fee Head",
        "action": "acc-feestruct",
        "fields": [
            {"name": "head", "label": "Fee Head", "type": "text", "required": True},
            {"name": "amount", "label": "Amount (₹)", "type": "number", "required": True},
            {
                "name": "cycle",
                "label": "Cycle",
                "type": "select",
                "required": True,
                "options": ["Semester", "Annual", "One-Time"],
            },
        ],
    },
    ("accountant", "payments"): {
        "title": "Payment Verification",
        "subtitle": "Verify incoming student fee receipts.",
        "bucket": "acc_payments",
        "columns": ["Ref", "Student", "Amount (₹)", "Status"],
        "keys": ["id", "student", "amount", "status"],
        "defaults": [
            {
                "id": "PAY-9013",
                "student": "24ECE019 Diya Patel",
                "amount": "60000",
                "status": "Pending",
            }
        ],
        "form_title": "Verify Payment",
        "action": "acc-verify",
        "fields": [
            {
                "name": "fee_id",
                "label": "Payment / Fee ID",
                "type": "text",
                "required": True,
                "default": "PAY-9013",
            }
        ],
    },
    ("accountant", "reversals"): {
        "title": "Payment Reversals",
        "subtitle": "Record audited refund or reversal entries.",
        "bucket": "acc_reversals",
        "columns": ["Ref", "Fee ID", "Amount (₹)", "Reason"],
        "keys": ["id", "fee_id", "amount", "reason"],
        "defaults": [],
        "form_title": "Record Reversal",
        "action": "acc-reverse",
        "fields": [
            {"name": "fee_id", "label": "Fee Account ID", "type": "text", "required": True},
            {"name": "amount", "label": "Amount (₹)", "type": "number", "required": True},
            {"name": "reason", "label": "Reversal Reason", "type": "text", "required": True},
        ],
    },
    ("accountant", "expenses"): {
        "title": "Institutional Expenses",
        "subtitle": "Log approved departmental and operational expenses.",
        "bucket": "acc_expenses",
        "columns": ["Ref", "Category", "Title", "Amount (₹)"],
        "keys": ["id", "category", "title", "amount"],
        "defaults": [
            {
                "id": "EXP-01",
                "category": "Laboratory",
                "title": "Server UPS Battery",
                "amount": "24000",
            }
        ],
        "form_title": "Record Expense",
        "action": "acc-expense",
        "fields": [
            {
                "name": "category",
                "label": "Category",
                "type": "select",
                "required": True,
                "options": [
                    "Laboratory",
                    "Maintenance",
                    "Administration",
                    "Transport",
                    "Hostel",
                    "Library",
                ],
            },
            {"name": "title", "label": "Expense Title", "type": "text", "required": True},
            {"name": "amount", "label": "Amount (₹)", "type": "number", "required": True},
        ],
    },
    ("accountant", "payroll"): {
        "title": "Staff Payroll",
        "subtitle": "Review and disburse monthly payroll runs.",
        "bucket": "acc_payroll",
        "columns": ["Run ID", "Month", "Employees", "Status"],
        "keys": ["id", "month", "employees", "status"],
        "defaults": [
            {"id": "PRL-2026-12", "month": "December 2026", "employees": "196", "status": "Ready"}
        ],
        "form_title": "Disburse Payroll Run",
        "action": "acc-payroll",
        "fields": [
            {
                "name": "run_id",
                "label": "Payroll Run ID",
                "type": "text",
                "required": True,
                "default": "PRL-2026-12",
            }
        ],
    },
    ("exam_controller", "registration"): {
        "title": "Registration Window",
        "subtitle": "Open or close exam registration windows per cycle.",
        "bucket": "exm_windows",
        "columns": ["Cycle", "Status", "Opens", "Closes"],
        "keys": ["cycle_id", "status", "reg_open", "reg_close"],
        "defaults": [
            {
                "id": "CYC-2026-R",
                "cycle_id": "CYC-2026-R",
                "status": "Open",
                "reg_open": "2026-12-01",
                "reg_close": "2026-12-30",
            }
        ],
        "form_title": "Update Window",
        "action": "exm-window",
        "fields": [
            {
                "name": "cycle_id",
                "label": "Cycle",
                "type": "select",
                "required": True,
                "options": ["CYC-2026-R", "CYC-2026-P", "CYC-2026-S"],
            },
            {
                "name": "status",
                "label": "Status",
                "type": "select",
                "required": True,
                "options": ["Open", "Closed"],
            },
            {"name": "reg_open", "label": "Opens", "type": "date", "required": True},
            {"name": "reg_close", "label": "Closes", "type": "date", "required": True},
        ],
    },
    ("exam_controller", "exams"): {
        "title": "Exam Sessions",
        "subtitle": "Schedule theory and practical examinations.",
        "bucket": "exm_sessions",
        "columns": ["Ref", "Name", "Subject", "Date"],
        "keys": ["id", "name", "subject_code", "date"],
        "defaults": [
            {
                "id": "EX-01",
                "name": "Dec 2026 Regular",
                "subject_code": "CS301",
                "date": "2027-01-05",
            }
        ],
        "form_title": "Schedule Examination",
        "action": "exm-create",
        "fields": [
            {"name": "name", "label": "Examination Name", "type": "text", "required": True},
            {"name": "subject_code", "label": "Subject Code", "type": "text", "required": True},
            {"name": "date", "label": "Exam Date", "type": "date", "required": True},
        ],
    },
    ("exam_controller", "hall-tickets"): {
        "title": "Hall Tickets",
        "subtitle": "Release verified hall tickets to eligible candidates.",
        "bucket": "exm_tickets",
        "columns": ["Ref", "Session", "Released Count", "Status"],
        "keys": ["id", "session", "count", "status"],
        "defaults": [
            {"id": "HT-01", "session": "Dec 2026 Regular", "count": "1420", "status": "Released"}
        ],
        "form_title": "Release Hall Tickets",
        "action": "exm-release",
        "fields": [
            {
                "name": "session",
                "label": "Session Name",
                "type": "text",
                "required": True,
                "default": "Dec 2026 Regular",
            }
        ],
    },
    ("exam_controller", "seating"): {
        "title": "Seating Arrangement",
        "subtitle": "Allocate rooms and seat numbers for examinations.",
        "bucket": "exm_seating",
        "columns": ["Ref", "Student", "Room", "Seat", "Subject"],
        "keys": ["id", "student_id", "room_no", "seat_no", "subject_code"],
        "defaults": [
            {
                "id": "ST-01",
                "student_id": "24CSE042",
                "room_no": "Hall-B2",
                "seat_no": "A-14",
                "subject_code": "CS301",
            }
        ],
        "form_title": "Allocate Seat",
        "action": "exm-seat",
        "fields": [
            {"name": "student_id", "label": "Student ID", "type": "text", "required": True},
            {"name": "room_no", "label": "Room", "type": "text", "required": True},
            {"name": "seat_no", "label": "Seat Number", "type": "text", "required": True},
            {"name": "subject_code", "label": "Subject Code", "type": "text", "required": True},
        ],
    },
    ("exam_controller", "duties"): {
        "title": "Invigilation Duties",
        "subtitle": "Assign faculty invigilators to examination rooms.",
        "bucket": "exm_duties",
        "columns": ["Ref", "Faculty", "Room", "Date"],
        "keys": ["id", "faculty", "room", "date"],
        "defaults": [
            {"id": "DT-01", "faculty": "Dr. Priya Nair", "room": "Hall-B2", "date": "2027-01-05"}
        ],
        "form_title": "Assign Duty",
        "action": "exm-duty",
        "fields": [
            {"name": "faculty", "label": "Faculty", "type": "text", "required": True},
            {"name": "room", "label": "Room", "type": "text", "required": True},
            {"name": "date", "label": "Date", "type": "date", "required": True},
        ],
    },
    ("exam_controller", "incidents"): {
        "title": "Incidents & Malpractice",
        "subtitle": "Log and track examination malpractice or incident records.",
        "bucket": "exm_incidents",
        "columns": ["Ref", "Student", "Room", "Summary", "Status"],
        "keys": ["id", "student", "room", "summary", "status"],
        "defaults": [],
        "form_title": "Record Incident",
        "action": "exm-incident",
        "fields": [
            {"name": "student", "label": "Student ID", "type": "text", "required": True},
            {"name": "room", "label": "Room", "type": "text", "required": True},
            {"name": "summary", "label": "Incident Summary", "type": "textarea", "required": True},
        ],
    },
    ("exam_controller", "results"): {
        "title": "Results Processing",
        "subtitle": "Prepare SGPA/CGPA results for Principal approval.",
        "bucket": "exm_results",
        "columns": ["Ref", "Session", "Status"],
        "keys": ["id", "session", "status"],
        "defaults": [{"id": "RES-2026-S5", "session": "Semester V Regular", "status": "In Review"}],
        "form_title": "Submit Results for Publication",
        "action": "exm-results",
        "fields": [{"name": "session", "label": "Session", "type": "text", "required": True}],
    },
    ("library", "catalogue"): {
        "title": "Book Catalogue",
        "subtitle": "Manage print and digital library titles.",
        "bucket": "lib_books",
        "columns": ["Ref", "Title", "Author", "Copies"],
        "keys": ["id", "title", "author", "copies"],
        "defaults": [
            {
                "id": "BK-2041",
                "title": "Operating System Concepts",
                "author": "Silberschatz",
                "copies": "4",
            }
        ],
        "form_title": "Add Book Title",
        "action": "lib-book",
        "fields": [
            {"name": "title", "label": "Title", "type": "text", "required": True},
            {"name": "author", "label": "Author", "type": "text", "required": True},
            {
                "name": "copies",
                "label": "Copies",
                "type": "number",
                "required": True,
                "default": "2",
            },
        ],
    },
    ("library", "circulation"): {
        "title": "Issue / Return",
        "subtitle": "Record book loans and returns.",
        "bucket": "lib_loans",
        "columns": ["Ref", "Student", "Book", "Status"],
        "keys": ["id", "student_id", "book_title", "status"],
        "defaults": [
            {
                "id": "LN-8801",
                "student_id": "24CSE042",
                "book_title": "Operating System Concepts",
                "status": "Issued",
            }
        ],
        "form_title": "Issue Book",
        "action": "lib-issue",
        "fields": [
            {"name": "student_id", "label": "Student ID", "type": "text", "required": True},
            {"name": "book_title", "label": "Book Title", "type": "text", "required": True},
        ],
    },
    ("library", "fines"): {
        "title": "Library Fines",
        "subtitle": "Assess late return, damaged, or lost book fines.",
        "bucket": "lib_fines",
        "columns": ["Ref", "Student", "Book", "Type", "Amount (₹)"],
        "keys": ["id", "student_id", "book_title", "fine_type", "amount"],
        "defaults": [],
        "form_title": "Assess Fine",
        "action": "lib-fine",
        "fields": [
            {"name": "student_id", "label": "Student ID", "type": "text", "required": True},
            {"name": "book_title", "label": "Book Title", "type": "text", "required": True},
            {"name": "amount", "label": "Amount (₹)", "type": "number", "required": True},
            {
                "name": "fine_type",
                "label": "Fine Type",
                "type": "select",
                "required": True,
                "options": ["Late Return", "Lost Book", "Damaged Book"],
            },
        ],
    },
    ("library", "no-dues"): {
        "title": "No-Dues Clearance",
        "subtitle": "Approve student library clearance certificates.",
        "bucket": "lib_nodues",
        "columns": ["Ref", "Student", "Status"],
        "keys": ["id", "student_id", "status"],
        "defaults": [{"id": "ND-01", "student_id": "24CSE042", "status": "Pending Book Return"}],
        "form_title": "Clear Student No-Dues",
        "action": "lib-clear",
        "fields": [{"name": "student_id", "label": "Student ID", "type": "text", "required": True}],
    },
    ("naac", "cycles"): {
        "title": "Accreditation Cycles",
        "subtitle": "Configure NAAC, NBA, IQAC, and AISHE cycles.",
        "bucket": "naac_cycles",
        "columns": ["Ref", "Name", "Framework", "Status"],
        "keys": ["id", "name", "framework", "status"],
        "defaults": [
            {
                "id": "NAAC-C3",
                "name": "Cycle III (2026-27)",
                "framework": "NAAC RAF",
                "status": "Active",
            }
        ],
        "form_title": "Create Cycle",
        "action": "naac-cycle",
        "fields": [
            {"name": "name", "label": "Cycle Name", "type": "text", "required": True},
            {
                "name": "framework",
                "label": "Framework",
                "type": "text",
                "required": True,
                "default": "NAAC RAF",
            },
        ],
    },
    ("naac", "evidence"): {
        "title": "Evidence Vault",
        "subtitle": "Review and add accreditation evidence records.",
        "bucket": "naac_evidence",
        "columns": ["Ref", "Cycle", "Criterion", "Title", "Status"],
        "keys": ["id", "cycle_id", "criterion", "title", "status"],
        "defaults": [
            {
                "id": "NEV-401",
                "cycle_id": "NAAC-C3",
                "criterion": "Criterion II",
                "title": "Outcome Attainment CS301",
                "status": "Pending",
            }
        ],
        "form_title": "Add Evidence Record",
        "action": "naac-ev",
        "fields": [
            {
                "name": "cycle_id",
                "label": "Cycle ID",
                "type": "text",
                "required": True,
                "default": "NAAC-C3",
            },
            {
                "name": "criterion",
                "label": "Criterion",
                "type": "select",
                "required": True,
                "options": [
                    "Criterion I",
                    "Criterion II",
                    "Criterion III",
                    "Criterion IV",
                    "Criterion V",
                    "Criterion VI",
                    "Criterion VII",
                ],
            },
            {"name": "title", "label": "Evidence Title", "type": "text", "required": True},
        ],
    },
    ("naac", "reports"): {
        "title": "IQAC Audit Reports",
        "subtitle": "Summary readiness across all seven criteria.",
        "bucket": "naac_reports",
        "columns": ["Criterion", "Evidence Count", "Verified", "Readiness"],
        "keys": ["criterion", "count", "verified", "readiness"],
        "defaults": [
            {
                "id": "C1",
                "criterion": "Criterion I - Curricular Aspects",
                "count": "28",
                "verified": "24",
                "readiness": "86%",
            },
            {
                "id": "C2",
                "criterion": "Criterion II - Teaching-Learning",
                "count": "42",
                "verified": "35",
                "readiness": "83%",
            },
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("non_teaching_staff", "transport"): {
        "title": "Transport Operations",
        "subtitle": "Active routes, bus fleet status, and driver logs.",
        "bucket": "nt_transport",
        "columns": ["Route", "Bus No.", "Driver", "Status"],
        "keys": ["id", "bus", "driver", "status"],
        "defaults": [
            {"id": "R-04", "bus": "KA-01-F-4021", "driver": "Mahesh K.", "status": "On Route"}
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("non_teaching_staff", "hostel"): {
        "title": "Hostel Operations",
        "subtitle": "Occupancy, maintenance status, and gate log overview.",
        "bucket": "nt_hostel",
        "columns": ["Block", "Warden", "Occupancy", "Status"],
        "keys": ["id", "warden", "occupancy", "status"],
        "defaults": [
            {
                "id": "Block-B",
                "warden": "Mr. Rajesh Kulkarni",
                "occupancy": "96%",
                "status": "Operational",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("non_teaching_staff", "maintenance"): {
        "title": "Maintenance Tickets",
        "subtitle": "Track and log campus facility maintenance tickets.",
        "bucket": "nt_maint",
        "columns": ["Ref", "Unit", "Issue", "Priority", "Status"],
        "keys": ["id", "unit", "issue", "priority", "status"],
        "defaults": [
            {
                "id": "MNT-302",
                "unit": "Block B",
                "issue": "Water cooler filter",
                "priority": "High",
                "status": "In Progress",
            }
        ],
        "form_title": "Log Maintenance Ticket",
        "action": "nt-ticket",
        "fields": [
            {"name": "unit", "label": "Unit / Block", "type": "text", "required": True},
            {"name": "issue", "label": "Issue", "type": "text", "required": True},
            {
                "name": "priority",
                "label": "Priority",
                "type": "select",
                "required": True,
                "options": ["Low", "Medium", "High"],
            },
        ],
    },
    ("non_teaching_staff", "reports"): {
        "title": "Work Reports",
        "subtitle": "Submit daily, weekly, or monthly operational summaries.",
        "bucket": "nt_reports",
        "columns": ["Ref", "Period", "Summary", "Date"],
        "keys": ["id", "period", "summary", "date"],
        "defaults": [],
        "form_title": "Submit Work Report",
        "action": "nt-report",
        "fields": [
            {
                "name": "period",
                "label": "Report Period",
                "type": "select",
                "required": True,
                "options": ["Daily", "Weekly", "Monthly"],
            },
            {"name": "summary", "label": "Work Summary", "type": "textarea", "required": True},
        ],
    },
    ("parent", "attendance"): {
        "title": "Child Attendance",
        "subtitle": "Subject-wise attendance for Aarav Sharma (24CSE042).",
        "bucket": "par_att",
        "columns": ["Course", "Attended", "Total", "Percent"],
        "keys": ["course", "attended", "total", "pct"],
        "defaults": [
            {
                "id": "CS301",
                "course": "Database Systems",
                "attended": "34",
                "total": "38",
                "pct": "89.5%",
            },
            {
                "id": "CS302",
                "course": "Operating Systems",
                "attended": "32",
                "total": "36",
                "pct": "88.9%",
            },
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("parent", "results"): {
        "title": "Results & Progress",
        "subtitle": "Published semester grades for linked ward.",
        "bucket": "par_res",
        "columns": ["Semester", "SGPA", "Credits", "Status"],
        "keys": ["sem", "sgpa", "credits", "status"],
        "defaults": [
            {"id": "S4", "sem": "Semester IV", "sgpa": "8.75", "credits": "24", "status": "PASS"}
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("parent", "fees"): {
        "title": "Fee Status",
        "subtitle": "Tuition and exam fee receipts for linked ward.",
        "bucket": "par_fees",
        "columns": ["Receipt", "Term", "Amount", "Status"],
        "keys": ["id", "term", "amount", "status"],
        "defaults": [
            {
                "id": "RCP-2026-441",
                "term": "Sem V Tuition",
                "amount": "₹60,000",
                "status": "Verified",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("parent", "transport"): {
        "title": "Transport",
        "subtitle": "Bus route pass details for linked ward.",
        "bucket": "par_trn",
        "columns": ["Route", "Stop", "Pickup", "Status"],
        "keys": ["id", "stop", "pickup", "status"],
        "defaults": [
            {"id": "R-04", "stop": "Central Park Gate", "pickup": "07:45 AM", "status": "Active"}
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("parent", "hostel"): {
        "title": "Hostel",
        "subtitle": "Hostel room allocation for linked ward.",
        "bucket": "par_hst",
        "columns": ["Block", "Room", "Warden", "Status"],
        "keys": ["id", "room", "warden", "status"],
        "defaults": [
            {
                "id": "Block-B",
                "room": "B-214",
                "warden": "Mr. Rajesh Kulkarni",
                "status": "Allocated",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("principal", "approvals"): {
        "title": "Executive Approvals",
        "subtitle": "Review and sign off institutional requests.",
        "bucket": "pri_approvals",
        "columns": ["Ref", "Category", "Requested By", "Status"],
        "keys": ["id", "category", "requested_by", "status"],
        "defaults": [
            {
                "id": "BUD-118",
                "category": "Lab Equipment CapEx",
                "requested_by": "HOD CSE",
                "status": "Pending",
            }
        ],
        "form_title": "Decide Approval",
        "action": "pri-approve",
        "fields": [
            {
                "name": "request_id",
                "label": "Request ID",
                "type": "text",
                "required": True,
                "default": "BUD-118",
            },
            {
                "name": "decision",
                "label": "Decision",
                "type": "select",
                "required": True,
                "options": ["Approved", "Rejected"],
            },
        ],
    },
    ("principal", "results"): {
        "title": "Result Publication",
        "subtitle": "Approve final semester results for student visibility.",
        "bucket": "pri_results",
        "columns": ["Ref", "Session", "Status"],
        "keys": ["id", "session", "status"],
        "defaults": [
            {"id": "EXA-204", "session": "Semester V Regular", "status": "Pending Signature"}
        ],
        "form_title": "Publish Results",
        "action": "pri-results",
        "fields": [
            {
                "name": "session_id",
                "label": "Session Ref",
                "type": "text",
                "required": True,
                "default": "EXA-204",
            }
        ],
    },
    ("principal", "circulars"): {
        "title": "Institutional Circulars",
        "subtitle": "Broadcast official circulars across all portals.",
        "bucket": "pri_circulars",
        "columns": ["Ref", "Title", "Message", "Date"],
        "keys": ["id", "title", "message", "date"],
        "defaults": [],
        "form_title": "Publish Circular",
        "action": "pri-circular",
        "fields": [
            {"name": "title", "label": "Circular Title", "type": "text", "required": True},
            {"name": "message", "label": "Message", "type": "textarea", "required": True},
        ],
    },
    ("principal", "analytics"): {
        "title": "Institutional Analytics",
        "subtitle": "Key academic, financial, and accreditation KPIs.",
        "bucket": "pri_analytics",
        "columns": ["Metric", "Current", "Target", "Trend"],
        "keys": ["metric", "current", "target", "trend"],
        "defaults": [
            {
                "id": "M1",
                "metric": "Pass Percentage",
                "current": "92.4%",
                "target": "90.0%",
                "trend": "+1.8%",
            },
            {
                "id": "M2",
                "metric": "Placement Rate",
                "current": "84.0%",
                "target": "80.0%",
                "trend": "+3.2%",
            },
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("super_admin", "institution"): {
        "title": "Institution Profile",
        "subtitle": "Core institutional metadata and active academic session.",
        "bucket": "sa_inst",
        "columns": ["Field", "Value"],
        "keys": ["field", "value"],
        "defaults": [
            {
                "id": "I1",
                "field": "Institution Name",
                "value": "College Management System Demo Institute",
            },
            {"id": "I2", "field": "Academic Year", "value": "2026-2027"},
        ],
        "form_title": "Update Institution Profile",
        "action": "sa-inst",
        "fields": [
            {"name": "name", "label": "Institution Name", "type": "text", "required": True},
            {
                "name": "academic_year",
                "label": "Academic Year",
                "type": "text",
                "required": True,
                "default": "2026-2027",
            },
        ],
    },
    ("super_admin", "departments"): {
        "title": "Departments",
        "subtitle": "Create and manage academic and administrative departments.",
        "bucket": "sa_depts",
        "columns": ["Code", "Name", "Category", "Head"],
        "keys": ["code", "name", "category", "head"],
        "defaults": [
            {
                "id": "DEPT-CSE",
                "code": "DEPT-CSE",
                "name": "Computer Science & Engineering",
                "category": "Academic",
                "head": "Dr. Rajesh Verma",
            }
        ],
        "form_title": "Create Department",
        "action": "sa-dept",
        "fields": [
            {"name": "code", "label": "Department Code", "type": "text", "required": True},
            {"name": "name", "label": "Department Name", "type": "text", "required": True},
            {
                "name": "category",
                "label": "Category",
                "type": "select",
                "required": True,
                "options": ["Academic", "Administrative", "Non-Administrative"],
            },
            {"name": "head", "label": "Head", "type": "text", "required": False},
        ],
    },
    ("super_admin", "staff"): {
        "title": "Staff Accounts",
        "subtitle": "Provision staff accounts and assign portal roles.",
        "bucket": "sa_staff",
        "columns": ["Ref", "Email", "Name", "Role", "Department"],
        "keys": ["id", "email", "name", "role", "department_id"],
        "defaults": [
            {
                "id": "USR-FAC-1",
                "email": "faculty@cms.edu",
                "name": "Dr. Priya Nair",
                "role": "faculty",
                "department_id": "DEPT-CSE",
            }
        ],
        "form_title": "Create Staff Account",
        "action": "sa-staff",
        "fields": [
            {"name": "email", "label": "Official Email", "type": "email", "required": True},
            {"name": "name", "label": "Full Name", "type": "text", "required": True},
            {
                "name": "role",
                "label": "Role",
                "type": "select",
                "required": True,
                "options": [
                    "faculty",
                    "hod",
                    "academic_admin",
                    "exam_controller",
                    "accountant",
                    "library",
                    "naac",
                    "non_teaching_staff",
                    "principal",
                    "parent",
                ],
            },
            {
                "name": "department_id",
                "label": "Department",
                "type": "select",
                "required": True,
                "options": ["DEPT-CSE", "DEPT-ECE", "DEPT-ADM", "DEPT-LIB", "DEPT-TRN", "DEPT-HST"],
            },
        ],
    },
    ("super_admin", "students"): {
        "title": "Student Accounts",
        "subtitle": "Provision student portal accounts.",
        "bucket": "sa_students",
        "columns": ["Ref", "Email", "Name", "Department"],
        "keys": ["id", "email", "name", "department_id"],
        "defaults": [
            {
                "id": "USR-STU-1",
                "email": "student@cms.edu",
                "name": "Aarav Sharma",
                "department_id": "DEPT-CSE",
            }
        ],
        "form_title": "Create Student Account",
        "action": "sa-student",
        "fields": [
            {"name": "email", "label": "Official Email", "type": "email", "required": True},
            {"name": "name", "label": "Full Name", "type": "text", "required": True},
            {
                "name": "department_id",
                "label": "Department",
                "type": "select",
                "required": True,
                "options": ["DEPT-CSE", "DEPT-ECE"],
            },
        ],
    },
    ("super_admin", "rbac"): {
        "title": "Roles & Audit",
        "subtitle": "RBAC role summary and immutable audit preview.",
        "bucket": "sa_audit",
        "columns": ["Timestamp", "Actor", "Action", "Resource"],
        "keys": ["ts", "actor", "action", "resource"],
        "defaults": [
            {
                "id": "A1",
                "ts": "2026-12-29 10:15",
                "actor": "USR-SA-1",
                "action": "ROLE_CHECK",
                "resource": "DEPT-CSE",
            },
            {
                "id": "A2",
                "ts": "2026-12-29 09:42",
                "actor": "USR-EXM-1",
                "action": "HALL_TICKET_RELEASE",
                "resource": "Dec 2026",
            },
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("academic_admin", "academic-years"): {
        "title": "Academic Years",
        "subtitle": "Manage institution academic calendar years.",
        "bucket": "acad_years",
        "columns": ["Code", "Name", "Start", "End", "Status"],
        "keys": ["code", "name", "start", "end", "status"],
        "defaults": [
            {
                "id": "AY1",
                "code": "AY2026-27",
                "name": "Academic Year 2026-27",
                "start": "2026-07-01",
                "end": "2027-06-30",
                "status": "Current",
            }
        ],
        "form_title": "Create Academic Year",
        "action": "acad-year",
        "fields": [
            {"name": "code", "label": "Year Code", "type": "text", "required": True},
            {"name": "name", "label": "Name", "type": "text", "required": True},
            {"name": "start", "label": "Start Date", "type": "date", "required": True},
            {"name": "end", "label": "End Date", "type": "date", "required": True},
        ],
    },
    ("academic_admin", "regulations"): {
        "title": "Academic Regulations",
        "subtitle": "Attendance minimums, credit caps, and promotion thresholds.",
        "bucket": "acad_regs",
        "columns": ["Code", "Name", "Min Att %", "Status"],
        "keys": ["code", "name", "min_att", "status"],
        "defaults": [
            {
                "id": "REG1",
                "code": "R26",
                "name": "Regulation 2026 CBCS",
                "min_att": "75%",
                "status": "Active",
            }
        ],
        "form_title": "Create Regulation",
        "action": "acad-regulation",
        "fields": [
            {"name": "code", "label": "Code", "type": "text", "required": True},
            {"name": "name", "label": "Name", "type": "text", "required": True},
            {
                "name": "min_att",
                "label": "Min Attendance %",
                "type": "text",
                "required": True,
                "default": "75%",
            },
        ],
    },
    ("academic_admin", "semesters"): {
        "title": "Semesters",
        "subtitle": "Term schedules and student course registration windows.",
        "bucket": "acad_sems",
        "columns": ["Code", "Name", "Term", "Registration", "State"],
        "keys": ["code", "name", "term", "reg", "status"],
        "defaults": [
            {
                "id": "S1",
                "code": "2026-ODD",
                "name": "Odd Semester 2026",
                "term": "1",
                "reg": "Open",
                "status": "Current",
            }
        ],
        "form_title": "Create Semester",
        "action": "acad-semester",
        "fields": [
            {"name": "code", "label": "Code", "type": "text", "required": True},
            {"name": "name", "label": "Name", "type": "text", "required": True},
            {"name": "term", "label": "Term #", "type": "number", "required": True, "default": "2"},
        ],
    },
    ("academic_admin", "curriculum"): {
        "title": "Curriculum & Regulations",
        "subtitle": "Semester-wise course mapping across programmes.",
        "bucket": "acad_curr",
        "columns": ["Programme", "Semester", "Course", "Type"],
        "keys": ["prog", "sem", "course", "status"],
        "defaults": [
            {
                "id": "C1",
                "prog": "BTECH-CSE",
                "sem": "Sem 5",
                "course": "CS301 DBMS",
                "status": "Mandatory",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("academic_admin", "electives"): {
        "title": "Elective Baskets",
        "subtitle": "Elective groups and min/max course limits.",
        "bucket": "acad_elec",
        "columns": ["Programme", "Semester", "Basket", "Min-Max"],
        "keys": ["prog", "sem", "name", "limits"],
        "defaults": [
            {
                "id": "E1",
                "prog": "BTECH-CSE",
                "sem": "Sem 5",
                "name": "Open Elective I",
                "limits": "1 - 2",
            }
        ],
        "form_title": "Create Elective Basket",
        "action": "acad-elective",
        "fields": [
            {"name": "prog", "label": "Programme", "type": "text", "required": True},
            {"name": "sem", "label": "Semester", "type": "text", "required": True},
            {"name": "name", "label": "Basket Name", "type": "text", "required": True},
            {
                "name": "limits",
                "label": "Min-Max",
                "type": "text",
                "required": True,
                "default": "1 - 2",
            },
        ],
    },
    ("academic_admin", "enrollments"): {
        "title": "Course Enrollments",
        "subtitle": "Student registrations across course offerings.",
        "bucket": "acad_enr",
        "columns": ["Student", "Course", "Section", "Status"],
        "keys": ["student", "course", "section", "status"],
        "defaults": [
            {
                "id": "EN1",
                "student": "Aarav Sharma",
                "course": "CS301",
                "section": "A",
                "status": "REGISTERED",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("academic_admin", "student-mapping"): {
        "title": "Student Programme Mapping",
        "subtitle": "Map students to programmes and current semesters.",
        "bucket": "acad_smap",
        "columns": ["Roll #", "Student", "Programme", "Semester", "Status"],
        "keys": ["roll", "student", "prog", "sem", "status"],
        "defaults": [
            {
                "id": "SM1",
                "roll": "24CSE042",
                "student": "Aarav Sharma",
                "prog": "BTECH-CSE",
                "sem": "Sem 5",
                "status": "ACTIVE",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("academic_admin", "calendar"): {
        "title": "Academic Calendar",
        "subtitle": "Holidays, deadlines, and examination milestones.",
        "bucket": "acad_cal",
        "columns": ["Event", "Type", "Start Date", "End Date"],
        "keys": ["title", "etype", "start", "end"],
        "defaults": [
            {
                "id": "CE1",
                "title": "End Semester Exams",
                "etype": "EXAM_WINDOW",
                "start": "2026-12-10",
                "end": "2026-12-24",
            }
        ],
        "form_title": "Add Calendar Event",
        "action": "acad-calendar",
        "fields": [
            {"name": "title", "label": "Title", "type": "text", "required": True},
            {"name": "etype", "label": "Type", "type": "text", "required": True},
            {"name": "start", "label": "Start Date", "type": "date", "required": True},
            {"name": "end", "label": "End Date", "type": "date", "required": True},
        ],
    },
    ("academic_admin", "progression"): {
        "title": "Academic Progression",
        "subtitle": "Semester promotion, probation, and detention records.",
        "bucket": "acad_prog",
        "columns": ["Student", "Transition", "CGPA", "Outcome"],
        "keys": ["student", "trans", "cgpa", "status"],
        "defaults": [
            {
                "id": "PR1",
                "student": "Aarav Sharma",
                "trans": "Sem 4 -> 5",
                "cgpa": "8.64",
                "status": "PROMOTED",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("academic_admin", "requests"): {
        "title": "Academic Requests",
        "subtitle": "Credit waivers and academic petitions.",
        "bucket": "acad_req",
        "columns": ["Ref", "Submitted By", "Subject", "Status"],
        "keys": ["id", "user", "subject", "status"],
        "defaults": [
            {
                "id": "REQ1",
                "user": "Aarav Sharma",
                "subject": "Elective Switch Request",
                "status": "OPEN",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("accountant", "student-fees"): {
        "title": "Student Fee Accounts & Invoices",
        "subtitle": "Student invoices and payment statuses.",
        "bucket": "acc_invoices",
        "columns": ["Invoice #", "Student", "Amount", "Due Date", "Status"],
        "keys": ["inv", "student", "amount", "due", "status"],
        "defaults": [
            {
                "id": "INV1",
                "inv": "INV-00012",
                "student": "Aarav Sharma",
                "amount": "45000",
                "due": "2026-12-31",
                "status": "ISSUED",
            }
        ],
        "form_title": "Generate Student Invoice",
        "action": "acc-invoice",
        "fields": [
            {"name": "inv", "label": "Invoice #", "type": "text", "required": True},
            {"name": "student", "label": "Student", "type": "text", "required": True},
            {"name": "amount", "label": "Amount", "type": "number", "required": True},
            {"name": "due", "label": "Due Date", "type": "date", "required": True},
        ],
    },
    ("accountant", "concessions"): {
        "title": "Concessions & Scholarships",
        "subtitle": "Merit and need-based tuition fee waivers.",
        "bucket": "acc_concessions",
        "columns": ["Student", "Reason", "Amount", "Status"],
        "keys": ["student", "reason", "amount", "status"],
        "defaults": [
            {
                "id": "CON1",
                "student": "Aarav Sharma",
                "reason": "Merit Scholarship",
                "amount": "15000",
                "status": "Approved",
            }
        ],
        "form_title": "Apply Concession",
        "action": "acc-concession",
        "fields": [
            {"name": "student", "label": "Student", "type": "text", "required": True},
            {"name": "reason", "label": "Reason", "type": "text", "required": True},
            {"name": "amount", "label": "Amount", "type": "number", "required": True},
        ],
    },
    ("accountant", "budgets"): {
        "title": "Department Budgets",
        "subtitle": "Departmental fiscal allocations and utilization.",
        "bucket": "acc_budgets",
        "columns": ["Department", "Fiscal Year", "Allocated", "Utilized"],
        "keys": ["dept", "fy", "allocated", "utilized"],
        "defaults": [
            {
                "id": "B1",
                "dept": "CSE",
                "fy": "2026-27",
                "allocated": "2500000",
                "utilized": "1140000",
            }
        ],
        "form_title": "Allocate Budget",
        "action": "acc-budget",
        "fields": [
            {"name": "dept", "label": "Department", "type": "text", "required": True},
            {
                "name": "fy",
                "label": "Fiscal Year",
                "type": "text",
                "required": True,
                "default": "2026-27",
            },
            {"name": "allocated", "label": "Allocated", "type": "number", "required": True},
            {
                "name": "utilized",
                "label": "Utilized",
                "type": "number",
                "required": True,
                "default": "0",
            },
        ],
    },
    ("exam_controller", "eligibility"): {
        "title": "Eligibility Screening",
        "subtitle": "Attendance and fee clearance verification.",
        "bucket": "exm_elig",
        "columns": ["Roll #", "Student", "Course", "Attendance %", "Status"],
        "keys": ["roll", "student", "course", "att", "status"],
        "defaults": [
            {
                "id": "EL1",
                "roll": "24CSE042",
                "student": "Aarav Sharma",
                "course": "CS301",
                "att": "88.5%",
                "status": "Eligible",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("exam_controller", "marks"): {
        "title": "Marks Moderation",
        "subtitle": "Moderation and final lock of exam scores.",
        "bucket": "exm_marks",
        "columns": ["Roll #", "Course", "Total Marks", "Grade", "Lock"],
        "keys": ["roll", "course", "total", "grade", "status"],
        "defaults": [
            {
                "id": "MK1",
                "roll": "24CSE042",
                "course": "CS301",
                "total": "84",
                "grade": "A",
                "status": "Moderated",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("exam_controller", "revaluation"): {
        "title": "Revaluation & Appeals",
        "subtitle": "Review student script revaluation applications.",
        "bucket": "exm_reval",
        "columns": ["Student", "Course", "Reason", "Status"],
        "keys": ["student", "course", "reason", "status"],
        "defaults": [
            {
                "id": "RV1",
                "student": "Meera Nair",
                "course": "CS302",
                "reason": "Totalling check",
                "status": "PENDING",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("library", "reservations"): {
        "title": "Book Reservations",
        "subtitle": "Queued member holds awaiting pickup.",
        "bucket": "lib_res",
        "columns": ["Book", "Member", "Date", "Status"],
        "keys": ["book", "member", "date", "status"],
        "defaults": [
            {
                "id": "LR1",
                "book": "Clean Architecture",
                "member": "Aarav Sharma",
                "date": "2026-12-28",
                "status": "HOLD",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("naac", "criteria"): {
        "title": "Criteria & Metrics",
        "subtitle": "NAAC Criteria I-VII quantitative KPIs.",
        "bucket": "naac_criteria",
        "columns": ["Criterion", "Metric", "Target", "Achieved"],
        "keys": ["crit", "title", "target", "achieved"],
        "defaults": [
            {
                "id": "NC1",
                "crit": "C3.1",
                "title": "Peer-reviewed Publications",
                "target": "50",
                "achieved": "42",
            }
        ],
        "form_title": "Add Criterion Metric",
        "action": "naac-metric",
        "fields": [
            {"name": "crit", "label": "Criterion Code", "type": "text", "required": True},
            {"name": "title", "label": "Metric", "type": "text", "required": True},
            {"name": "target", "label": "Target", "type": "text", "required": True},
            {"name": "achieved", "label": "Achieved", "type": "text", "required": True},
        ],
    },
    ("non_teaching_staff", "tasks"): {
        "title": "Assigned Campus Tasks",
        "subtitle": "Daily campus operational tasks and checklists.",
        "bucket": "nts_tasks",
        "columns": ["Ref", "Facility", "Task", "Priority", "Status"],
        "keys": ["id", "facility", "task", "priority", "status"],
        "defaults": [
            {
                "id": "NT1",
                "facility": "Block A",
                "task": "Morning HVAC check",
                "priority": "MEDIUM",
                "status": "OPEN",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("non_teaching_staff", "leaves"): {
        "title": "My Leave Requests",
        "subtitle": "Staff leave balance and time-off requests.",
        "bucket": "nts_leaves",
        "columns": ["Type", "From", "To", "Reason", "Status"],
        "keys": ["ltype", "from_date", "to_date", "reason", "status"],
        "defaults": [
            {
                "id": "NL1",
                "ltype": "Casual",
                "from_date": "2026-12-20",
                "to_date": "2026-12-21",
                "reason": "Family function",
                "status": "APPROVED",
            }
        ],
        "form_title": "Apply for Leave",
        "action": "nts-leave",
        "fields": [
            {
                "name": "ltype",
                "label": "Leave Type",
                "type": "select",
                "required": True,
                "options": ["Casual", "Earned", "Medical"],
            },
            {"name": "from_date", "label": "From", "type": "date", "required": True},
            {"name": "to_date", "label": "To", "type": "date", "required": True},
            {"name": "reason", "label": "Reason", "type": "textarea", "required": True},
        ],
    },
    ("parent", "ward-profile"): {
        "title": "Ward Profile",
        "subtitle": "Registered student and guardian details.",
        "bucket": "par_ward",
        "columns": ["Roll #", "Student", "Programme", "Semester", "Status"],
        "keys": ["roll", "student", "prog", "sem", "status"],
        "defaults": [
            {
                "id": "PW1",
                "roll": "24CSE042",
                "student": "Aarav Sharma",
                "prog": "B.Tech CSE",
                "sem": "Sem 5",
                "status": "ACTIVE",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("principal", "departments"): {
        "title": "Departments Performance",
        "subtitle": "Department staffing and student enrollment summary.",
        "bucket": "prin_depts",
        "columns": ["Code", "Department", "HOD", "Faculty", "Students"],
        "keys": ["code", "name", "hod", "fac", "stu"],
        "defaults": [
            {
                "id": "PD1",
                "code": "CSE",
                "name": "Computer Science & Engineering",
                "hod": "Dr. Rajesh Verma",
                "fac": "24",
                "stu": "480",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("principal", "accreditation"): {
        "title": "NAAC / NBA Accreditation Readiness",
        "subtitle": "Monitor institutional accreditation progress.",
        "bucket": "prin_naac",
        "columns": ["Code", "Framework", "Title", "Status"],
        "keys": ["code", "framework", "title", "status"],
        "defaults": [
            {
                "id": "PN1",
                "code": "NAAC-C3",
                "framework": "NAAC",
                "title": "Cycle 3 Self-Study",
                "status": "IN_PROGRESS",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("super_admin", "workflows"): {
        "title": "Approval Workflows",
        "subtitle": "Configured multi-step institutional workflows.",
        "bucket": "sa_workflows",
        "columns": ["Code", "Workflow", "Entity Type", "Status"],
        "keys": ["code", "name", "entity", "status"],
        "defaults": [
            {
                "id": "WF1",
                "code": "LEAVE-APR",
                "name": "Faculty Leave Approval",
                "entity": "LeaveRequest",
                "status": "Active",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("super_admin", "audit"): {
        "title": "Audit Logs",
        "subtitle": "Immutable compliance and security audit trail.",
        "bucket": "sa_audit",
        "columns": ["Timestamp", "Actor", "Action", "Resource"],
        "keys": ["ts", "actor", "action", "resource"],
        "defaults": [
            {
                "id": "A1",
                "ts": "2026-12-29 10:15",
                "actor": "USR-SA-1",
                "action": "ROLE_CHECK",
                "resource": "DEPT-CSE",
            }
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("academic_admin", "admissions"): {
        "title": "Admissions & Intake",
        "subtitle": "Admission cycles, seat matrix, and applicant decisions.",
        "bucket": "acad_adm",
        "columns": ["App #", "Applicant", "Programme", "Status"],
        "keys": ["app_no", "name", "prog", "status"],
        "defaults": [
            {
                "id": "ADM1",
                "app_no": "APP-2026-001",
                "name": "Rohan Kapoor",
                "prog": "BTECH-CSE",
                "status": "OFFERED",
            },
        ],
        "form_title": "Create Admission Cycle",
        "action": "acad-adm-cycle",
        "fields": [
            {"name": "app_no", "label": "Cycle Code", "type": "text", "required": True},
            {"name": "name", "label": "Cycle Name", "type": "text", "required": True},
            {"name": "prog", "label": "Programme", "type": "text", "required": True},
        ],
    },
    ("academic_admin", "placements"): {
        "title": "Placements & Campus Drives",
        "subtitle": "Employers, CGPA-gated drives, and placement offers.",
        "bucket": "acad_placements",
        "columns": ["Employer", "Role", "CTC (LPA)", "Status"],
        "keys": ["emp", "role", "ctc", "status"],
        "defaults": [
            {
                "id": "PL1",
                "emp": "Zoho Labs",
                "role": "Software Engineer",
                "ctc": "10.5",
                "status": "Open",
            },
        ],
        "form_title": "Schedule Placement Drive",
        "action": "acad-drive",
        "fields": [
            {"name": "emp", "label": "Employer", "type": "text", "required": True},
            {"name": "role", "label": "Role", "type": "text", "required": True},
            {"name": "ctc", "label": "CTC (LPA)", "type": "number", "required": True},
        ],
    },
    ("academic_admin", "alumni"): {
        "title": "Alumni Relations",
        "subtitle": "Alumni directory, events, and mentorships.",
        "bucket": "acad_alumni",
        "columns": ["Name", "Grad Year", "Company", "Mentor"],
        "keys": ["name", "year", "company", "mentor"],
        "defaults": [
            {
                "id": "AL1",
                "name": "Ananya Iyer",
                "year": "2021",
                "company": "Google",
                "mentor": "Yes",
            },
        ],
        "form_title": "Create Alumni Event",
        "action": "acad-alumni-event",
        "fields": [
            {"name": "name", "label": "Event Title", "type": "text", "required": True},
            {"name": "year", "label": "Year", "type": "text", "required": True, "default": "2026"},
            {"name": "company", "label": "Venue", "type": "text", "required": True},
        ],
    },
    ("exam_controller", "convocation"): {
        "title": "Convocation & Degree Certificates",
        "subtitle": "Graduation applications, convocation ceremonies, and degree issuance.",
        "bucket": "exm_convocation",
        "columns": ["Cert #", "Student", "Programme", "Award Class"],
        "keys": ["cert", "student", "prog", "cls"],
        "defaults": [
            {
                "id": "CV1",
                "cert": "DEG-2026-00001",
                "student": "Aarav Sharma",
                "prog": "B.Tech CSE",
                "cls": "First Class",
            },
        ],
        "form_title": "Issue Degree Certificate",
        "action": "exm-degree",
        "fields": [
            {"name": "cert", "label": "Certificate #", "type": "text", "required": True},
            {"name": "student", "label": "Student", "type": "text", "required": True},
            {"name": "prog", "label": "Programme", "type": "text", "required": True},
        ],
    },
    ("accountant", "ledger"): {
        "title": "General Ledger & Bank Reconciliation",
        "subtitle": "Journal entries and bank statement reconciliation.",
        "bucket": "acc_ledger",
        "columns": ["Entry #", "Description", "Debit", "Status"],
        "keys": ["entry", "desc", "amt", "status"],
        "defaults": [
            {
                "id": "JE1",
                "entry": "JE-00001",
                "desc": "Tuition Fee Settlement",
                "amt": "₹4,50,000.00",
                "status": "RECONCILED",
            },
        ],
        "form_title": "Post Journal Entry",
        "action": "acc-journal",
        "fields": [
            {"name": "entry", "label": "Entry #", "type": "text", "required": True},
            {"name": "desc", "label": "Description", "type": "text", "required": True},
            {"name": "amt", "label": "Amount", "type": "number", "required": True},
        ],
    },
    ("accountant", "procurement"): {
        "title": "Purchase Orders & Procurement",
        "subtitle": "Vendor purchase orders and approvals.",
        "bucket": "acc_po",
        "columns": ["PO #", "Vendor", "Amount", "Status"],
        "keys": ["po", "vendor", "amt", "status"],
        "defaults": [
            {
                "id": "PO1",
                "po": "PO-2026-0001",
                "vendor": "Dell Campus Systems",
                "amt": "₹3,20,000.00",
                "status": "APPROVED",
            },
        ],
        "form_title": "Issue Purchase Order",
        "action": "acc-po",
        "fields": [
            {"name": "po", "label": "PO #", "type": "text", "required": True},
            {"name": "vendor", "label": "Vendor", "type": "text", "required": True},
            {"name": "amt", "label": "Total Amount", "type": "number", "required": True},
        ],
    },
    ("non_teaching_staff", "bookings"): {
        "title": "Facility Bookings, Assets & Inventory",
        "subtitle": "Auditorium bookings, campus assets, and consumable stock.",
        "bucket": "nts_bookings",
        "columns": ["Facility", "Purpose", "Date", "Status"],
        "keys": ["fac", "purpose", "date", "status"],
        "defaults": [
            {
                "id": "BK1",
                "fac": "AUD-MAIN",
                "purpose": "Orientation Seminar",
                "date": "2026-12-30",
                "status": "CONFIRMED",
            },
        ],
        "form_title": "Book Campus Facility",
        "action": "nts-booking",
        "fields": [
            {"name": "fac", "label": "Facility", "type": "text", "required": True},
            {"name": "purpose", "label": "Purpose", "type": "text", "required": True},
            {"name": "date", "label": "Date", "type": "date", "required": True},
        ],
    },
    ("non_teaching_staff", "visitors"): {
        "title": "Gate & Visitor Log",
        "subtitle": "Campus security check-in and check-out registry.",
        "bucket": "nts_visitors",
        "columns": ["Visitor", "Host", "Purpose", "Status"],
        "keys": ["visitor", "host", "purpose", "status"],
        "defaults": [
            {
                "id": "VL1",
                "visitor": "Vikram Rao",
                "host": "Dr. Rajesh Verma",
                "purpose": "Guest Lecture",
                "status": "Checked In",
            },
        ],
        "form_title": "Check In Visitor",
        "action": "nts-visitor",
        "fields": [
            {"name": "visitor", "label": "Visitor Name", "type": "text", "required": True},
            {"name": "host", "label": "Host", "type": "text", "required": True},
            {"name": "purpose", "label": "Purpose", "type": "text", "required": True},
        ],
    },
    ("non_teaching_staff", "payslips"): {
        "title": "My Payslips",
        "subtitle": "Monthly staff salary statements.",
        "bucket": "nts_payslips",
        "columns": ["Period", "Basic", "Allowances", "Net Pay"],
        "keys": ["period", "basic", "allow", "net"],
        "defaults": [
            {
                "id": "PS1",
                "period": "2026-12",
                "basic": "₹32,000.00",
                "allow": "₹6,400.00",
                "net": "₹35,200.00",
            },
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("principal", "admissions-placements"): {
        "title": "Admissions, Placements & Outcomes",
        "subtitle": "Seat intake utilization and placement offers overview.",
        "bucket": "prin_outcomes",
        "columns": ["Category", "Metric", "Value", "Status"],
        "keys": ["cat", "metric", "val", "status"],
        "defaults": [
            {
                "id": "PRN1",
                "cat": "Admissions",
                "metric": "Intake Fill",
                "val": "94%",
                "status": "On Track",
            },
            {
                "id": "PRN2",
                "cat": "Placements",
                "metric": "Offers Issued",
                "val": "182",
                "status": "Active",
            },
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("super_admin", "hr-ops"): {
        "title": "HR Operations, Hiring & Exits",
        "subtitle": "Read-only monitoring of job postings, staff attendance, and exits.",
        "bucket": "sa_hrops",
        "columns": ["Code", "Title", "Type", "Status"],
        "keys": ["code", "title", "jtype", "status"],
        "defaults": [
            {
                "id": "JOB1",
                "code": "JOB-CSE-01",
                "title": "Assistant Professor",
                "jtype": "FULL_TIME",
                "status": "OPEN",
            },
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("super_admin", "governance"): {
        "title": "Backups & API Keys",
        "subtitle": "Read-only snapshot of tenant backups and active API keys.",
        "bucket": "sa_gov",
        "columns": ["Resource", "Identifier", "Detail", "Status"],
        "keys": ["res", "ident", "detail", "status"],
        "defaults": [
            {
                "id": "GOV1",
                "res": "BackupJob",
                "ident": "FULL_SNAPSHOT",
                "detail": "2026-12-29",
                "status": "COMPLETED",
            },
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
    ("super_admin", "privacy"): {
        "title": "DPDP Privacy Compliance",
        "subtitle": "Read-only audit of subject consent records and privacy requests.",
        "bucket": "sa_dpdp",
        "columns": ["Type", "Subject", "Purpose", "Status"],
        "keys": ["rtype", "subj", "purpose", "status"],
        "defaults": [
            {
                "id": "DP1",
                "rtype": "EXPORT",
                "subj": "student@cms.edu",
                "purpose": "Academic Records",
                "status": "COMPLETED",
            },
        ],
        "form_title": "",
        "action": "",
        "fields": [],
    },
}


def get_other_role_section(*, tenant_id: str, role: str, section: str) -> dict[str, Any]:
    """Return complete fixture view-model for every tab of the remaining 9 roles."""
    sec = section or "overview"
    if sec == "overview":
        return dict(
            ROLE_OVERVIEW_FIXTURES.get(
                role,
                {
                    "page_title": f"{role_label(role)} Dashboard",
                    "subtitle": "Portal overview.",
                    "sections": [],
                },
            )
        )

    if role == "parent" and sec == "enquiries":
        items = get_tenant_bucket(tenant_id, "parent_enquiries", [])
        return {
            "page_title": "Enquiries & PTM",
            "subtitle": "Send enquiries or request a parent-teacher meeting.",
            "sections": [
                {
                    "title": "Submitted Enquiries & PTM Requests",
                    "columns": ["Ref", "Type", "Subject", "Message", "Status"],
                    "rows": [
                        [i["id"], i.get("kind", "Enquiry"), i["subject"], i["message"], i["status"]]
                        for i in items
                    ],
                }
            ],
            "forms": [
                _generic_record_form(
                    "Send Enquiry",
                    "par-comm",
                    "/parent?section=enquiries",
                    [
                        {"name": "subject", "label": "Subject", "type": "text", "required": True},
                        {
                            "name": "message",
                            "label": "Message",
                            "type": "textarea",
                            "required": True,
                        },
                    ],
                    "Send Enquiry",
                ),
                _generic_record_form(
                    "Request Parent-Teacher Meeting",
                    "par-ptm",
                    "/parent?section=enquiries",
                    [
                        {
                            "name": "preferred_date",
                            "label": "Preferred Date",
                            "type": "date",
                            "required": True,
                        },
                        {"name": "topic", "label": "Topic", "type": "text", "required": True},
                    ],
                    "Request Meeting",
                ),
            ],
        }

    spec = _TAB_SPECS.get((role, sec))
    if spec is not None:
        role_path = f"/{role.replace('_', '-')}"
        if role == "non_teaching_staff":
            role_path = "/non-teaching"
        out: dict[str, Any] = {
            "page_title": spec["title"],
            "subtitle": spec["subtitle"],
            "sections": [
                _bucket_section(
                    tenant_id,
                    spec["bucket"],
                    spec["title"],
                    spec["columns"],
                    spec["keys"],
                    spec["defaults"],
                )
            ],
        }
        if spec["action"] and role != "super_admin":
            out["forms"] = [
                _generic_record_form(
                    spec["form_title"],
                    spec["action"],
                    f"{role_path}?section={sec}",
                    spec["fields"],
                    spec["form_title"],
                )
            ]
        return out

    return {
        "page_title": f"{role_label(role)} - {sec.replace('-', ' ').title()}",
        "subtitle": "Select a module from the sidebar.",
        "sections": [],
    }


def get_workflows_data(*, tenant_id: str) -> dict[str, Any]:
    """Return shared institutional workflows with decision form."""
    items = get_tenant_bucket(tenant_id, "workflows", DEFAULT_WORKFLOWS)
    return {
        "page_title": "Institutional Workflows",
        "subtitle": "Cross-role approval pipelines and audit tracking.",
        "kpis": [{"label": "Active Workflows", "value": str(len(items)), "sub": "Tenant-scoped"}],
        "sections": [
            {
                "title": "Workflow Queue",
                "columns": ["Ref", "Workflow Type", "Initiator", "Current Stage", "Status"],
                "rows": [
                    [w["id"], w["type"], w["initiator"], w["stage"], w["status"]] for w in items
                ],
            }
        ],
        "forms": [
            _generic_record_form(
                "Record Workflow Decision",
                "workflow-decide",
                "/workflows",
                [
                    {
                        "name": "workflow_id",
                        "label": "Workflow ID",
                        "type": "select",
                        "required": True,
                        "options": [w["id"] for w in items],
                    },
                    {
                        "name": "decision",
                        "label": "Decision",
                        "type": "select",
                        "required": True,
                        "options": ["Approved", "Rejected"],
                    },
                ],
                "Submit Decision",
            )
        ],
    }


def get_v1_module_data(*, module_slug: str, tenant_id: str = "INST-DEMO-1") -> dict[str, Any]:
    """Return generic /api/v1 module workspace data with create form."""
    spec = V1_MODULES_BY_SLUG[module_slug]
    bucket = f"v1_{module_slug}"
    defaults = [
        {
            "id": f"{spec.code.replace(' ', '-')}-001",
            "name": f"Primary {spec.title} Record",
            "status": "Active",
            "updated": "2026-12-29",
        },
        {
            "id": f"{spec.code.replace(' ', '-')}-002",
            "name": f"Review {spec.title} Record",
            "status": "Pending",
            "updated": "2026-12-28",
        },
    ]
    items = get_tenant_bucket(tenant_id, bucket, defaults)
    rows = [
        [i["id"], i["name"], "-", i["status"], i["updated"]][: len(spec.columns)] for i in items
    ]
    return {
        "page_title": f"{spec.title} ({spec.code})",
        "subtitle": spec.description,
        "sections": [
            {
                "title": f"{spec.title} Records",
                "badge": "Fixture Mode (Phase 4)",
                "columns": list(spec.columns),
                "rows": rows,
            }
        ],
        "forms": [
            _generic_record_form(
                f"Create {spec.title} Record",
                "v1-create",
                f"/modules/{module_slug}",
                [
                    {"name": "name", "label": "Record Title", "type": "text", "required": True},
                    {
                        "name": "status",
                        "label": "Status",
                        "type": "select",
                        "required": True,
                        "options": ["Active", "Pending", "Draft"],
                    },
                ],
                "Create Record",
            )
        ],
    }


def perform_other_role_action(
    *,
    tenant_id: str,
    role: str,
    action: str,
    payload: dict[str, Any],
) -> ActionResult:
    """Validate and execute fixture actions for the remaining 9 roles and shared actions."""
    today_iso = date.today().isoformat()

    if action == "workflow-decide":
        wf_id = str(payload.get("workflow_id") or "").strip()
        decision = str(payload.get("decision") or "").strip()
        if decision not in {"Approved", "Rejected"}:
            return ActionResult(False, "Invalid workflow decision.")
        updated = update_tenant_item(
            tenant_id, "workflows", wf_id, {"status": decision}, DEFAULT_WORKFLOWS
        )
        if updated is None:
            return ActionResult(False, f"Workflow {wf_id} not found.")
        return ActionResult(True, f"Workflow {wf_id} marked {decision}.", record_id=wf_id)

    if action.startswith("v1-create:"):
        slug = action.split(":", 1)[1]
        name = str(payload.get("name") or "").strip()
        if len(name) < 3:
            return ActionResult(False, "Record title must be at least 3 characters.")
        rec = append_tenant_item(
            tenant_id,
            f"v1_{slug}",
            {"name": name, "status": str(payload.get("status") or "Active"), "updated": today_iso},
            [],
        )
        return ActionResult(True, f"Record {rec['id']} created.", record_id=rec["id"])

    if role == "parent" and action == "par-comm":
        subject = str(payload.get("subject") or "").strip()
        message = str(payload.get("message") or "").strip()
        if len(subject) < 3 or len(message) < 5:
            return ActionResult(False, "Subject and message are required.")
        rec = append_tenant_item(
            tenant_id,
            "parent_enquiries",
            {"kind": "Enquiry", "subject": subject, "message": message, "status": "Sent"},
            [],
        )
        return ActionResult(True, f"Enquiry {rec['id']} sent.", record_id=rec["id"])

    if role == "parent" and action == "par-ptm":
        pref_date = str(payload.get("preferred_date") or "").strip()
        topic = str(payload.get("topic") or "").strip()
        if not pref_date or len(topic) < 3:
            return ActionResult(False, "Preferred date and topic are required.")
        rec = append_tenant_item(
            tenant_id,
            "parent_enquiries",
            {
                "kind": "PTM",
                "subject": topic,
                "message": f"Preferred date: {pref_date}",
                "status": "Requested",
            },
            [],
        )
        return ActionResult(True, f"PTM request {rec['id']} submitted.", record_id=rec["id"])

    # Generic table-backed action handler for declarative _TAB_SPECS
    for (spec_role, _sec), spec in _TAB_SPECS.items():
        if spec_role == role and spec["action"] == action:
            record = {k: str(payload.get(k) or "").strip() for k in spec["keys"] if k != "id"}
            if "date" in spec["keys"] and not record.get("date"):
                record["date"] = today_iso
            if "status" in spec["keys"] and not record.get("status"):
                record["status"] = "Saved"
            rec = append_tenant_item(tenant_id, spec["bucket"], record, spec["defaults"])
            return ActionResult(
                True, f"{spec['form_title']} saved ({rec['id']}).", record_id=rec["id"]
            )

    return ActionResult(False, f"Unsupported action: {action}")
