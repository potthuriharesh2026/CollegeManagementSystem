"""Faculty and HOD portal ORM section loaders and action handlers."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.utils import timezone

from apps.academic.models import Course, CourseOffering
from apps.accreditation.models import AccreditationMetric, EvidenceItem
from apps.admission.models import StudentRecord
from apps.campus_ops.models import HostelRoom, InventoryItem, Laboratory, TransportRoute
from apps.communication.models import Circular, NotificationMessage
from apps.examination.models import ExamMarksEntry, ExamSession, StudentSemesterResult
from apps.graduation.models import GraduationClearance
from apps.hr.models import Employee, LeaveRequest, LeaveType, Payslip
from apps.placement.models import (
    InternshipLog,
    PlacementDrive,
    PlacementOffer,
)
from apps.research.models import PatentRecord, Publication, ResearchGrant
from apps.student_dev.models import GrievanceTicket, MentoringLog
from apps.system.models import ApprovalRequest, Department, User
from apps.teaching.models import (
    Assignment,
    AssignmentSubmission,
    ClassSession,
    CourseMaterial,
    StudentAttendance,
    StudentLeaveRequest,
    TimetableSlot,
)
from apps.web.providers.base import ActionResult
from apps.web.providers.orm.helpers import (
    course_map,
    create_workflow_request,
    fmt_date,
    fmt_money,
    fmt_time,
    form_spec,
    offering_map,
    student_lookup,
    sync_graduation_clearance,
    table_spec,
    user_name_map,
)

DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _employee_payslips_view(inst_id: UUID, uid: UUID) -> dict[str, Any]:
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


def faculty_section(inst_id: UUID, uid: UUID, sec: str) -> dict[str, Any]:
    """Return real DB view-model for every Faculty portal section."""
    offerings = list(
        CourseOffering.objects.select_related("course").filter(
            institution_id=inst_id, faculty_user_id=uid
        )[:50]
    )
    if not offerings:
        offerings = list(
            CourseOffering.objects.select_related("course").filter(institution_id=inst_id)[:10]
        )
    offering_ids = [o.id for o in offerings]
    course_ids = [o.course_id for o in offerings]
    user = User.objects.filter(id=uid).first()
    emp = (
        Employee.objects.select_related("department")
        .filter(institution_id=inst_id, user_id=uid)
        .first()
    )
    umap = user_name_map(inst_id)
    slookup = student_lookup(inst_id)

    if sec == "profile":
        return {
            "page_title": "My Profile",
            "subtitle": "Faculty appointment details and contact info.",
            "custom_cards": [
                {
                    "title": "Faculty Profile",
                    "items": [
                        {
                            "label": "Name",
                            "value": (emp.full_name if emp else None)
                            or (user.full_name if user else "-"),
                        },
                        {"label": "Employee Code", "value": emp.employee_code if emp else "-"},
                        {
                            "label": "Department",
                            "value": emp.department.name if emp and emp.department else "-",
                        },
                        {"label": "Designation", "value": emp.designation if emp else "Faculty"},
                        {"label": "Email", "value": user.email if user else "-"},
                    ],
                }
            ],
            "forms": [
                form_spec(
                    "Update Contact Phone",
                    "fac-profile",
                    "/faculty?section=profile",
                    [{"name": "phone", "label": "Phone Number", "type": "text", "required": True}],
                    "Save Phone",
                )
            ],
        }

    if sec == "subjects":
        return {
            "page_title": "Assigned Subjects",
            "subtitle": "Active course offerings assigned to you.",
            "sections": [
                table_spec(
                    "Teaching Load",
                    ["Code", "Course", "Section", "Enrolled", "Capacity"],
                    [
                        [
                            o.course.code,
                            o.course.title,
                            o.section,
                            str(o.enrolled_count),
                            str(o.max_capacity),
                        ]
                        for o in offerings
                    ],
                )
            ],
        }

    if sec == "timetable":
        slots = list(
            TimetableSlot.objects.select_related("classroom")
            .filter(institution_id=inst_id, faculty_user_id=uid)
            .order_by("day_of_week", "start_time")
        )
        omap = offering_map(inst_id)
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
                    off.section if off else "-",
                    s.classroom.code if s.classroom else "-",
                ]
            )
        return {
            "page_title": "Teaching Timetable",
            "subtitle": "Weekly classes scheduled for your courses.",
            "sections": [
                table_spec("Class Slots", ["Day", "Time", "Course", "Section", "Room"], rows)
            ],
        }

    if sec == "attendance":
        sessions = list(
            ClassSession.objects.select_related("timetable_slot")
            .filter(institution_id=inst_id, conducted_by_id=uid)
            .order_by("-session_date")[:25]
        )
        students = list(
            StudentRecord.objects.filter(institution_id=inst_id, user_id__isnull=False)[:40]
        )
        return {
            "page_title": "Mark Attendance",
            "subtitle": "Record session attendance for students in your courses.",
            "sections": [
                table_spec(
                    "Recent Class Sessions",
                    ["Date", "Topic", "Start", "End"],
                    [
                        [
                            fmt_date(cs.session_date),
                            cs.topic or "-",
                            fmt_time(cs.timetable_slot.start_time) if cs.timetable_slot else "-",
                            fmt_time(cs.timetable_slot.end_time) if cs.timetable_slot else "-",
                        ]
                        for cs in sessions
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Mark Student Attendance",
                    "fac-attendance",
                    "/faculty?section=attendance",
                    [
                        {
                            "name": "offering_id",
                            "label": "Course Offering",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{o.id}|{o.course.code} (Sec {o.section})" for o in offerings
                            ]
                            or ["none|No offerings"],
                        },
                        {
                            "name": "student_user_id",
                            "label": "Student",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{s.user_id}|{s.roll_number} - {s.full_name}" for s in students
                            ]
                            or ["none|No students"],
                        },
                        {"name": "date", "label": "Session Date", "type": "date", "required": True},
                        {
                            "name": "status",
                            "label": "Status",
                            "type": "select",
                            "required": True,
                            "options": ["PRESENT", "ABSENT", "LATE"],
                        },
                    ],
                    "Record Attendance",
                )
            ],
        }

    if sec == "assignments":
        asns = list(
            Assignment.objects.filter(
                institution_id=inst_id, course_offering_id__in=offering_ids
            ).order_by("-due_at")[:30]
        )
        subs = list(
            AssignmentSubmission.objects.select_related("assignment")
            .filter(institution_id=inst_id, assignment_id__in=[a.id for a in asns])
            .order_by("-submitted_at")[:30]
        )
        return {
            "page_title": "Assignments & Evaluation",
            "subtitle": "Publish assignments and inspect student submissions.",
            "sections": [
                table_spec(
                    "Published Assignments",
                    ["Title", "Due Date", "Max Marks"],
                    [[a.title, fmt_date(a.due_at), str(a.max_marks)] for a in asns],
                ),
                table_spec(
                    "Student Submissions",
                    ["Assignment", "Student", "Submitted", "Marks", "Feedback"],
                    [
                        [
                            sb.assignment.title,
                            slookup[str(sb.student_user_id)].full_name
                            if str(sb.student_user_id) in slookup
                            else umap.get(str(sb.student_user_id), "-"),
                            fmt_date(sb.submitted_at),
                            str(sb.marks_awarded or "-"),
                            sb.feedback or "-",
                        ]
                        for sb in subs
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Create Assignment",
                    "fac-assignment",
                    "/faculty?section=assignments",
                    [
                        {
                            "name": "offering_id",
                            "label": "Course Offering",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{o.id}|{o.course.code} (Sec {o.section})" for o in offerings
                            ]
                            or ["none|No offerings"],
                        },
                        {
                            "name": "title",
                            "label": "Assignment Title",
                            "type": "text",
                            "required": True,
                        },
                        {"name": "due_date", "label": "Due Date", "type": "date", "required": True},
                        {
                            "name": "max_marks",
                            "label": "Max Marks",
                            "type": "number",
                            "required": True,
                        },
                    ],
                    "Publish Assignment",
                )
            ],
        }

    if sec == "materials":
        mats = list(
            CourseMaterial.objects.filter(
                institution_id=inst_id, course_offering_id__in=offering_ids
            ).order_by("-created_at")[:30]
        )
        return {
            "page_title": "Study Materials & Quizzes",
            "subtitle": "Upload lecture notes and reference links.",
            "sections": [
                table_spec(
                    "Uploaded Materials",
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
                ),
            ],
            "forms": [
                form_spec(
                    "Upload Study Material",
                    "fac-material",
                    "/faculty?section=materials",
                    [
                        {
                            "name": "offering_id",
                            "label": "Course Offering",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{o.id}|{o.course.code} (Sec {o.section})" for o in offerings
                            ]
                            or ["none|No offerings"],
                        },
                        {"name": "title", "label": "Title", "type": "text", "required": True},
                        {
                            "name": "external_url",
                            "label": "Resource Link (optional)",
                            "type": "text",
                            "required": False,
                        },
                        {
                            "name": "description",
                            "label": "Notes",
                            "type": "textarea",
                            "required": False,
                        },
                    ],
                    "Add Material",
                )
            ],
        }

    if sec == "marks":
        cmap = course_map(inst_id)
        marks = list(
            ExamMarksEntry.objects.select_related("exam_session")
            .filter(institution_id=inst_id, course_id__in=course_ids)
            .order_by("-updated_at")[:40]
        )
        students = list(
            StudentRecord.objects.filter(institution_id=inst_id, user_id__isnull=False)[:40]
        )
        return {
            "page_title": "Internal Marks",
            "subtitle": "Record internal assessment scores for your subjects.",
            "sections": [
                table_spec(
                    "Marks Ledger",
                    ["Session", "Course", "Student", "Internal", "Total", "Passed"],
                    [
                        [
                            mk.exam_session.name,
                            cmap[str(mk.course_id)].code if str(mk.course_id) in cmap else "-",
                            slookup[str(mk.student_user_id)].roll_number
                            if str(mk.student_user_id) in slookup
                            else "-",
                            str(mk.internal_marks),
                            str(mk.total_marks),
                            "Pass" if mk.passed else "Fail",
                        ]
                        for mk in marks
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Enter Internal Marks",
                    "fac-marks",
                    "/faculty?section=marks",
                    [
                        {
                            "name": "course_id",
                            "label": "Course",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{o.course_id}|{o.course.code} - {o.course.title}"
                                for o in offerings
                            ]
                            or ["none|No course"],
                        },
                        {
                            "name": "student_user_id",
                            "label": "Student",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{s.user_id}|{s.roll_number} - {s.full_name}" for s in students
                            ]
                            or ["none|No students"],
                        },
                        {
                            "name": "internal_marks",
                            "label": "Internal Marks",
                            "type": "number",
                            "required": True,
                        },
                    ],
                    "Save Marks",
                )
            ],
        }

    if sec == "mentoring":
        logs = list(
            MentoringLog.objects.filter(institution_id=inst_id, mentor_user_id=uid).order_by(
                "-meeting_date"
            )[:30]
        )
        students = list(
            StudentRecord.objects.filter(institution_id=inst_id, user_id__isnull=False)[:40]
        )
        return {
            "page_title": "Student Mentoring",
            "subtitle": "Mentee advising logs and follow-up actions.",
            "sections": [
                table_spec(
                    "Mentoring Sessions",
                    ["Date", "Student", "Summary", "Action Items"],
                    [
                        [
                            fmt_date(lg.meeting_date),
                            slookup[str(lg.student_user_id)].full_name
                            if str(lg.student_user_id) in slookup
                            else umap.get(str(lg.student_user_id), "-"),
                            lg.summary,
                            lg.action_items or "-",
                        ]
                        for lg in logs
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Log Mentoring Session",
                    "fac-mentoring",
                    "/faculty?section=mentoring",
                    [
                        {
                            "name": "student_user_id",
                            "label": "Mentee",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{s.user_id}|{s.roll_number} - {s.full_name}" for s in students
                            ]
                            or ["none|No students"],
                        },
                        {
                            "name": "summary",
                            "label": "Discussion Summary",
                            "type": "textarea",
                            "required": True,
                        },
                        {
                            "name": "action_items",
                            "label": "Action Items",
                            "type": "text",
                            "required": False,
                        },
                    ],
                    "Log Session",
                )
            ],
        }

    if sec == "research":
        pubs = list(
            Publication.objects.filter(institution_id=inst_id).order_by("-publication_year")[:20]
        )
        grants = list(ResearchGrant.objects.filter(institution_id=inst_id)[:20])
        pats = list(PatentRecord.objects.filter(institution_id=inst_id)[:20])
        return {
            "page_title": "Research & Publications",
            "subtitle": "Faculty publications, funded grants, and patents.",
            "sections": [
                table_spec(
                    "Publications",
                    ["Title", "Journal / Conf", "Indexing", "Year"],
                    [
                        [p.title, p.journal_or_conference, p.indexing, str(p.publication_year)]
                        for p in pubs
                    ],
                ),
                table_spec(
                    "Research Grants",
                    ["Code", "Title", "Agency", "Sanctioned", "Status"],
                    [
                        [
                            g.grant_code,
                            g.title,
                            g.funding_agency,
                            fmt_money(g.sanctioned_amount),
                            g.status,
                        ]
                        for g in grants
                    ],
                ),
                table_spec(
                    "Patents",
                    ["App No", "Title", "Filed", "Status"],
                    [
                        [pt.application_number, pt.title, fmt_date(pt.filing_date), pt.status]
                        for pt in pats
                    ],
                ),
            ],
        }

    if sec == "naac":
        evs = list(
            EvidenceItem.objects.select_related("metric__cycle").filter(institution_id=inst_id)[:30]
        )
        metrics = list(
            AccreditationMetric.objects.select_related("cycle").filter(institution_id=inst_id)[:20]
        )
        return {
            "page_title": "NAAC Contributions",
            "subtitle": "Submit documentary evidence for accreditation metrics.",
            "sections": [
                table_spec(
                    "Submitted Evidence",
                    ["Cycle", "Criterion", "Title", "Verified"],
                    [
                        [
                            e.metric.cycle.code,
                            e.metric.criterion_code,
                            e.title,
                            "Verified" if e.verified else "Pending",
                        ]
                        for e in evs
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Add NAAC Evidence",
                    "fac-naac",
                    "/faculty?section=naac",
                    [
                        {
                            "name": "metric_id",
                            "label": "Metric",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{m.id}|{m.cycle.code} · {m.criterion_code}" for m in metrics
                            ]
                            or ["none|No metrics"],
                        },
                        {
                            "name": "title",
                            "label": "Evidence Title",
                            "type": "text",
                            "required": True,
                        },
                    ],
                    "Submit Evidence",
                )
            ],
        }

    if sec == "leaves":
        leaves = (
            list(
                LeaveRequest.objects.filter(institution_id=inst_id, employee=emp).order_by(
                    "-created_at"
                )[:20]
            )
            if emp
            else []
        )
        ltypes = list(LeaveType.objects.filter(institution_id=inst_id))
        return {
            "page_title": "Leave Requests",
            "subtitle": "Apply for faculty leave and track HOD approval.",
            "sections": [
                table_spec(
                    "My Leave History",
                    ["From", "To", "Days", "Reason", "Status"],
                    [
                        [
                            fmt_date(lv.start_date),
                            fmt_date(lv.end_date),
                            str(lv.days_count),
                            lv.reason,
                            lv.status,
                        ]
                        for lv in leaves
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Apply for Leave",
                    "fac-leave",
                    "/faculty?section=leaves",
                    [
                        {
                            "name": "leave_type_id",
                            "label": "Leave Type",
                            "type": "select",
                            "required": True,
                            "options": [f"{lt.id}|{lt.name}" for lt in ltypes]
                            or ["none|Casual Leave"],
                        },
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

    if sec == "payslips":
        return _employee_payslips_view(inst_id, uid)

    if sec == "notifications":
        notes = list(
            NotificationMessage.objects.filter(
                institution_id=inst_id, recipient_user_id=uid
            ).order_by("-created_at")[:20]
        )
        circulars = list(
            Circular.objects.filter(institution_id=inst_id).order_by("-published_at")[:20]
        )
        return {
            "page_title": "Notifications",
            "subtitle": "Faculty inbox and official circulars.",
            "sections": [
                table_spec(
                    "Messages",
                    ["Date", "Subject", "Status"],
                    [[fmt_date(n.created_at), n.subject, n.status] for n in notes],
                ),
                table_spec(
                    "Circulars",
                    ["Date", "Title", "Category", "Status"],
                    [[fmt_date(c.published_at), c.title, c.category, c.status] for c in circulars],
                ),
            ],
        }

    sessions = ClassSession.objects.filter(institution_id=inst_id, conducted_by_id=uid).count()
    return {
        "page_title": "Faculty Dashboard",
        "subtitle": "Your teaching load, sessions, and assigned courses.",
        "kpis": [
            {"label": "Assigned Offerings", "value": str(len(offerings))},
            {"label": "Sessions Conducted", "value": str(sessions)},
        ],
        "sections": [
            table_spec(
                "Assigned Courses",
                ["Code", "Title", "Section", "Enrolled"],
                [
                    [o.course.code, o.course.title, o.section, str(o.enrolled_count)]
                    for o in offerings
                ],
            )
        ],
    }


def faculty_action(inst_id: UUID, uid: UUID, action: str, payload: dict[str, Any]) -> ActionResult:
    """Execute Faculty CSRF form submissions against ORM models."""
    if action == "fac-profile":
        phone = str(payload.get("phone") or "").strip()
        if len(phone) < 7:
            return ActionResult(False, "Enter a valid phone number.")
        User.objects.filter(id=uid).update(phone=phone)
        return ActionResult(True, "Faculty contact phone updated.")

    if action == "fac-assignment":
        oid = str(payload.get("offering_id") or "").split("|", 1)[0].strip()
        title = str(payload.get("title") or "").strip()
        due_str = str(payload.get("due_date") or "").strip()
        max_marks = int(payload.get("max_marks") or 20)
        if oid == "none" or len(title) < 3 or not due_str:
            return ActionResult(False, "Offering, title, and due date are required.")
        asn = Assignment.objects.create(
            institution_id=inst_id,
            course_offering_id=UUID(oid),
            title=title,
            due_at=timezone.now().replace(
                year=int(due_str[:4]), month=int(due_str[5:7]), day=int(due_str[8:10])
            ),
            max_marks=Decimal(str(max_marks)),
            created_by_id=uid,
        )
        return ActionResult(True, f"Assignment '{asn.title}' published.", record_id=str(asn.id))

    if action == "fac-material":
        oid = str(payload.get("offering_id") or "").split("|", 1)[0].strip()
        title = str(payload.get("title") or "").strip()
        if oid == "none" or len(title) < 3:
            return ActionResult(False, "Offering and material title are required.")
        mat = CourseMaterial.objects.create(
            institution_id=inst_id,
            course_offering_id=UUID(oid),
            title=title,
            description=str(payload.get("description") or "").strip(),
            external_url=str(payload.get("external_url") or "").strip(),
            uploaded_by_id=uid,
        )
        return ActionResult(True, f"Study material '{mat.title}' uploaded.", record_id=str(mat.id))

    if action == "fac-attendance":
        oid = str(payload.get("offering_id") or "").split("|", 1)[0].strip()
        suid = str(payload.get("student_user_id") or "").split("|", 1)[0].strip()
        dt_str = str(payload.get("date") or date.today().isoformat()).strip()
        status_val = str(payload.get("status") or "PRESENT").strip()
        if oid == "none" or suid == "none":
            return ActionResult(False, "Course offering and student are required.")
        dt = date.fromisoformat(dt_str)
        cs, _ = ClassSession.objects.get_or_create(
            institution_id=inst_id,
            course_offering_id=UUID(oid),
            session_date=dt,
            start_time=timezone.datetime.strptime("09:00", "%H:%M").time(),
            defaults={
                "end_time": timezone.datetime.strptime("10:00", "%H:%M").time(),
                "conducted_by_id": uid,
            },
        )
        StudentAttendance.objects.update_or_create(
            institution_id=inst_id,
            class_session=cs,
            student_user_id=UUID(suid),
            defaults={"status": status_val, "marked_by_id": uid},
        )
        return ActionResult(True, f"Marked {status_val} on {dt_str}.")

    if action == "fac-marks":
        cid = str(payload.get("course_id") or "").split("|", 1)[0].strip()
        suid = str(payload.get("student_user_id") or "").split("|", 1)[0].strip()
        val = Decimal(str(payload.get("internal_marks") or 0))
        if cid == "none" or suid == "none":
            return ActionResult(False, "Course and student are required.")
        sess = ExamSession.objects.filter(institution_id=inst_id).first()
        if sess is None:
            return ActionResult(False, "No examination session configured.")
        ExamMarksEntry.objects.update_or_create(
            institution_id=inst_id,
            exam_session=sess,
            course_id=UUID(cid),
            student_user_id=UUID(suid),
            defaults={"internal_marks": val, "total_marks": val, "passed": val >= 16},
        )
        return ActionResult(True, f"Saved internal marks ({val}).")

    if action == "fac-mentoring":
        suid = str(payload.get("student_user_id") or "").split("|", 1)[0].strip()
        summary = str(payload.get("summary") or "").strip()
        if suid == "none" or len(summary) < 4:
            return ActionResult(False, "Mentee and discussion summary are required.")
        MentoringLog.objects.create(
            institution_id=inst_id,
            mentor_user_id=uid,
            student_user_id=UUID(suid),
            meeting_date=date.today(),
            summary=summary,
            action_items=str(payload.get("action_items") or "").strip(),
        )
        return ActionResult(True, "Mentoring note logged.")

    if action == "fac-naac":
        mid = str(payload.get("metric_id") or "").split("|", 1)[0].strip()
        title = str(payload.get("title") or "").strip()
        if mid == "none" or len(title) < 3:
            return ActionResult(False, "Metric and evidence title are required.")
        EvidenceItem.objects.create(
            institution_id=inst_id,
            metric_id=UUID(mid),
            document_id=uuid.uuid4(),
            title=title,
        )
        return ActionResult(True, f"NAAC evidence '{title}' submitted.")

    if action == "fac-leave":
        lt_id = str(payload.get("leave_type_id") or "").split("|", 1)[0].strip()
        fd = str(payload.get("from_date") or "").strip()
        td = str(payload.get("to_date") or "").strip()
        reason = str(payload.get("reason") or "").strip()
        emp = Employee.objects.filter(institution_id=inst_id, user_id=uid).first()
        if emp is None or lt_id == "none" or not fd or not td:
            return ActionResult(False, "Employee profile, leave type, and dates are required.")
        d1, d2 = date.fromisoformat(fd), date.fromisoformat(td)
        days = max(1, (d2 - d1).days + 1)
        lv = LeaveRequest.objects.create(
            institution_id=inst_id,
            employee=emp,
            leave_type_id=UUID(lt_id),
            start_date=d1,
            end_date=d2,
            days_count=Decimal(str(days)),
            reason=reason,
        )
        create_workflow_request(
            inst_id=inst_id,
            requested_by_id=uid,
            code="LEAVE-APR",
            name="Staff & Faculty Leave Approval",
            entity_type="LeaveRequest",
            entity_id=lv.id,
            title=f"Leave Request: {emp.full_name} ({days} days)",
            payload={"from_date": fd, "to_date": td, "reason": reason},
        )
        return ActionResult(True, "Leave request submitted to HOD.", record_id=str(lv.id))

    return ActionResult(False, f"Unsupported Faculty action '{action}'.")


def hod_section(inst_id: UUID, uid: UUID, sec: str) -> dict[str, Any]:
    """Return real DB view-model for every HOD portal section."""
    _ = uid
    umap = user_name_map(inst_id)
    slookup = student_lookup(inst_id)

    if sec == "faculty":
        emps = list(
            Employee.objects.select_related("department").filter(institution_id=inst_id)[:50]
        )
        return {
            "page_title": "Department Faculty",
            "subtitle": "Faculty and staff roster in your department.",
            "sections": [
                table_spec(
                    "Faculty Roster",
                    ["Code", "Name", "Department", "Designation", "Status"],
                    [
                        [
                            e.employee_code,
                            e.full_name,
                            e.department.name if e.department else "-",
                            e.designation,
                            e.status,
                        ]
                        for e in emps
                    ],
                )
            ],
        }

    if sec == "students":
        stus = list(
            StudentRecord.objects.filter(institution_id=inst_id).order_by("roll_number")[:60]
        )
        return {
            "page_title": "Department Students",
            "subtitle": "Enrolled students directory.",
            "sections": [
                table_spec(
                    "Students",
                    ["Roll No", "Full Name", "Semester", "Email", "Status"],
                    [
                        [
                            s.roll_number or s.admission_number,
                            s.full_name,
                            f"Sem {s.current_semester}",
                            s.email,
                            s.status,
                        ]
                        for s in stus
                    ],
                )
            ],
        }

    if sec == "academics":
        offs = list(
            CourseOffering.objects.select_related("course").filter(institution_id=inst_id)[:50]
        )
        return {
            "page_title": "Curriculum & Allocation",
            "subtitle": "Course offerings and faculty assignments.",
            "sections": [
                table_spec(
                    "Course Offerings",
                    ["Code", "Title", "Section", "Faculty", "Enrolled"],
                    [
                        [
                            o.course.code,
                            o.course.title,
                            o.section,
                            umap.get(str(o.faculty_user_id), "-"),
                            str(o.enrolled_count),
                        ]
                        for o in offs
                    ],
                )
            ],
        }

    if sec == "timetable":
        slots = list(
            TimetableSlot.objects.select_related("classroom")
            .filter(institution_id=inst_id)
            .order_by("day_of_week", "start_time")[:50]
        )
        omap = offering_map(inst_id)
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
                    off.section if off else "-",
                    s.classroom.code if s.classroom else "-",
                    umap.get(str(s.faculty_user_id), "-"),
                ]
            )
        return {
            "page_title": "Department Timetable",
            "subtitle": "Master weekly schedule across sections.",
            "sections": [
                table_spec(
                    "Timetable Slots",
                    ["Day", "Time", "Subject", "Section", "Room", "Faculty"],
                    rows,
                )
            ],
        }

    if sec == "attendance":
        atts = list(
            StudentAttendance.objects.select_related("class_session")
            .filter(institution_id=inst_id)
            .order_by("-class_session__session_date")[:40]
        )
        return {
            "page_title": "Attendance Monitoring",
            "subtitle": "Recent department attendance entries.",
            "sections": [
                table_spec(
                    "Attendance Log",
                    ["Date", "Student", "Topic", "Status"],
                    [
                        [
                            fmt_date(a.class_session.session_date),
                            slookup[str(a.student_user_id)].roll_number
                            if str(a.student_user_id) in slookup
                            else "-",
                            a.class_session.topic or "-",
                            a.status,
                        ]
                        for a in atts
                    ],
                )
            ],
        }

    if sec == "results":
        res = list(
            StudentSemesterResult.objects.select_related("exam_session")
            .filter(institution_id=inst_id)
            .order_by("-published_at")[:40]
        )
        return {
            "page_title": "Results Review",
            "subtitle": "Semester result summary across students.",
            "sections": [
                table_spec(
                    "Published Results",
                    ["Roll No", "Student", "Session", "SGPA", "CGPA", "Status"],
                    [
                        [
                            slookup[str(r.student_user_id)].roll_number
                            if str(r.student_user_id) in slookup
                            else "-",
                            slookup[str(r.student_user_id)].full_name
                            if str(r.student_user_id) in slookup
                            else "-",
                            r.exam_session.name,
                            str(r.sgpa),
                            str(r.cgpa),
                            r.result_status,
                        ]
                        for r in res
                    ],
                )
            ],
        }

    if sec == "approvals":
        leaves = list(
            LeaveRequest.objects.select_related("employee")
            .filter(institution_id=inst_id)
            .order_by("-created_at")[:30]
        )
        stu_leaves = list(
            StudentLeaveRequest.objects.filter(institution_id=inst_id).order_by("-created_at")[:30]
        )
        tks = list(
            GrievanceTicket.objects.filter(institution_id=inst_id).order_by("-created_at")[:30]
        )
        pending_lvs = [lv for lv in leaves if str(lv.status).upper() == "PENDING"]
        pending_stu = [sl for sl in stu_leaves if str(sl.status).upper() == "PENDING"]
        open_tks = [t for t in tks if str(t.status).upper() not in {"RESOLVED", "CLOSED"}]
        forms = []
        if pending_lvs:
            forms.append(
                form_spec(
                    "Decide Faculty Leave Request",
                    "hod-decide",
                    "/hod?section=approvals",
                    [
                        {
                            "name": "request_id",
                            "label": "Leave Request",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{lv.id}|{lv.employee.full_name} ({fmt_date(lv.start_date)})"
                                for lv in pending_lvs
                            ],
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
            )
        if pending_stu:
            forms.append(
                form_spec(
                    "Decide Student Leave Request",
                    "hod-stu-leave",
                    "/hod?section=approvals",
                    [
                        {
                            "name": "student_leave_id",
                            "label": "Student Leave",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{sl.id}|"
                                + (
                                    slookup[str(sl.student_user_id)].full_name
                                    if str(sl.student_user_id) in slookup
                                    else str(sl.student_user_id)[:8]
                                )
                                + f" ({fmt_date(sl.from_date)} to {fmt_date(sl.to_date)})"
                                for sl in pending_stu
                            ],
                        },
                        {
                            "name": "decision",
                            "label": "Decision",
                            "type": "select",
                            "required": True,
                            "options": ["APPROVED", "REJECTED"],
                        },
                        {"name": "remarks", "label": "Remarks", "type": "text", "required": False},
                    ],
                    "Update Student Leave",
                )
            )
        if open_tks:
            forms.append(
                form_spec(
                    "Resolve Student / Parent Request",
                    "hod-ticket-resolve",
                    "/hod?section=approvals",
                    [
                        {
                            "name": "ticket_id",
                            "label": "Open Ticket",
                            "type": "select",
                            "required": True,
                            "options": [
                                f"{t.id}|{t.ticket_number} — {t.subject}" for t in open_tks
                            ],
                        },
                        {
                            "name": "resolution_notes",
                            "label": "Resolution Notes",
                            "type": "textarea",
                            "required": True,
                        },
                    ],
                    "Resolve Ticket",
                )
            )
        return {
            "page_title": "Approvals & Leaves",
            "subtitle": "Faculty/student leave requests and student grievances.",
            "sections": [
                table_spec(
                    "Faculty & Staff Leave Requests",
                    ["Employee", "From", "To", "Days", "Reason", "Status"],
                    [
                        [
                            lv.employee.full_name,
                            fmt_date(lv.start_date),
                            fmt_date(lv.end_date),
                            str(lv.days_count),
                            lv.reason,
                            lv.status,
                        ]
                        for lv in leaves
                    ],
                ),
                table_spec(
                    "Student Leave Requests",
                    ["Student", "From", "To", "Reason", "Status"],
                    [
                        [
                            slookup[str(sl.student_user_id)].full_name
                            if str(sl.student_user_id) in slookup
                            else str(sl.student_user_id)[:8],
                            fmt_date(sl.from_date),
                            fmt_date(sl.to_date),
                            sl.reason,
                            sl.status,
                        ]
                        for sl in stu_leaves
                    ],
                ),
                table_spec(
                    "Student Requests & Grievances",
                    ["Ticket", "Category", "Subject", "Resolution", "Status"],
                    [
                        [
                            t.ticket_number,
                            t.category,
                            t.subject,
                            t.resolution_notes or "-",
                            t.status,
                        ]
                        for t in tks
                    ],
                ),
            ],
            "forms": forms,
        }

    if sec == "mentoring":
        logs = list(
            MentoringLog.objects.filter(institution_id=inst_id).order_by("-meeting_date")[:30]
        )
        return {
            "page_title": "Mentoring Overview",
            "subtitle": "Faculty mentor sessions with students.",
            "sections": [
                table_spec(
                    "Mentoring Logs",
                    ["Date", "Mentor", "Student", "Summary"],
                    [
                        [
                            fmt_date(lg.meeting_date),
                            umap.get(str(lg.mentor_user_id), "-"),
                            slookup[str(lg.student_user_id)].full_name
                            if str(lg.student_user_id) in slookup
                            else "-",
                            lg.summary,
                        ]
                        for lg in logs
                    ],
                )
            ],
        }

    if sec == "naac":
        evs = list(
            EvidenceItem.objects.select_related("metric__cycle").filter(institution_id=inst_id)[:30]
        )
        pending_evs = [e for e in evs if not e.verified]
        forms = []
        if pending_evs:
            forms.append(
                form_spec(
                    "Verify NAAC Evidence Item",
                    "hod-naac-decide",
                    "/hod?section=naac",
                    [
                        {
                            "name": "evidence_id",
                            "label": "Evidence Item",
                            "type": "select",
                            "required": True,
                            "options": [f"{e.id}|{e.title}" for e in pending_evs],
                        },
                        {
                            "name": "decision",
                            "label": "Decision",
                            "type": "select",
                            "required": True,
                            "options": ["Verified", "Rejected"],
                        },
                    ],
                    "Record Decision",
                )
            )
        return {
            "page_title": "NAAC Verification",
            "subtitle": "Verify department faculty accreditation evidence.",
            "sections": [
                table_spec(
                    "Evidence Queue",
                    ["Cycle", "Criterion", "Title", "Verified"],
                    [
                        [
                            e.metric.cycle.code,
                            e.metric.criterion_code,
                            e.title,
                            "Verified" if e.verified else "Pending",
                        ]
                        for e in evs
                    ],
                )
            ],
            "forms": forms,
        }

    if sec == "resources":
        labs = list(Laboratory.objects.filter(institution_id=inst_id)[:25])
        inv = list(InventoryItem.objects.filter(institution_id=inst_id)[:25])
        routes = list(TransportRoute.objects.filter(institution_id=inst_id)[:15])
        rooms = list(HostelRoom.objects.filter(institution_id=inst_id)[:15])
        return {
            "page_title": "Labs, Inventory & Facilities",
            "subtitle": "Department laboratories, equipment stock, transport & hostel summary.",
            "sections": [
                table_spec(
                    "Laboratories",
                    ["Code", "Name", "Capacity", "Active"],
                    [
                        [
                            lb.code,
                            lb.name,
                            str(lb.capacity),
                            "Active" if lb.is_active else "Inactive",
                        ]
                        for lb in labs
                    ],
                ),
                table_spec(
                    "Inventory",
                    ["SKU", "Item", "Lab", "Qty On Hand", "Reorder Level"],
                    [
                        [
                            it.sku,
                            it.name,
                            it.lab_name,
                            str(it.quantity_on_hand),
                            str(it.reorder_level),
                        ]
                        for it in inv
                    ],
                ),
                table_spec(
                    "Transport Overview",
                    ["Code", "Route", "Occupancy"],
                    [
                        [rt.route_code, rt.name, f"{rt.occupied_seats}/{rt.capacity}"]
                        for rt in routes
                    ],
                ),
                table_spec(
                    "Hostel Overview",
                    ["Hostel", "Room", "Occupancy"],
                    [
                        [rm.hostel_name, rm.room_number, f"{rm.occupied_count}/{rm.capacity}"]
                        for rm in rooms
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Approve Lab No-Dues Clearance",
                    "hod-lab-nodues",
                    "/hod?section=resources",
                    [
                        {
                            "name": "clearance_id",
                            "label": "Pending Lab Clearance",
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
                                    institution_id=inst_id, lab_cleared=False
                                )[:40]
                            ]
                            or ["none|All students lab-cleared"],
                        }
                    ],
                    "Grant Lab Clearance",
                )
            ],
        }

    if sec == "payslips":
        return _employee_payslips_view(inst_id, uid)

    if sec == "placements":
        slookup = student_lookup(inst_id)
        drives = list(
            PlacementDrive.objects.select_related("employer")
            .filter(institution_id=inst_id)
            .order_by("-drive_date")[:20]
        )
        offers = list(
            PlacementOffer.objects.select_related("application__drive__employer").filter(
                institution_id=inst_id
            )[:30]
        )
        internships = list(
            InternshipLog.objects.select_related("employer").filter(institution_id=inst_id)[:30]
        )
        return {
            "page_title": "Department Placements & Internships",
            "subtitle": "Campus recruitment drives, student offers, and internship tracking.",
            "sections": [
                table_spec(
                    "Active Placement Drives",
                    ["Employer", "Role", "Type", "Min CGPA", "CTC (LPA)", "Date", "Open"],
                    [
                        [
                            d.employer.name,
                            d.title,
                            d.drive_type,
                            str(d.min_cgpa),
                            str(d.ctc_lpa or "-"),
                            fmt_date(d.drive_date),
                            "Open" if d.is_open else "Closed",
                        ]
                        for d in drives
                    ],
                ),
                table_spec(
                    "Student Placement Offers",
                    ["Student", "Employer", "Role", "CTC (LPA)", "Accepted"],
                    [
                        [
                            slookup[str(o.application.student_user_id)].full_name
                            if str(o.application.student_user_id) in slookup
                            else "-",
                            o.application.drive.employer.name,
                            o.role_title,
                            str(o.ctc_lpa),
                            "Accepted" if o.accepted else "Pending",
                        ]
                        for o in offers
                    ],
                ),
                table_spec(
                    "Internship Logs",
                    ["Student", "Company", "Role", "Start", "End", "Completed"],
                    [
                        [
                            slookup[str(i.student_user_id)].full_name
                            if str(i.student_user_id) in slookup
                            else "-",
                            i.employer.name,
                            i.role_title,
                            fmt_date(i.start_date),
                            fmt_date(i.end_date),
                            "Yes" if i.completed else "Ongoing",
                        ]
                        for i in internships
                    ],
                ),
            ],
        }

    if sec == "notices":
        circs = list(Circular.objects.filter(institution_id=inst_id).order_by("-published_at")[:25])
        return {
            "page_title": "Department Notices",
            "subtitle": "Publish announcements to department faculty and students.",
            "sections": [
                table_spec(
                    "Published Notices",
                    ["Date", "Title", "Category", "Status"],
                    [[fmt_date(c.published_at), c.title, c.category, c.status] for c in circs],
                )
            ],
            "forms": [
                form_spec(
                    "Publish Department Notice",
                    "hod-notice",
                    "/hod?section=notices",
                    [
                        {"name": "title", "label": "Title", "type": "text", "required": True},
                        {
                            "name": "message",
                            "label": "Message",
                            "type": "textarea",
                            "required": True,
                        },
                    ],
                    "Publish Notice",
                )
            ],
        }

    depts = Department.objects.filter(institution_id=inst_id).count()
    courses = Course.objects.filter(institution_id=inst_id).count()
    stus = StudentRecord.objects.filter(institution_id=inst_id).count()
    emps = Employee.objects.filter(institution_id=inst_id).count()
    return {
        "page_title": "HOD Dashboard",
        "subtitle": "Departmental overview across faculty, students, courses, and approvals.",
        "kpis": [
            {"label": "Departments", "value": str(depts)},
            {"label": "Courses", "value": str(courses)},
            {"label": "Faculty / Staff", "value": str(emps)},
            {"label": "Students", "value": str(stus)},
        ],
        "sections": [],
    }


def hod_action(inst_id: UUID, uid: UUID, action: str, payload: dict[str, Any]) -> ActionResult:
    """Execute HOD approval and notice mutations against ORM."""
    if action == "hod-decide":
        rid = str(payload.get("request_id") or "").split("|", 1)[0].strip()
        dec = str(payload.get("decision") or "Approved").strip()
        lv = LeaveRequest.objects.filter(institution_id=inst_id, id=UUID(rid)).first()
        if lv is None:
            return ActionResult(False, "Leave request not found.")
        lv.status = (
            LeaveRequest.Status.APPROVED if dec == "Approved" else LeaveRequest.Status.REJECTED
        )
        lv.decided_by_id = uid
        lv.decided_at = timezone.now()
        lv.save(update_fields=["status", "decided_by_id", "decided_at", "updated_at"])
        ApprovalRequest.objects.filter(
            institution_id=inst_id, entity_type="LeaveRequest", entity_id=lv.id
        ).update(status=str(lv.status).upper(), decided_at=lv.decided_at)
        return ActionResult(True, f"Leave request {dec.lower()}.")

    if action == "hod-stu-leave":
        sl_id = str(payload.get("student_leave_id") or "").split("|", 1)[0].strip()
        dec = str(payload.get("decision") or "APPROVED").strip().upper()
        sl = StudentLeaveRequest.objects.filter(institution_id=inst_id, id=UUID(sl_id)).first()
        if sl is None:
            return ActionResult(False, "Student leave request not found.")
        sl.status = "APPROVED" if dec == "APPROVED" else "REJECTED"
        sl.decided_by_id = uid
        sl.remarks = str(payload.get("remarks") or "").strip()
        sl.save(update_fields=["status", "decided_by_id", "remarks", "updated_at"])
        return ActionResult(True, f"Student leave marked {sl.status}.", record_id=str(sl.id))

    if action == "hod-ticket-resolve":
        tid = str(payload.get("ticket_id") or "").split("|", 1)[0].strip()
        notes = str(payload.get("resolution_notes") or "").strip()
        tk = GrievanceTicket.objects.filter(institution_id=inst_id, id=UUID(tid)).first()
        if tk is None or not notes:
            return ActionResult(False, "Ticket and resolution notes are required.")
        tk.status = "RESOLVED"
        tk.resolution_notes = notes
        tk.resolved_at = timezone.now()
        tk.save(update_fields=["status", "resolution_notes", "resolved_at", "updated_at"])
        return ActionResult(True, f"Resolved ticket {tk.ticket_number}.", record_id=str(tk.id))

    if action == "hod-lab-nodues":
        cid = str(payload.get("clearance_id") or "").split("|", 1)[0].strip()
        if not cid or cid == "none":
            return ActionResult(False, "No pending lab clearance selected.")
        clr = GraduationClearance.objects.filter(institution_id=inst_id, id=UUID(cid)).first()
        if clr is None:
            return ActionResult(False, "Clearance record not found.")
        clr.lab_cleared = True
        sync_graduation_clearance(inst_id, clr)
        return ActionResult(True, "Laboratory no-dues clearance granted.", record_id=str(clr.id))

    if action == "hod-naac-decide":
        eid = str(payload.get("evidence_id") or "").split("|", 1)[0].strip()
        dec = str(payload.get("decision") or "Verified").strip()
        ev = EvidenceItem.objects.filter(institution_id=inst_id, id=UUID(eid)).first()
        if ev is None:
            return ActionResult(False, "Evidence item not found.")
        ev.verified = dec == "Verified"
        ev.verified_by_user_id = uid
        ev.save(update_fields=["verified", "verified_by_user_id", "updated_at"])
        return ActionResult(True, f"NAAC evidence marked {dec}.")

    if action == "hod-notice":
        title = str(payload.get("title") or "").strip()
        body = str(payload.get("message") or "").strip()
        if len(title) < 3 or len(body) < 4:
            return ActionResult(False, "Title and message are required.")
        c = Circular.objects.create(
            institution_id=inst_id,
            title=title,
            body=body,
            category="Department",
            status="published",
            published_at=timezone.now(),
            published_by_id=uid,
        )
        return ActionResult(True, f"Notice '{c.title}' published.", record_id=str(c.id))

    return ActionResult(False, f"Unsupported HOD action '{action}'.")
