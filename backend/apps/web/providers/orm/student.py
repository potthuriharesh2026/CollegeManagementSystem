"""Student portal ORM section loaders and action handlers (all 21 modules)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from apps.academic.models import CourseRegistration
from apps.admission.models import StudentRecord
from apps.campus_ops.models import (
    HostelAllocation,
    LibraryBook,
    LibraryLoan,
    TransportPass,
    TransportRoute,
)
from apps.communication.models import Circular, NotificationMessage
from apps.examination.models import (
    ExamEligibility,
    ExamMarksEntry,
    ExamRegistration,
    ExamSchedule,
    HallTicket,
    RevaluationRequest,
    StudentSemesterResult,
)
from apps.finance.models import FeeInvoice, FeeReceipt, PaymentTransaction, StudentFeeAccount
from apps.graduation.models import DegreeCertificate, GraduationApplication, GraduationClearance
from apps.placement.models import DriveApplication, PlacementDrive
from apps.portal.common import get_portal_ext, update_portal_ext
from apps.student_dev.models import GrievanceTicket, WelfareApplication
from apps.system.models import User
from apps.teaching.models import (
    Assignment,
    AssignmentSubmission,
    CourseMaterial,
    StudentAttendance,
    StudentLeaveRequest,
    TimetableSlot,
)
from apps.web.providers.base import ActionResult
from apps.web.providers.orm.helpers import (
    course_map,
    default_programme_and_year,
    fmt_date,
    fmt_money,
    fmt_time,
    form_spec,
    institution_obj,
    offering_map,
    table_spec,
    user_name_map,
)

DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def student_section(inst_id: UUID, uid: UUID, sec: str, subtab: str = "") -> dict[str, Any]:
    """Return real DB view-model for every Student portal section."""
    regs = list(
        CourseRegistration.objects.select_related("course_offering__course")
        .filter(institution_id=inst_id, student_user_id=uid)
        .order_by("-registered_at")[:50]
    )
    offering_ids = [r.course_offering_id for r in regs]
    stu = StudentRecord.objects.filter(institution_id=inst_id, user_id=uid).first()
    user = User.objects.filter(id=uid).first()

    if sec == "profile":
        return {
            "page_title": "My Profile",
            "subtitle": "Student academic identity and contact settings.",
            "custom_cards": [
                {
                    "title": "Student Identity",
                    "items": [
                        {
                            "label": "Full Name",
                            "value": (stu.full_name if stu else None)
                            or (user.full_name if user else "-"),
                        },
                        {
                            "label": "Roll Number",
                            "value": (stu.roll_number if stu else None) or "-",
                        },
                        {
                            "label": "Admission No",
                            "value": (stu.admission_number if stu else None) or "-",
                        },
                        {
                            "label": "Semester",
                            "value": f"Sem {stu.current_semester}" if stu else "-",
                        },
                        {"label": "Email", "value": user.email if user else "-"},
                        {
                            "label": "Phone",
                            "value": (
                                stu.phone if stu and stu.phone else (user.phone if user else "")
                            )
                            or "-",
                        },
                    ],
                }
            ],
            "forms": [
                form_spec(
                    "Update Contact Phone",
                    "stu-profile",
                    "/student?section=profile",
                    [{"name": "phone", "label": "Mobile Number", "type": "text", "required": True}],
                    "Save Contact",
                )
            ],
        }

    if sec == "academics":
        return {
            "page_title": "Academic Management",
            "subtitle": "Registered courses and credit breakdown.",
            "kpis": [
                {"label": "Registered Courses", "value": str(len(regs))},
                {
                    "label": "Total Credits",
                    "value": str(
                        sum(
                            int(r.credits_snapshot or r.course_offering.course.credits or 0)
                            for r in regs
                        )
                    ),
                },
            ],
            "sections": [
                table_spec(
                    "Enrolled Courses",
                    ["Code", "Title", "Type", "Credits", "Status"],
                    [
                        [
                            r.course_offering.course.code,
                            r.course_offering.course.title,
                            r.course_offering.course.course_type,
                            str(r.credits_snapshot or r.course_offering.course.credits),
                            r.status,
                        ]
                        for r in regs
                    ],
                )
            ],
        }

    if sec == "materials":
        mats = list(
            CourseMaterial.objects.filter(
                institution_id=inst_id, course_offering_id__in=offering_ids
            ).order_by("-created_at")[:50]
        )
        return {
            "page_title": "Study Materials & Quizzes",
            "subtitle": "Materials published for your registered courses.",
            "sections": [
                table_spec(
                    "Course Materials",
                    ["Title", "Description", "Link", "Uploaded"],
                    [
                        [
                            m.title,
                            m.description or "-",
                            m.external_url or "-",
                            fmt_date(m.created_at),
                        ]
                        for m in mats
                    ],
                )
            ],
        }

    if sec == "attendance":
        att = list(
            StudentAttendance.objects.select_related("class_session")
            .filter(institution_id=inst_id, student_user_id=uid)
            .order_by("-class_session__session_date")[:100]
        )
        total = len(att)
        present = sum(1 for a in att if str(a.status).lower() in {"present", "p", "late"})
        pct = f"{(present / total * 100):.1f}%" if total else "0.0%"
        return {
            "page_title": "Attendance Management",
            "subtitle": "Session attendance records and target calculator.",
            "kpis": [{"label": "Overall", "value": pct, "sub": f"{present} / {total} sessions"}],
            "attendance_calc": {"attended": present, "total": max(total, 1)},
            "sections": [
                table_spec(
                    "Recent Attendance Sessions",
                    ["Date", "Topic", "Status"],
                    [
                        [
                            fmt_date(a.class_session.session_date),
                            a.class_session.topic or "-",
                            a.status,
                        ]
                        for a in att[:40]
                    ],
                )
            ],
        }

    if sec == "timetable":
        slots = list(
            TimetableSlot.objects.select_related("classroom")
            .filter(institution_id=inst_id, course_offering_id__in=offering_ids)
            .order_by("day_of_week", "start_time")
        )
        omap = offering_map(inst_id)
        umap = user_name_map(inst_id)
        rows = []
        for s in slots:
            off = omap.get(str(s.course_offering_id))
            day_lbl = (
                DAY_NAMES[s.day_of_week]
                if isinstance(s.day_of_week, int) and 0 <= s.day_of_week < len(DAY_NAMES)
                else str(s.day_of_week)
            )
            rows.append(
                [
                    day_lbl,
                    f"{fmt_time(s.start_time)}-{fmt_time(s.end_time)}",
                    off.course.code if off else "-",
                    off.course.title if off else "-",
                    s.classroom.code if s.classroom else "-",
                    umap.get(str(s.faculty_user_id), "-"),
                ]
            )
        return {
            "page_title": "Weekly Timetable",
            "subtitle": "Scheduled classes for your enrolled sections.",
            "sections": [
                table_spec(
                    "Class Schedule",
                    ["Day", "Time", "Code", "Course", "Room", "Faculty"],
                    rows,
                )
            ],
        }

    if sec == "assignments":
        asns = list(
            Assignment.objects.filter(
                institution_id=inst_id, course_offering_id__in=offering_ids
            ).order_by("-due_at")[:50]
        )
        subs = {
            str(sb.assignment_id): sb
            for sb in AssignmentSubmission.objects.filter(
                institution_id=inst_id, student_user_id=uid
            )
        }
        return {
            "page_title": "Assignments and Submissions",
            "subtitle": "Pending coursework and submission status.",
            "sections": [
                table_spec(
                    "Assignments",
                    ["ID", "Title", "Due Date", "Max Marks", "Status", "Marks Awarded"],
                    [
                        [
                            str(a.id)[:8],
                            a.title,
                            fmt_date(a.due_at),
                            str(a.max_marks),
                            "Submitted" if str(a.id) in subs else "Pending",
                            str(subs[str(a.id)].marks_awarded)
                            if str(a.id) in subs and subs[str(a.id)].marks_awarded is not None
                            else "-",
                        ]
                        for a in asns
                    ],
                )
            ],
            "forms": [
                form_spec(
                    "Submit Assignment",
                    "stu-assign-submit",
                    "/student?section=assignments",
                    [
                        {
                            "name": "assignment_id",
                            "label": "Assignment",
                            "type": "select",
                            "required": True,
                            "options": [f"{a.id}|{a.title}" for a in asns]
                            or ["none|No assignments"],
                        },
                        {
                            "name": "answer_text",
                            "label": "Submission Link / Answer",
                            "type": "textarea",
                            "required": True,
                        },
                    ],
                    "Submit Assignment",
                )
            ],
        }

    if sec == "exams":
        tab = subtab or "eligibility"
        subtabs = [
            {"slug": "eligibility", "label": "Eligibility"},
            {"slug": "hall-tickets", "label": "Hall Tickets"},
            {"slug": "requests", "label": "Revaluation & Requests"},
        ]
        cmap = course_map(inst_id)
        if tab == "hall-tickets":
            hts = list(
                HallTicket.objects.select_related("exam_session").filter(
                    institution_id=inst_id, student_user_id=uid
                )
            )
            sections = [
                table_spec(
                    "Issued Hall Tickets",
                    ["Ticket No", "Session", "Room", "Seat", "Issued Date"],
                    [
                        [
                            h.ticket_number,
                            h.exam_session.name,
                            h.room_code or "-",
                            h.seat_number or "-",
                            fmt_date(h.issued_at),
                        ]
                        for h in hts
                    ],
                )
            ]
        elif tab == "requests":
            revs = list(
                RevaluationRequest.objects.select_related("exam_session").filter(
                    institution_id=inst_id, student_user_id=uid
                )
            )
            marks_opts = [
                f"{m.id}|"
                + (
                    cmap[str(m.course_id)].code
                    if str(m.course_id) in cmap
                    else str(m.course_id)[:8]
                )
                + f" ({m.exam_session.code} — {m.total_marks} marks)"
                for m in ExamMarksEntry.objects.select_related("exam_session").filter(
                    institution_id=inst_id, student_user_id=uid
                )[:20]
            ]
            sections = [
                table_spec(
                    "Revaluation Requests",
                    ["Session", "Reason", "Revised Marks", "Status"],
                    [
                        [
                            rv.exam_session.name,
                            rv.reason,
                            str(rv.revised_external_marks or "-"),
                            rv.status,
                        ]
                        for rv in revs
                    ],
                )
            ]
            return {
                "page_title": "Examination Management",
                "subtitle": "Exam schedules, eligibility, hall tickets, and revaluation requests.",
                "subtabs": subtabs,
                "active_subtab": tab,
                "sections": sections,
                "forms": [
                    form_spec(
                        "Apply for Revaluation",
                        "stu-reval",
                        "/student?section=exams&tab=requests",
                        [
                            {
                                "name": "marks_entry_id",
                                "label": "Marks Record",
                                "type": "select",
                                "required": True,
                                "options": marks_opts or ["none|No marks published yet"],
                            },
                            {
                                "name": "reason",
                                "label": "Revaluation Reason",
                                "type": "textarea",
                                "required": True,
                            },
                        ],
                        "Submit Revaluation",
                    )
                ],
            }
        else:
            eligs = list(
                ExamEligibility.objects.select_related("exam_session").filter(
                    institution_id=inst_id, student_user_id=uid
                )
            )
            scheds = list(
                ExamSchedule.objects.select_related("exam_session").filter(institution_id=inst_id)[
                    :20
                ]
            )
            ex_regs = list(
                ExamRegistration.objects.select_related("exam_session").filter(
                    institution_id=inst_id, student_user_id=uid
                )[:20]
            )
            sched_opts = [
                f"{sc.id}|"
                + f"{sc.exam_session.code} — "
                + (
                    cmap[str(sc.course_id)].code
                    if str(sc.course_id) in cmap
                    else str(sc.course_id)[:8]
                )
                for sc in scheds
            ]
            sections = [
                table_spec(
                    "Exam Eligibility Status",
                    ["Session", "Course", "Attendance %", "Fee Cleared", "Eligible"],
                    [
                        [
                            el.exam_session.name,
                            cmap[str(el.course_id)].code
                            if str(el.course_id) in cmap
                            else str(el.course_id)[:8],
                            f"{el.attendance_percent}%",
                            "Yes" if el.fee_cleared else "No",
                            "Eligible" if el.is_eligible else "Not Eligible",
                        ]
                        for el in eligs
                    ],
                ),
                table_spec(
                    "My Exam Registrations",
                    ["Session", "Course", "Type", "Fee Cleared", "Status"],
                    [
                        [
                            er.exam_session.code,
                            cmap[str(er.course_id)].code if str(er.course_id) in cmap else "-",
                            er.exam_type,
                            "Yes" if er.fee_cleared else "Pending",
                            er.status,
                        ]
                        for er in ex_regs
                    ],
                ),
                table_spec(
                    "Upcoming Exam Schedule",
                    ["Session", "Course", "Date", "Slot"],
                    [
                        [
                            sc.exam_session.name,
                            cmap[str(sc.course_id)].code if str(sc.course_id) in cmap else "-",
                            fmt_date(sc.exam_date),
                            f"{fmt_time(sc.start_time)}-{fmt_time(sc.end_time)}",
                        ]
                        for sc in scheds
                    ],
                ),
            ]
            return {
                "page_title": "Examination Management",
                "subtitle": "Exam schedules, eligibility, hall tickets, and revaluation requests.",
                "subtabs": subtabs,
                "active_subtab": tab,
                "sections": sections,
                "forms": [
                    form_spec(
                        "Register for Examination",
                        "stu-exam-reg",
                        "/student?section=exams",
                        [
                            {
                                "name": "schedule_id",
                                "label": "Exam Paper",
                                "type": "select",
                                "required": True,
                                "options": sched_opts or ["none|No exam papers scheduled"],
                            },
                            {
                                "name": "exam_type",
                                "label": "Registration Type",
                                "type": "select",
                                "required": True,
                                "options": ["REGULAR", "ARREAR", "SUPPLEMENTARY"],
                            },
                        ],
                        "Register for Exam",
                    )
                ],
            }
        return {
            "page_title": "Examination Management",
            "subtitle": "Exam schedules, eligibility, hall tickets, and revaluation requests.",
            "subtabs": subtabs,
            "active_subtab": tab,
            "sections": sections,
        }

    if sec == "results":
        res = list(
            StudentSemesterResult.objects.select_related("exam_session")
            .filter(institution_id=inst_id, student_user_id=uid)
            .order_by("-published_at")[:20]
        )
        return {
            "page_title": "Results and Marks",
            "subtitle": "Official published semester results.",
            "sections": [
                table_spec(
                    "Semester Summary",
                    ["Session", "Credits", "SGPA", "CGPA", "Result"],
                    [
                        [
                            r.exam_session.name,
                            str(r.earned_credits),
                            str(r.sgpa),
                            str(r.cgpa),
                            r.result_status,
                        ]
                        for r in res
                    ],
                )
            ],
        }

    if sec == "fees":
        invs = list(
            FeeInvoice.objects.filter(institution_id=inst_id, student_user_id=uid).order_by(
                "-due_date"
            )[:30]
        )
        txns = list(
            PaymentTransaction.objects.select_related("invoice")
            .filter(institution_id=inst_id, invoice__student_user_id=uid)
            .order_by("-paid_at")[:20]
        )
        pending_invs = [i for i in invs if str(i.status).upper() != "PAID"]
        forms = []
        if pending_invs:
            forms.append(
                form_spec(
                    "Pay Fee Invoice",
                    "stu-fee-pay",
                    "/student?section=fees",
                    [
                        {
                            "name": "fee_id",
                            "label": "Invoice",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{i.id}|{i.invoice_number}"
                                + f" ({fmt_money(i.total_amount - i.paid_amount)})"
                                for i in pending_invs
                            ],
                        },
                        {
                            "name": "payment_method",
                            "label": "Method",
                            "type": "select",
                            "required": True,
                            "options": ["UPI", "NetBanking", "Card"],
                        },
                    ],
                    "Pay Now",
                )
            )
        return {
            "page_title": "Fees and Payments",
            "subtitle": "Student fee invoices and payment receipts.",
            "sections": [
                table_spec(
                    "Fee Invoices",
                    ["Invoice", "Total", "Paid", "Due Date", "Status"],
                    [
                        [
                            i.invoice_number,
                            fmt_money(i.total_amount),
                            fmt_money(i.paid_amount),
                            fmt_date(i.due_date),
                            i.status,
                        ]
                        for i in invs
                    ],
                ),
                table_spec(
                    "Payment Receipts",
                    ["Invoice", "Gateway", "Amount", "Date", "Status"],
                    [
                        [
                            t.invoice.invoice_number,
                            t.gateway,
                            fmt_money(t.amount),
                            fmt_date(t.paid_at),
                            t.status,
                        ]
                        for t in txns
                    ],
                ),
            ],
            "forms": forms,
        }

    if sec == "placements":
        drives = list(
            PlacementDrive.objects.select_related("employer")
            .filter(institution_id=inst_id)
            .order_by("-drive_date")[:20]
        )
        apps = list(
            DriveApplication.objects.select_related("drive").filter(
                institution_id=inst_id, student_user_id=uid
            )[:20]
        )
        open_drives = [f"{d.id}|{d.employer.name} — {d.title}" for d in drives if d.is_open]
        return {
            "page_title": "Placements & Internships",
            "subtitle": "Campus drives and your applications.",
            "sections": [
                table_spec(
                    "Open Placement Drives",
                    ["Company", "Role", "CTC (LPA)", "Min CGPA", "Date", "Status"],
                    [
                        [
                            d.employer.name,
                            d.title,
                            str(d.ctc_lpa or "-"),
                            str(d.min_cgpa),
                            fmt_date(d.drive_date),
                            "Open" if d.is_open else "Closed",
                        ]
                        for d in drives
                    ],
                ),
                table_spec(
                    "My Applications",
                    ["Drive", "CGPA Snapshot", "Status"],
                    [[a.drive.title, str(a.cgpa_snapshot or "-"), a.status] for a in apps],
                ),
            ],
            "forms": [
                form_spec(
                    "Apply for Campus Placement Drive",
                    "stu-apply-drive",
                    "/student?section=placements",
                    [
                        {
                            "name": "drive_id",
                            "label": "Open Drive",
                            "type": "select",
                            "required": True,
                            "options": open_drives or ["none|No open drives right now"],
                        }
                    ],
                    "Apply Now",
                )
            ],
        }

    if sec == "welfare":
        wapps = list(
            WelfareApplication.objects.filter(institution_id=inst_id, student_user_id=uid)[:20]
        )
        return {
            "page_title": "Student Welfare & Scholarships",
            "subtitle": "Scholarship and financial aid applications.",
            "sections": [
                table_spec(
                    "My Welfare Applications",
                    ["Scheme", "Amount Requested", "Status"],
                    [[w.scheme_name, fmt_money(w.amount_requested), w.status] for w in wapps],
                ),
            ],
            "forms": [
                form_spec(
                    "Apply for Scholarship / Welfare Aid",
                    "stu-welfare",
                    "/student?section=welfare",
                    [
                        {
                            "name": "scheme_name",
                            "label": "Scholarship / Scheme",
                            "type": "select",
                            "required": True,
                            "options": [
                                "Merit-cum-Means Scholarship",
                                "First-Generation Tuition Aid",
                                "Sports Excellence Grant",
                                "Emergency Medical Financial Aid",
                            ],
                        },
                        {
                            "name": "amount_requested",
                            "label": "Amount Requested (INR)",
                            "type": "number",
                            "required": True,
                            "default": "15000",
                        },
                    ],
                    "Submit Aid Application",
                )
            ],
        }

    if sec == "graduation":
        clrs = list(GraduationClearance.objects.filter(institution_id=inst_id, student_user_id=uid))
        g_apps = list(
            GraduationApplication.objects.filter(institution_id=inst_id, student_user_id=uid)
        )
        certs = list(DegreeCertificate.objects.filter(institution_id=inst_id, student_user_id=uid))
        return {
            "page_title": "Graduation & Convocation",
            "subtitle": "Apply for graduation, track clearance, and download degrees.",
            "sections": [
                table_spec(
                    "Graduation Application",
                    ["Credits", "Clearance", "Status", "Remarks"],
                    [
                        [
                            "Passed" if g.credit_check_passed else "Pending",
                            "Passed" if g.clearance_passed else "Pending",
                            g.status,
                            g.remarks or "-",
                        ]
                        for g in g_apps
                    ],
                ),
                table_spec(
                    "Clearance Checklist",
                    ["Library", "Hostel", "Finance", "Lab", "Overall"],
                    [
                        [
                            "Yes" if c.library_cleared else "Pending",
                            "Yes" if c.hostel_cleared else "Pending",
                            "Yes" if c.finance_cleared else "Pending",
                            "Yes" if c.lab_cleared else "Pending",
                            "Cleared" if c.all_cleared else "In Progress",
                        ]
                        for c in clrs
                    ],
                ),
                table_spec(
                    "Degree Certificates",
                    ["Certificate No", "Programme", "CGPA", "Class", "Issued"],
                    [
                        [
                            dc.certificate_number,
                            dc.programme_name,
                            str(dc.cgpa),
                            dc.award_class,
                            fmt_date(dc.issued_at),
                        ]
                        for dc in certs
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Apply for Graduation & No-Dues Clearance",
                    "stu-grad-apply",
                    "/student?section=graduation",
                    [
                        {
                            "name": "remarks",
                            "label": "Convocation Remarks / Gown Size",
                            "type": "text",
                            "required": False,
                            "default": "Attending convocation in person",
                        }
                    ],
                    "Submit Graduation Application",
                )
            ],
        }

    if sec == "transport":
        passes = list(
            TransportPass.objects.select_related("route").filter(
                institution_id=inst_id, student_user_id=uid
            )
        )
        routes = list(TransportRoute.objects.filter(institution_id=inst_id)[:25])
        return {
            "page_title": "Transport Management",
            "subtitle": "Your bus pass and campus transport routes.",
            "sections": [
                table_spec(
                    "My Transport Pass",
                    ["Route", "Vehicle", "Valid Until", "Status"],
                    [
                        [p.route.name, p.route.vehicle_number, fmt_date(p.valid_until), p.status]
                        for p in passes
                    ],
                ),
                table_spec(
                    "Campus Bus Routes",
                    ["Code", "Route Name", "Vehicle", "Occupied / Capacity"],
                    [
                        [r.route_code, r.name, r.vehicle_number, f"{r.occupied_seats}/{r.capacity}"]
                        for r in routes
                    ],
                ),
            ],
        }

    if sec == "hostel":
        allocs = list(
            HostelAllocation.objects.select_related("room").filter(
                institution_id=inst_id, student_user_id=uid
            )
        )
        return {
            "page_title": "Hostel Management",
            "subtitle": "Your hostel room allocation and status.",
            "sections": [
                table_spec(
                    "Room Allocation",
                    ["Hostel", "Room No", "Allocated Date", "Status"],
                    [
                        [a.room.hostel_name, a.room.room_number, fmt_date(a.allocated_at), a.status]
                        for a in allocs
                    ],
                ),
            ],
        }

    if sec == "library":
        tab = subtab or "catalogue"
        subtabs = [
            {"slug": "catalogue", "label": "Book Catalogue"},
            {"slug": "issued", "label": "Issued Books"},
            {"slug": "reservations", "label": "Reservations"},
            {"slug": "no-dues", "label": "No-Dues Status"},
        ]
        books = list(LibraryBook.objects.filter(institution_id=inst_id).order_by("title")[:40])
        loans = list(
            LibraryLoan.objects.select_related("book").filter(
                institution_id=inst_id, borrower_user_id=uid
            )
        )
        if tab == "issued":
            sections = [
                table_spec(
                    "My Library Loans",
                    ["Book", "Issued", "Due Date", "Fine", "Status"],
                    [
                        [
                            ln.book.title,
                            fmt_date(ln.issued_at),
                            fmt_date(ln.due_date),
                            fmt_money(ln.fine_amount),
                            ln.status,
                        ]
                        for ln in loans
                    ],
                )
            ]
        elif tab == "reservations":
            ext = get_portal_ext(institution_obj(inst_id))
            res_list = [
                r
                for r in (ext.get("library_reservations") or [])
                if str(r.get("student_user_id")) == str(uid)
            ]
            sections = [
                table_spec(
                    "Book Reservations",
                    ["Book", "Notes", "Status"],
                    [
                        [
                            r.get("book_id", "-"),
                            r.get("librarian_remarks", "-"),
                            r.get("status", "Reserved"),
                        ]
                        for r in res_list
                    ],
                )
            ]
        elif tab == "no-dues":
            clrs = list(
                GraduationClearance.objects.filter(institution_id=inst_id, student_user_id=uid)
            )
            sections = [
                table_spec(
                    "Library No-Dues Clearance",
                    ["Library Cleared", "Finance Cleared", "Overall"],
                    [
                        [
                            "Cleared" if c.library_cleared else "Pending",
                            "Cleared" if c.finance_cleared else "Pending",
                            "Cleared" if c.all_cleared else "Pending",
                        ]
                        for c in clrs
                    ],
                )
            ]
        else:
            sections = [
                table_spec(
                    "Library Catalogue",
                    ["ISBN", "Title", "Author", "Available / Total"],
                    [
                        [b.isbn, b.title, b.author, f"{b.available_copies}/{b.total_copies}"]
                        for b in books
                    ],
                )
            ]
        return {
            "page_title": "Library Management",
            "subtitle": "Search library books, inspect issued loans, and reserve titles.",
            "subtabs": subtabs,
            "active_subtab": tab,
            "sections": sections,
            "forms": [
                form_spec(
                    "Reserve a Book",
                    "stu-lib-reserve",
                    "/student?section=library",
                    [
                        {
                            "name": "book_id",
                            "label": "Book",
                            "type": "select",
                            "required": True,
                            "options": [f"{b.isbn}|{b.title}" for b in books]
                            or ["BK-101|Reference Book"],
                        },
                        {
                            "name": "notes",
                            "label": "Collection Notes",
                            "type": "text",
                            "required": False,
                        },
                    ],
                    "Reserve Book",
                )
            ],
        }

    if sec == "certificates":
        ext = get_portal_ext(institution_obj(inst_id))
        certs = [
            c for c in (ext.get("student_certificates") or []) if str(c.get("user_id")) == str(uid)
        ]
        return {
            "page_title": "Certificates and Documents",
            "subtitle": "Request bonafide, study conduct, or transfer certificates.",
            "sections": [
                table_spec(
                    "Requested Certificates",
                    ["Ref", "Type", "Purpose", "Requested", "Status"],
                    [
                        [
                            c.get("id", "-"),
                            c.get("type", "-"),
                            c.get("purpose", "-"),
                            c.get("date", "-"),
                            c.get("status", "Pending"),
                        ]
                        for c in certs
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Request Certificate",
                    "stu-cert",
                    "/student?section=certificates",
                    [
                        {
                            "name": "type",
                            "label": "Certificate Type",
                            "type": "select",
                            "required": True,
                            "options": [
                                "Bonafide Certificate",
                                "Study Conduct Certificate",
                                "Transfer Certificate",
                            ],
                        },
                        {"name": "purpose", "label": "Purpose", "type": "text", "required": True},
                    ],
                    "Request Certificate",
                )
            ],
        }

    if sec == "leaves":
        db_leaves = list(
            StudentLeaveRequest.objects.filter(
                institution_id=inst_id, student_user_id=uid
            ).order_by("-created_at")[:30]
        )
        ext = get_portal_ext(institution_obj(inst_id))
        ext_leaves = [
            lv for lv in (ext.get("student_leaves") or []) if str(lv.get("user_id")) == str(uid)
        ]
        rows = [
            [
                str(lv.id)[:8],
                fmt_date(lv.from_date),
                fmt_date(lv.to_date),
                lv.reason,
                f"{lv.status}" + (f" ({lv.remarks})" if lv.remarks else ""),
            ]
            for lv in db_leaves
        ]
        rows.extend(
            [
                [
                    lv.get("id", "-"),
                    lv.get("from_date", "-"),
                    lv.get("to_date", "-"),
                    lv.get("reason", "-"),
                    lv.get("status", "Pending"),
                ]
                for lv in ext_leaves
            ]
        )
        return {
            "page_title": "Leave Management",
            "subtitle": "Apply for academic or medical leave.",
            "sections": [
                table_spec(
                    "My Leave Applications",
                    ["Ref", "From", "To", "Reason", "Status"],
                    rows,
                ),
            ],
            "forms": [
                form_spec(
                    "Apply for Leave",
                    "stu-leave",
                    "/student?section=leaves",
                    [
                        {
                            "name": "from_date",
                            "label": "From Date",
                            "type": "date",
                            "required": True,
                        },
                        {"name": "to_date", "label": "To Date", "type": "date", "required": True},
                        {"name": "reason", "label": "Reason", "type": "textarea", "required": True},
                    ],
                    "Submit Leave",
                )
            ],
        }

    if sec == "requests":
        tickets = list(
            GrievanceTicket.objects.filter(
                institution_id=inst_id, submitted_by_user_id=uid
            ).order_by("-created_at")[:30]
        )
        return {
            "page_title": "Requests and Complaints",
            "subtitle": "Submit and track live service requests.",
            "sections": [
                table_spec(
                    "My Requests",
                    ["Ticket", "Category", "Subject", "Created", "Status"],
                    [
                        [t.ticket_number, t.category, t.subject, fmt_date(t.created_at), t.status]
                        for t in tickets
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Submit Request / Complaint",
                    "stu-req",
                    "/student?section=requests",
                    [
                        {
                            "name": "category",
                            "label": "Category",
                            "type": "select",
                            "required": True,
                            "options": [
                                "Academic",
                                "Examination",
                                "Fees",
                                "Hostel",
                                "Transport",
                                "Library",
                                "General",
                            ],
                        },
                        {
                            "name": "description",
                            "label": "Description",
                            "type": "textarea",
                            "required": True,
                        },
                    ],
                    "Submit Request",
                )
            ],
        }

    if sec == "notifications":
        notes = list(
            NotificationMessage.objects.filter(
                institution_id=inst_id, recipient_user_id=uid
            ).order_by("-created_at")[:30]
        )
        circulars = list(
            Circular.objects.filter(institution_id=inst_id).order_by("-published_at")[:15]
        )
        return {
            "page_title": "Notifications",
            "subtitle": "Messages and institutional circulars addressed to you.",
            "sections": [
                table_spec(
                    "Inbox Notifications",
                    ["Date", "Channel", "Subject", "Status"],
                    [[fmt_date(n.created_at), n.channel, n.subject, n.status] for n in notes],
                ),
                table_spec(
                    "Circulars",
                    ["Date", "Title", "Category", "Status"],
                    [[fmt_date(c.published_at), c.title, c.category, c.status] for c in circulars],
                ),
            ],
        }

    if sec == "settings":
        return {
            "page_title": "Student Account Settings",
            "subtitle": "Portal account status and security links.",
            "custom_cards": [
                {
                    "title": "Security & Access",
                    "items": [
                        {"label": "Account Email", "value": user.email if user else "-"},
                        {
                            "label": "MFA Enabled",
                            "value": "Yes" if user and user.mfa_enabled else "No",
                        },
                        {"label": "Password Reset", "value": "Available via /password-reset"},
                    ],
                }
            ],
        }

    att_total = StudentAttendance.objects.filter(
        institution_id=inst_id, student_user_id=uid
    ).count()
    inv_count = FeeInvoice.objects.filter(institution_id=inst_id, student_user_id=uid).count()
    circulars = list(Circular.objects.filter(institution_id=inst_id).order_by("-published_at")[:10])
    return {
        "page_title": "Student Dashboard",
        "subtitle": "Your courses, attendance, fees, and notices.",
        "kpis": [
            {"label": "Registered Courses", "value": str(len(regs))},
            {"label": "Attendance Records", "value": str(att_total)},
            {"label": "Fee Invoices", "value": str(inv_count)},
            {"label": "Circulars", "value": str(len(circulars))},
        ],
        "sections": [
            table_spec(
                "Recent Institutional Circulars",
                ["Date", "Title", "Category", "Status"],
                [[fmt_date(c.published_at), c.title, c.category, c.status] for c in circulars],
            )
        ],
    }


def student_action(inst_id: UUID, uid: UUID, action: str, payload: dict[str, Any]) -> ActionResult:
    """Execute Student portal CSRF form submissions against ORM / tenant ext."""
    if action == "stu-req":
        category = str(payload.get("category") or "General").strip()
        desc = str(payload.get("description") or "").strip()
        if len(desc) < 5:
            return ActionResult(False, "Description must be at least 5 characters.")
        ticket = GrievanceTicket.objects.create(
            institution_id=inst_id,
            ticket_number=f"REQ-{uuid.uuid4().hex[:8].upper()}",
            submitted_by_user_id=uid,
            category=category,
            subject=category,
            description=desc,
        )
        return ActionResult(
            True, f"Request {ticket.ticket_number} submitted.", record_id=str(ticket.id)
        )

    if action == "stu-profile":
        phone = str(payload.get("phone") or "").strip()
        if len(phone) < 7:
            return ActionResult(False, "Enter a valid phone number.")
        User.objects.filter(id=uid).update(phone=phone)
        StudentRecord.objects.filter(institution_id=inst_id, user_id=uid).update(phone=phone)
        return ActionResult(True, "Contact phone updated.")

    if action == "stu-cert":
        ctype = str(payload.get("type") or "Bonafide Certificate").strip()
        purpose = str(payload.get("purpose") or "").strip()
        if len(purpose) < 3:
            return ActionResult(False, "Purpose must be at least 3 characters.")
        cid = f"CERT-{uuid.uuid4().hex[:6].upper()}"
        update_portal_ext(
            inst_id,
            lambda ext: ext.setdefault("student_certificates", []).append(
                {
                    "id": cid,
                    "user_id": str(uid),
                    "type": ctype,
                    "purpose": purpose,
                    "date": date.today().isoformat(),
                    "status": "Requested",
                }
            ),
        )
        return ActionResult(True, f"Certificate request {cid} submitted.", record_id=cid)

    if action == "stu-leave":
        from_d = str(payload.get("from_date") or "").strip()
        to_d = str(payload.get("to_date") or "").strip()
        reason = str(payload.get("reason") or "").strip()
        if not from_d or not to_d or len(reason) < 4:
            return ActionResult(False, "Dates and reason are required.")
        try:
            fd = date.fromisoformat(from_d[:10])
            td = date.fromisoformat(to_d[:10])
        except ValueError:
            return ActionResult(False, "Invalid leave dates.")
        lv = StudentLeaveRequest.objects.create(
            institution_id=inst_id,
            student_user_id=uid,
            from_date=fd,
            to_date=td,
            reason=reason,
            status="PENDING",
        )
        return ActionResult(True, "Leave request submitted to HOD.", record_id=str(lv.id))

    if action == "stu-exam-reg":
        sid = str(payload.get("schedule_id") or "").split("|", 1)[0].strip()
        if not sid or sid == "none":
            return ActionResult(False, "Select an exam paper.")
        sched = (
            ExamSchedule.objects.select_related("exam_session")
            .filter(institution_id=inst_id, id=UUID(sid))
            .first()
        )
        if sched is None:
            return ActionResult(False, "Exam schedule not found.")
        acct = StudentFeeAccount.objects.filter(institution_id=inst_id, student_user_id=uid).first()
        fee_ok = acct is None or acct.balance_due <= Decimal("0")
        reg, _ = ExamRegistration.objects.get_or_create(
            institution_id=inst_id,
            exam_session=sched.exam_session,
            student_user_id=uid,
            course_id=sched.course_id,
            defaults={
                "exam_type": str(payload.get("exam_type") or "REGULAR"),
                "fee_cleared": fee_ok,
                "status": "REGISTERED",
            },
        )
        return ActionResult(
            True, f"Registered for exam session {sched.exam_session.code}.", record_id=str(reg.id)
        )

    if action == "stu-reval":
        mid = str(payload.get("marks_entry_id") or "").split("|", 1)[0].strip()
        reason = str(payload.get("reason") or "").strip()
        if not mid or mid == "none" or len(reason) < 4:
            return ActionResult(False, "Select a marks entry and provide a reason.")
        entry = (
            ExamMarksEntry.objects.select_related("exam_session")
            .filter(institution_id=inst_id, id=UUID(mid), student_user_id=uid)
            .first()
        )
        if entry is None:
            return ActionResult(False, "Marks record not found.")
        rv = RevaluationRequest.objects.create(
            institution_id=inst_id,
            exam_session=entry.exam_session,
            marks_entry=entry,
            student_user_id=uid,
            reason=reason,
            status="PENDING",
        )
        return ActionResult(True, "Revaluation request submitted.", record_id=str(rv.id))

    if action == "stu-apply-drive":
        did = str(payload.get("drive_id") or "").split("|", 1)[0].strip()
        if not did or did == "none":
            return ActionResult(False, "Select an open placement drive.")
        drive = PlacementDrive.objects.filter(institution_id=inst_id, id=UUID(did)).first()
        if drive is None or not drive.is_open:
            return ActionResult(False, "Placement drive is closed or unavailable.")
        res = (
            StudentSemesterResult.objects.filter(institution_id=inst_id, student_user_id=uid)
            .order_by("-published_at")
            .first()
        )
        cgpa = res.cgpa if res else Decimal("8.00")
        if cgpa < drive.min_cgpa:
            return ActionResult(False, f"Minimum CGPA {drive.min_cgpa} required (yours: {cgpa}).")
        app, created = DriveApplication.objects.get_or_create(
            institution_id=inst_id,
            drive=drive,
            student_user_id=uid,
            defaults={"cgpa_snapshot": cgpa, "status": "APPLIED"},
        )
        msg = f"Applied to {drive.title}." if created else f"Already applied to {drive.title}."
        return ActionResult(True, msg, record_id=str(app.id))

    if action == "stu-welfare":
        scheme = str(payload.get("scheme_name") or "").strip()
        try:
            amt = Decimal(str(payload.get("amount_requested") or "0").strip())
        except Exception:
            amt = Decimal("0")
        if not scheme or amt <= 0:
            return ActionResult(False, "Scheme name and positive amount are required.")
        wapp = WelfareApplication.objects.create(
            institution_id=inst_id,
            student_user_id=uid,
            scheme_name=scheme,
            amount_requested=amt,
            status="SUBMITTED",
        )
        return ActionResult(
            True, f"Submitted welfare application for {scheme}.", record_id=str(wapp.id)
        )

    if action == "stu-grad-apply":
        rec = StudentRecord.objects.filter(institution_id=inst_id, user_id=uid).first()
        prog, _, _ = default_programme_and_year(inst_id)
        pid = rec.programme_id if rec and rec.programme_id else (prog.id if prog else None)
        if pid is None:
            return ActionResult(False, "No academic programme linked to your record.")
        with transaction.atomic():
            clr, _ = GraduationClearance.objects.get_or_create(
                institution_id=inst_id, student_user_id=uid
            )
            gapp, _ = GraduationApplication.objects.get_or_create(
                institution_id=inst_id,
                student_user_id=uid,
                defaults={
                    "programme_id": pid,
                    "credit_check_passed": True,
                    "clearance_passed": clr.all_cleared,
                    "status": "SUBMITTED",
                    "remarks": str(payload.get("remarks") or "").strip(),
                },
            )
        return ActionResult(
            True, "Graduation application and no-dues clearance initiated.", record_id=str(gapp.id)
        )

    if action == "stu-assign-submit":
        raw_id = str(payload.get("assignment_id") or "").split("|", 1)[0].strip()
        ans = str(payload.get("answer_text") or "").strip()
        if raw_id == "none" or not ans:
            return ActionResult(False, "Select an assignment and provide submission text/link.")
        sub, _ = AssignmentSubmission.objects.update_or_create(
            institution_id=inst_id,
            assignment_id=UUID(raw_id),
            student_user_id=uid,
            defaults={"submission_text": ans},
        )
        return ActionResult(True, "Assignment submitted successfully.", record_id=str(sub.id))

    if action == "stu-fee-pay":
        raw_id = str(payload.get("fee_id") or "").split("|", 1)[0].strip()
        method = str(payload.get("payment_method") or "UPI").strip()
        inv = (
            FeeInvoice.objects.select_related("fee_account")
            .filter(institution_id=inst_id, id=UUID(raw_id), student_user_id=uid)
            .first()
        )
        if inv is None:
            return ActionResult(False, "Fee invoice not found.")
        amt = inv.total_amount - inv.paid_amount
        if amt <= 0:
            return ActionResult(False, "Invoice is already paid.")
        with transaction.atomic():
            txn = PaymentTransaction.objects.create(
                institution_id=inst_id,
                invoice=inv,
                gateway=method,
                gateway_order_id=f"ORD-{uuid.uuid4().hex[:8].upper()}",
                gateway_payment_id=f"PAY-{uuid.uuid4().hex[:8].upper()}",
                amount=amt,
                status=PaymentTransaction.Status.SUCCESS,
                webhook_verified=True,
                paid_at=timezone.now(),
            )
            FeeReceipt.objects.create(
                institution_id=inst_id,
                receipt_number=f"RCPT-{uuid.uuid4().hex[:8].upper()}",
                payment=txn,
                invoice=inv,
                amount=amt,
            )
            inv.paid_amount = inv.total_amount
            inv.status = FeeInvoice.Status.PAID
            inv.save(update_fields=["paid_amount", "status", "updated_at"])
            if inv.fee_account:
                inv.fee_account.total_paid += amt
                inv.fee_account.balance_due = max(Decimal("0"), inv.fee_account.balance_due - amt)
                inv.fee_account.save(update_fields=["total_paid", "balance_due", "updated_at"])
        return ActionResult(
            True, f"Payment of {fmt_money(amt)} completed for {inv.invoice_number}."
        )

    if action == "stu-lib-reserve":
        bid = str(payload.get("book_id") or "").split("|", 1)[0].strip()
        notes = str(payload.get("notes") or "").strip()
        rid = f"RES-{uuid.uuid4().hex[:6].upper()}"
        update_portal_ext(
            inst_id,
            lambda ext: ext.setdefault("library_reservations", []).append(
                {
                    "id": rid,
                    "student_user_id": str(uid),
                    "book_id": bid,
                    "librarian_remarks": notes,
                    "status": "Reserved",
                    "expires_on": (date.today() + timedelta(days=3)).isoformat(),
                }
            ),
        )
        return ActionResult(True, f"Reserved book {bid} ({rid}).", record_id=rid)

    return ActionResult(False, f"Unsupported Student action '{action}'.")
