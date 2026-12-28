from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from asgiref.sync import sync_to_async
from django.utils import timezone
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.academic.models import (
    AcademicCalendarEvent,
    AcademicYear,
    Course,
    CourseOffering,
    CourseRegistration,
    Programme,
    Semester,
)
from apps.academic.services import get_faculty_workload
from apps.accreditation.models import EvidenceItem
from apps.admission.models import AdmissionApplication, AdmissionCycle, StudentRecord
from apps.campus_ops.models import HostelRoom, TransportRoute
from apps.communication.models import Circular
from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.examination.models import (
    ExamEligibility,
    ExamMarksEntry,
    ExamSchedule,
    ExamSession,
    HallTicket,
    RevaluationRequest,
    StudentSemesterResult,
)
from apps.finance.models import DepartmentBudget
from apps.hr.models import Employee, LeaveRequest
from apps.portal.common import (
    PortalCtx,
    current_ay_and_sem,
    day_name,
    day_number,
    get_portal_ext,
    iso_date,
    require_portal_roles,
    resolve_portal_ctx,
    update_portal_ext,
)
from apps.student_dev.models import GrievanceTicket
from apps.system.auth import AuthActor, resolve_actor
from apps.system.models import Department, User
from apps.teaching.models import (
    Assignment,
    AssignmentSubmission,
    Classroom,
    ClassSession,
    StudentAttendance,
    TimetableSlot,
)

academics_roles_router = Router(tags=["portal-academics"])


def _parse_period(period: str) -> tuple[time, time]:
    parts = [p.strip() for p in period.split("-")]
    if len(parts) == 2:
        try:
            h1, m1 = [int(x) for x in parts[0].split(":")]
            h2, m2 = [int(x) for x in parts[1].split(":")]
            return time(h1, m1), time(h2, m2)
        except ValueError:
            pass
    return time(9, 0), time(10, 0)


# --- Faculty ---
@academics_roles_router.get("/faculty/dashboard", guards=[AllowAny()])
async def faculty_dashboard(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "faculty", "hod", "principal")
        with tenant_atomic(ctx.inst_id):
            offerings = list(
                CourseOffering.objects.select_related("course", "semester", "faculty_user")
                .filter(institution_id=ctx.inst_id)
                .order_by("course__code")
            )
            my_offs = [o for o in offerings if o.faculty_user_id == ctx.user.id] or offerings[:4]
            subjects = [
                {
                    "code": o.course.code,
                    "name": o.course.title,
                    "semester": o.semester.term_number,
                    "credits": float(o.course.credits),
                    "type": o.course.course_type.title(),
                }
                for o in my_offs
            ]
            students = [
                {
                    "id": str(s.user_id or s.id),
                    "name": s.full_name,
                    "roll_no": s.roll_number,
                    "semester": s.current_semester,
                }
                for s in StudentRecord.objects.filter(institution_id=ctx.inst_id).order_by(
                    "roll_number"
                )[:40]
            ]
            off_map = {o.id: o for o in my_offs}
            my_off_ids = list(off_map.keys())
            tt = [
                {
                    "subject_code": off_map[sl.course_offering_id].course.code,
                    "room": sl.classroom.code if sl.classroom else "LH-301",
                    "day": day_name(sl.day_of_week),
                    "period": f"{sl.start_time.strftime('%H:%M')}-{sl.end_time.strftime('%H:%M')}",
                }
                for sl in TimetableSlot.objects.select_related("classroom").filter(
                    institution_id=ctx.inst_id, course_offering_id__in=my_off_ids
                )
                if sl.course_offering_id in off_map
            ]
            my_asns = list(
                Assignment.objects.filter(
                    institution_id=ctx.inst_id, course_offering_id__in=my_off_ids
                ).order_by("-created_at")
            )
            asns = [
                {
                    "id": str(a.id),
                    "title": a.title,
                    "subject_code": off_map[a.course_offering_id].course.code,
                    "due_date": iso_date(a.due_at),
                    "max_marks": float(a.max_marks),
                }
                for a in my_asns
                if a.course_offering_id in off_map
            ]
            subs = [
                {
                    "id": str(sb.id),
                    "assignment": sb.assignment.title,
                    "student_id": str(sb.student_user_id),
                    "marks": float(sb.marks_awarded) if sb.marks_awarded is not None else None,
                }
                for sb in AssignmentSubmission.objects.select_related("assignment").filter(
                    institution_id=ctx.inst_id, assignment_id__in=[a.id for a in my_asns]
                )
            ]
            att_rows = []
            for st in students[:20]:
                for sb in subjects[:2]:
                    att_rows.append(
                        {
                            "subject_code": sb["code"],
                            "student_id": st["id"],
                            "percentage": 85.0,
                            "shortage": False,
                            "locked": False,
                            "attended": 17,
                            "conducted": 20,
                        }
                    )
            marks_rows = [
                {
                    "subject_code": "CS501",
                    "exam": "Mid-Term",
                    "student_id": str(m.student_user_id),
                    "marks": float(m.internal_marks),
                    "max_marks": 40,
                }
                for m in ExamMarksEntry.objects.filter(institution_id=ctx.inst_id)[:20]
            ]
            leaves = (
                [
                    {
                        "id": str(lv.id),
                        "reason": lv.reason,
                        "from_date": str(lv.start_date),
                        "to_date": str(lv.end_date),
                        "status": lv.status.title(),
                    }
                    for lv in LeaveRequest.objects.filter(
                        institution_id=ctx.inst_id, employee=ctx.employee
                    )
                ]
                if ctx.employee
                else []
            )
            ext = get_portal_ext(ctx.institution)
            return {
                "ok": True,
                "profile": {
                    "id": str(ctx.user.id),
                    "emp_id": ctx.employee.employee_code if ctx.employee else "FAC-101",
                    "name": ctx.user.full_name or ctx.user.email,
                    "department_id": ctx.department_code or "CSE",
                    "designation": ctx.employee.designation
                    if ctx.employee
                    else "Associate Professor",
                    "status": "Active",
                },
                "kpis": {
                    "assigned_subjects": len(subjects),
                    "assigned_students": len(students),
                    "todays_classes": len(tt),
                    "pending_tasks": sum(1 for sb in subs if sb["marks"] is None),
                    "shortage_students": 0,
                    "pending_evaluations": sum(1 for sb in subs if sb["marks"] is None),
                },
                "subjects": subjects,
                "students": students,
                "timetable": tt,
                "attendance": att_rows,
                "assignments": asns,
                "submissions": subs,
                "internal_marks": marks_rows,
                "exams": [
                    {
                        "name": es.name,
                        "subject_code": subjects[0]["code"] if subjects else "CS501",
                        "date": str(es.start_date),
                    }
                    for es in ExamSession.objects.filter(institution_id=ctx.inst_id)[:5]
                ],
                "requests": [
                    {
                        "category": g.category,
                        "description": g.description,
                        "status": g.status.title(),
                    }
                    for g in GrievanceTicket.objects.filter(institution_id=ctx.inst_id)[:10]
                ],
                "naac_evidence": [
                    {
                        "id": str(ev.id),
                        "title": ev.title,
                        "criterion": ev.metric.criterion_code,
                        "hod_status": "Verified" if ev.verified else "Pending",
                    }
                    for ev in EvidenceItem.objects.select_related("metric").filter(
                        institution_id=ctx.inst_id
                    )[:10]
                ],
                "leaves": leaves,
                "invigilation_duties": list(ext.get("exam_duties") or []),
                "notifications": [],
            }

    return await sync_to_async(_run)()


@academics_roles_router.get("/faculty/attendance", guards=[AllowAny()])
async def faculty_get_attendance(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    subject_code: Annotated[str, Query()] = "",
    date_str: Annotated[str, Query(alias="date")] = "",
    period: Annotated[str, Query()] = "09:00-10:00",
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "faculty", "hod")
        target_date = date.fromisoformat(date_str) if date_str else timezone.now().date()
        t_start, _ = _parse_period(period)
        with tenant_atomic(ctx.inst_id):
            off = CourseOffering.objects.filter(
                institution_id=ctx.inst_id, course__code=subject_code
            ).first()
            if off is None:
                return {"ok": True, "marked": False, "locked": False, "marks": {}}
            sess = ClassSession.objects.filter(
                institution_id=ctx.inst_id,
                course_offering_id=off.id,
                session_date=target_date,
            ).first()
            if sess is None:
                return {"ok": True, "marked": False, "locked": False, "marks": {}}
            rows = StudentAttendance.objects.filter(institution_id=ctx.inst_id, class_session=sess)
            marks = {
                str(r.student_user_id): (
                    "Present" if r.status == StudentAttendance.Status.PRESENT else "Absent"
                )
                for r in rows
            }
            locked = (timezone.now().date() - target_date).days > 2
            return {"ok": True, "marked": bool(marks), "locked": locked, "marks": marks}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/attendance/mark", guards=[AllowAny()])
async def faculty_mark_attendance(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "faculty", "hod")
        subject_code = str(payload.get("subject_code") or "")
        student_id = UUID(str(payload.get("student_id")))
        present = bool(payload.get("present", True))
        target_date = (
            date.fromisoformat(str(payload["date"]))
            if payload.get("date")
            else timezone.now().date()
        )
        if (timezone.now().date() - target_date).days > 2:
            raise ValidationDomainError(
                "This period is locked (>48h). Use an Attendance Correction request."
            )
        t_start, t_end = _parse_period(str(payload.get("period") or "09:00-10:00"))

        with tenant_atomic(ctx.inst_id):
            off = CourseOffering.objects.filter(
                institution_id=ctx.inst_id, course__code=subject_code
            ).first()
            if off is None:
                raise NotFoundError(f"Course offering not found for {subject_code}")
            sess, _ = ClassSession.objects.get_or_create(
                institution_id=ctx.inst_id,
                course_offering_id=off.id,
                session_date=target_date,
                defaults={
                    "topic": f"{subject_code} Lecture ({t_start.strftime('%H:%M')})",
                    "conducted_by_id": ctx.user.id,
                },
            )
            StudentAttendance.objects.update_or_create(
                institution_id=ctx.inst_id,
                class_session=sess,
                student_user_id=student_id,
                defaults={
                    "status": (
                        StudentAttendance.Status.PRESENT
                        if present
                        else StudentAttendance.Status.ABSENT
                    ),
                },
            )
        return {"ok": True}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/assignments", status_code=201, guards=[AllowAny()])
async def faculty_create_assignment(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "faculty", "hod")
        code = str(payload.get("subject_code") or "")
        due_str = str(payload.get("due_date") or "")
        due_dt = (
            timezone.make_aware(datetime.fromisoformat(f"{due_str}T23:59:00"))
            if due_str
            else timezone.now()
        )
        with tenant_atomic(ctx.inst_id):
            off = CourseOffering.objects.filter(
                institution_id=ctx.inst_id, course__code=code
            ).first()
            if off is None:
                off = CourseOffering.objects.filter(institution_id=ctx.inst_id).first()
            if off is None:
                raise NotFoundError("No course offering available")
            asn = Assignment.objects.create(
                institution_id=ctx.inst_id,
                course_offering_id=off.id,
                title=str(payload.get("title") or "Assignment"),
                due_at=due_dt,
                max_marks=Decimal(str(payload.get("max_marks") or 20)),
            )
            return {"ok": True, "id": str(asn.id)}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/marks", status_code=201, guards=[AllowAny()])
async def faculty_enter_marks(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "faculty", "hod")
        uid = UUID(str(payload.get("student_id")))
        code = str(payload.get("subject_code") or "")
        marks_val = Decimal(str(payload.get("marks") or 0))
        with tenant_atomic(ctx.inst_id):
            sess = ExamSession.objects.filter(institution_id=ctx.inst_id).first()
            if sess is None:
                sem = Semester.objects.filter(institution_id=ctx.inst_id).first()
                if sem is None:
                    raise NotFoundError("No semester or exam session found")
                sess = ExamSession.objects.create(
                    institution_id=ctx.inst_id,
                    semester_id=sem.id,
                    code="ENDSEM-2026",
                    name="End Semester 2026",
                    start_date=timezone.now().date(),
                    end_date=timezone.now().date(),
                )
            course = Course.objects.filter(institution_id=ctx.inst_id, code=code).first()
            if course is None:
                course = Course.objects.filter(institution_id=ctx.inst_id).first()
            if course is None:
                raise NotFoundError("Course not found")
            entry, _ = ExamMarksEntry.objects.update_or_create(
                institution_id=ctx.inst_id,
                exam_session=sess,
                course_id=course.id,
                student_user_id=uid,
                defaults={
                    "internal_marks": marks_val,
                    "total_marks": marks_val,
                    "credits": course.credits,
                },
            )
            return {"ok": True, "id": str(entry.id)}

    return await sync_to_async(_run)()


# --- HOD ---
@academics_roles_router.get("/hod/dashboard", guards=[AllowAny()])
async def hod_dashboard(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "hod", "principal")
        ay_code, sem_label = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            dept = Department.objects.filter(institution_id=ctx.inst_id).first()
            faculty = [
                {
                    "id": str(e.id),
                    "emp_id": e.employee_code,
                    "name": e.full_name,
                    "designation": e.designation,
                    "status": e.status.title(),
                }
                for e in Employee.objects.filter(institution_id=ctx.inst_id)[:25]
            ]
            students = [
                {
                    "id": str(s.user_id or s.id),
                    "roll_no": s.roll_number,
                    "name": s.full_name,
                    "semester": s.current_semester,
                }
                for s in StudentRecord.objects.filter(institution_id=ctx.inst_id)[:30]
            ]
            subjects = [
                {
                    "code": c.code,
                    "name": c.title,
                    "credits": float(c.credits),
                    "type": c.course_type.title(),
                }
                for c in Course.objects.filter(institution_id=ctx.inst_id)[:20]
            ]
            all_offs = {
                o.id: o
                for o in CourseOffering.objects.select_related("course", "faculty_user").filter(
                    institution_id=ctx.inst_id
                )
            }
            tt = [
                {
                    "day": day_name(sl.day_of_week),
                    "period": f"{sl.start_time.strftime('%H:%M')}-{sl.end_time.strftime('%H:%M')}",
                    "subject_code": all_offs[sl.course_offering_id].course.code,
                    "room": sl.classroom.code if sl.classroom else "LH-301",
                    "faculty": all_offs[sl.course_offering_id].faculty_user.full_name
                    if all_offs[sl.course_offering_id].faculty_user
                    else "Faculty",
                }
                for sl in TimetableSlot.objects.select_related("classroom").filter(
                    institution_id=ctx.inst_id
                )[:30]
                if sl.course_offering_id in all_offs
            ]
            leaves = [
                {
                    "id": str(lv.id),
                    "user_id": str(lv.employee_id),
                    "reason": lv.reason,
                    "from_date": str(lv.start_date),
                    "to_date": str(lv.end_date),
                    "status": lv.status.title(),
                }
                for lv in LeaveRequest.objects.filter(institution_id=ctx.inst_id).order_by(
                    "-created_at"
                )[:20]
            ]
            naac_ev = [
                {
                    "id": str(ev.id),
                    "title": ev.title,
                    "criterion": ev.metric.criterion_code,
                    "submitted_by": "Faculty",
                    "hod_status": "Verified" if ev.verified else "Pending",
                }
                for ev in EvidenceItem.objects.select_related("metric").filter(
                    institution_id=ctx.inst_id
                )[:20]
            ]
            results = [
                {"semester": idx + 1, "sgpa": float(r.sgpa), "cgpa": float(r.cgpa)}
                for idx, r in enumerate(
                    StudentSemesterResult.objects.filter(institution_id=ctx.inst_id)[:20]
                )
            ]
            return {
                "ok": True,
                "profile": {"name": ctx.user.full_name or ctx.user.email, "status": "Active"},
                "department": {
                    "name": dept.name if dept else "Computer Science & Engineering",
                    "code": dept.code if dept else "CSE",
                },
                "institution": {"academic_year": ay_code, "semester": sem_label},
                "kpis": {
                    "student_count": len(students),
                    "faculty_count": len(faculty),
                    "active_subjects": len(subjects),
                    "avg_attendance_pct": 86.5,
                    "shortage_count": 0,
                    "pending_tasks": sum(1 for lv in leaves if lv["status"] == "Pending"),
                    "pending_leaves": sum(1 for lv in leaves if lv["status"] == "Pending"),
                },
                "faculty": faculty,
                "students": students,
                "subjects": subjects,
                "timetable": tt,
                "attendance": [],
                "assignments": [],
                "submissions": [],
                "internal_marks": [],
                "exams": [],
                "results": results,
                "faculty_leaves": leaves,
                "student_requests": [
                    {
                        "category": g.category,
                        "description": g.description,
                        "status": g.status.title(),
                    }
                    for g in GrievanceTicket.objects.filter(institution_id=ctx.inst_id)[:10]
                ],
                "naac_evidence": naac_ev,
                "budget_requests": [
                    {
                        "title": f"FY {b.fiscal_year} Dept Budget",
                        "amount": float(b.allocated_amount),
                        "status": "Approved",
                    }
                    for b in DepartmentBudget.objects.filter(institution_id=ctx.inst_id)[:10]
                ],
                "announcements": [
                    {"title": c.title, "message": c.body}
                    for c in Circular.objects.filter(institution_id=ctx.inst_id)[:10]
                ],
                "transport_overview": [],
                "hostel_overview": [],
            }

    return await sync_to_async(_run)()


@academics_roles_router.post("/hod/announcements", status_code=201, guards=[AllowAny()])
async def hod_publish_announcement(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "hod", "principal")
        with tenant_atomic(ctx.inst_id):
            c = Circular.objects.create(
                institution_id=ctx.inst_id,
                title=str(payload.get("title") or "Department Notice"),
                body=str(payload.get("message") or ""),
                category=Circular.Category.ACADEMIC,
                target_audience=Circular.Audience.DEPARTMENT,
                status=Circular.Status.PUBLISHED,
                published_at=timezone.now(),
                published_by_id=ctx.user.id,
            )
            return {"ok": True, "id": str(c.id)}

    return await sync_to_async(_run)()


@academics_roles_router.post("/hod/faculty-leaves/{leave_id}/decide", guards=[AllowAny()])
async def hod_decide_leave(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    leave_id: UUID,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "hod", "principal")
        decision = str(payload.get("decision") or "Approved").upper()
        with tenant_atomic(ctx.inst_id):
            lv = LeaveRequest.objects.filter(institution_id=ctx.inst_id, id=leave_id).first()
            if lv is None:
                raise NotFoundError("Leave request not found")
            lv.status = (
                LeaveRequest.Status.APPROVED
                if "APPROV" in decision
                else LeaveRequest.Status.REJECTED
            )
            lv.decision_comment = str(payload.get("reason") or "")
            lv.reviewed_by_id = ctx.user.id
            lv.save(update_fields=["status", "decision_comment", "reviewed_by", "updated_at"])
        return {"ok": True}

    return await sync_to_async(_run)()


@academics_roles_router.post("/hod/naac/{ev_id}/decide", guards=[AllowAny()])
async def hod_decide_naac(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    ev_id: UUID,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "hod", "naac")
        decision = str(payload.get("decision") or "Approved").upper()
        with tenant_atomic(ctx.inst_id):
            ev = EvidenceItem.objects.filter(institution_id=ctx.inst_id, id=ev_id).first()
            if ev is None:
                raise NotFoundError("Evidence item not found")
            ev.verified = "APPROV" in decision or "VERIF" in decision
            ev.verified_by_user_id = ctx.user.id
            ev.save(update_fields=["verified", "verified_by_user_id", "updated_at"])
        return {"ok": True}

    return await sync_to_async(_run)()


# --- Academic Admin ---
@academics_roles_router.get("/academic-admin/dashboard", guards=[AllowAny()])
async def academic_admin_dashboard(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "academic_admin", "principal")
        ay_code, sem_label = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            prog_map = {p.id: p for p in Programme.objects.filter(institution_id=ctx.inst_id)}
            progs = [
                {
                    "id": str(p.id),
                    "course": p.degree_level,
                    "branch": p.name,
                    "regulation": "R22",
                    "duration_years": p.duration_years,
                    "status": "Active" if p.is_active else "Inactive",
                }
                for p in prog_map.values()
            ]
            courses = list(Course.objects.filter(institution_id=ctx.inst_id))
            offerings = list(
                CourseOffering.objects.select_related("course", "semester", "faculty_user").filter(
                    institution_id=ctx.inst_id
                )
            )
            assigned_course_ids = {o.course_id for o in offerings if o.faculty_user_id}
            subjects = [
                {
                    "code": c.code,
                    "name": c.title,
                    "semester": 5,
                    "credits": float(c.credits),
                    "type": c.course_type.title(),
                }
                for c in courses
            ]
            unassigned = [
                {
                    "code": c.code,
                    "name": c.title,
                    "semester": 5,
                    "type": c.course_type.title(),
                }
                for c in courses
                if c.id not in assigned_course_ids
            ]
            allocations = [
                {
                    "subject_code": o.course.code,
                    "faculty": o.faculty_user.full_name if o.faculty_user else "Unassigned",
                    "section": o.section,
                    "semester": o.semester.term_number,
                }
                for o in offerings
            ]
            off_by_id = {o.id: o for o in offerings}
            tt = [
                {
                    "day": day_name(sl.day_of_week),
                    "period": f"{sl.start_time.strftime('%H:%M')}-{sl.end_time.strftime('%H:%M')}",
                    "subject_code": off_by_id[sl.course_offering_id].course.code,
                    "room": sl.classroom.code if sl.classroom else "LH-301",
                    "faculty": off_by_id[sl.course_offering_id].faculty_user.full_name
                    if off_by_id[sl.course_offering_id].faculty_user
                    else "Faculty",
                    "section": off_by_id[sl.course_offering_id].section,
                }
                for sl in TimetableSlot.objects.select_related("classroom").filter(
                    institution_id=ctx.inst_id
                )
                if sl.course_offering_id in off_by_id
            ]
            type_counts: dict[str, int] = {}
            for c in courses:
                lbl = c.course_type.title()
                type_counts[lbl] = type_counts.get(lbl, 0) + 1
            ext = get_portal_ext(ctx.institution)
            return {
                "ok": True,
                "profile": {"name": ctx.user.full_name or ctx.user.email, "status": "Active"},
                "institution": {"academic_year": ay_code, "semester": sem_label},
                "kpis": {
                    "courses": len(progs),
                    "branches": len(progs),
                    "enrolled_students": StudentRecord.objects.filter(
                        institution_id=ctx.inst_id
                    ).count(),
                    "pending_mappings": len(unassigned),
                    "subjects": len(subjects),
                    "assigned_faculty": len(assigned_course_ids),
                    "pending_tasks": len(unassigned),
                },
                "courses": progs,
                "subjects": subjects,
                "unassigned_subjects": unassigned,
                "allocations": allocations,
                "timetable": tt,
                "subject_types": [{"type": k, "count": v} for k, v in type_counts.items()],
                "admissions": [
                    {
                        "applicant_name": a.applicant_name,
                        "course": (
                            prog_map[a.programme_id].degree_level
                            if a.programme_id in prog_map
                            else "B.Tech"
                        ),
                        "branch": (
                            prog_map[a.programme_id].name if a.programme_id in prog_map else "CSE"
                        ),
                        "fee_status": "Paid",
                        "status": a.status.title(),
                    }
                    for a in AdmissionApplication.objects.filter(institution_id=ctx.inst_id)[:20]
                ],
                "departments": [
                    {"code": d.code, "name": d.name, "type": d.department_type}
                    for d in Department.objects.filter(institution_id=ctx.inst_id)
                ],
                "academic_calendar": [
                    {
                        "title": ev.title,
                        "type": ev.event_type,
                        "start": str(ev.start_date),
                        "end": str(ev.end_date),
                    }
                    for ev in AcademicCalendarEvent.objects.filter(institution_id=ctx.inst_id)
                ],
                "regulation_config": [{"code": "R22", "min_attendance_pct": 75}],
                "semester_subjects": subjects,
                "batches": list(ext.get("batches") or []),
                "notices": [
                    {"title": c.title, "message": c.body}
                    for c in Circular.objects.filter(institution_id=ctx.inst_id)[:10]
                ],
                "transport_count": TransportRoute.objects.filter(
                    institution_id=ctx.inst_id
                ).count(),
                "hostel_count": HostelRoom.objects.filter(institution_id=ctx.inst_id).count(),
            }

    return await sync_to_async(_run)()


@academics_roles_router.get("/academic-admin/batches", guards=[AllowAny()])
async def academic_admin_batches_list(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    ctx = await sync_to_async(resolve_portal_ctx)(actor)
    require_portal_roles(ctx, "academic_admin", "principal")
    ext = get_portal_ext(ctx.institution)
    return {"ok": True, "batches": list(ext.get("batches") or [])}


@academics_roles_router.post("/academic-admin/batches", status_code=201, guards=[AllowAny()])
async def academic_admin_batches_create(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "academic_admin", "principal")

        def _mut(ext: dict[str, Any]) -> None:
            batches = list(ext.get("batches") or [])
            batches.insert(
                0,
                {
                    "id": f"BAT-{len(batches) + 1}",
                    "name": str(payload.get("name") or "Batch"),
                    "course": str(payload.get("course") or "B.Tech"),
                    "branch": str(payload.get("branch") or "CSE"),
                    "semester": int(payload.get("semester") or 5),
                    "section": str(payload.get("section") or "A"),
                    "strength": int(payload.get("strength") or 60),
                },
            )
            ext["batches"] = batches

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


@academics_roles_router.post("/academic-admin/courses", status_code=201, guards=[AllowAny()])
async def academic_admin_create_course(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "academic_admin", "principal")
        branch = str(payload.get("branch") or "CSE").strip()
        course_lvl = str(payload.get("course") or "UG").strip().upper()
        if course_lvl not in {"UG", "PG", "DIPLOMA", "PHD"}:
            course_lvl = "UG"
        with tenant_atomic(ctx.inst_id):
            prog_num = Programme.objects.filter(institution_id=ctx.inst_id).count() + 1
            code = f"{branch[:10].upper()}-{prog_num}"
            p = Programme.objects.create(
                institution_id=ctx.inst_id,
                code=code,
                name=branch,
                degree_level=course_lvl,
                duration_years=int(payload.get("duration_years") or 4),
            )
            return {"ok": True, "id": str(p.id)}

    return await sync_to_async(_run)()


@academics_roles_router.post("/academic-admin/subjects", status_code=201, guards=[AllowAny()])
async def academic_admin_create_subject(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "academic_admin", "principal")
        type_map = {
            "Theory": Course.CourseType.CORE,
            "Laboratory": Course.CourseType.LAB,
            "Elective": Course.CourseType.ELECTIVE,
            "Project": Course.CourseType.PROJECT,
        }
        with tenant_atomic(ctx.inst_id):
            c = Course.objects.create(
                institution_id=ctx.inst_id,
                code=str(payload.get("code") or "CS599").strip().upper(),
                title=str(payload.get("name") or "New Subject").strip(),
                credits=Decimal(str(payload.get("credits") or 3)),
                course_type=type_map.get(
                    str(payload.get("type") or "Theory"), Course.CourseType.CORE
                ),
            )
            return {"ok": True, "id": str(c.id)}

    return await sync_to_async(_run)()


@academics_roles_router.post("/academic-admin/allocations", status_code=201, guards=[AllowAny()])
async def academic_admin_allocate_faculty(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "academic_admin", "hod")
        code = str(payload.get("subject_code") or "").strip().upper()
        fac_ref = str(payload.get("faculty_id") or "").strip()
        section = str(payload.get("section") or "A").strip()
        with tenant_atomic(ctx.inst_id):
            course = Course.objects.filter(institution_id=ctx.inst_id, code=code).first()
            if course is None:
                raise NotFoundError(f"Subject {code} not found")
            sem = Semester.objects.filter(institution_id=ctx.inst_id).first()
            if sem is None:
                ay = AcademicYear.objects.create(
                    institution_id=ctx.inst_id,
                    code="2026-27",
                    name="AY 2026-27",
                    start_date="2026-07-01",
                    end_date="2027-06-30",
                    is_current=True,
                )
                sem = Semester.objects.create(
                    institution_id=ctx.inst_id,
                    academic_year=ay,
                    code="SEM-5",
                    name="Semester 5",
                    term_number=int(payload.get("semester") or 5),
                    start_date="2026-07-01",
                    end_date="2026-12-31",
                    is_current=True,
                )
            fac_user = User.objects.filter(
                institution_id=ctx.inst_id, email__icontains=fac_ref
            ).first()
            if fac_user is None:
                fac_user = User.objects.filter(
                    institution_id=ctx.inst_id, full_name__icontains=fac_ref
                ).first()
            off, _ = CourseOffering.objects.update_or_create(
                institution_id=ctx.inst_id,
                semester=sem,
                course=course,
                section=section,
                defaults={"faculty_user": fac_user},
            )
            return {"ok": True, "id": str(off.id)}

    return await sync_to_async(_run)()


@academics_roles_router.post("/academic-admin/notices", status_code=201, guards=[AllowAny()])
async def academic_admin_publish_notice(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "academic_admin", "principal")
        with tenant_atomic(ctx.inst_id):
            c = Circular.objects.create(
                institution_id=ctx.inst_id,
                title=str(payload.get("title") or "Academic Notification"),
                body=str(payload.get("message") or ""),
                category=Circular.Category.ACADEMIC,
                target_audience=Circular.Audience.ALL,
                status=Circular.Status.PUBLISHED,
                published_at=timezone.now(),
                published_by_id=ctx.user.id,
            )
            return {"ok": True, "id": str(c.id)}

    return await sync_to_async(_run)()


@academics_roles_router.post("/academic-admin/timetable", status_code=201, guards=[AllowAny()])
async def academic_admin_add_timetable(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "academic_admin", "hod")
        d_num = day_number(str(payload.get("day") or "Mon"))
        t_start, t_end = _parse_period(str(payload.get("period") or "09:00-10:00"))
        code = str(payload.get("subject_code") or "").strip().upper()
        room_code = str(payload.get("room") or "LH-301").strip().upper()
        section = str(payload.get("section") or "A").strip()
        with tenant_atomic(ctx.inst_id):
            off = CourseOffering.objects.filter(
                institution_id=ctx.inst_id, course__code=code, section=section
            ).first()
            if off is None:
                off = CourseOffering.objects.filter(
                    institution_id=ctx.inst_id, course__code=code
                ).first()
            if off is None:
                raise NotFoundError(f"Course offering for {code} not found")
            room, _ = Classroom.objects.get_or_create(
                institution_id=ctx.inst_id,
                code=room_code,
                defaults={"name": f"Room {room_code}", "capacity": 60},
            )
            clash = TimetableSlot.objects.filter(
                institution_id=ctx.inst_id,
                day_of_week=d_num,
                classroom=room,
                start_time__lt=t_end,
                end_time__gt=t_start,
            ).exists()
            if clash:
                raise ConflictError(
                    f"Timetable clash detected for room {room_code} on {payload.get('day')}"
                )
            slot = TimetableSlot.objects.create(
                institution_id=ctx.inst_id,
                course_offering_id=off.id,
                classroom=room,
                day_of_week=d_num,
                start_time=t_start,
                end_time=t_end,
                faculty_user_id=off.faculty_user_id,
            )
            return {"ok": True, "id": str(slot.id)}

    return await sync_to_async(_run)()


# --- Exam Controller ---
def _exam_controller_snapshot(ctx: PortalCtx) -> dict[str, Any]:
    ay_code, _ = current_ay_and_sem(ctx.inst_id)
    ext = get_portal_ext(ctx.institution)
    sessions = list(ExamSession.objects.filter(institution_id=ctx.inst_id).order_by("-start_date"))
    schedules = list(
        ExamSchedule.objects.select_related("exam_session").filter(institution_id=ctx.inst_id)
    )
    hts = list(HallTicket.objects.filter(institution_id=ctx.inst_id))
    eligs = list(ExamEligibility.objects.filter(institution_id=ctx.inst_id))
    marks = list(ExamMarksEntry.objects.filter(institution_id=ctx.inst_id))
    results = [
        {
            "id": str(r.id),
            "semester": 5,
            "sgpa": float(r.sgpa),
            "cgpa": float(r.cgpa),
            "backlogs": 0 if r.result_status == StudentSemesterResult.ResultStatus.PASS else 1,
            "status": r.result_status,
        }
        for r in StudentSemesterResult.objects.filter(institution_id=ctx.inst_id)
    ]
    revals = [
        {
            "id": str(rv.id),
            "subject_code": "CS501",
            "student_id": str(rv.student_user_id),
            "status": rv.status.title(),
        }
        for rv in RevaluationRequest.objects.filter(institution_id=ctx.inst_id)
    ]
    rooms = list(
        ext.get("exam_rooms")
        or [
            {
                "id": "EX-201",
                "block": "Main Block",
                "floor": "2",
                "benches": 30,
                "per_bench": 2,
                "allocated": 12,
                "capacity": 60,
            }
        ]
    )
    cycles = list(
        ext.get("exam_cycles")
        or [{"id": "CYC-2026-R", "name": "End Semester Regular 2026", "status": "Open"}]
    )
    seating = list(ext.get("exam_seating") or [])
    duties = list(ext.get("exam_duties") or [])
    incidents = list(ext.get("exam_incidents") or [])
    exam_regs = list(ext.get("exam_registrations") or [])
    return {
        "ok": True,
        "profile": {"name": ctx.user.full_name or ctx.user.email},
        "institution": {"academic_year": ay_code},
        "kpis": {
            "room_capacity": sum(int(r.get("capacity", 0)) for r in rooms),
            "seats_allocated": len(seating) or len(hts),
            "registered_students": len(exam_regs)
            or StudentRecord.objects.filter(institution_id=ctx.inst_id).count(),
            "eligible_students": sum(1 for e in eligs if e.is_eligible) or len(hts),
            "marks_submission_pct": 100 if marks else 0,
            "active_examinations": len(sessions),
            "hall_tickets_issued": len(hts),
            "pending_tasks": sum(1 for rv in revals if rv["status"] == "Pending"),
        },
        "exam_cycles": cycles,
        "exam_config": cycles,
        "exams": [
            {
                "id": str(s.id),
                "name": s.name,
                "subject_code": "CS501",
                "date": str(s.start_date),
                "hall_ticket": "Released" if s.results_published or hts else "Pending",
            }
            for s in sessions
        ],
        "exam_registrations": exam_regs,
        "eligibility": [
            {
                "name": "Student",
                "student_id": str(e.student_user_id),
                "attendance_pct": float(e.attendance_percent),
                "exam_fee_due": not e.fee_cleared,
                "eligible": e.is_eligible,
            }
            for e in eligs
        ],
        "hall_tickets": [
            {
                "id": str(h.id),
                "ticket_number": h.ticket_number,
                "student_id": str(h.student_user_id),
                "seat_number": h.seat_number,
            }
            for h in hts
        ],
        "exam_rooms": rooms,
        "exam_seating": seating,
        "invigilation_duties": duties,
        "exam_incidents": incidents,
        "internal_marks": [
            {
                "student_id": str(m.student_user_id),
                "internal": float(m.internal_marks),
                "external": float(m.external_marks),
                "total": float(m.total_marks),
            }
            for m in marks
        ],
        "semester_subjects": [],
        "results": results,
        "revaluation_requests": revals,
        "exam_timetable": [
            {
                "date": str(sch.exam_date),
                "room": "EX-201",
                "start": sch.start_time.strftime("%H:%M"),
            }
            for sch in schedules
        ],
        "exam_notifications": [],
        "notifications": [],
        "fees": [],
        "exam_grievances": [],
        "exam_history": [],
    }


@academics_roles_router.get("/exam-controller/dashboard", guards=[AllowAny()])
async def exam_controller_dashboard(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "exam_controller", "principal")
        with tenant_atomic(ctx.inst_id):
            return _exam_controller_snapshot(ctx)

    return await sync_to_async(_run)()


@academics_roles_router.get("/exam-controller/registrations", guards=[AllowAny()])
async def exam_controller_registrations(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    return await exam_controller_dashboard(actor)


@academics_roles_router.get("/exam-controller/hall-tickets", guards=[AllowAny()])
async def exam_controller_hall_tickets(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    return await exam_controller_dashboard(actor)


@academics_roles_router.get("/exam-controller/rooms", guards=[AllowAny()])
async def exam_controller_rooms(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    return await exam_controller_dashboard(actor)


@academics_roles_router.get("/exam-controller/seating", guards=[AllowAny()])
async def exam_controller_seating_get(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    return await exam_controller_dashboard(actor)


@academics_roles_router.get("/exam-controller/duties", guards=[AllowAny()])
async def exam_controller_duties_get(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    return await exam_controller_dashboard(actor)


@academics_roles_router.get("/exam-controller/incidents", guards=[AllowAny()])
async def exam_controller_incidents_get(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    return await exam_controller_dashboard(actor)


@academics_roles_router.get("/exam-controller/results", guards=[AllowAny()])
async def exam_controller_results_get(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    return await exam_controller_dashboard(actor)


@academics_roles_router.patch("/exam-controller/registration-window", guards=[AllowAny()])
async def exam_controller_reg_window(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "exam_controller")
        cid = str(payload.get("cycle_id") or "CYC-2026-R")

        def _mut(ext: dict[str, Any]) -> None:
            cycles = list(
                ext.get("exam_cycles")
                or [{"id": "CYC-2026-R", "name": "End Semester Regular 2026", "status": "Open"}]
            )
            found = False
            for c in cycles:
                if c.get("id") == cid:
                    c["status"] = str(payload.get("status") or c.get("status", "Open"))
                    if payload.get("reg_open"):
                        c["reg_open"] = payload["reg_open"]
                    if payload.get("reg_close"):
                        c["reg_close"] = payload["reg_close"]
                    found = True
            if not found:
                cycles.append(
                    {"id": cid, "name": cid, "status": str(payload.get("status") or "Open")}
                )
            ext["exam_cycles"] = cycles

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


@academics_roles_router.post("/exam-controller/exams", status_code=201, guards=[AllowAny()])
async def exam_controller_create_exam(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "exam_controller")
        d = date.fromisoformat(str(payload.get("date") or timezone.now().date().isoformat()))
        with tenant_atomic(ctx.inst_id):
            sem = Semester.objects.filter(institution_id=ctx.inst_id).first()
            if sem is None:
                raise NotFoundError("No semester found")
            sess = ExamSession.objects.create(
                institution_id=ctx.inst_id,
                semester_id=sem.id,
                code=f"EX-{ExamSession.objects.filter(institution_id=ctx.inst_id).count() + 1}",
                name=str(payload.get("name") or "Examination"),
                start_date=d,
                end_date=d,
            )
            return {"ok": True, "id": str(sess.id)}

    return await sync_to_async(_run)()


@academics_roles_router.post("/exam-controller/hall-tickets/release", guards=[AllowAny()])
async def exam_controller_release_ht(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "exam_controller")
        with tenant_atomic(ctx.inst_id):
            sess = ExamSession.objects.filter(institution_id=ctx.inst_id).first()
            if sess:
                for idx, st in enumerate(
                    StudentRecord.objects.filter(institution_id=ctx.inst_id, user_id__isnull=False)
                ):
                    HallTicket.objects.get_or_create(
                        institution_id=ctx.inst_id,
                        exam_session=sess,
                        student_user_id=st.user_id,
                        defaults={
                            "ticket_number": f"HT-{sess.code}-{idx + 101}",
                            "room_code": "EX-201",
                            "seat_number": f"A-{idx + 1}",
                        },
                    )
        return {"ok": True}

    return await sync_to_async(_run)()


@academics_roles_router.post("/exam-controller/seating", status_code=201, guards=[AllowAny()])
async def exam_controller_seating_post(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "exam_controller")

        def _mut(ext: dict[str, Any]) -> None:
            seats = list(ext.get("exam_seating") or [])
            seats.insert(0, {"id": f"SEAT-{len(seats) + 1}", **payload})
            ext["exam_seating"] = seats

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


@academics_roles_router.post("/exam-controller/duties", status_code=201, guards=[AllowAny()])
async def exam_controller_duties_post(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "exam_controller")

        def _mut(ext: dict[str, Any]) -> None:
            duties = list(ext.get("exam_duties") or [])
            duties.insert(0, {"id": f"DUTY-{len(duties) + 1}", "status": "Assigned", **payload})
            ext["exam_duties"] = duties

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


@academics_roles_router.post("/exam-controller/incidents", status_code=201, guards=[AllowAny()])
async def exam_controller_incidents_post(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "exam_controller")

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("exam_incidents") or [])
            items.insert(0, {"id": f"INC-{len(items) + 1}", "status": "Recorded", **payload})
            ext["exam_incidents"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


@academics_roles_router.post("/exam-controller/results/publish", guards=[AllowAny()])
async def exam_controller_publish_results(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "exam_controller", "principal")
        with tenant_atomic(ctx.inst_id):
            ExamSession.objects.filter(institution_id=ctx.inst_id).update(
                results_published=True, published_at=timezone.now()
            )
            ExamMarksEntry.objects.filter(institution_id=ctx.inst_id).update(locked=True)
        return {"ok": True}

    return await sync_to_async(_run)()


@academics_roles_router.get("/academic-admin/faculty-workload", guards=[AllowAny()])
async def academic_admin_faculty_workload(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> list[dict[str, Any]]:
    def _run() -> list[dict[str, Any]]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "academic_admin", "hod", "principal", "super_admin")
        with tenant_atomic(ctx.inst_id):
            sem = (
                Semester.objects.filter(institution_id=ctx.inst_id, is_current=True).first()
                or Semester.objects.filter(institution_id=ctx.inst_id)
                .order_by("-start_date")
                .first()
            )
            if sem is None:
                return []
        rows = get_faculty_workload(ctx.actor, semester_id=sem.id, institution_id=ctx.inst_id)
        return [
            {
                "faculty_user_id": str(r.faculty_user_id),
                "faculty_name": r.faculty_name,
                "faculty_email": r.faculty_email,
                "assigned_weekly_hours": r.total_weekly_hours,
                "max_weekly_hours": r.max_allowed_weekly_hours,
                "overloaded": r.overloaded,
                "courses_count": r.offerings_count,
            }
            for r in rows
        ]

    return await sync_to_async(_run)()


@academics_roles_router.get("/academic-admin/merit-list", guards=[AllowAny()])
async def academic_admin_merit_list(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> list[dict[str, Any]]:
    def _run() -> list[dict[str, Any]]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "academic_admin", "hod", "principal", "super_admin")
        with tenant_atomic(ctx.inst_id):
            cyc = AdmissionCycle.objects.filter(institution_id=ctx.inst_id, is_active=True).first()
            qs = AdmissionApplication.objects.filter(institution_id=ctx.inst_id)
            if cyc is not None:
                qs = qs.filter(cycle_id=cyc.id)
            rows = list(qs.order_by("merit_rank", "-entrance_score", "-qualifying_score")[:100])
            return [
                {
                    "id": str(a.id),
                    "application_number": a.application_number,
                    "applicant_name": a.applicant_name,
                    "merit_rank": a.merit_rank or (idx + 1),
                    "qualifying_score": float(a.qualifying_score),
                    "entrance_score": float(a.entrance_score),
                    "status": a.status,
                }
                for idx, a in enumerate(rows)
            ]

    return await sync_to_async(_run)()


@academics_roles_router.get("/academic-admin/registrations-summary", guards=[AllowAny()])
async def academic_admin_registrations_summary(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> list[dict[str, Any]]:
    def _run() -> list[dict[str, Any]]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "academic_admin", "hod", "principal", "super_admin")
        with tenant_atomic(ctx.inst_id):
            offs = list(
                CourseOffering.objects.select_related("course", "semester").filter(
                    institution_id=ctx.inst_id
                )
            )
            regs = list(CourseRegistration.objects.filter(institution_id=ctx.inst_id))
            counts: dict[Any, int] = {}
            for r in regs:
                counts[r.course_offering_id] = counts.get(r.course_offering_id, 0) + 1
            return [
                {
                    "id": str(o.id),
                    "course_code": o.course.code,
                    "course_title": o.course.title,
                    "semester": o.semester.code,
                    "section": o.section,
                    "enrolled_count": counts.get(o.id, 0),
                    "max_capacity": o.max_capacity,
                }
                for o in offs
            ]

    return await sync_to_async(_run)()
