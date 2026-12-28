from __future__ import annotations

import uuid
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
from apps.accreditation.models import AccreditationCycle, AccreditationMetric, EvidenceItem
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
from apps.hr.models import Employee, LeaveRequest, LeaveType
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
from apps.student_dev.models import GrievanceTicket, MentoringLog
from apps.system.auth import AuthActor, resolve_actor
from apps.system.models import Department, User
from apps.teaching.models import (
    Assignment,
    AssignmentSubmission,
    Classroom,
    ClassSession,
    CourseMaterial,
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
def _faculty_role_check(actor: AuthActor) -> PortalCtx:
    ctx = resolve_portal_ctx(actor)
    require_portal_roles(ctx, "faculty", "hod", "principal")
    return ctx


def _default_syllabus(course: Course) -> dict[str, Any]:
    return {
        "units": [
            {
                "unit": "Unit I",
                "title": f"Foundations & Core Principles of {course.title}",
                "co": "CO1",
                "hours": 9,
            },
            {
                "unit": "Unit II",
                "title": f"Architecture, Models & Analytical Techniques ({course.code})",
                "co": "CO2",
                "hours": 10,
            },
            {
                "unit": "Unit III",
                "title": f"Implementation Patterns & Problem Solving in {course.code}",
                "co": "CO3",
                "hours": 10,
            },
            {
                "unit": "Unit IV",
                "title": "Performance Evaluation, Testing & Optimization",
                "co": "CO4",
                "hours": 8,
            },
            {
                "unit": "Unit V",
                "title": "Applied Case Studies & Industry Standards",
                "co": "CO5",
                "hours": 8,
            },
        ],
        "outcomes": [
            {
                "code": "CO1",
                "statement": (
                    f"Explain foundational terminology and conceptual models in {course.title}."
                ),
            },
            {
                "code": "CO2",
                "statement": (
                    "Apply structured methods to formulate and solve core domain problems."
                ),
            },
            {
                "code": "CO3",
                "statement": "Design, implement, and verify practical modular solutions.",
            },
            {
                "code": "CO4",
                "statement": "Evaluate performance trade-offs, complexity, and system constraints.",
            },
        ],
    }


@academics_roles_router.get("/faculty/dashboard", guards=[AllowAny()])
async def faculty_dashboard(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        ext = get_portal_ext(ctx.institution)
        fac_key = str(ctx.user.id)
        prof_extra = dict((ext.get("faculty_profiles") or {}).get(fac_key) or {})
        fac_docs = [
            d
            for d in (ext.get("faculty_documents") or [])
            if str(d.get("faculty_user_id") or "") == fac_key
        ]
        asn_meta_map = dict(ext.get("assignment_meta") or {})
        sub_evals = dict(ext.get("submission_evals") or {})
        sub_versions = dict(ext.get("assignment_versions") or {})
        marks_meta_map = dict(ext.get("marks_meta") or {})
        fac_settings = dict(
            (ext.get("faculty_settings") or {}).get(fac_key)
            or {"email_alerts": True, "eval_alerts": True, "language": "English (India)"}
        )

        with tenant_atomic(ctx.inst_id):
            offerings = list(
                CourseOffering.objects.select_related("course", "semester", "faculty_user")
                .filter(institution_id=ctx.inst_id)
                .order_by("course__code")
            )
            my_offs = [o for o in offerings if o.faculty_user_id == ctx.user.id] or offerings[:4]
            subjects = [
                {
                    "id": str(o.id),
                    "code": o.course.code,
                    "name": o.course.title,
                    "semester": o.semester.term_number,
                    "department_id": ctx.department_code or "CSE",
                    "credits": float(o.course.credits),
                    "type": o.course.course_type.title(),
                }
                for o in my_offs
            ]
            stu_objs = list(
                StudentRecord.objects.filter(institution_id=ctx.inst_id).order_by("roll_number")[
                    :40
                ]
            )
            students = [
                {
                    "id": str(s.user_id or s.id),
                    "name": s.full_name,
                    "roll_no": s.roll_number,
                    "semester": s.current_semester,
                    "section": getattr(s, "section", "") or "A",
                    "email": s.email or "",
                }
                for s in stu_objs
            ]
            stu_by_uid = {str(s.user_id): s for s in stu_objs if s.user_id}

            off_map = {o.id: o for o in my_offs}
            my_off_ids = list(off_map.keys())
            course_by_id = {o.course_id: o.course for o in offerings}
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
            asns = []
            for a in my_asns:
                if a.course_offering_id not in off_map:
                    continue
                meta = dict(asn_meta_map.get(str(a.id)) or {})
                asns.append(
                    {
                        "id": str(a.id),
                        "title": a.title,
                        "subject_code": off_map[a.course_offering_id].course.code,
                        "assignment_type": meta.get("assignment_type", "Theory Assignment"),
                        "section": meta.get("section", "A"),
                        "instructions": a.instructions,
                        "allow_resubmission": bool(meta.get("allow_resubmission", True)),
                        "allow_late": bool(meta.get("allow_late", False)),
                        "due_date": iso_date(a.due_at),
                        "max_marks": float(a.max_marks),
                        "status": "Active",
                    }
                )
            subs = []
            for sb in AssignmentSubmission.objects.select_related("assignment").filter(
                institution_id=ctx.inst_id, assignment_id__in=[a.id for a in my_asns]
            ):
                ev_meta = dict(sub_evals.get(str(sb.id)) or {})
                ver_list = list(sub_versions.get(f"{sb.assignment_id}:{sb.student_user_id}") or [])
                stu_match = stu_by_uid.get(str(sb.student_user_id))
                subs.append(
                    {
                        "id": str(sb.id),
                        "assignment_id": str(sb.assignment_id),
                        "assignment": sb.assignment.title,
                        "student_id": str(sb.student_user_id),
                        "student_name": stu_match.full_name if stu_match else "",
                        "roll_no": stu_match.roll_number if stu_match else "",
                        "submitted_at": sb.submitted_at.isoformat(),
                        "version": max(1, len(ver_list)),
                        "marks": (
                            float(sb.marks_awarded) if sb.marks_awarded is not None else None
                        ),
                        "grade": ev_meta.get(
                            "grade", "A" if sb.marks_awarded is not None else None
                        ),
                        "feedback": sb.feedback or "",
                        "published": bool(ev_meta.get("published", sb.marks_awarded is not None)),
                        "status": ev_meta.get(
                            "status",
                            "Evaluated" if sb.marks_awarded is not None else "Submitted",
                        ),
                    }
                )

            # Real student attendance aggregation from ClassSession + StudentAttendance
            sessions_by_off: dict[Any, list[ClassSession]] = {}
            for cs in ClassSession.objects.filter(
                institution_id=ctx.inst_id, course_offering_id__in=my_off_ids
            ):
                sessions_by_off.setdefault(cs.course_offering_id, []).append(cs)
            all_sess_ids = [cs.id for sess_list in sessions_by_off.values() for cs in sess_list]
            att_status_map: dict[tuple[Any, str], str] = {}
            for sa in StudentAttendance.objects.filter(
                institution_id=ctx.inst_id, class_session_id__in=all_sess_ids
            ):
                att_status_map[(sa.class_session_id, str(sa.student_user_id))] = sa.status

            att_rows = []
            shortage_students_set: set[str] = set()
            for off in my_offs[:4]:
                off_sessions = sessions_by_off.get(off.id, [])
                cond = len(off_sessions)
                locked_any = any(
                    (timezone.now().date() - cs.session_date).days > 2 for cs in off_sessions
                )
                for st in students[:25]:
                    if cond > 0:
                        attended = sum(
                            1
                            for cs in off_sessions
                            if att_status_map.get(
                                (cs.id, st["id"]), StudentAttendance.Status.PRESENT
                            )
                            in {
                                StudentAttendance.Status.PRESENT,
                                StudentAttendance.Status.LATE,
                                StudentAttendance.Status.EXCUSED,
                            }
                        )
                        pct = round((attended / cond) * 100.0, 1)
                    else:
                        attended = 0
                        pct = 100.0
                    shortage = cond > 0 and pct < 75.0
                    if shortage:
                        shortage_students_set.add(st["id"])
                    att_rows.append(
                        {
                            "id": f"{off.course.code}:{st['id']}",
                            "subject_code": off.course.code,
                            "student_id": st["id"],
                            "percentage": pct,
                            "shortage": shortage,
                            "locked": locked_any,
                            "attended": attended,
                            "conducted": cond,
                        }
                    )

            marks_rows = []
            for m in ExamMarksEntry.objects.filter(institution_id=ctx.inst_id).order_by(
                "-updated_at"
            )[:60]:
                crs = course_by_id.get(m.course_id)
                mm = dict(marks_meta_map.get(str(m.id)) or {})
                marks_rows.append(
                    {
                        "id": str(m.id),
                        "subject_code": crs.code if crs else "CS501",
                        "exam": mm.get("exam", "Mid Examination 1"),
                        "student_id": str(m.student_user_id),
                        "marks": float(m.internal_marks),
                        "max_marks": int(mm.get("max_marks", 40)),
                        "published": bool(mm.get("published", m.moderated or m.locked)),
                    }
                )

            leaves = (
                [
                    {
                        "id": str(lv.id),
                        "leave_type": lv.leave_type.name if lv.leave_type else "Leave",
                        "reason": lv.reason,
                        "from_date": str(lv.start_date),
                        "to_date": str(lv.end_date),
                        "status": lv.status.title(),
                    }
                    for lv in LeaveRequest.objects.select_related("leave_type")
                    .filter(institution_id=ctx.inst_id, employee=ctx.employee)
                    .order_by("-created_at")
                ]
                if ctx.employee
                else []
            )

            corrections_out = []
            for c in ext.get("attendance_corrections") or []:
                s_date = str(c.get("session_date") or "")
                day_locked = False
                if s_date:
                    try:
                        day_locked = (timezone.now().date() - date.fromisoformat(s_date)).days > 2
                    except ValueError:
                        day_locked = False
                corrections_out.append(
                    {
                        "id": c.get("id", ""),
                        "student_id": c.get("student_user_id", ""),
                        "subject_code": c.get("subject_code", ""),
                        "session_date": s_date,
                        "period": c.get("period", ""),
                        "existing_status": c.get("existing_status", "Absent"),
                        "requested_status": c.get("requested_status", "Present"),
                        "day_locked": day_locked,
                        "reason": c.get("reason", ""),
                        "status": c.get("status", "Submitted"),
                        "reviewer_response": c.get("reviewer_response", ""),
                    }
                )

            notifications_out = [
                {
                    "id": str(c.id),
                    "title": c.title,
                    "message": c.body,
                    "source": c.category or "Academic Circular",
                    "created_at": c.created_at.isoformat(),
                }
                for c in Circular.objects.filter(
                    institution_id=ctx.inst_id, status=Circular.Status.PUBLISHED
                ).order_by("-created_at")[:15]
            ]

            naac_rows = [
                {
                    "id": str(ev.id),
                    "cycle_id": ev.metric.cycle.code
                    if ev.metric and ev.metric.cycle
                    else "NAAC-C3",
                    "title": ev.title,
                    "criterion": ev.metric.criterion_code,
                    "hod_status": "Verified" if ev.verified else "Pending",
                    "status": "Verified" if ev.verified else "Submitted",
                }
                for ev in EvidenceItem.objects.select_related("metric", "metric__cycle")
                .filter(institution_id=ctx.inst_id)
                .order_by("-created_at")[:20]
            ]

            return {
                "ok": True,
                "profile": {
                    "id": str(ctx.user.id),
                    "emp_id": ctx.employee.employee_code if ctx.employee else "FAC-101",
                    "name": ctx.user.full_name or ctx.user.email,
                    "email": ctx.user.email,
                    "department_id": ctx.department_code or "CSE",
                    "designation": ctx.employee.designation
                    if ctx.employee
                    else "Associate Professor",
                    "role": ctx.portal_role,
                    "joining_date": (
                        str(ctx.employee.date_of_joining) if ctx.employee else "2022-07-01"
                    ),
                    "status": "Active",
                    "phone": prof_extra.get("phone", ""),
                    "personal_email": prof_extra.get("personal_email", ""),
                    "qualification": prof_extra.get("qualification", "Ph.D."),
                    "specialization": prof_extra.get("specialization", "Computer Science"),
                    "address": prof_extra.get("address", ""),
                    "photo_url": prof_extra.get("photo_url"),
                    "documents": fac_docs,
                },
                "kpis": {
                    "assigned_subjects": len(subjects),
                    "assigned_students": len(students),
                    "todays_classes": len(tt),
                    "pending_tasks": sum(1 for sb in subs if sb["marks"] is None),
                    "shortage_students": len(shortage_students_set),
                    "pending_evaluations": sum(1 for sb in subs if sb["marks"] is None),
                },
                "subjects": subjects,
                "students": students,
                "timetable": tt,
                "attendance": att_rows,
                "attendance_corrections": corrections_out,
                "assignments": asns,
                "submissions": subs,
                "internal_marks": marks_rows,
                "exams": [
                    {
                        "id": str(es.id),
                        "name": es.name,
                        "subject_code": subjects[0]["code"] if subjects else "CS501",
                        "date": str(es.start_date),
                        "room": "LH-301",
                    }
                    for es in ExamSession.objects.filter(institution_id=ctx.inst_id)[:5]
                ],
                "requests": [
                    {
                        "id": str(g.id),
                        "student_id": str(g.submitted_by_user_id or ""),
                        "category": g.category,
                        "description": g.description,
                        "status": g.status.title(),
                        "response": g.resolution_notes,
                    }
                    for g in GrievanceTicket.objects.filter(institution_id=ctx.inst_id).order_by(
                        "-created_at"
                    )[:15]
                ],
                "naac_evidence": naac_rows,
                "leaves": leaves,
                "invigilation_duties": list(ext.get("exam_duties") or []),
                "materials": list(ext.get("faculty_materials") or []),
                "lesson_plans": list(ext.get("faculty_lesson_plans") or []),
                "course_progress": dict(ext.get("faculty_course_progress") or {}),
                "notifications": notifications_out,
                "settings": fac_settings,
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
        ctx = _faculty_role_check(actor)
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
                instructions=str(payload.get("instructions") or ""),
                due_at=due_dt,
                max_marks=Decimal(str(payload.get("max_marks") or 20)),
            )

        def _mut(ext: dict[str, Any]) -> None:
            amap = dict(ext.get("assignment_meta") or {})
            amap[str(asn.id)] = {
                "assignment_type": str(payload.get("assignment_type") or "Theory Assignment"),
                "section": str(payload.get("section") or "A"),
                "allow_resubmission": bool(payload.get("allow_resubmission", True)),
                "allow_late": bool(payload.get("allow_late", False)),
            }
            ext["assignment_meta"] = amap

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "id": str(asn.id)}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/assignments/evaluate", guards=[AllowAny()])
async def faculty_evaluate_assignment(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        sub_id = UUID(str(payload.get("submission_id")))
        eval_status = str(payload.get("status") or "Evaluated")
        published = bool(payload.get("published", True))
        feedback = str(payload.get("feedback") or "")
        raw_marks = payload.get("marks")
        marks_dec = (
            Decimal(str(raw_marks))
            if raw_marks is not None and raw_marks != "" and eval_status == "Evaluated"
            else None
        )
        with tenant_atomic(ctx.inst_id):
            sub = AssignmentSubmission.objects.filter(institution_id=ctx.inst_id, id=sub_id).first()
            if sub is None:
                raise NotFoundError("Assignment submission not found")
            sub.marks_awarded = marks_dec
            sub.feedback = feedback
            sub.save(update_fields=["marks_awarded", "feedback", "updated_at"])

        def _mut(ext: dict[str, Any]) -> None:
            smap = dict(ext.get("submission_evals") or {})
            smap[str(sub.id)] = {
                "status": eval_status,
                "grade": payload.get("grade") if eval_status == "Evaluated" else None,
                "published": published if eval_status == "Evaluated" else True,
                "resubmission_deadline": payload.get("resubmission_deadline"),
                "evaluated_by": str(ctx.user.id),
                "evaluated_at": timezone.now().isoformat(),
            }
            ext["submission_evals"] = smap

        update_portal_ext(ctx.inst_id, _mut)
        return {
            "ok": True,
            "submission_id": str(sub.id),
            "status": eval_status,
            "published": published,
        }

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/marks", status_code=201, guards=[AllowAny()])
async def faculty_enter_marks(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        uid = UUID(str(payload.get("student_id")))
        code = str(payload.get("subject_code") or "")
        marks_val = Decimal(str(payload.get("marks") or 0))
        published = bool(payload.get("published", False))
        exam_name = str(payload.get("exam") or "Mid Examination 1")
        max_marks = int(payload.get("max_marks") or 40)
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
                    "moderated": published,
                },
            )

        def _mut(ext: dict[str, Any]) -> None:
            mmap = dict(ext.get("marks_meta") or {})
            mmap[str(entry.id)] = {
                "exam": exam_name,
                "max_marks": max_marks,
                "published": published,
                "component_type": str(payload.get("component_type") or "Internal"),
            }
            ext["marks_meta"] = mmap

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "id": str(entry.id), "published": published}

    return await sync_to_async(_run)()


@academics_roles_router.patch("/faculty/profile", guards=[AllowAny()])
async def faculty_update_profile(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        fac_key = str(ctx.user.id)
        updated: dict[str, Any] = {}

        def _mut(ext: dict[str, Any]) -> None:
            profiles = dict(ext.get("faculty_profiles") or {})
            curr = dict(profiles.get(fac_key) or {})
            for field in ("phone", "personal_email", "qualification", "specialization", "address"):
                if field in payload:
                    curr[field] = str(payload.get(field) or "").strip()
            profiles[fac_key] = curr
            ext["faculty_profiles"] = profiles
            updated.update(curr)

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "profile": updated}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/profile/photo", guards=[AllowAny()])
async def faculty_upload_photo(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        fac_key = str(ctx.user.id)
        photo_url = str(payload.get("data_url") or "")
        if not photo_url:
            raise ValidationDomainError("Photo image data is required")

        def _mut(ext: dict[str, Any]) -> None:
            profiles = dict(ext.get("faculty_profiles") or {})
            curr = dict(profiles.get(fac_key) or {})
            curr["photo_url"] = photo_url
            curr["photo_file_name"] = str(payload.get("file_name") or "avatar.png")
            profiles[fac_key] = curr
            ext["faculty_profiles"] = profiles

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "photo_url": photo_url}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/documents", status_code=201, guards=[AllowAny()])
async def faculty_upload_document(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        doc_title = str(payload.get("title") or "").strip()
        if not doc_title:
            raise ValidationDomainError("Document title is required")
        doc = {
            "id": f"FDOC-{uuid.uuid4().hex[:8].upper()}",
            "faculty_user_id": str(ctx.user.id),
            "title": doc_title,
            "doc_type": str(payload.get("doc_type") or "Certificate"),
            "file_name": str(payload.get("file_name") or "document.pdf"),
            "uploaded_at": timezone.now().isoformat(),
        }

        def _mut(ext: dict[str, Any]) -> None:
            docs = list(ext.get("faculty_documents") or [])
            docs.insert(0, doc)
            ext["faculty_documents"] = docs

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "document": doc}

    return await sync_to_async(_run)()


@academics_roles_router.get("/faculty/subjects/{code}/syllabus", guards=[AllowAny()])
async def faculty_subject_syllabus(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    code: str,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        ext = get_portal_ext(ctx.institution)
        with tenant_atomic(ctx.inst_id):
            course = Course.objects.filter(institution_id=ctx.inst_id, code=code).first()
            if course is None:
                raise NotFoundError(f"Subject {code} not found")
            custom = dict((ext.get("subject_syllabi") or {}).get(code) or {})
            data = custom or _default_syllabus(course)
            return {
                "ok": True,
                "subject_code": course.code,
                "subject_name": course.title,
                "units": data.get("units", []),
                "outcomes": data.get("outcomes", []),
            }

    return await sync_to_async(_run)()


@academics_roles_router.get("/faculty/materials", guards=[AllowAny()])
async def faculty_list_materials(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        ext = get_portal_ext(ctx.institution)
        items = list(ext.get("faculty_materials") or [])
        return {"ok": True, "materials": items}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/materials", status_code=201, guards=[AllowAny()])
async def faculty_create_material(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        title = str(payload.get("title") or "").strip()
        if not title:
            raise ValidationDomainError("Material title is required")
        subject_code = str(payload.get("subject_code") or "CS501")
        with tenant_atomic(ctx.inst_id):
            off = CourseOffering.objects.filter(
                institution_id=ctx.inst_id, course__code=subject_code
            ).first()
            if off is not None:
                unit_label = str(payload.get("unit", "Unit I"))
                cat_label = str(payload.get("category", "Lecture Notes"))
                cm = CourseMaterial.objects.create(
                    institution_id=ctx.inst_id,
                    course_offering_id=off.id,
                    title=title,
                    description=f"{unit_label} · {cat_label}",
                    published_by_id=ctx.user.id,
                )
                item_id = str(cm.id)
            else:
                item_id = f"MAT-{uuid.uuid4().hex[:8].upper()}"

        item = {
            "id": item_id,
            "subject_code": subject_code,
            "unit": str(payload.get("unit") or "Unit I"),
            "title": title,
            "category": str(payload.get("category") or "Lecture Notes (PDF)"),
            "file_name": str(payload.get("file_name") or "LectureNotes.pdf"),
            "status": str(payload.get("status") or "Draft"),
            "faculty_user_id": str(ctx.user.id),
            "created_at": timezone.now().isoformat(),
        }

        def _mut(ext: dict[str, Any]) -> None:
            mats = list(ext.get("faculty_materials") or [])
            mats.insert(0, item)
            ext["faculty_materials"] = mats

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "material": item}

    return await sync_to_async(_run)()


@academics_roles_router.patch("/faculty/materials/{item_id}", guards=[AllowAny()])
async def faculty_update_material(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    item_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        found: dict[str, Any] = {}

        def _mut(ext: dict[str, Any]) -> None:
            mats = list(ext.get("faculty_materials") or [])
            for m in mats:
                if str(m.get("id")) == item_id:
                    if "status" in payload:
                        m["status"] = str(payload["status"])
                    if "title" in payload:
                        m["title"] = str(payload["title"])
                    found.update(m)
                    break
            ext["faculty_materials"] = mats

        update_portal_ext(ctx.inst_id, _mut)
        if not found:
            raise NotFoundError("Study material not found")
        return {"ok": True, "material": found}

    return await sync_to_async(_run)()


@academics_roles_router.get("/faculty/lesson-plans", guards=[AllowAny()])
async def faculty_list_lesson_plans(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        ext = get_portal_ext(ctx.institution)
        return {"ok": True, "lesson_plans": list(ext.get("faculty_lesson_plans") or [])}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/lesson-plans", status_code=201, guards=[AllowAny()])
async def faculty_create_lesson_plan(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        topic = str(payload.get("topic") or "").strip()
        if not topic:
            raise ValidationDomainError("Lesson plan topic is required")
        plan = {
            "id": f"LP-{uuid.uuid4().hex[:8].upper()}",
            "subject_code": str(payload.get("subject_code") or "CS501"),
            "unit": str(payload.get("unit") or "Unit I"),
            "topic": topic,
            "methodology": str(payload.get("methodology") or "Interactive Lecture"),
            "planned_date": str(payload.get("planned_date") or iso_date(timezone.now())),
            "actual_date": "",
            "status": str(payload.get("status") or "Planned"),
            "hod_status": "Pending",
            "faculty_user_id": str(ctx.user.id),
        }

        def _mut(ext: dict[str, Any]) -> None:
            plans = list(ext.get("faculty_lesson_plans") or [])
            plans.insert(0, plan)
            ext["faculty_lesson_plans"] = plans

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "lesson_plan": plan}

    return await sync_to_async(_run)()


@academics_roles_router.patch("/faculty/lesson-plans/{plan_id}", guards=[AllowAny()])
async def faculty_update_lesson_plan(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    plan_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        updated: dict[str, Any] = {}

        def _mut(ext: dict[str, Any]) -> None:
            plans = list(ext.get("faculty_lesson_plans") or [])
            for p in plans:
                if str(p.get("id")) == plan_id:
                    if "status" in payload:
                        p["status"] = str(payload["status"])
                        if p["status"] == "Completed" and not p.get("actual_date"):
                            p["actual_date"] = str(
                                payload.get("actual_date") or iso_date(timezone.now())
                            )
                    if "actual_date" in payload:
                        p["actual_date"] = str(payload["actual_date"])
                    updated.update(p)
                    break
            ext["faculty_lesson_plans"] = plans

        update_portal_ext(ctx.inst_id, _mut)
        if not updated:
            raise NotFoundError("Lesson plan not found")
        return {"ok": True, "lesson_plan": updated}

    return await sync_to_async(_run)()


@academics_roles_router.get("/faculty/course-progress", guards=[AllowAny()])
async def faculty_get_course_progress(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        ext = get_portal_ext(ctx.institution)
        stored = dict(ext.get("faculty_course_progress") or {})
        with tenant_atomic(ctx.inst_id):
            offs = list(
                CourseOffering.objects.select_related("course").filter(institution_id=ctx.inst_id)
            )
            my_offs = [o for o in offs if o.faculty_user_id == ctx.user.id] or offs[:4]
            subjects_out: dict[str, Any] = {}
            for off in my_offs:
                code = off.course.code
                cond = ClassSession.objects.filter(
                    institution_id=ctx.inst_id, course_offering_id=off.id
                ).count()
                subj_units = dict(stored.get(code) or {})
                units_list = []
                for idx, uname in enumerate(["Unit I", "Unit II", "Unit III", "Unit IV", "Unit V"]):
                    if uname in subj_units:
                        u_entry = dict(subj_units[uname])
                    else:
                        auto_pct = max(0, min(100, round(((cond - idx * 9) / 9) * 100)))
                        u_entry = {
                            "unit": uname,
                            "pct": auto_pct,
                            "status": (
                                "Completed"
                                if auto_pct >= 100
                                else ("In Progress" if auto_pct > 0 else "Pending")
                            ),
                        }
                    units_list.append(u_entry)
                overall_pct = round(sum(u["pct"] for u in units_list) / len(units_list))
                subjects_out[code] = {
                    "subject_code": code,
                    "subject_name": off.course.title,
                    "conducted": cond,
                    "planned": 45,
                    "overall_pct": overall_pct,
                    "units": units_list,
                }
            return {"ok": True, "progress": subjects_out}

    return await sync_to_async(_run)()


@academics_roles_router.patch("/faculty/course-progress/{subject_code}", guards=[AllowAny()])
async def faculty_update_course_progress(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    subject_code: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        unit = str(payload.get("unit") or "Unit I")
        pct = max(0, min(100, int(payload.get("pct") or 0)))
        status_str = str(
            payload.get("status")
            or ("Completed" if pct >= 100 else ("In Progress" if pct > 0 else "Pending"))
        )

        def _mut(ext: dict[str, Any]) -> None:
            cp = dict(ext.get("faculty_course_progress") or {})
            subj_units = dict(cp.get(subject_code) or {})
            subj_units[unit] = {
                "unit": unit,
                "pct": pct,
                "status": status_str,
                "updated_at": timezone.now().isoformat(),
            }
            cp[subject_code] = subj_units
            ext["faculty_course_progress"] = cp

        update_portal_ext(ctx.inst_id, _mut)
        return {
            "ok": True,
            "subject_code": subject_code,
            "unit": unit,
            "pct": pct,
            "status": status_str,
        }

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/exam-duties/{duty_id}/acknowledge", guards=[AllowAny()])
async def faculty_acknowledge_exam_duty(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    duty_id: str,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        found = False

        def _mut(ext: dict[str, Any]) -> None:
            nonlocal found
            duties = list(ext.get("exam_duties") or [])
            for d in duties:
                if str(d.get("id")) == duty_id:
                    d["status"] = "Acknowledged"
                    d["acknowledged_at"] = timezone.now().isoformat()
                    found = True
                    break
            if not found:
                duties.append(
                    {
                        "id": duty_id,
                        "status": "Acknowledged",
                        "acknowledged_at": timezone.now().isoformat(),
                    }
                )
                found = True
            ext["exam_duties"] = duties

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "duty_id": duty_id, "status": "Acknowledged"}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/exam-duties/{duty_id}/conflict", guards=[AllowAny()])
async def faculty_report_exam_duty_conflict(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    duty_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        reason = str(payload.get("reason") or "").strip()
        if not reason:
            raise ValidationDomainError("Conflict reason is required")

        def _mut(ext: dict[str, Any]) -> None:
            duties = list(ext.get("exam_duties") or [])
            matched = False
            for d in duties:
                if str(d.get("id")) == duty_id:
                    d["status"] = "Conflict Reported"
                    d["conflict_reason"] = reason
                    d["reported_at"] = timezone.now().isoformat()
                    matched = True
                    break
            if not matched:
                duties.append(
                    {
                        "id": duty_id,
                        "status": "Conflict Reported",
                        "conflict_reason": reason,
                        "reported_at": timezone.now().isoformat(),
                    }
                )
            ext["exam_duties"] = duties

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "duty_id": duty_id, "status": "Conflict Reported"}

    return await sync_to_async(_run)()


@academics_roles_router.get("/faculty/mentoring", guards=[AllowAny()])
async def faculty_list_mentoring(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        ext = get_portal_ext(ctx.institution)
        meta_map = dict(ext.get("mentoring_meta") or {})
        with tenant_atomic(ctx.inst_id):
            stu_map = {
                str(s.user_id): s.full_name
                for s in StudentRecord.objects.filter(institution_id=ctx.inst_id)
                if s.user_id
            }
            logs = list(
                MentoringLog.objects.filter(
                    institution_id=ctx.inst_id, mentor_user_id=ctx.user.id
                ).order_by("-meeting_date", "-created_at")
            )
            notes = []
            for lg in logs:
                meta = dict(meta_map.get(str(lg.id)) or {})
                notes.append(
                    {
                        "id": str(lg.id),
                        "student_id": str(lg.student_user_id),
                        "student": stu_map.get(str(lg.student_user_id), str(lg.student_user_id)),
                        "date": str(lg.meeting_date),
                        "category": meta.get("category", "Academic Progress"),
                        "note": lg.summary,
                        "followUp": meta.get("follow_up", lg.action_items or ""),
                    }
                )
            return {"ok": True, "notes": notes}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/mentoring/notes", status_code=201, guards=[AllowAny()])
async def faculty_create_mentoring_note(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        stu_uid = UUID(str(payload.get("student_id")))
        note_text = str(payload.get("note") or "").strip()
        if not note_text:
            raise ValidationDomainError("Mentoring notes cannot be empty")
        m_date = (
            date.fromisoformat(str(payload["date"]))
            if payload.get("date")
            else timezone.now().date()
        )
        follow_up = str(payload.get("follow_up") or "")
        category = str(payload.get("category") or "Academic Progress")
        with tenant_atomic(ctx.inst_id):
            log = MentoringLog.objects.create(
                institution_id=ctx.inst_id,
                mentor_user_id=ctx.user.id,
                student_user_id=stu_uid,
                meeting_date=m_date,
                summary=note_text,
                action_items=follow_up,
            )
            stu = StudentRecord.objects.filter(institution_id=ctx.inst_id, user_id=stu_uid).first()
            stu_name = stu.full_name if stu else str(stu_uid)

        def _mut(ext: dict[str, Any]) -> None:
            mmap = dict(ext.get("mentoring_meta") or {})
            mmap[str(log.id)] = {"category": category, "follow_up": follow_up}
            ext["mentoring_meta"] = mmap

        update_portal_ext(ctx.inst_id, _mut)
        return {
            "ok": True,
            "note": {
                "id": str(log.id),
                "student_id": str(stu_uid),
                "student": stu_name,
                "date": str(m_date),
                "category": category,
                "note": note_text,
                "followUp": follow_up,
            },
        }

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/requests/{req_id}/respond", guards=[AllowAny()])
async def faculty_respond_request(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    req_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        tid = UUID(req_id)
        action = str(payload.get("action") or "Respond")
        remarks = str(payload.get("remarks") or "").strip()
        with tenant_atomic(ctx.inst_id):
            ticket = GrievanceTicket.objects.filter(institution_id=ctx.inst_id, id=tid).first()
            if ticket is None:
                raise NotFoundError("Student request not found")
            if action in {"Mark Resolved", "Respond"}:
                ticket.status = GrievanceTicket.Status.RESOLVED
                ticket.resolved_at = timezone.now()
            else:
                ticket.status = GrievanceTicket.Status.INVESTIGATING
            ticket.resolution_notes = remarks or action
            ticket.save(update_fields=["status", "resolution_notes", "resolved_at", "updated_at"])
            return {"ok": True, "id": str(ticket.id), "status": ticket.status.title()}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/requests/{req_id}/forward", guards=[AllowAny()])
async def faculty_forward_request(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    req_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        tid = UUID(req_id)
        remarks = str(payload.get("remarks") or "").strip()
        with tenant_atomic(ctx.inst_id):
            ticket = GrievanceTicket.objects.filter(institution_id=ctx.inst_id, id=tid).first()
            if ticket is None:
                raise NotFoundError("Student request not found")
            ticket.status = GrievanceTicket.Status.INVESTIGATING
            ticket.resolution_notes = (
                f"Forwarded to HOD: {remarks}" if remarks else "Forwarded to HOD"
            )
            ticket.save(update_fields=["status", "resolution_notes", "updated_at"])
            return {"ok": True, "id": str(ticket.id), "status": ticket.status.title()}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/leaves", status_code=201, guards=[AllowAny()])
async def faculty_apply_leave(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        ltype_name = str(payload.get("leave_type") or "Casual Leave")
        from_str = str(payload.get("from_date") or "")
        to_str = str(payload.get("to_date") or "")
        reason = str(payload.get("reason") or "").strip()
        if not from_str or not to_str or to_str < from_str:
            raise ValidationDomainError("Valid from_date and to_date are required")
        d1 = date.fromisoformat(from_str)
        d2 = date.fromisoformat(to_str)
        days = Decimal(str((d2 - d1).days + 1))

        with tenant_atomic(ctx.inst_id):
            emp = (
                ctx.employee
                or Employee.objects.filter(institution_id=ctx.inst_id, user=ctx.user).first()
            )
            if emp is None:
                dept = Department.objects.filter(institution_id=ctx.inst_id).first()
                emp = Employee.objects.create(
                    institution_id=ctx.inst_id,
                    user=ctx.user,
                    employee_code=f"FAC-{str(ctx.user.id)[:6].upper()}",
                    full_name=ctx.user.full_name or ctx.user.email,
                    email=ctx.user.email,
                    department=dept,
                    designation="Faculty",
                    date_of_joining=timezone.now().date(),
                )
            code_map = {
                "Casual Leave": "CL",
                "Medical Leave": "ML",
                "Academic / Conference Duty": "OD",
                "Earned Leave": "EL",
            }
            lt_code = code_map.get(ltype_name, ltype_name[:12].upper())
            lt, _ = LeaveType.objects.get_or_create(
                institution_id=ctx.inst_id,
                code=lt_code,
                defaults={"name": ltype_name, "annual_quota_days": Decimal("12.0")},
            )
            lv = LeaveRequest.objects.create(
                institution_id=ctx.inst_id,
                employee=emp,
                leave_type=lt,
                start_date=d1,
                end_date=d2,
                days_count=days,
                reason=reason,
            )
            return {"ok": True, "id": str(lv.id), "status": lv.status.title()}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/leaves/{leave_id}/cancel", guards=[AllowAny()])
async def faculty_cancel_leave(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    leave_id: str,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        lid = UUID(leave_id)
        with tenant_atomic(ctx.inst_id):
            lv = LeaveRequest.objects.filter(institution_id=ctx.inst_id, id=lid).first()
            if lv is None:
                raise NotFoundError("Leave request not found")
            lv.status = LeaveRequest.Status.CANCELLED
            lv.save(update_fields=["status", "updated_at"])
            return {"ok": True, "id": str(lv.id), "status": lv.status.title()}

    return await sync_to_async(_run)()


@academics_roles_router.post(
    "/faculty/attendance-corrections/{corr_id}/decide", guards=[AllowAny()]
)
async def faculty_decide_attendance_correction(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    corr_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        decision = str(payload.get("decision") or "Recommend Approval")
        remarks = str(payload.get("remarks") or "").strip()
        target_item: dict[str, Any] = {}

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("attendance_corrections") or [])
            for item in items:
                if str(item.get("id")) == corr_id:
                    s_date = str(item.get("session_date") or "")
                    locked = False
                    if s_date:
                        try:
                            locked = (timezone.now().date() - date.fromisoformat(s_date)).days > 2
                        except ValueError:
                            locked = False
                    if decision in {"Approve", "Recommend Approval"} and not locked:
                        item["status"] = "Approved"
                    elif decision == "Reject Request":
                        item["status"] = "Rejected"
                    elif decision == "Escalate to HOD" or locked:
                        item["status"] = "Escalated to HOD"
                    else:
                        item["status"] = "Under Review"
                    item["reviewer_response"] = remarks or decision
                    item["assigned_reviewer"] = ctx.user.full_name or ctx.portal_role
                    item["last_updated_at"] = timezone.now().isoformat()
                    target_item.update(item)
                    break
            ext["attendance_corrections"] = items

        update_portal_ext(ctx.inst_id, _mut)
        if not target_item:
            raise NotFoundError("Attendance correction request not found")

        if target_item.get("status") == "Approved":
            with tenant_atomic(ctx.inst_id):
                try:
                    stu_uid = UUID(str(target_item.get("student_user_id")))
                    s_date = date.fromisoformat(str(target_item.get("session_date")))
                    code = str(target_item.get("subject_code") or "")
                    off = CourseOffering.objects.filter(
                        institution_id=ctx.inst_id, course__code=code
                    ).first()
                    if off is not None:
                        sess = ClassSession.objects.filter(
                            institution_id=ctx.inst_id,
                            course_offering_id=off.id,
                            session_date=s_date,
                        ).first()
                        if sess is not None:
                            req_status = (
                                StudentAttendance.Status.PRESENT
                                if str(target_item.get("requested_status")).lower() == "present"
                                else StudentAttendance.Status.ABSENT
                            )
                            StudentAttendance.objects.update_or_create(
                                institution_id=ctx.inst_id,
                                class_session=sess,
                                student_user_id=stu_uid,
                                defaults={"status": req_status},
                            )
                except (ValueError, TypeError):
                    pass

        return {"ok": True, "id": corr_id, "status": target_item["status"]}

    return await sync_to_async(_run)()


@academics_roles_router.post("/faculty/naac", status_code=201, guards=[AllowAny()])
async def faculty_submit_naac(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        cycle_code = str(payload.get("cycle_id") or "NAAC-C3")
        criterion = str(payload.get("criterion") or "Criterion II")
        title = str(payload.get("title") or "").strip()
        if not title:
            raise ValidationDomainError("NAAC evidence title is required")
        with tenant_atomic(ctx.inst_id):
            cyc, _ = AccreditationCycle.objects.get_or_create(
                institution_id=ctx.inst_id,
                code=cycle_code,
                defaults={
                    "framework": AccreditationCycle.Framework.NAAC,
                    "title": f"{cycle_code} Assessment",
                    "academic_year_code": "2026-27",
                },
            )
            metric, _ = AccreditationMetric.objects.get_or_create(
                institution_id=ctx.inst_id,
                cycle=cyc,
                criterion_code=criterion,
                defaults={"title": f"{criterion} Teaching & Learning"},
            )
            ev = EvidenceItem.objects.create(
                institution_id=ctx.inst_id,
                metric=metric,
                document_id=uuid.uuid4(),
                title=title,
                verified=False,
            )
            return {"ok": True, "id": str(ev.id), "cycle_id": cycle_code, "criterion": criterion}

    return await sync_to_async(_run)()


@academics_roles_router.get("/faculty/settings", guards=[AllowAny()])
async def faculty_get_settings(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        ext = get_portal_ext(ctx.institution)
        settings_map = dict(ext.get("faculty_settings") or {})
        curr = dict(
            settings_map.get(str(ctx.user.id))
            or {"email_alerts": True, "eval_alerts": True, "language": "English (India)"}
        )
        return {"ok": True, "settings": curr}

    return await sync_to_async(_run)()


@academics_roles_router.patch("/faculty/settings", guards=[AllowAny()])
async def faculty_update_settings(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _faculty_role_check(actor)
        fac_key = str(ctx.user.id)
        updated: dict[str, Any] = {}

        def _mut(ext: dict[str, Any]) -> None:
            smap = dict(ext.get("faculty_settings") or {})
            curr = dict(
                smap.get(fac_key)
                or {"email_alerts": True, "eval_alerts": True, "language": "English (India)"}
            )
            if "email_alerts" in payload:
                curr["email_alerts"] = bool(payload["email_alerts"])
            if "eval_alerts" in payload:
                curr["eval_alerts"] = bool(payload["eval_alerts"])
            if "language" in payload:
                curr["language"] = str(payload["language"])
            smap[fac_key] = curr
            ext["faculty_settings"] = smap
            updated.update(curr)

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "settings": updated}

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
