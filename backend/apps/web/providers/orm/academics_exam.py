"""ORM section and action handlers for Academic Admin and Exam Controller portals."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import transaction

from apps.academic.models import (
    AcademicCalendarEvent,
    AcademicRegulation,
    AcademicYear,
    Course,
    CourseOffering,
    CourseRegistration,
    CurriculumCourse,
    ElectiveGroup,
    Programme,
    Semester,
    StudentProgression,
)
from apps.admission.models import (
    AdmissionApplication,
    AdmissionCycle,
    AdmissionOffer,
    SeatMatrix,
    StudentBatch,
    StudentRecord,
)
from apps.alumni.models import AlumniDonation, AlumniEvent, AlumniProfile
from apps.communication.models import Circular
from apps.examination.models import (
    AnswerSheetBundle,
    EvaluatorAssignment,
    ExamEligibility,
    ExamMarksEntry,
    ExamRegistration,
    ExamSchedule,
    ExamSession,
    HallTicket,
    InvigilatorAssignment,
    QuestionPaper,
    RevaluationRequest,
    StudentSemesterResult,
)
from apps.finance.models import StudentFeeAccount
from apps.graduation.models import (
    CertificateReissueRequest,
    ConvocationEvent,
    DegreeCertificate,
    GraduationApplication,
)
from apps.hr.models import Employee
from apps.placement.models import (
    DriveApplication,
    Employer,
    PlacementDrive,
    PlacementOffer,
)
from apps.student_dev.models import AntiRaggingIncident, GrievanceTicket
from apps.system.models import Department, Role, User, UserRoleAssignment
from apps.teaching.models import Classroom, TimetableSlot
from apps.web.providers.base import ActionResult
from apps.web.providers.orm.helpers import (
    fmt_date,
    fmt_time,
    form_spec,
    offering_map,
    student_lookup,
    table_spec,
    user_name_map,
)


def _split_opt(raw: Any) -> str:
    s = str(raw or "").strip()
    return s.split("|", 1)[0].strip() if "|" in s else s


def _safe_date(raw: Any, fallback: date | None = None) -> date | None:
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
# ACADEMIC ADMIN PORTAL (17 modules)
# ============================================================================


def academic_admin_section(inst_id: UUID, user_id: str, sec: str) -> dict[str, Any]:
    url = f"/academic-admin?section={sec}"
    depts = {str(d.id): d for d in Department.objects.filter(institution_id=inst_id)}
    progs = list(Programme.objects.filter(institution_id=inst_id).order_by("code"))
    prog_map = {str(p.id): p for p in progs}
    years = list(AcademicYear.objects.filter(institution_id=inst_id).order_by("-start_date"))
    sems = list(
        Semester.objects.select_related("academic_year")
        .filter(institution_id=inst_id)
        .order_by("-start_date")
    )
    courses = list(
        Course.objects.select_related("department").filter(institution_id=inst_id).order_by("code")
    )
    names = user_name_map(inst_id)

    prog_opts = [f"{p.id}|{p.code} — {p.name}" for p in progs]
    dept_opts = [f"{d.id}|{d.code} — {d.name}" for d in depts.values()]
    yr_opts = [f"{y.id}|{y.code} ({y.name})" for y in years]
    sem_opts = [f"{s.id}|{s.code} — {s.name}" for s in sems]
    course_opts = [f"{c.id}|{c.code} — {c.title}" for c in courses]

    if sec == "academic-years":
        rows = [
            [
                y.code,
                y.name,
                fmt_date(y.start_date),
                fmt_date(y.end_date),
                "Current" if y.is_current else ("Active" if y.is_active else "Inactive"),
            ]
            for y in years
        ]
        return {
            "page_title": "Academic Years",
            "subtitle": "Manage institution academic calendar years and active cycle.",
            "sections": [
                table_spec(
                    "Academic Years", ["Code", "Title", "Start Date", "End Date", "Status"], rows
                )
            ],
            "forms": [
                form_spec(
                    "Create Academic Year",
                    "acad-year",
                    url,
                    [
                        {
                            "name": "code",
                            "label": "Year Code",
                            "type": "text",
                            "required": True,
                            "placeholder": "AY2026-27",
                        },
                        {
                            "name": "name",
                            "label": "Name",
                            "type": "text",
                            "required": True,
                            "placeholder": "Academic Year 2026-27",
                        },
                        {
                            "name": "start_date",
                            "label": "Start Date",
                            "type": "date",
                            "required": True,
                        },
                        {"name": "end_date", "label": "End Date", "type": "date", "required": True},
                    ],
                    "Save Academic Year",
                )
            ],
        }

    if sec == "courses":
        rows = [
            [
                p.code,
                p.name,
                p.degree_level,
                depts[str(p.department_id)].code
                if p.department_id and str(p.department_id) in depts
                else "-",
                f"{p.duration_years} yrs / {p.total_semesters} sems",
                f"{p.total_credits_required}",
                "Active" if p.is_active else "Inactive",
            ]
            for p in progs
        ]
        return {
            "page_title": "Courses / Programmes",
            "subtitle": "Degree programmes, credit totals, and semester durations.",
            "sections": [
                table_spec(
                    "Programmes",
                    [
                        "Code",
                        "Programme Name",
                        "Level",
                        "Department",
                        "Duration",
                        "Credits Required",
                        "Status",
                    ],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Create Programme",
                    "acad-prog",
                    url,
                    [
                        {
                            "name": "code",
                            "label": "Programme Code",
                            "type": "text",
                            "required": True,
                            "placeholder": "BTECH-AI",
                        },
                        {
                            "name": "name",
                            "label": "Programme Name",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "degree_level",
                            "label": "Degree Level",
                            "type": "select",
                            "required": True,
                            "options": ["UG", "PG", "DIPLOMA", "PHD"],
                        },
                        {
                            "name": "department_id",
                            "label": "Department",
                            "type": "select",
                            "required": True,
                            "options": dept_opts or ["NONE|No department"],
                        },
                        {
                            "name": "duration_years",
                            "label": "Duration (Years)",
                            "type": "number",
                            "required": True,
                            "default": "4",
                        },
                        {
                            "name": "total_credits_required",
                            "label": "Total Credits",
                            "type": "number",
                            "required": True,
                            "default": "160",
                        },
                    ],
                    "Add Programme",
                )
            ],
        }

    if sec == "regulations":
        regs = list(
            AcademicRegulation.objects.select_related("programme").filter(institution_id=inst_id)
        )
        rows = [
            [
                r.code,
                r.name,
                r.programme.code if r.programme else "All Programmes",
                str(r.effective_from_year),
                f"{r.min_attendance_percent}%",
                f"{r.min_semester_credits}-{r.max_semester_credits}",
                f"CGPA>={r.min_cgpa_for_promotion}, Backlogs<={r.max_backlogs_for_promotion}",
                "Active" if r.is_active else "Archived",
            ]
            for r in regs
        ]
        return {
            "page_title": "Academic Regulations",
            "subtitle": "Attendance minimums, semester credit caps, and promotion thresholds.",
            "sections": [
                table_spec(
                    "Regulations",
                    [
                        "Code",
                        "Name",
                        "Programme",
                        "Effective Year",
                        "Min Attendance",
                        "Credit Range",
                        "Promotion Rule",
                        "Status",
                    ],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Create Regulation",
                    "acad-regulation",
                    url,
                    [
                        {
                            "name": "code",
                            "label": "Regulation Code",
                            "type": "text",
                            "required": True,
                            "placeholder": "R26",
                        },
                        {
                            "name": "name",
                            "label": "Regulation Name",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "programme_id",
                            "label": "Programme",
                            "type": "select",
                            "required": False,
                            "options": ["|All Programmes", *prog_opts],
                        },
                        {
                            "name": "effective_from_year",
                            "label": "Effective Year",
                            "type": "number",
                            "required": True,
                            "default": "2026",
                        },
                        {
                            "name": "min_attendance_percent",
                            "label": "Min Attendance %",
                            "type": "number",
                            "required": True,
                            "default": "75",
                        },
                        {
                            "name": "max_backlogs_for_promotion",
                            "label": "Max Backlogs",
                            "type": "number",
                            "required": True,
                            "default": "4",
                        },
                    ],
                    "Save Regulation",
                )
            ],
        }

    if sec == "semesters":
        rows = [
            [
                s.code,
                s.name,
                s.academic_year.code if s.academic_year else "-",
                f"Sem {s.term_number}",
                fmt_date(s.start_date),
                fmt_date(s.end_date),
                "Open" if s.registration_open else "Closed",
                "Current" if s.is_current else "Scheduled",
            ]
            for s in sems
        ]
        return {
            "page_title": "Semesters",
            "subtitle": "Term schedules, dates, and student course registration windows.",
            "sections": [
                table_spec(
                    "Academic Semesters",
                    [
                        "Code",
                        "Name",
                        "Academic Year",
                        "Term",
                        "Start",
                        "End",
                        "Registration",
                        "State",
                    ],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Create Semester",
                    "acad-semester",
                    url,
                    [
                        {
                            "name": "academic_year_id",
                            "label": "Academic Year",
                            "type": "select",
                            "required": True,
                            "options": yr_opts or ["NONE|Create Academic Year first"],
                        },
                        {
                            "name": "code",
                            "label": "Semester Code",
                            "type": "text",
                            "required": True,
                            "placeholder": "2026-EVEN",
                        },
                        {
                            "name": "name",
                            "label": "Name",
                            "type": "text",
                            "required": True,
                            "placeholder": "Even Semester 2026-27",
                        },
                        {
                            "name": "term_number",
                            "label": "Term Number",
                            "type": "number",
                            "required": True,
                            "default": "2",
                        },
                        {
                            "name": "start_date",
                            "label": "Start Date",
                            "type": "date",
                            "required": True,
                        },
                        {"name": "end_date", "label": "End Date", "type": "date", "required": True},
                    ],
                    "Create Semester",
                )
            ],
        }

    if sec == "subjects":
        rows = [
            [
                c.code,
                c.title,
                c.department.code if c.department else "-",
                c.course_type,
                f"{c.credits}",
                f"{c.lecture_hours}-{c.tutorial_hours}-{c.practical_hours}",
                f"{c.pass_marks}/{c.max_marks}",
            ]
            for c in courses
        ]
        return {
            "page_title": "Subjects Catalog",
            "subtitle": "Institution-wide courses, credits, L-T-P structure, and pass marks.",
            "sections": [
                table_spec(
                    "Subject Catalog",
                    ["Code", "Title", "Department", "Type", "Credits", "L-T-P", "Pass / Max"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Add Subject",
                    "acad-course",
                    url,
                    [
                        {
                            "name": "code",
                            "label": "Subject Code",
                            "type": "text",
                            "required": True,
                            "placeholder": "CS501",
                        },
                        {
                            "name": "title",
                            "label": "Subject Title",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "department_id",
                            "label": "Department",
                            "type": "select",
                            "required": True,
                            "options": dept_opts or ["NONE|No department"],
                        },
                        {
                            "name": "course_type",
                            "label": "Type",
                            "type": "select",
                            "required": True,
                            "options": ["CORE", "ELECTIVE", "LAB", "PROJECT", "AUDIT"],
                        },
                        {
                            "name": "credits",
                            "label": "Credits",
                            "type": "number",
                            "required": True,
                            "default": "4",
                        },
                    ],
                    "Create Subject",
                )
            ],
        }

    if sec == "curriculum":
        curr = list(
            CurriculumCourse.objects.select_related("programme", "course", "regulation").filter(
                institution_id=inst_id
            )
        )
        rows = [
            [
                cc.programme.code if cc.programme else "-",
                f"Sem {cc.semester_number}",
                cc.course.code if cc.course else "-",
                cc.course.title if cc.course else "-",
                cc.regulation.code if cc.regulation else "-",
                "Mandatory" if cc.is_mandatory else (cc.elective_group or "Elective"),
            ]
            for cc in curr
        ]
        regs = [
            f"{r.id}|{r.code}" for r in AcademicRegulation.objects.filter(institution_id=inst_id)
        ]
        return {
            "page_title": "Curriculum & Regulations",
            "subtitle": "Semester-wise course mapping across programmes and regulations.",
            "sections": [
                table_spec(
                    "Curriculum Matrix",
                    ["Programme", "Semester", "Course Code", "Title", "Regulation", "Category"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Map Subject to Curriculum",
                    "acad-curriculum",
                    url,
                    [
                        {
                            "name": "programme_id",
                            "label": "Programme",
                            "type": "select",
                            "required": True,
                            "options": prog_opts or ["NONE|No programme"],
                        },
                        {
                            "name": "course_id",
                            "label": "Subject",
                            "type": "select",
                            "required": True,
                            "options": course_opts or ["NONE|No subject"],
                        },
                        {
                            "name": "regulation_id",
                            "label": "Regulation",
                            "type": "select",
                            "required": False,
                            "options": ["|None", *regs],
                        },
                        {
                            "name": "semester_number",
                            "label": "Semester #",
                            "type": "number",
                            "required": True,
                            "default": "1",
                        },
                        {
                            "name": "is_mandatory",
                            "label": "Mandatory?",
                            "type": "select",
                            "required": True,
                            "options": ["YES|Yes (Mandatory)", "NO|No (Elective)"],
                        },
                    ],
                    "Map Subject",
                )
            ],
        }

    if sec == "electives":
        groups = list(
            ElectiveGroup.objects.select_related("programme").filter(institution_id=inst_id)
        )
        rows = [
            [
                g.programme.code if g.programme else "-",
                f"Sem {g.semester_number}",
                g.name,
                f"{g.min_courses} - {g.max_courses}",
                str(len(g.course_ids or [])),
            ]
            for g in groups
        ]
        return {
            "page_title": "Elective Baskets",
            "subtitle": "Elective baskets and min/max choice constraints per semester.",
            "sections": [
                table_spec(
                    "Elective Groups",
                    ["Programme", "Semester", "Basket Name", "Min-Max Courses", "Courses Linked"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Create Elective Basket",
                    "acad-elective",
                    url,
                    [
                        {
                            "name": "programme_id",
                            "label": "Programme",
                            "type": "select",
                            "required": True,
                            "options": prog_opts or ["NONE|No programme"],
                        },
                        {
                            "name": "semester_number",
                            "label": "Semester #",
                            "type": "number",
                            "required": True,
                            "default": "5",
                        },
                        {
                            "name": "name",
                            "label": "Basket Name",
                            "type": "text",
                            "required": True,
                            "placeholder": "Open Elective I",
                        },
                        {
                            "name": "min_courses",
                            "label": "Min Courses",
                            "type": "number",
                            "required": True,
                            "default": "1",
                        },
                        {
                            "name": "max_courses",
                            "label": "Max Courses",
                            "type": "number",
                            "required": True,
                            "default": "2",
                        },
                    ],
                    "Save Basket",
                )
            ],
        }

    if sec == "enrollments":
        regs = list(
            CourseRegistration.objects.select_related(
                "semester", "course_offering__course", "student_user"
            )
            .filter(institution_id=inst_id)
            .order_by("-registered_at")[:60]
        )
        rows = [
            [
                r.student_user.full_name or r.student_user.email if r.student_user else "-",
                r.course_offering.course.code
                if r.course_offering and r.course_offering.course
                else "-",
                r.course_offering.section if r.course_offering else "-",
                r.semester.code if r.semester else "-",
                r.registration_type,
                str(r.credits_snapshot),
                r.status,
            ]
            for r in regs
        ]
        return {
            "page_title": "Course Enrollments",
            "subtitle": "Student registrations across course offerings and credit snapshots.",
            "sections": [
                table_spec(
                    "Student Enrollments",
                    ["Student", "Course", "Section", "Semester", "Type", "Credits", "Status"],
                    rows,
                )
            ],
        }

    if sec == "student-mapping":
        studs = list(
            StudentRecord.objects.filter(institution_id=inst_id).order_by("roll_number")[:60]
        )
        rows = [
            [
                s.roll_number or s.admission_number,
                s.full_name,
                prog_map[str(s.programme_id)].code
                if s.programme_id and str(s.programme_id) in prog_map
                else "-",
                depts[str(s.department_id)].code
                if s.department_id and str(s.department_id) in depts
                else "-",
                f"Sem {s.current_semester}",
                str(s.admission_year),
                s.status,
            ]
            for s in studs
        ]
        stud_opts = [f"{s.id}|{s.roll_number or s.admission_number} — {s.full_name}" for s in studs]
        return {
            "page_title": "Student Programme Mapping",
            "subtitle": "Map admitted students to programmes, departments, and current semesters.",
            "sections": [
                table_spec(
                    "Student Directory",
                    [
                        "Roll / Adm #",
                        "Student",
                        "Programme",
                        "Department",
                        "Semester",
                        "Adm Year",
                        "Status",
                    ],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Update Student Mapping",
                    "acad-student-map",
                    url,
                    [
                        {
                            "name": "student_id",
                            "label": "Student",
                            "type": "select",
                            "required": True,
                            "options": stud_opts or ["NONE|No students"],
                        },
                        {
                            "name": "programme_id",
                            "label": "Programme",
                            "type": "select",
                            "required": True,
                            "options": prog_opts or ["NONE|No programmes"],
                        },
                        {
                            "name": "current_semester",
                            "label": "Current Semester",
                            "type": "number",
                            "required": True,
                            "default": "1",
                        },
                    ],
                    "Update Mapping",
                )
            ],
        }

    if sec == "allocations":
        offs = list(
            CourseOffering.objects.select_related("semester", "course", "programme", "faculty_user")
            .filter(institution_id=inst_id)
            .order_by("course__code", "section")
        )
        rows = [
            [
                o.course.code if o.course else "-",
                o.course.title if o.course else "-",
                o.section,
                o.semester.code if o.semester else "-",
                o.programme.code if o.programme else "-",
                o.faculty_user.full_name if o.faculty_user else "Unassigned",
                f"{o.enrolled_count}/{o.max_capacity}",
            ]
            for o in offs
        ]
        facs = [
            f"{u.id}|{u.full_name or u.email}"
            for u in User.objects.filter(institution_id=inst_id, is_active=True)[:50]
        ]
        return {
            "page_title": "Faculty Course Allocations",
            "subtitle": "Assign course offerings and sections to faculty members.",
            "sections": [
                table_spec(
                    "Course Offerings",
                    ["Code", "Title", "Section", "Semester", "Programme", "Faculty", "Enrolled"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Create Course Offering & Allocate Faculty",
                    "acad-allocate",
                    url,
                    [
                        {
                            "name": "semester_id",
                            "label": "Semester",
                            "type": "select",
                            "required": True,
                            "options": sem_opts or ["NONE|No semesters"],
                        },
                        {
                            "name": "course_id",
                            "label": "Subject",
                            "type": "select",
                            "required": True,
                            "options": course_opts or ["NONE|No subjects"],
                        },
                        {
                            "name": "faculty_user_id",
                            "label": "Faculty",
                            "type": "select",
                            "required": True,
                            "options": facs or ["NONE|No faculty"],
                        },
                        {
                            "name": "section",
                            "label": "Section",
                            "type": "text",
                            "required": True,
                            "default": "A",
                        },
                        {
                            "name": "max_capacity",
                            "label": "Max Capacity",
                            "type": "number",
                            "required": True,
                            "default": "60",
                        },
                    ],
                    "Save Allocation",
                )
            ],
        }

    if sec == "batches":
        batches = list(StudentBatch.objects.filter(institution_id=inst_id))
        rows = [
            [
                prog_map[str(b.programme_id)].code
                if b.programme_id and str(b.programme_id) in prog_map
                else "-",
                b.academic_year_code,
                b.section,
                f"Sem {b.semester_number}",
                str(b.capacity),
                names.get(str(b.coordinator_user_id), "-")
                if b.coordinator_user_id
                else "Unassigned",
            ]
            for b in batches
        ]
        return {
            "page_title": "Batches & Sections",
            "subtitle": "Cohort sections, student capacity caps, and batch coordinators.",
            "sections": [
                table_spec(
                    "Student Batches",
                    [
                        "Programme",
                        "Academic Year",
                        "Section",
                        "Semester",
                        "Capacity",
                        "Coordinator",
                    ],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Create Batch / Section",
                    "acad-batch",
                    url,
                    [
                        {
                            "name": "programme_id",
                            "label": "Programme",
                            "type": "select",
                            "required": True,
                            "options": prog_opts or ["NONE|No programme"],
                        },
                        {
                            "name": "academic_year_code",
                            "label": "Academic Year Code",
                            "type": "text",
                            "required": True,
                            "default": years[0].code if years else "AY2026-27",
                        },
                        {
                            "name": "section",
                            "label": "Section",
                            "type": "text",
                            "required": True,
                            "default": "A",
                        },
                        {
                            "name": "semester_number",
                            "label": "Semester #",
                            "type": "number",
                            "required": True,
                            "default": "1",
                        },
                        {
                            "name": "capacity",
                            "label": "Capacity",
                            "type": "number",
                            "required": True,
                            "default": "60",
                        },
                    ],
                    "Create Batch",
                )
            ],
        }

    if sec == "calendar":
        events = list(
            AcademicCalendarEvent.objects.select_related("academic_year", "semester").filter(
                institution_id=inst_id
            )
        )
        rows = [
            [
                e.title,
                e.event_type,
                fmt_date(e.start_date),
                fmt_date(e.end_date),
                e.academic_year.code if e.academic_year else "-",
                "Working" if e.is_working_day else "Holiday",
            ]
            for e in events
        ]
        return {
            "page_title": "Academic Calendar",
            "subtitle": "Holidays, add/drop deadlines, registration windows, and convocation.",
            "sections": [
                table_spec(
                    "Calendar Events",
                    ["Title", "Type", "Start", "End", "Year", "Working Day"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Add Calendar Event",
                    "acad-calendar",
                    url,
                    [
                        {
                            "name": "academic_year_id",
                            "label": "Academic Year",
                            "type": "select",
                            "required": True,
                            "options": yr_opts or ["NONE|No academic year"],
                        },
                        {"name": "title", "label": "Event Title", "type": "text", "required": True},
                        {
                            "name": "event_type",
                            "label": "Event Type",
                            "type": "select",
                            "required": True,
                            "options": [
                                "HOLIDAY",
                                "REGISTRATION_WINDOW",
                                "ADD_DROP_DEADLINE",
                                "CLASSES_START",
                                "CLASSES_END",
                                "EXAM_WINDOW",
                                "CONVOCATION",
                                "OTHER",
                            ],
                        },
                        {
                            "name": "start_date",
                            "label": "Start Date",
                            "type": "date",
                            "required": True,
                        },
                        {"name": "end_date", "label": "End Date", "type": "date", "required": True},
                    ],
                    "Add Event",
                )
            ],
        }

    if sec == "timetable":
        offs = offering_map(inst_id)
        slots = list(
            TimetableSlot.objects.select_related("classroom")
            .filter(institution_id=inst_id)
            .order_by("day_of_week", "start_time")[:60]
        )
        rows = [
            [
                s.day_of_week,
                f"{fmt_time(s.start_time)}-{fmt_time(s.end_time)}",
                (
                    f"{offs[str(s.course_offering_id)].course.code} "
                    f"({offs[str(s.course_offering_id)].section})"
                )
                if str(s.course_offering_id) in offs
                else "-",
                s.classroom.code if s.classroom else "-",
                names.get(str(s.faculty_user_id), "-") if s.faculty_user_id else "-",
            ]
            for s in slots
        ]
        rooms = [
            f"{c.id}|{c.code} ({c.name})"
            for c in Classroom.objects.filter(institution_id=inst_id, is_active=True)
        ]
        off_opts = [f"{oid}|{o.course.code} Sec-{o.section}" for oid, o in offs.items()]
        return {
            "page_title": "Institutional Timetable",
            "subtitle": "Master weekly schedule across offerings, classrooms, and faculty.",
            "sections": [
                table_spec(
                    "Timetable Slots", ["Day", "Time", "Offering", "Classroom", "Faculty"], rows
                )
            ],
            "forms": [
                form_spec(
                    "Schedule Timetable Slot",
                    "acad-timetable",
                    url,
                    [
                        {
                            "name": "course_offering_id",
                            "label": "Course Offering",
                            "type": "select",
                            "required": True,
                            "options": off_opts or ["NONE|No offerings"],
                        },
                        {
                            "name": "classroom_id",
                            "label": "Classroom",
                            "type": "select",
                            "required": True,
                            "options": rooms or ["NONE|No classrooms"],
                        },
                        {
                            "name": "day_of_week",
                            "label": "Day",
                            "type": "select",
                            "required": True,
                            "options": ["MON", "TUE", "WED", "THU", "FRI", "SAT"],
                        },
                        {
                            "name": "start_time",
                            "label": "Start Time",
                            "type": "text",
                            "required": True,
                            "default": "09:00",
                        },
                        {
                            "name": "end_time",
                            "label": "End Time",
                            "type": "text",
                            "required": True,
                            "default": "10:00",
                        },
                    ],
                    "Add Slot",
                )
            ],
        }

    if sec == "progression":
        slookup = student_lookup(inst_id)
        progs_list = list(
            StudentProgression.objects.select_related("programme", "academic_year").filter(
                institution_id=inst_id
            )[:60]
        )
        rows = [
            [
                slookup[str(p.student_user_id)].full_name
                if str(p.student_user_id) in slookup
                else names.get(str(p.student_user_id), str(p.student_user_id)[:8]),
                p.programme.code if p.programme else "-",
                f"Sem {p.from_semester} -> {p.to_semester}",
                str(p.cgpa_snapshot),
                str(p.backlog_count),
                p.outcome,
            ]
            for p in progs_list
        ]
        stud_opts = [
            f"{s.user_id}|{s.roll_number or s.admission_number} — {s.full_name}"
            for s in StudentRecord.objects.filter(institution_id=inst_id, user__isnull=False)[:50]
        ]
        return {
            "page_title": "Academic Progression",
            "subtitle": "Semester-to-semester promotion, probation, and detention decisions.",
            "sections": [
                table_spec(
                    "Progression Decisions",
                    ["Student", "Programme", "Transition", "CGPA", "Backlogs", "Outcome"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Record Student Progression",
                    "acad-progression",
                    url,
                    [
                        {
                            "name": "student_user_id",
                            "label": "Student",
                            "type": "select",
                            "required": True,
                            "options": stud_opts or ["NONE|No linked students"],
                        },
                        {
                            "name": "programme_id",
                            "label": "Programme",
                            "type": "select",
                            "required": True,
                            "options": prog_opts or ["NONE|No programmes"],
                        },
                        {
                            "name": "academic_year_id",
                            "label": "Academic Year",
                            "type": "select",
                            "required": True,
                            "options": yr_opts or ["NONE|No academic year"],
                        },
                        {
                            "name": "from_semester",
                            "label": "From Sem",
                            "type": "number",
                            "required": True,
                            "default": "1",
                        },
                        {
                            "name": "to_semester",
                            "label": "To Sem",
                            "type": "number",
                            "required": True,
                            "default": "2",
                        },
                        {
                            "name": "outcome",
                            "label": "Outcome",
                            "type": "select",
                            "required": True,
                            "options": ["PROMOTED", "PROBATION", "DETAINED"],
                        },
                    ],
                    "Record Progression",
                )
            ],
        }

    if sec == "admissions":
        cycles = list(AdmissionCycle.objects.filter(institution_id=inst_id).order_by("-start_date"))
        apps = list(
            AdmissionApplication.objects.select_related("cycle")
            .filter(institution_id=inst_id)
            .order_by("-created_at")[:50]
        )
        seats = list(SeatMatrix.objects.select_related("cycle").filter(institution_id=inst_id))
        offers = list(
            AdmissionOffer.objects.select_related("application")
            .filter(institution_id=inst_id)
            .order_by("-offered_at")[:30]
        )
        app_opts = [
            f"{a.id}|{a.application_number} — {a.applicant_name} ({a.status})" for a in apps
        ]
        return {
            "page_title": "Admissions & Intake",
            "subtitle": "Manage admission cycles, applicant screening, seat matrix, and offers.",
            "sections": [
                table_spec(
                    "Admission Cycles",
                    ["Code", "Cycle", "Start", "End", "Status"],
                    [
                        [
                            c.code,
                            c.name,
                            fmt_date(c.start_date),
                            fmt_date(c.end_date),
                            "Active" if c.is_active else "Closed",
                        ]
                        for c in cycles
                    ],
                ),
                table_spec(
                    "Seat Matrix",
                    ["Cycle", "Programme", "Category", "Filled / Total"],
                    [
                        [
                            s.cycle.code,
                            prog_map[str(s.programme_id)].code
                            if str(s.programme_id) in prog_map
                            else "-",
                            s.category,
                            f"{s.filled_seats}/{s.total_seats}",
                        ]
                        for s in seats
                    ],
                ),
                table_spec(
                    "Applications",
                    ["App #", "Applicant", "Programme", "Rank", "Score", "Status"],
                    [
                        [
                            a.application_number,
                            a.applicant_name,
                            prog_map[str(a.programme_id)].code
                            if str(a.programme_id) in prog_map
                            else "-",
                            str(a.merit_rank or "-"),
                            str(a.qualifying_score or "-"),
                            a.status,
                        ]
                        for a in apps
                    ],
                ),
                table_spec(
                    "Admission Offers",
                    ["Offer #", "Applicant", "Offered On", "Status"],
                    [
                        [
                            o.offer_number,
                            o.application.applicant_name,
                            fmt_date(o.offered_at),
                            o.status,
                        ]
                        for o in offers
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Create Admission Cycle",
                    "acad-adm-cycle",
                    url,
                    [
                        {
                            "name": "academic_year_id",
                            "label": "Academic Year",
                            "type": "select",
                            "required": True,
                            "options": yr_opts or ["NONE|No academic year"],
                        },
                        {
                            "name": "code",
                            "label": "Cycle Code",
                            "type": "text",
                            "required": True,
                            "placeholder": "ADM-2026",
                        },
                        {"name": "name", "label": "Title", "type": "text", "required": True},
                        {
                            "name": "start_date",
                            "label": "Start Date",
                            "type": "date",
                            "required": True,
                        },
                        {"name": "end_date", "label": "End Date", "type": "date", "required": True},
                    ],
                    "Create Cycle",
                ),
                form_spec(
                    "Screen Application",
                    "acad-adm-decide",
                    url,
                    [
                        {
                            "name": "application_id",
                            "label": "Application",
                            "type": "select",
                            "required": True,
                            "options": app_opts or ["NONE|No applications"],
                        },
                        {
                            "name": "status",
                            "label": "Stage / Decision",
                            "type": "select",
                            "required": True,
                            "options": ["SHORTLISTED", "OFFERED", "ENROLLED", "REJECTED"],
                        },
                    ],
                    "Update Application",
                ),
            ],
        }

    if sec == "placements":
        emps = list(Employer.objects.filter(institution_id=inst_id, is_active=True))
        drives = list(
            PlacementDrive.objects.select_related("employer")
            .filter(institution_id=inst_id)
            .order_by("-drive_date")
        )
        apps = list(
            DriveApplication.objects.select_related("drive").filter(institution_id=inst_id)[:40]
        )
        offers = list(
            PlacementOffer.objects.select_related("application__drive").filter(
                institution_id=inst_id
            )[:30]
        )
        emp_opts = [f"{e.id}|{e.code} — {e.name}" for e in emps]
        return {
            "page_title": "Placements & Campus Drives",
            "subtitle": "Recruiting employers, CGPA-gated drives, offers, and training sessions.",
            "sections": [
                table_spec(
                    "Campus Drives",
                    ["Employer", "Title", "Type", "Min CGPA", "CTC (LPA)", "Date", "Open"],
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
                    "Applications & Offers",
                    ["Drive", "Apps Count", "Offers Issued"],
                    [
                        [
                            d.title,
                            str(sum(1 for a in apps if a.drive_id == d.id)),
                            str(sum(1 for o in offers if o.application.drive_id == d.id)),
                        ]
                        for d in drives[:15]
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Schedule Placement Drive",
                    "acad-drive",
                    url,
                    [
                        {
                            "name": "employer_id",
                            "label": "Employer",
                            "type": "select",
                            "required": True,
                            "options": emp_opts or ["NONE|No active employers"],
                        },
                        {
                            "name": "title",
                            "label": "Role / Drive Title",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "drive_type",
                            "label": "Drive Type",
                            "type": "select",
                            "required": True,
                            "options": ["FULL_TIME", "INTERNSHIP", "PPO"],
                        },
                        {
                            "name": "min_cgpa",
                            "label": "Minimum CGPA",
                            "type": "number",
                            "required": True,
                            "default": "6.5",
                        },
                        {
                            "name": "ctc_lpa",
                            "label": "CTC (LPA)",
                            "type": "number",
                            "required": True,
                            "default": "8.0",
                        },
                        {
                            "name": "drive_date",
                            "label": "Drive Date",
                            "type": "date",
                            "required": True,
                        },
                    ],
                    "Create Drive",
                )
            ],
        }

    if sec == "alumni":
        profiles = list(
            AlumniProfile.objects.filter(institution_id=inst_id).order_by("-graduation_year")[:40]
        )
        events = list(AlumniEvent.objects.filter(institution_id=inst_id).order_by("-event_date"))
        donations = list(
            AlumniDonation.objects.select_related("alumni").filter(institution_id=inst_id)[:25]
        )
        return {
            "page_title": "Alumni Relations",
            "subtitle": "Alumni directory, mentorships, homecoming events, and endowments.",
            "sections": [
                table_spec(
                    "Alumni Directory",
                    ["Name", "Grad Year", "Programme", "Company", "Role", "Mentor"],
                    [
                        [
                            p.full_name,
                            str(p.graduation_year),
                            p.programme_name,
                            p.current_company or "-",
                            p.designation or "-",
                            "Yes" if p.willing_to_mentor else "No",
                        ]
                        for p in profiles
                    ],
                ),
                table_spec(
                    "Alumni Events",
                    ["Event", "Date", "Location", "RSVPs"],
                    [
                        [e.title, fmt_date(e.event_date), e.location, str(e.rsvp_count)]
                        for e in events
                    ],
                ),
                table_spec(
                    "Donations & Endowments",
                    ["Alumnus", "Amount", "Purpose", "Date"],
                    [
                        [
                            d.alumni.full_name,
                            str(d.amount),
                            d.purpose,
                            fmt_date(d.donated_at),
                        ]
                        for d in donations
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Create Alumni Event",
                    "acad-alumni-event",
                    url,
                    [
                        {"name": "title", "label": "Event Title", "type": "text", "required": True},
                        {"name": "event_date", "label": "Date", "type": "date", "required": True},
                        {
                            "name": "location",
                            "label": "Venue / City",
                            "type": "text",
                            "required": True,
                        },
                    ],
                    "Publish Event",
                )
            ],
        }

    if sec == "requests":
        grievances = list(
            GrievanceTicket.objects.filter(institution_id=inst_id).order_by("-created_at")[:40]
        )
        rows = [
            [
                g.ticket_number,
                names.get(str(g.submitted_by_user_id), "-")
                if g.submitted_by_user_id and not g.is_anonymous
                else "Anonymous",
                g.subject,
                fmt_date(g.created_at),
                g.status,
            ]
            for g in grievances
        ]
        open_tks = [
            f"{g.id}|{g.ticket_number} — {g.subject}"
            for g in grievances
            if g.status not in {"RESOLVED", "CLOSED"}
        ]
        return {
            "page_title": "Academic Requests",
            "subtitle": "Academic petitions, credit waivers, and registration appeals.",
            "sections": [
                table_spec(
                    "Academic Requests Queue",
                    ["Ref", "Submitted By", "Subject", "Date", "Status"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Resolve Request / Grievance",
                    "acad-req-resolve",
                    url,
                    [
                        {
                            "name": "ticket_id",
                            "label": "Open Request",
                            "type": "select",
                            "required": True,
                            "options": open_tks or ["NONE|No open requests"],
                        },
                        {
                            "name": "resolution_notes",
                            "label": "Resolution Notes",
                            "type": "textarea",
                            "required": True,
                        },
                    ],
                    "Resolve Request",
                )
            ],
        }

    if sec == "notices":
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
            "page_title": "Academic Notices",
            "subtitle": "Publish academic circulars, registration windows, and deadlines.",
            "sections": [
                table_spec(
                    "Published Notices", ["Title", "Category", "Audience", "Date", "Status"], rows
                )
            ],
            "forms": [
                form_spec(
                    "Publish Academic Notice",
                    "acad-notice",
                    url,
                    [
                        {"name": "title", "label": "Title", "type": "text", "required": True},
                        {
                            "name": "target_audience",
                            "label": "Audience",
                            "type": "select",
                            "required": True,
                            "options": ["ALL", "STUDENTS", "FACULTY"],
                        },
                        {"name": "body", "label": "Message", "type": "textarea", "required": True},
                    ],
                    "Publish Circular",
                )
            ],
        }

    # overview
    cur_sem = next((s for s in sems if s.is_current), sems[0] if sems else None)
    off_count = CourseOffering.objects.filter(institution_id=inst_id, is_active=True).count()
    reg_count = CourseRegistration.objects.filter(
        institution_id=inst_id, status="REGISTERED"
    ).count()
    return {
        "page_title": "Academic Admin Dashboard",
        "subtitle": f"Current Term: {cur_sem.name if cur_sem else 'Not configured'}",
        "kpis": [
            {
                "label": "Programmes",
                "value": str(len(progs)),
                "sub": f"{len(courses)} active subjects",
            },
            {"label": "Course Offerings", "value": str(off_count), "sub": "Across departments"},
            {"label": "Enrollments", "value": str(reg_count), "sub": "Active registrations"},
            {"label": "Academic Years", "value": str(len(years)), "sub": f"{len(sems)} semesters"},
        ],
        "sections": [
            table_spec(
                "Semesters Overview",
                ["Code", "Semester", "Start Date", "End Date", "Registration"],
                [
                    [
                        s.code,
                        s.name,
                        fmt_date(s.start_date),
                        fmt_date(s.end_date),
                        "Open" if s.registration_open else "Closed",
                    ]
                    for s in sems[:8]
                ],
            )
        ],
    }


def academic_admin_action(
    inst_id: UUID, user_id: str, action: str, payload: dict[str, Any]
) -> ActionResult:
    uid = UUID(user_id)
    if action == "acad-year":
        code = str(payload.get("code") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        sd = _safe_date(payload.get("start_date"), date.today())
        ed = _safe_date(payload.get("end_date"), date.today())
        if not code or not name or not sd or not ed:
            return ActionResult(False, "Code, name, start date, and end date are required.")
        if AcademicYear.objects.filter(institution_id=inst_id, code=code).exists():
            return ActionResult(False, f"Academic year {code} already exists.")
        obj = AcademicYear.objects.create(
            institution_id=inst_id, code=code, name=name, start_date=sd, end_date=ed, is_active=True
        )
        return ActionResult(True, f"Academic year {code} created.", str(obj.id))

    if action == "acad-prog":
        code = str(payload.get("code") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        dept_id = _split_opt(payload.get("department_id"))
        if not code or not name or dept_id in ("", "NONE"):
            return ActionResult(False, "Code, name, and department are required.")
        if Programme.objects.filter(institution_id=inst_id, code=code).exists():
            return ActionResult(False, f"Programme {code} already exists.")
        obj = Programme.objects.create(
            institution_id=inst_id,
            code=code,
            name=name,
            degree_level=str(payload.get("degree_level") or "UG"),
            department_id=dept_id,
            duration_years=max(1, _safe_int(payload.get("duration_years"), 4)),
            total_credits_required=_safe_dec(payload.get("total_credits_required"), "160"),
            is_active=True,
        )
        return ActionResult(True, f"Programme {code} added.", str(obj.id))

    if action == "acad-regulation":
        code = str(payload.get("code") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        prog_id = _split_opt(payload.get("programme_id")) or None
        if not code or not name:
            return ActionResult(False, "Regulation code and name are required.")
        if AcademicRegulation.objects.filter(institution_id=inst_id, code=code).exists():
            return ActionResult(False, f"Regulation {code} already exists.")
        obj = AcademicRegulation.objects.create(
            institution_id=inst_id,
            code=code,
            name=name,
            programme_id=prog_id,
            effective_from_year=_safe_int(payload.get("effective_from_year"), 2026),
            min_attendance_percent=_safe_dec(payload.get("min_attendance_percent"), "75"),
            max_backlogs_for_promotion=_safe_int(payload.get("max_backlogs_for_promotion"), 4),
            is_active=True,
        )
        return ActionResult(True, f"Regulation {code} saved.", str(obj.id))

    if action == "acad-semester":
        yr_id = _split_opt(payload.get("academic_year_id"))
        code = str(payload.get("code") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        sd = _safe_date(payload.get("start_date"), date.today())
        ed = _safe_date(payload.get("end_date"), date.today())
        if yr_id in ("", "NONE") or not code or not name or not sd or not ed:
            return ActionResult(
                False, "Academic year, semester code, name, and dates are required."
            )
        if Semester.objects.filter(institution_id=inst_id, code=code).exists():
            return ActionResult(False, f"Semester {code} already exists.")
        obj = Semester.objects.create(
            institution_id=inst_id,
            academic_year_id=yr_id,
            code=code,
            name=name,
            term_number=max(1, _safe_int(payload.get("term_number"), 1)),
            start_date=sd,
            end_date=ed,
            registration_open=True,
        )
        return ActionResult(True, f"Semester {code} created.", str(obj.id))

    if action == "acad-course":
        code = str(payload.get("code") or "").strip().upper()
        title = str(payload.get("title") or "").strip()
        dept_id = _split_opt(payload.get("department_id"))
        if not code or not title or dept_id in ("", "NONE"):
            return ActionResult(False, "Code, title, and department are required.")
        if Course.objects.filter(institution_id=inst_id, code=code).exists():
            return ActionResult(False, f"Subject {code} already exists.")
        obj = Course.objects.create(
            institution_id=inst_id,
            code=code,
            title=title,
            department_id=dept_id,
            course_type=str(payload.get("course_type") or "CORE"),
            credits=_safe_dec(payload.get("credits"), "4"),
        )
        return ActionResult(True, f"Subject {code} added to catalog.", str(obj.id))

    if action == "acad-curriculum":
        prog_id = _split_opt(payload.get("programme_id"))
        course_id = _split_opt(payload.get("course_id"))
        reg_id = _split_opt(payload.get("regulation_id")) or None
        sem_num = max(1, _safe_int(payload.get("semester_number"), 1))
        if prog_id in ("", "NONE") or course_id in ("", "NONE"):
            return ActionResult(False, "Programme and subject are required.")
        obj, created = CurriculumCourse.objects.update_or_create(
            institution_id=inst_id,
            programme_id=prog_id,
            course_id=course_id,
            semester_number=sem_num,
            defaults={
                "regulation_id": reg_id,
                "is_mandatory": _split_opt(payload.get("is_mandatory")) != "NO",
            },
        )
        return ActionResult(
            True,
            f"Curriculum mapping {'created' if created else 'updated'} for Sem {sem_num}.",
            str(obj.id),
        )

    if action == "acad-elective":
        prog_id = _split_opt(payload.get("programme_id"))
        name = str(payload.get("name") or "").strip()
        if prog_id in ("", "NONE") or not name:
            return ActionResult(False, "Programme and basket name are required.")
        obj, _ = ElectiveGroup.objects.update_or_create(
            institution_id=inst_id,
            programme_id=prog_id,
            semester_number=max(1, _safe_int(payload.get("semester_number"), 5)),
            name=name,
            defaults={
                "min_courses": max(1, _safe_int(payload.get("min_courses"), 1)),
                "max_courses": max(1, _safe_int(payload.get("max_courses"), 2)),
            },
        )
        return ActionResult(True, f"Elective basket '{name}' saved.", str(obj.id))

    if action == "acad-student-map":
        stu_id = _split_opt(payload.get("student_id"))
        prog_id = _split_opt(payload.get("programme_id"))
        sem_num = max(1, _safe_int(payload.get("current_semester"), 1))
        stu = StudentRecord.objects.filter(institution_id=inst_id, id=stu_id).first()
        if not stu or prog_id in ("", "NONE"):
            return ActionResult(False, "Valid student and programme are required.")
        stu.programme_id = prog_id
        stu.current_semester = sem_num
        stu.save(update_fields=["programme_id", "current_semester", "updated_at"])
        return ActionResult(True, f"Updated {stu.full_name} to Sem {sem_num}.", str(stu.id))

    if action == "acad-allocate":
        sem_id = _split_opt(payload.get("semester_id"))
        course_id = _split_opt(payload.get("course_id"))
        fac_id = _split_opt(payload.get("faculty_user_id"))
        sec = str(payload.get("section") or "A").strip().upper()
        if sem_id in ("", "NONE") or course_id in ("", "NONE") or fac_id in ("", "NONE"):
            return ActionResult(False, "Semester, subject, and faculty are required.")
        obj, _ = CourseOffering.objects.update_or_create(
            institution_id=inst_id,
            semester_id=sem_id,
            course_id=course_id,
            section=sec,
            defaults={
                "faculty_user_id": fac_id,
                "max_capacity": max(1, _safe_int(payload.get("max_capacity"), 60)),
                "is_active": True,
            },
        )
        return ActionResult(True, f"Faculty allocated to section {sec}.", str(obj.id))

    if action == "acad-batch":
        prog_id = _split_opt(payload.get("programme_id"))
        yr_code = str(payload.get("academic_year_code") or "").strip()
        sec = str(payload.get("section") or "A").strip().upper()
        if prog_id in ("", "NONE") or not yr_code:
            return ActionResult(False, "Programme and academic year code are required.")
        obj = StudentBatch.objects.create(
            institution_id=inst_id,
            programme_id=prog_id,
            academic_year_code=yr_code,
            section=sec,
            semester_number=max(1, _safe_int(payload.get("semester_number"), 1)),
            capacity=max(1, _safe_int(payload.get("capacity"), 60)),
        )
        return ActionResult(True, f"Batch {yr_code}-{sec} created.", str(obj.id))

    if action == "acad-calendar":
        yr_id = _split_opt(payload.get("academic_year_id"))
        title = str(payload.get("title") or "").strip()
        sd = _safe_date(payload.get("start_date"), date.today())
        ed = _safe_date(payload.get("end_date"), sd)
        etype = str(payload.get("event_type") or "OTHER")
        if yr_id in ("", "NONE") or not title or not sd or not ed:
            return ActionResult(False, "Academic year, title, and dates are required.")
        obj = AcademicCalendarEvent.objects.create(
            institution_id=inst_id,
            academic_year_id=yr_id,
            title=title,
            event_type=etype,
            start_date=sd,
            end_date=ed,
            is_working_day=etype != "HOLIDAY",
        )
        return ActionResult(True, f"Calendar event '{title}' added.", str(obj.id))

    if action == "acad-timetable":
        off_id = _split_opt(payload.get("course_offering_id"))
        room_id = _split_opt(payload.get("classroom_id"))
        day = str(payload.get("day_of_week") or "MON")
        st_s = str(payload.get("start_time") or "09:00").strip()
        et_s = str(payload.get("end_time") or "10:00").strip()
        off = CourseOffering.objects.filter(institution_id=inst_id, id=off_id).first()
        if not off or room_id in ("", "NONE"):
            return ActionResult(False, "Valid offering and classroom are required.")
        try:
            st = time.fromisoformat(st_s)
            et = time.fromisoformat(et_s)
        except ValueError:
            return ActionResult(False, "Times must be HH:MM format.")
        obj = TimetableSlot.objects.create(
            institution_id=inst_id,
            course_offering_id=off.id,
            classroom_id=room_id,
            day_of_week=day,
            start_time=st,
            end_time=et,
            faculty_user_id=off.faculty_user_id,
        )
        return ActionResult(True, f"Timetable slot scheduled for {day} {st_s}.", str(obj.id))

    if action == "acad-progression":
        stu_uid = _split_opt(payload.get("student_user_id"))
        prog_id = _split_opt(payload.get("programme_id"))
        yr_id = _split_opt(payload.get("academic_year_id"))
        f_sem = max(1, _safe_int(payload.get("from_semester"), 1))
        t_sem = max(1, _safe_int(payload.get("to_semester"), 2))
        if stu_uid in ("", "NONE") or prog_id in ("", "NONE") or yr_id in ("", "NONE"):
            return ActionResult(False, "Student, programme, and academic year are required.")
        obj, _ = StudentProgression.objects.update_or_create(
            institution_id=inst_id,
            student_user_id=stu_uid,
            academic_year_id=yr_id,
            from_semester=f_sem,
            defaults={
                "programme_id": prog_id,
                "to_semester": t_sem,
                "outcome": str(payload.get("outcome") or "PROMOTED"),
                "evaluated_by_id": uid,
            },
        )
        return ActionResult(True, f"Progression recorded: Sem {f_sem} -> Sem {t_sem}.", str(obj.id))

    if action == "acad-notice":
        title = str(payload.get("title") or "").strip()
        body = str(payload.get("body") or "").strip()
        if not title or not body:
            return ActionResult(False, "Title and message are required.")
        obj = Circular.objects.create(
            institution_id=inst_id,
            title=title,
            body=body,
            category="ACADEMIC",
            target_audience=str(payload.get("target_audience") or "ALL"),
            status="PUBLISHED",
            published_at=datetime.now(UTC),
            published_by_id=uid,
        )
        return ActionResult(True, f"Academic notice '{title}' published.", str(obj.id))

    if action == "acad-adm-cycle":
        yr_id = _split_opt(payload.get("academic_year_id"))
        code = str(payload.get("code") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        sd = _safe_date(payload.get("start_date"), date.today())
        ed = _safe_date(payload.get("end_date"), sd)
        if yr_id in ("", "NONE") or not code or not name or not sd or not ed:
            return ActionResult(False, "Academic year, code, title, and dates are required.")
        if AdmissionCycle.objects.filter(institution_id=inst_id, code=code).exists():
            return ActionResult(False, f"Admission cycle {code} already exists.")
        obj = AdmissionCycle.objects.create(
            institution_id=inst_id,
            academic_year_id=yr_id,
            code=code,
            name=name,
            start_date=sd,
            end_date=ed,
            is_active=True,
        )
        return ActionResult(True, f"Admission cycle {code} created.", str(obj.id))

    if action == "acad-adm-decide":
        aid = _split_opt(payload.get("application_id"))
        app = (
            AdmissionApplication.objects.select_related("cycle")
            .filter(institution_id=inst_id, id=aid)
            .first()
        )
        if not app:
            return ActionResult(False, "Admission application not found.")
        target_status = str(payload.get("status") or "SHORTLISTED")
        with transaction.atomic():
            app.status = target_status
            app.save(update_fields=["status", "updated_at"])
            if target_status == "OFFERED":
                AdmissionOffer.objects.get_or_create(
                    institution_id=inst_id,
                    application=app,
                    defaults={
                        "offer_number": f"OFF-{app.application_number}",
                        "status": "ISSUED",
                    },
                )
            elif target_status == "ENROLLED":
                u = User.objects.filter(institution_id=inst_id, email__iexact=app.email).first()
                if u is None:
                    u = User(
                        institution_id=inst_id,
                        email=app.email,
                        full_name=app.applicant_name,
                        phone=app.phone,
                        is_active=True,
                    )
                    u.set_password("Welcome@2026")
                    u.save()
                if not StudentRecord.objects.filter(
                    institution_id=inst_id, email__iexact=app.email
                ).exists():
                    cnt = StudentRecord.objects.filter(institution_id=inst_id).count() + 1
                    prog = Programme.objects.filter(id=app.programme_id).first()
                    StudentRecord.objects.create(
                        institution_id=inst_id,
                        user=u,
                        application=app,
                        admission_number=f"ADM{cnt:04d}",
                        roll_number=f"26{prog.code[:3].upper() if prog else 'GEN'}{cnt:03d}",
                        full_name=app.applicant_name,
                        email=app.email,
                        phone=app.phone,
                        programme_id=app.programme_id,
                        department_id=prog.department_id if prog else None,
                        admission_year=date.today().year,
                        current_semester=1,
                        status="ACTIVE",
                    )
                role_obj = Role.objects.filter(institution_id=inst_id, code="STUDENT").first()
                if role_obj:
                    UserRoleAssignment.objects.get_or_create(
                        institution_id=inst_id,
                        user=u,
                        role=role_obj,
                        defaults={"is_active": True},
                    )
                StudentFeeAccount.objects.get_or_create(
                    institution_id=inst_id,
                    student_user_id=u.id,
                    defaults={"account_ref": f"FA-{str(u.id)[:8].upper()}"},
                )
                seat = SeatMatrix.objects.filter(
                    institution_id=inst_id,
                    cycle=app.cycle,
                    programme_id=app.programme_id,
                ).first()
                if seat:
                    seat.filled_seats += 1
                    seat.save(update_fields=["filled_seats", "updated_at"])
        return ActionResult(
            True, f"Application {app.application_number} -> {app.status}.", str(app.id)
        )

    if action == "acad-req-resolve":
        tid = _split_opt(payload.get("ticket_id"))
        notes = str(payload.get("resolution_notes") or "").strip()
        tk = GrievanceTicket.objects.filter(institution_id=inst_id, id=tid).first()
        if not tk or not notes:
            return ActionResult(False, "Open request and resolution notes are required.")
        tk.status = "RESOLVED"
        tk.resolution_notes = notes
        tk.resolved_at = datetime.now(UTC)
        tk.save(update_fields=["status", "resolution_notes", "resolved_at", "updated_at"])
        return ActionResult(True, f"Resolved request {tk.ticket_number}.", str(tk.id))

    if action == "acad-drive":
        eid = _split_opt(payload.get("employer_id"))
        title = str(payload.get("title") or "").strip()
        dd = _safe_date(payload.get("drive_date"), date.today())
        if eid in ("", "NONE") or not title or not dd:
            return ActionResult(False, "Employer, title, and date are required.")
        obj = PlacementDrive.objects.create(
            institution_id=inst_id,
            employer_id=eid,
            title=title,
            drive_type=str(payload.get("drive_type") or "FULL_TIME"),
            min_cgpa=_safe_dec(payload.get("min_cgpa"), "6.5"),
            ctc_lpa=_safe_dec(payload.get("ctc_lpa"), "8.0"),
            drive_date=dd,
            is_open=True,
        )
        return ActionResult(True, f"Placement drive '{title}' scheduled.", str(obj.id))

    if action == "acad-alumni-event":
        title = str(payload.get("title") or "").strip()
        ed = _safe_date(payload.get("event_date"), date.today())
        loc = str(payload.get("location") or "").strip()
        if not title or not ed or not loc:
            return ActionResult(False, "Title, date, and venue are required.")
        obj = AlumniEvent.objects.create(
            institution_id=inst_id, title=title, event_date=ed, location=loc
        )
        return ActionResult(True, f"Alumni event '{title}' published.", str(obj.id))

    return ActionResult(False, f"Unsupported academic admin action: {action}")


# ============================================================================
# EXAM CONTROLLER PORTAL (11 modules)
# ============================================================================


def exam_controller_section(inst_id: UUID, user_id: str, sec: str) -> dict[str, Any]:
    url = f"/exam-controller?section={sec}"
    sessions = list(ExamSession.objects.filter(institution_id=inst_id).order_by("-start_date"))
    schedules = list(
        ExamSchedule.objects.select_related("exam_session")
        .filter(institution_id=inst_id)
        .order_by("exam_date", "start_time")
    )
    courses = {str(c.id): c for c in Course.objects.filter(institution_id=inst_id)}
    sems = list(Semester.objects.filter(institution_id=inst_id).order_by("-start_date"))
    names = user_name_map(inst_id)
    slookup = student_lookup(inst_id)

    sess_opts = [f"{s.id}|{s.code} — {s.name}" for s in sessions]
    sched_opts = [
        (
            f"{sc.id}|{sc.exam_session.code} "
            f"{courses[str(sc.course_id)].code if str(sc.course_id) in courses else ''} "
            f"({fmt_date(sc.exam_date)})"
        )
        for sc in schedules
    ]
    course_opts = [f"{cid}|{c.code} — {c.title}" for cid, c in courses.items()]
    sem_opts = [f"{s.id}|{s.code} — {s.name}" for s in sems]

    if sec == "registration":
        regs = list(
            ExamRegistration.objects.select_related("exam_session").filter(institution_id=inst_id)[
                :60
            ]
        )
        rows = [
            [
                slookup[str(r.student_user_id)].roll_number
                if str(r.student_user_id) in slookup
                else "-",
                slookup[str(r.student_user_id)].full_name
                if str(r.student_user_id) in slookup
                else names.get(str(r.student_user_id), "-"),
                r.exam_session.code if r.exam_session else "-",
                courses[str(r.course_id)].code if str(r.course_id) in courses else "-",
                r.exam_type,
                "Cleared" if r.fee_cleared else "Due",
                r.status,
            ]
            for r in regs
        ]
        return {
            "page_title": "Exam Registrations",
            "subtitle": "Regular, arrear, and supplementary exam candidate registrations.",
            "sections": [
                table_spec(
                    "Exam Registrations",
                    ["Roll #", "Student", "Session", "Course", "Type", "Fee Status", "Status"],
                    rows,
                )
            ],
        }

    if sec == "exams":
        rows = [
            [
                s.exam_session.code if s.exam_session else "-",
                courses[str(s.course_id)].code if str(s.course_id) in courses else "-",
                courses[str(s.course_id)].title if str(s.course_id) in courses else "-",
                fmt_date(s.exam_date),
                f"{fmt_time(s.start_time)}-{fmt_time(s.end_time)}",
                str(s.max_marks),
            ]
            for s in schedules
        ]
        return {
            "page_title": "Exam Sessions & Timetable",
            "subtitle": "Manage exam sessions and course-level exam date sheets.",
            "sections": [
                table_spec(
                    "Exam Sessions",
                    ["Code", "Name", "Type", "Start", "End", "Published"],
                    [
                        [
                            s.code,
                            s.name,
                            s.exam_type,
                            fmt_date(s.start_date),
                            fmt_date(s.end_date),
                            "Yes" if s.results_published else "No",
                        ]
                        for s in sessions
                    ],
                ),
                table_spec(
                    "Exam Timetable",
                    ["Session", "Course", "Title", "Date", "Slot", "Max Marks"],
                    rows,
                ),
            ],
            "forms": [
                form_spec(
                    "Create Exam Session",
                    "exm-session",
                    url,
                    [
                        {
                            "name": "semester_id",
                            "label": "Semester",
                            "type": "select",
                            "required": True,
                            "options": sem_opts or ["NONE|No semester"],
                        },
                        {
                            "name": "code",
                            "label": "Session Code",
                            "type": "text",
                            "required": True,
                            "placeholder": "DEC2026",
                        },
                        {
                            "name": "name",
                            "label": "Session Name",
                            "type": "text",
                            "required": True,
                            "placeholder": "End Semester Dec 2026",
                        },
                        {
                            "name": "exam_type",
                            "label": "Type",
                            "type": "select",
                            "required": True,
                            "options": ["END_SEM", "MID_SEM", "SUPPLEMENTARY", "PRACTICAL"],
                        },
                        {
                            "name": "start_date",
                            "label": "Start Date",
                            "type": "date",
                            "required": True,
                        },
                        {"name": "end_date", "label": "End Date", "type": "date", "required": True},
                    ],
                    "Create Session",
                ),
                form_spec(
                    "Add Exam Schedule",
                    "exm-schedule",
                    url,
                    [
                        {
                            "name": "exam_session_id",
                            "label": "Exam Session",
                            "type": "select",
                            "required": True,
                            "options": sess_opts or ["NONE|No session"],
                        },
                        {
                            "name": "course_id",
                            "label": "Course",
                            "type": "select",
                            "required": True,
                            "options": course_opts or ["NONE|No courses"],
                        },
                        {
                            "name": "exam_date",
                            "label": "Exam Date",
                            "type": "date",
                            "required": True,
                        },
                        {
                            "name": "start_time",
                            "label": "Start Time",
                            "type": "text",
                            "required": True,
                            "default": "09:30",
                        },
                        {
                            "name": "end_time",
                            "label": "End Time",
                            "type": "text",
                            "required": True,
                            "default": "12:30",
                        },
                    ],
                    "Schedule Paper",
                ),
            ],
        }

    if sec == "eligibility":
        eligs = list(
            ExamEligibility.objects.select_related("exam_session").filter(institution_id=inst_id)[
                :60
            ]
        )
        rows = [
            [
                slookup[str(e.student_user_id)].roll_number
                if str(e.student_user_id) in slookup
                else "-",
                slookup[str(e.student_user_id)].full_name
                if str(e.student_user_id) in slookup
                else names.get(str(e.student_user_id), "-"),
                courses[str(e.course_id)].code if str(e.course_id) in courses else "-",
                f"{e.attendance_percent}%",
                "Cleared" if e.fee_cleared else "Due",
                "Eligible" if e.is_eligible else "Detained",
                e.override_reason or "-",
            ]
            for e in eligs
        ]
        elig_opts = [
            f"{e.id}|"
            + (
                slookup[str(e.student_user_id)].roll_number
                if str(e.student_user_id) in slookup
                else str(e.student_user_id)[:8]
            )
            + f" — {courses[str(e.course_id)].code if str(e.course_id) in courses else ''}"
            for e in eligs
        ]
        return {
            "page_title": "Eligibility Screening",
            "subtitle": "Attendance and fee-clearance screening with condonation override.",
            "sections": [
                table_spec(
                    "Candidate Eligibility",
                    ["Roll #", "Student", "Course", "Attendance", "Fee", "Status", "Override Note"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Override / Verify Eligibility",
                    "exm-elig-override",
                    url,
                    [
                        {
                            "name": "eligibility_id",
                            "label": "Candidate Record",
                            "type": "select",
                            "required": True,
                            "options": elig_opts or ["NONE|No eligibility records"],
                        },
                        {
                            "name": "is_eligible",
                            "label": "Decision",
                            "type": "select",
                            "required": True,
                            "options": ["YES|Mark Eligible (Condone)", "NO|Detain Candidate"],
                        },
                        {
                            "name": "override_reason",
                            "label": "Justification",
                            "type": "text",
                            "required": True,
                        },
                    ],
                    "Apply Eligibility Decision",
                )
            ],
        }

    if sec == "hall-tickets":
        tickets = list(
            HallTicket.objects.select_related("exam_session")
            .filter(institution_id=inst_id)
            .order_by("-issued_at")[:60]
        )
        rows = [
            [
                t.ticket_number,
                slookup[str(t.student_user_id)].roll_number
                if str(t.student_user_id) in slookup
                else "-",
                slookup[str(t.student_user_id)].full_name
                if str(t.student_user_id) in slookup
                else names.get(str(t.student_user_id), "-"),
                t.exam_session.code if t.exam_session else "-",
                t.room_code,
                t.seat_number,
                fmt_date(t.issued_at),
            ]
            for t in tickets
        ]
        return {
            "page_title": "Hall Tickets",
            "subtitle": "Issue hall tickets to eligible candidates for active exam sessions.",
            "sections": [
                table_spec(
                    "Issued Hall Tickets",
                    ["Ticket #", "Roll #", "Student", "Session", "Room", "Seat", "Issued On"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Issue Hall Tickets for Session",
                    "exm-hall-tickets",
                    url,
                    [
                        {
                            "name": "exam_session_id",
                            "label": "Exam Session",
                            "type": "select",
                            "required": True,
                            "options": sess_opts or ["NONE|No sessions"],
                        },
                        {
                            "name": "room_code",
                            "label": "Default Hall / Room",
                            "type": "text",
                            "required": True,
                            "default": "HALL-A",
                        },
                    ],
                    "Generate Hall Tickets",
                )
            ],
        }

    if sec == "seating":
        tickets = list(
            HallTicket.objects.select_related("exam_session")
            .filter(institution_id=inst_id)
            .order_by("room_code", "seat_number")[:60]
        )
        rows = [
            [
                t.room_code,
                t.seat_number,
                t.ticket_number,
                slookup[str(t.student_user_id)].full_name
                if str(t.student_user_id) in slookup
                else names.get(str(t.student_user_id), "-"),
                t.exam_session.code if t.exam_session else "-",
            ]
            for t in tickets
        ]
        return {
            "page_title": "Seating Plans",
            "subtitle": "Examination hall and seat allocation across sessions.",
            "sections": [
                table_spec(
                    "Hall Seating Arrangement",
                    ["Room", "Seat #", "Ticket #", "Candidate", "Session"],
                    rows,
                )
            ],
        }

    if sec == "duties":
        invs = list(
            InvigilatorAssignment.objects.select_related("exam_schedule__exam_session").filter(
                institution_id=inst_id
            )[:50]
        )
        evals = list(
            EvaluatorAssignment.objects.select_related("exam_schedule__exam_session").filter(
                institution_id=inst_id
            )[:50]
        )
        inv_rows = [
            [
                names.get(str(i.faculty_user_id), "-"),
                courses[str(i.exam_schedule.course_id)].code
                if i.exam_schedule and str(i.exam_schedule.course_id) in courses
                else "-",
                fmt_date(i.exam_schedule.exam_date) if i.exam_schedule else "-",
                i.room_code,
                i.duty_role,
            ]
            for i in invs
        ]
        eval_rows = [
            [
                names.get(str(e.faculty_user_id), "-"),
                courses[str(e.exam_schedule.course_id)].code
                if e.exam_schedule and str(e.exam_schedule.course_id) in courses
                else "-",
                f"{e.assigned_scripts}/{e.max_scripts}",
                e.status,
            ]
            for e in evals
        ]
        fac_opts = [
            f"{e.user_id}|{e.full_name} ({e.employee_code})"
            for e in Employee.objects.filter(institution_id=inst_id, user__isnull=False)[:50]
        ]
        return {
            "page_title": "Invigilation & Evaluator Duties",
            "subtitle": "Faculty exam hall invigilation and script evaluation assignments.",
            "sections": [
                table_spec(
                    "Invigilation Roster",
                    ["Faculty", "Course", "Exam Date", "Room", "Role"],
                    inv_rows,
                ),
                table_spec(
                    "Evaluator Assignments",
                    ["Evaluator", "Course", "Scripts Assigned/Max", "Status"],
                    eval_rows,
                ),
            ],
            "forms": [
                form_spec(
                    "Assign Invigilator Duty",
                    "exm-duty",
                    url,
                    [
                        {
                            "name": "exam_schedule_id",
                            "label": "Exam Schedule",
                            "type": "select",
                            "required": True,
                            "options": sched_opts or ["NONE|No schedules"],
                        },
                        {
                            "name": "faculty_user_id",
                            "label": "Faculty",
                            "type": "select",
                            "required": True,
                            "options": fac_opts or ["NONE|No faculty"],
                        },
                        {
                            "name": "room_code",
                            "label": "Room Code",
                            "type": "text",
                            "required": True,
                            "default": "HALL-A",
                        },
                        {
                            "name": "duty_role",
                            "label": "Duty Role",
                            "type": "select",
                            "required": True,
                            "options": ["CHIEF_SUPERINTENDENT", "INVIGILATOR", "RELIEVER", "SQUAD"],
                        },
                    ],
                    "Assign Duty",
                )
            ],
        }

    if sec == "marks":
        marks = list(
            ExamMarksEntry.objects.select_related("exam_session").filter(institution_id=inst_id)[
                :60
            ]
        )
        bundles = list(
            AnswerSheetBundle.objects.select_related("exam_schedule").filter(
                institution_id=inst_id
            )[:30]
        )
        rows = [
            [
                slookup[str(m.student_user_id)].roll_number
                if str(m.student_user_id) in slookup
                else "-",
                courses[str(m.course_id)].code if str(m.course_id) in courses else "-",
                m.exam_session.code if m.exam_session else "-",
                f"{m.internal_marks} + {m.external_marks} = {m.total_marks}",
                m.grade or "-",
                "Locked" if m.locked else ("Moderated" if m.moderated else "Draft"),
            ]
            for m in marks
        ]
        b_rows = [
            [
                b.bundle_code,
                b.anonymous_code_prefix,
                str(b.script_count),
                names.get(str(b.evaluator_user_id), "-"),
                b.status,
            ]
            for b in bundles
        ]
        return {
            "page_title": "Marks Moderation",
            "subtitle": "Internal + external marks entry verification, moderation, and lock.",
            "sections": [
                table_spec(
                    "Exam Marks Ledger",
                    ["Roll #", "Course", "Session", "Marks (Int+Ext=Total)", "Grade", "Lock State"],
                    rows,
                ),
                table_spec(
                    "Answer Sheet Bundles",
                    ["Bundle Code", "Anon Prefix", "Scripts", "Evaluator", "Status"],
                    b_rows,
                ),
            ],
            "forms": [
                form_spec(
                    "Moderate & Lock Session Marks",
                    "exm-lock-marks",
                    url,
                    [
                        {
                            "name": "exam_session_id",
                            "label": "Exam Session",
                            "type": "select",
                            "required": True,
                            "options": sess_opts or ["NONE|No sessions"],
                        }
                    ],
                    "Lock Session Marks",
                )
            ],
        }

    if sec == "results":
        res = list(
            StudentSemesterResult.objects.select_related("exam_session").filter(
                institution_id=inst_id
            )[:60]
        )
        rows = [
            [
                slookup[str(r.student_user_id)].roll_number
                if str(r.student_user_id) in slookup
                else "-",
                slookup[str(r.student_user_id)].full_name
                if str(r.student_user_id) in slookup
                else names.get(str(r.student_user_id), "-"),
                r.exam_session.code if r.exam_session else "-",
                f"{r.earned_credits}/{r.total_credits}",
                str(r.sgpa),
                str(r.cgpa),
                r.result_status,
            ]
            for r in res
        ]
        return {
            "page_title": "Result Publishing & Transcripts",
            "subtitle": "Publish semester SGPA/CGPA results and issue verified transcripts.",
            "sections": [
                table_spec(
                    "Semester Results",
                    [
                        "Roll #",
                        "Student",
                        "Session",
                        "Credits Earned/Total",
                        "SGPA",
                        "CGPA",
                        "Status",
                    ],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Publish Exam Session Results",
                    "exm-publish",
                    url,
                    [
                        {
                            "name": "exam_session_id",
                            "label": "Exam Session",
                            "type": "select",
                            "required": True,
                            "options": sess_opts or ["NONE|No sessions"],
                        }
                    ],
                    "Publish Results",
                )
            ],
        }

    if sec == "revaluation":
        revs = list(
            RevaluationRequest.objects.select_related("exam_session", "marks_entry").filter(
                institution_id=inst_id
            )
        )
        rows = [
            [
                slookup[str(r.student_user_id)].full_name
                if str(r.student_user_id) in slookup
                else names.get(str(r.student_user_id), "-"),
                courses[str(r.marks_entry.course_id)].code
                if r.marks_entry and str(r.marks_entry.course_id) in courses
                else "-",
                r.exam_session.code if r.exam_session else "-",
                r.reason,
                str(r.marks_entry.external_marks) if r.marks_entry else "-",
                str(r.revised_external_marks) if r.revised_external_marks is not None else "-",
                r.status,
            ]
            for r in revs
        ]
        rev_opts = [
            f"{r.id}|"
            + (
                slookup[str(r.student_user_id)].roll_number
                if str(r.student_user_id) in slookup
                else str(r.id)[:8]
            )
            + " ("
            + (
                courses[str(r.marks_entry.course_id)].code
                if r.marks_entry and str(r.marks_entry.course_id) in courses
                else ""
            )
            + ")"
            for r in revs
        ]
        return {
            "page_title": "Revaluation & Appeals",
            "subtitle": "Resolve student revaluation requests and update external marks.",
            "sections": [
                table_spec(
                    "Revaluation Queue",
                    ["Student", "Course", "Session", "Reason", "Orig Ext", "Revised Ext", "Status"],
                    rows,
                )
            ],
            "forms": [
                form_spec(
                    "Resolve Revaluation Request",
                    "exm-reval",
                    url,
                    [
                        {
                            "name": "reval_id",
                            "label": "Revaluation Request",
                            "type": "select",
                            "required": True,
                            "options": rev_opts or ["NONE|No requests"],
                        },
                        {
                            "name": "status",
                            "label": "Decision",
                            "type": "select",
                            "required": True,
                            "options": [
                                "COMPLETED|Revised & Completed",
                                "NO_CHANGE|No Change",
                                "REJECTED|Rejected",
                            ],
                        },
                        {
                            "name": "revised_external_marks",
                            "label": "Revised External Marks",
                            "type": "number",
                            "required": False,
                        },
                        {
                            "name": "evaluator_remarks",
                            "label": "Remarks",
                            "type": "text",
                            "required": True,
                        },
                    ],
                    "Resolve Revaluation",
                )
            ],
        }

    if sec == "convocation":
        events = list(
            ConvocationEvent.objects.filter(institution_id=inst_id).order_by("-ceremony_date")
        )
        apps = list(GraduationApplication.objects.filter(institution_id=inst_id)[:40])
        certs = list(
            DegreeCertificate.objects.select_related("convocation")
            .filter(institution_id=inst_id)
            .order_by("-issued_at")[:40]
        )
        reissues = list(
            CertificateReissueRequest.objects.select_related("original_certificate").filter(
                institution_id=inst_id
            )[:25]
        )
        ev_opts = [f"{e.id}|{e.code} — {e.name}" for e in events]
        grad_stud_opts = [
            f"{a.student_user_id}|"
            + (
                slookup[str(a.student_user_id)].full_name
                if str(a.student_user_id) in slookup
                else str(a.student_user_id)[:8]
            )
            + f" ({a.status})"
            for a in apps
        ]
        return {
            "page_title": "Convocation & Degree Certificates",
            "subtitle": "Graduation applications, convocation ceremonies, and verified degrees.",
            "sections": [
                table_spec(
                    "Convocation Ceremonies",
                    ["Code", "Name", "Date", "Venue"],
                    [[e.code, e.name, fmt_date(e.ceremony_date), e.venue] for e in events],
                ),
                table_spec(
                    "Graduation Applications",
                    ["Student", "Credit Check", "Clearance", "Status"],
                    [
                        [
                            slookup[str(a.student_user_id)].full_name
                            if str(a.student_user_id) in slookup
                            else names.get(str(a.student_user_id), "-"),
                            "Passed" if a.credit_check_passed else "Pending",
                            "Passed" if a.clearance_passed else "Pending",
                            a.status,
                        ]
                        for a in apps
                    ],
                ),
                table_spec(
                    "Issued Degree Certificates",
                    ["Cert #", "Student", "Programme", "CGPA", "Class", "Issued"],
                    [
                        [
                            c.certificate_number,
                            slookup[str(c.student_user_id)].full_name
                            if str(c.student_user_id) in slookup
                            else names.get(str(c.student_user_id), "-"),
                            c.programme_name,
                            str(c.cgpa),
                            c.award_class,
                            fmt_date(c.issued_at),
                        ]
                        for c in certs
                    ],
                ),
                table_spec(
                    "Reissue Requests",
                    ["Certificate #", "Reason", "Fee Cleared", "Status"],
                    [
                        [
                            r.original_certificate.certificate_number,
                            r.reason,
                            "Yes" if r.fee_cleared else "No",
                            r.status,
                        ]
                        for r in reissues
                    ],
                ),
            ],
            "forms": [
                form_spec(
                    "Create Convocation Ceremony",
                    "exm-convocation",
                    url,
                    [
                        {
                            "name": "code",
                            "label": "Ceremony Code",
                            "type": "text",
                            "required": True,
                            "placeholder": "CONV-2026",
                        },
                        {"name": "name", "label": "Title", "type": "text", "required": True},
                        {
                            "name": "ceremony_date",
                            "label": "Ceremony Date",
                            "type": "date",
                            "required": True,
                        },
                        {"name": "venue", "label": "Venue", "type": "text", "required": True},
                    ],
                    "Create Ceremony",
                ),
                form_spec(
                    "Issue Degree Certificate",
                    "exm-degree",
                    url,
                    [
                        {
                            "name": "convocation_id",
                            "label": "Convocation",
                            "type": "select",
                            "required": True,
                            "options": ev_opts or ["NONE|Create Convocation first"],
                        },
                        {
                            "name": "student_user_id",
                            "label": "Graduating Student",
                            "type": "select",
                            "required": True,
                            "options": grad_stud_opts or ["NONE|No applications"],
                        },
                        {
                            "name": "programme_name",
                            "label": "Programme",
                            "type": "text",
                            "required": True,
                            "default": "B.Tech Computer Science",
                        },
                        {
                            "name": "cgpa",
                            "label": "Final CGPA",
                            "type": "number",
                            "required": True,
                            "default": "8.50",
                        },
                    ],
                    "Issue Certificate",
                ),
            ],
        }

    if sec == "incidents":
        incs = list(
            AntiRaggingIncident.objects.filter(institution_id=inst_id).order_by("-incident_date")[
                :40
            ]
        )
        qps = list(
            QuestionPaper.objects.select_related("exam_schedule").filter(institution_id=inst_id)[
                :30
            ]
        )
        inc_rows = [
            [
                i.incident_number,
                fmt_date(i.incident_date),
                i.location,
                i.severity,
                i.description[:60],
                i.status,
            ]
            for i in incs
        ]
        qp_rows = [
            [
                courses[str(q.exam_schedule.course_id)].code
                if q.exam_schedule and str(q.exam_schedule.course_id) in courses
                else "-",
                q.set_code,
                q.status,
            ]
            for q in qps
        ]
        return {
            "page_title": "Unfair Means & Paper Security",
            "subtitle": "Malpractice incident reporting and question paper set clearance.",
            "sections": [
                table_spec(
                    "Examination Incidents & Unfair Means",
                    ["Incident #", "Date", "Hall / Location", "Severity", "Description", "Status"],
                    inc_rows,
                ),
                table_spec(
                    "Question Paper Sets", ["Course", "Set Code", "Approval Status"], qp_rows
                ),
            ],
            "forms": [
                form_spec(
                    "Log Exam Incident / Unfair Means",
                    "exm-incident",
                    url,
                    [
                        {
                            "name": "location",
                            "label": "Hall / Room",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "severity",
                            "label": "Severity",
                            "type": "select",
                            "required": True,
                            "options": ["LOW", "MEDIUM", "HIGH"],
                        },
                        {
                            "name": "description",
                            "label": "Incident Summary",
                            "type": "textarea",
                            "required": True,
                        },
                    ],
                    "Record Incident",
                )
            ],
        }

    # overview
    return {
        "page_title": "Exam Controller Dashboard",
        "subtitle": f"Active Exam Sessions: {len(sessions)}",
        "kpis": [
            {
                "label": "Exam Sessions",
                "value": str(len(sessions)),
                "sub": f"{len(schedules)} scheduled papers",
            },
            {
                "label": "Hall Tickets",
                "value": str(HallTicket.objects.filter(institution_id=inst_id).count()),
                "sub": "Issued across sessions",
            },
            {
                "label": "Marks Entries",
                "value": str(ExamMarksEntry.objects.filter(institution_id=inst_id).count()),
                "sub": "Moderated / pending",
            },
            {
                "label": "Revaluations",
                "value": str(
                    RevaluationRequest.objects.filter(institution_id=inst_id)
                    .exclude(status="COMPLETED")
                    .count()
                ),
                "sub": "Open appeals",
            },
        ],
        "sections": [
            table_spec(
                "Exam Sessions",
                ["Code", "Name", "Type", "Start", "End", "Published"],
                [
                    [
                        s.code,
                        s.name,
                        s.exam_type,
                        fmt_date(s.start_date),
                        fmt_date(s.end_date),
                        "Published" if s.results_published else "Draft",
                    ]
                    for s in sessions[:6]
                ],
            )
        ],
    }


def exam_controller_action(
    inst_id: UUID, user_id: str, action: str, payload: dict[str, Any]
) -> ActionResult:
    if action == "exm-session":
        sem_id = _split_opt(payload.get("semester_id"))
        code = str(payload.get("code") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        sd = _safe_date(payload.get("start_date"), date.today())
        ed = _safe_date(payload.get("end_date"), sd)
        if sem_id in ("", "NONE") or not code or not name or not sd or not ed:
            return ActionResult(False, "Semester, session code, name, and dates are required.")
        if ExamSession.objects.filter(institution_id=inst_id, code=code).exists():
            return ActionResult(False, f"Exam session {code} already exists.")
        obj = ExamSession.objects.create(
            institution_id=inst_id,
            semester_id=sem_id,
            code=code,
            name=name,
            exam_type=str(payload.get("exam_type") or "END_SEM"),
            start_date=sd,
            end_date=ed,
        )
        return ActionResult(True, f"Exam session {code} created.", str(obj.id))

    if action == "exm-schedule":
        sess_id = _split_opt(payload.get("exam_session_id"))
        course_id = _split_opt(payload.get("course_id"))
        ed = _safe_date(payload.get("exam_date"), date.today())
        if sess_id in ("", "NONE") or course_id in ("", "NONE") or not ed:
            return ActionResult(False, "Session, course, and date are required.")
        try:
            st = time.fromisoformat(str(payload.get("start_time") or "09:30").strip())
            et = time.fromisoformat(str(payload.get("end_time") or "12:30").strip())
        except ValueError:
            return ActionResult(False, "Times must be HH:MM.")
        obj, _ = ExamSchedule.objects.update_or_create(
            institution_id=inst_id,
            exam_session_id=sess_id,
            course_id=course_id,
            defaults={"exam_date": ed, "start_time": st, "end_time": et, "max_marks": 100},
        )
        return ActionResult(True, f"Exam scheduled for {ed.isoformat()}.", str(obj.id))

    if action == "exm-elig-override":
        elig_id = _split_opt(payload.get("eligibility_id"))
        elig = ExamEligibility.objects.filter(institution_id=inst_id, id=elig_id).first()
        if not elig:
            return ActionResult(False, "Eligibility record not found.")
        elig.is_eligible = _split_opt(payload.get("is_eligible")) == "YES"
        elig.override_reason = str(payload.get("override_reason") or "").strip()
        elig.save(update_fields=["is_eligible", "override_reason", "updated_at"])
        return ActionResult(True, "Eligibility decision updated.", str(elig.id))

    if action == "exm-hall-tickets":
        sess_id = _split_opt(payload.get("exam_session_id"))
        room = str(payload.get("room_code") or "HALL-A").strip().upper()
        sess = ExamSession.objects.filter(institution_id=inst_id, id=sess_id).first()
        if not sess:
            return ActionResult(False, "Exam session not found.")
        elig_uids = list(
            ExamEligibility.objects.filter(
                institution_id=inst_id, exam_session_id=sess.id, is_eligible=True
            )
            .values_list("student_user_id", flat=True)
            .distinct()
        )
        if not elig_uids:
            elig_uids = list(
                StudentRecord.objects.filter(
                    institution_id=inst_id, user__isnull=False
                ).values_list("user_id", flat=True)[:20]
            )
        created = 0
        with transaction.atomic():
            for idx, suid in enumerate(elig_uids, start=1):
                _, is_new = HallTicket.objects.get_or_create(
                    institution_id=inst_id,
                    exam_session_id=sess.id,
                    student_user_id=suid,
                    defaults={
                        "ticket_number": f"HT-{sess.code}-{idx:04d}",
                        "room_code": room,
                        "seat_number": f"S-{idx:03d}",
                    },
                )
                if is_new:
                    created += 1
        return ActionResult(True, f"Issued {created} hall tickets for {sess.code}.", str(sess.id))

    if action == "exm-duty":
        sched_id = _split_opt(payload.get("exam_schedule_id"))
        fac_id = _split_opt(payload.get("faculty_user_id"))
        room = str(payload.get("room_code") or "HALL-A").strip().upper()
        if sched_id in ("", "NONE") or fac_id in ("", "NONE"):
            return ActionResult(False, "Schedule and faculty are required.")
        obj = InvigilatorAssignment.objects.create(
            institution_id=inst_id,
            exam_schedule_id=sched_id,
            faculty_user_id=fac_id,
            room_code=room,
            duty_role=str(payload.get("duty_role") or "INVIGILATOR"),
        )
        return ActionResult(True, f"Invigilation duty assigned in {room}.", str(obj.id))

    if action == "exm-lock-marks":
        sess_id = _split_opt(payload.get("exam_session_id"))
        cnt = ExamMarksEntry.objects.filter(institution_id=inst_id, exam_session_id=sess_id).update(
            moderated=True, locked=True
        )
        return ActionResult(True, f"Locked and moderated {cnt} marks entries.", sess_id)

    if action == "exm-publish":
        sess_id = _split_opt(payload.get("exam_session_id"))
        sess = ExamSession.objects.filter(institution_id=inst_id, id=sess_id).first()
        if not sess:
            return ActionResult(False, "Exam session not found.")
        now_utc = datetime.now(UTC)
        with transaction.atomic():
            sess.results_published = True
            sess.published_at = now_utc
            sess.save(update_fields=["results_published", "published_at", "updated_at"])
            by_student: dict[Any, list[ExamMarksEntry]] = {}
            for m in ExamMarksEntry.objects.filter(institution_id=inst_id, exam_session=sess):
                by_student.setdefault(m.student_user_id, []).append(m)
            for suid, entries in by_student.items():
                tot_cr = sum((e.credits for e in entries), Decimal("0"))
                earned_cr = sum((e.credits for e in entries if e.passed), Decimal("0"))
                pts = sum((e.credits * e.grade_point for e in entries), Decimal("0"))
                sgpa = (pts / tot_cr).quantize(Decimal("0.01")) if tot_cr > 0 else Decimal("0")
                status = "PASS" if all(e.passed for e in entries) else "FAIL"
                StudentSemesterResult.objects.update_or_create(
                    institution_id=inst_id,
                    exam_session=sess,
                    student_user_id=suid,
                    defaults={
                        "total_credits": tot_cr,
                        "earned_credits": earned_cr,
                        "sgpa": sgpa,
                        "cgpa": sgpa,
                        "result_status": status,
                        "published_at": now_utc,
                    },
                )
        return ActionResult(
            True,
            f"Published results for {sess.code} ({len(by_student)} students).",
            str(sess.id),
        )

    if action == "exm-reval":
        rev_id = _split_opt(payload.get("reval_id"))
        rev = RevaluationRequest.objects.filter(institution_id=inst_id, id=rev_id).first()
        if not rev:
            return ActionResult(False, "Revaluation request not found.")
        rev.status = _split_opt(payload.get("status")) or "COMPLETED"
        rev.evaluator_remarks = str(payload.get("evaluator_remarks") or "").strip()
        rev.resolved_at = datetime.now(UTC)
        raw_marks = str(payload.get("revised_external_marks") or "").strip()
        if raw_marks:
            rev.revised_external_marks = _safe_dec(raw_marks)
        rev.save()
        return ActionResult(True, f"Revaluation marked {rev.status}.", str(rev.id))

    if action == "exm-incident":
        loc = str(payload.get("location") or "").strip()
        desc = str(payload.get("description") or "").strip()
        if not loc or not desc:
            return ActionResult(False, "Location and summary are required.")
        count = AntiRaggingIncident.objects.filter(institution_id=inst_id).count() + 1
        obj = AntiRaggingIncident.objects.create(
            institution_id=inst_id,
            incident_number=f"EXM-INC-{count:04d}",
            reported_by_user_id=UUID(user_id),
            location=loc,
            incident_date=date.today(),
            description=desc,
            severity=str(payload.get("severity") or "MEDIUM"),
            status="REPORTED",
        )
        return ActionResult(True, f"Incident {obj.incident_number} recorded.", str(obj.id))

    if action == "exm-convocation":
        code = str(payload.get("code") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        cd = _safe_date(payload.get("ceremony_date"), date.today())
        venue = str(payload.get("venue") or "").strip()
        if not code or not name or not cd or not venue:
            return ActionResult(False, "Code, title, date, and venue are required.")
        obj = ConvocationEvent.objects.create(
            institution_id=inst_id, code=code, name=name, ceremony_date=cd, venue=venue
        )
        return ActionResult(True, f"Convocation {code} created.", str(obj.id))

    if action == "exm-degree":
        cid = _split_opt(payload.get("convocation_id"))
        suid = _split_opt(payload.get("student_user_id"))
        pname = str(payload.get("programme_name") or "").strip()
        if cid in ("", "NONE") or suid in ("", "NONE") or not pname:
            return ActionResult(False, "Convocation, student, and programme are required.")
        cnt = DegreeCertificate.objects.filter(institution_id=inst_id).count() + 1
        cgpa = _safe_dec(payload.get("cgpa"), "8.0")
        cls = "First Class with Distinction" if cgpa >= Decimal("7.5") else "First Class"
        obj = DegreeCertificate.objects.create(
            institution_id=inst_id,
            student_user_id=suid,
            convocation_id=cid,
            certificate_type="DEGREE",
            certificate_number=f"DEG-{date.today().year}-{cnt:05d}",
            verification_code=f"VER-{cnt:06d}",
            programme_name=pname,
            cgpa=cgpa,
            award_class=cls,
        )
        return ActionResult(
            True, f"Degree certificate {obj.certificate_number} issued.", str(obj.id)
        )

    return ActionResult(False, f"Unsupported exam controller action: {action}")
