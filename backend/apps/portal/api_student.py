from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from asgiref.sync import sync_to_async
from django.db.models import F
from django.utils import timezone
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends

from apps.academic.models import (
    AcademicRegulation,
    CourseOffering,
    CourseRegistration,
    Programme,
)
from apps.admission.models import StudentGuardian, StudentRecord
from apps.campus_ops.models import (
    HostelAllocation,
    HostelRoom,
    LibraryBook,
    LibraryLoan,
    MaintenanceTicket,
    TransportPass,
    TransportRoute,
)
from apps.communication.models import Circular
from apps.core.errors import NotFoundError, ValidationDomainError
from apps.core.idempotency import execute_idempotent
from apps.core.rls import tenant_atomic
from apps.examination.models import (
    ExamMarksEntry,
    ExamSchedule,
    ExamSession,
    HallTicket,
    RevaluationRequest,
    StudentSemesterResult,
)
from apps.finance.models import (
    FeeInvoice,
    FeeReceipt,
    PaymentTransaction,
    StudentFeeAccount,
)
from apps.portal.common import (
    PortalCtx,
    current_ay_and_sem,
    day_name,
    get_portal_ext,
    iso_date,
    require_portal_roles,
    resolve_portal_ctx,
    update_portal_ext,
)
from apps.student_dev.models import GrievanceTicket
from apps.system.auth import AuthActor, resolve_actor
from apps.system.models import Department
from apps.teaching.models import (
    Assignment,
    AssignmentSubmission,
    ClassSession,
    StudentAttendance,
    TimetableSlot,
)

student_router = Router(prefix="/student", tags=["portal-student"])


def _student_ctx(actor: AuthActor) -> PortalCtx:
    ctx = resolve_portal_ctx(actor)
    require_portal_roles(ctx, "student", "parent")
    return ctx


def _student_target_user_id(ctx: PortalCtx) -> UUID:
    if ctx.student is not None and ctx.student.user_id is not None:
        return ctx.student.user_id
    if ctx.portal_role == "parent":
        stu = StudentRecord.objects.filter(
            institution_id=ctx.inst_id, user_id__isnull=False
        ).first()
        if stu and stu.user_id:
            return stu.user_id
    return ctx.user.id


def _student_record(ctx: PortalCtx) -> StudentRecord | None:
    if ctx.student is not None:
        return ctx.student
    uid = _student_target_user_id(ctx)
    return StudentRecord.objects.filter(institution_id=ctx.inst_id, user_id=uid).first()


def _student_meta_dict(ctx: PortalCtx, stu: StudentRecord | None, ay_code: str) -> dict[str, Any]:
    prog = (
        Programme.objects.filter(id=stu.programme_id).first() if stu and stu.programme_id else None
    )
    dept_name = "Computer Science & Engineering"
    hod_name = "Dr. S. Raghavan"
    if prog and prog.department_id:
        dept = Department.objects.select_related("head_user").filter(id=prog.department_id).first()
        if dept:
            dept_name = dept.name
            if dept.head_user:
                hod_name = dept.head_user.full_name or dept.head_user.email
    ext = get_portal_ext(ctx.institution)
    stu_ext = dict((ext.get("student_profiles") or {}).get(str(_student_target_user_id(ctx))) or {})
    return {
        "name": stu.full_name if stu else (ctx.user.full_name or ctx.user.email),
        "roll_no": stu.roll_number if stu else "CS24001",
        "reg_no": stu.admission_number if stu else "REG2024001",
        "admission_no": stu.admission_number if stu else "ADM-2024-001",
        "course": prog.degree_level if prog else "B.Tech",
        "branch": prog.name if prog else "Computer Science & Engineering",
        "semester": stu.current_semester if stu else 5,
        "current_year": max(1, ((stu.current_semester if stu else 5) + 1) // 2),
        "section": str(stu_ext.get("section") or "A"),
        "batch": f"{stu.admission_year}-{(stu.admission_year + 4)}" if stu else "2024-2028",
        "academic_year": ay_code,
        "regulation": "R22",
        "department": dept_name,
        "hod": hod_name,
        "class_advisor": "Dr. Ananya Rao",
        "status": stu.status.title() if stu else "Active",
        "student_id": str(_student_target_user_id(ctx)),
        "photo_url": stu_ext.get("photo_url") or "",
    }


def _build_attendance_payload(ctx: PortalCtx, uid: UUID) -> dict[str, Any]:
    regs = list(
        CourseRegistration.objects.select_related(
            "course_offering__course",
            "course_offering__semester",
            "course_offering__faculty_user",
        ).filter(institution_id=ctx.inst_id, student_user_id=uid)
    )
    records: list[dict[str, Any]] = []
    sessions_out: list[dict[str, Any]] = []
    total_cond = 0
    total_att = 0

    for reg in regs:
        off = reg.course_offering
        course = off.course
        sess_list = list(
            ClassSession.objects.select_related("timetable_slot")
            .filter(institution_id=ctx.inst_id, course_offering_id=off.id)
            .order_by("-session_date")
        )
        att_map = {
            a.class_session_id: a
            for a in StudentAttendance.objects.filter(
                institution_id=ctx.inst_id,
                class_session_id__in=[s.id for s in sess_list],
                student_user_id=uid,
            )
        }
        cond = len(sess_list)
        att = 0
        absent = 0
        for s in sess_list:
            rec = att_map.get(s.id)
            st_val = rec.status if rec else "PRESENT"
            is_pres = st_val in {StudentAttendance.Status.PRESENT, StudentAttendance.Status.LATE}
            if is_pres:
                att += 1
            else:
                absent += 1
            sessions_out.append(
                {
                    "id": str(s.id),
                    "subject_code": course.code,
                    "subject_name": course.title,
                    "semester": off.semester.term_number,
                    "faculty_name": (off.faculty_user.full_name if off.faculty_user else "Faculty"),
                    "date": str(s.session_date),
                    "day": s.session_date.strftime("%a"),
                    "period": (
                        f"{s.timetable_slot.start_time.strftime('%H:%M')}-"
                        f"{s.timetable_slot.end_time.strftime('%H:%M')}"
                    )
                    if s.timetable_slot
                    else "09:00-10:00",
                    "session_type": course.course_type.title(),
                    "room": "LH-301",
                    "status": st_val.title(),
                    "recorded_at": s.created_at.isoformat(),
                    "locked": (timezone.now().date() - s.session_date).days > 2,
                }
            )
        pct = round((att / cond) * 100, 1) if cond > 0 else 100.0
        total_cond += cond
        total_att += att
        needed = 0
        while cond > 0 and ((att + needed) / (cond + needed)) * 100 < 75.0:
            needed += 1
        safe = 0
        while cond > 0 and (att / (cond + safe + 1)) * 100 >= 75.0:
            safe += 1
        records.append(
            {
                "subject_code": course.code,
                "subject_name": course.title,
                "subject_type": course.course_type.title(),
                "semester": off.semester.term_number,
                "credits": float(course.credits),
                "faculty_name": off.faculty_user.full_name if off.faculty_user else "Faculty",
                "conducted": cond,
                "attended": att,
                "absent": absent,
                "approved_leaves": 0,
                "unrecorded": 0,
                "percentage": pct,
                "status": "Shortage"
                if pct < 75.0
                else ("Borderline" if pct < 80.0 else "Satisfactory"),
                "shortage": pct < 75.0,
                "classes_needed": needed,
                "safe_misses": safe,
                "consecutive_absences": 0,
                "last_marked_at": sessions_out[0]["recorded_at"] if sessions_out else None,
            }
        )

    overall_pct = round((total_att / total_cond) * 100, 1) if total_cond > 0 else 100.0
    below = sum(1 for r in records if r["shortage"])
    ext = get_portal_ext(ctx.institution)
    corrections = [
        c for c in (ext.get("attendance_corrections") or []) if c.get("student_user_id") == str(uid)
    ]
    leaves = [
        lv for lv in (ext.get("student_leaves") or []) if lv.get("student_user_id") == str(uid)
    ]
    alerts = [
        {
            "id": f"ALT-{r['subject_code']}",
            "severity": "danger",
            "title": f"Low attendance in {r['subject_code']}",
            "message": (
                f"{r['percentage']}% attended. "
                f"Attend next {r['classes_needed']} class(es) to reach 75%."
            ),
            "subject_code": r["subject_code"],
        }
        for r in records
        if r["shortage"]
    ]
    return {
        "ok": True,
        "policy": {
            "minimum_required_pct": 75,
            "condonation_min_pct": 65,
            "allow_csv_export": True,
            "allow_supporting_document": True,
        },
        "summary": {
            "overall_pct": overall_pct,
            "overall_status": "Shortage" if overall_pct < 75.0 else "Satisfactory",
            "total_conducted": total_cond,
            "unrecorded_sessions": 0,
            "total_attended": total_att,
            "total_absent": max(0, total_cond - total_att),
            "approved_leaves": sum(1 for lv in leaves if lv.get("status") == "Approved"),
            "below_threshold_subjects": below,
        },
        "records": records,
        "sessions": sessions_out,
        "calendar": {
            "holidays": [{"date": "2026-12-25", "title": "Christmas Holiday"}],
            "non_working_days": [],
            "events": [{"date": "2026-12-28", "title": "Semester Review"}],
            "approved_leaves": [
                {"from_date": lv["from_date"], "to_date": lv["to_date"]}
                for lv in leaves
                if lv.get("status") == "Approved"
            ],
        },
        "corrections": corrections,
        "leaves": leaves,
        "alerts": alerts,
    }


def _build_timetable_list(ctx: PortalCtx, uid: UUID) -> list[dict[str, Any]]:
    off_map = {
        o.id: o
        for o in CourseOffering.objects.select_related("course", "faculty_user").filter(
            institution_id=ctx.inst_id
        )
    }
    offering_ids = list(
        CourseRegistration.objects.filter(
            institution_id=ctx.inst_id, student_user_id=uid
        ).values_list("course_offering_id", flat=True)
    )
    qs = TimetableSlot.objects.select_related("classroom").filter(institution_id=ctx.inst_id)
    if offering_ids:
        qs = qs.filter(course_offering_id__in=offering_ids)
    out: list[dict[str, Any]] = []
    for slot in qs.order_by("day_of_week", "start_time"):
        off = off_map.get(slot.course_offering_id)
        if off is None:
            continue
        out.append(
            {
                "id": str(slot.id),
                "day": day_name(slot.day_of_week),
                "period": f"{slot.start_time.strftime('%H:%M')}-{slot.end_time.strftime('%H:%M')}",
                "subject_code": off.course.code,
                "subject_name": off.course.title,
                "room": slot.classroom.code if slot.classroom else "LH-301",
                "faculty": off.faculty_user.full_name if off.faculty_user else "Faculty",
                "section": off.section or "A",
            }
        )
    return out


def _build_assignments_payload(ctx: PortalCtx, uid: UUID) -> dict[str, Any]:
    off_map = {
        o.id: o
        for o in CourseOffering.objects.select_related("course", "semester", "faculty_user").filter(
            institution_id=ctx.inst_id
        )
    }
    offering_ids = list(
        CourseRegistration.objects.filter(
            institution_id=ctx.inst_id, student_user_id=uid
        ).values_list("course_offering_id", flat=True)
    )
    qs = Assignment.objects.filter(institution_id=ctx.inst_id)
    if offering_ids:
        qs = qs.filter(course_offering_id__in=offering_ids)
    ext = get_portal_ext(ctx.institution)
    sub_files_map = dict(ext.get("assignment_versions") or {})
    sub_evals_map = dict(ext.get("submission_evals") or {})
    asn_meta_map = dict(ext.get("assignment_meta") or {})

    now = timezone.now()
    items: list[dict[str, Any]] = []
    submitted_cnt = 0
    evaluated_cnt = 0
    overdue_cnt = 0
    by_subj: dict[str, dict[str, Any]] = {}

    for asn in qs.order_by("due_at"):
        off = off_map.get(asn.course_offering_id)
        if off is None:
            continue
        course = off.course
        sub = AssignmentSubmission.objects.filter(
            institution_id=ctx.inst_id, assignment=asn, student_user_id=uid
        ).first()
        ev_meta = dict(sub_evals_map.get(str(sub.id)) or {}) if sub else {}
        is_pub = bool(ev_meta.get("published", sub.marks_awarded is not None)) if sub else False
        ev_status = (
            (
                ev_meta.get("status")
                or ("Evaluated" if (sub and sub.marks_awarded is not None) else "Submitted")
            )
            if sub
            else None
        )
        days_rem = (asn.due_at.date() - now.date()).days
        versions = list(sub_files_map.get(f"{asn.id}:{uid}") or [])
        if sub:
            submitted_cnt += 1
            if ev_status == "Resubmission Required":
                disp = "Resubmission Required"
            elif sub.marks_awarded is not None and is_pub:
                evaluated_cnt += 1
                disp = "Evaluated"
            else:
                disp = "Submitted"
        elif days_rem < 0:
            overdue_cnt += 1
            disp = "Overdue"
        else:
            disp = "Pending"

        bucket = by_subj.setdefault(
            course.code, {"subject_code": course.code, "submitted": 0, "total": 0, "scores": []}
        )
        bucket["total"] += 1
        if sub:
            bucket["submitted"] += 1
            if sub.marks_awarded is not None and is_pub and asn.max_marks > 0:
                bucket["scores"].append(float(sub.marks_awarded / asn.max_marks * 100))

        sub_obj = None
        if sub:
            sub_obj = {
                "id": str(sub.id),
                "version": max(1, len(versions)),
                "is_late": sub.submitted_at > asn.due_at,
                "evaluation_status": (
                    "Published" if (sub.marks_awarded is not None and is_pub) else "Pending"
                ),
                "status": ev_status
                if is_pub or ev_status == "Resubmission Required"
                else "Submitted",
                "submitted_at": sub.submitted_at.isoformat(),
                "published": is_pub,
                "marks": float(sub.marks_awarded)
                if (sub.marks_awarded is not None and is_pub)
                else None,
                "grade": ev_meta.get("grade")
                or ("A" if (sub.marks_awarded is not None and is_pub) else None),
                "feedback": sub.feedback
                if (is_pub or ev_status == "Resubmission Required")
                else "",
                "answer_text": sub.submission_text,
                "rubric_scores": [],
            }
        asn_meta = dict(asn_meta_map.get(str(asn.id)) or {})
        items.append(
            {
                "id": str(asn.id),
                "title": asn.title,
                "subject_code": course.code,
                "subject_name": course.title,
                "semester": off.semester.term_number,
                "faculty_name": (off.faculty_user.full_name if off.faculty_user else "Faculty"),
                "assignment_type": asn_meta.get("assignment_type", "Written / Code"),
                "submission_mode": "Online",
                "assigned_date": iso_date(asn.created_at),
                "due_date": iso_date(asn.due_at),
                "effective_due_date": iso_date(asn.due_at),
                "days_remaining": days_rem,
                "max_marks": float(asn.max_marks),
                "display_status": disp,
                "can_submit": True,
                "allow_resubmission": bool(asn_meta.get("allow_resubmission", True)),
                "allow_late": bool(asn_meta.get("allow_late", True)),
                "allow_zip": True,
                "allowed_formats": ["pdf", "docx", "zip", "txt"],
                "max_file_mb": 10,
                "max_attachments": 3,
                "instructions": asn.instructions or "Submit your solution before the due date.",
                "description": asn.instructions,
                "rubric": [
                    {"criterion": "Completeness & Correctness", "max_marks": float(asn.max_marks)}
                ],
                "submission": sub_obj,
                "versions": versions,
            }
        )

    total = len(items)
    analytics_subj = [
        {
            "subject_code": v["subject_code"],
            "submitted": v["submitted"],
            "total": v["total"],
            "avg_published_pct": round(sum(v["scores"]) / len(v["scores"]), 1)
            if v["scores"]
            else 0,
        }
        for v in by_subj.values()
    ]
    return {
        "ok": True,
        "kpis": {
            "total": total,
            "completion_pct": round((submitted_cnt / total) * 100, 1) if total else 100,
            "pending": max(0, total - submitted_cnt),
            "submitted": submitted_cnt,
            "on_time": submitted_cnt,
            "late": 0,
            "evaluated": evaluated_cnt,
            "overdue": overdue_cnt,
            "upcoming_deadlines": sum(
                1 for i in items if 0 <= i["days_remaining"] <= 7 and i["submission"] is None
            ),
        },
        "assignments": items,
        "analytics": {"by_subject": analytics_subj},
        "notifications": [],
    }


def _build_fees_payload(ctx: PortalCtx, uid: UUID, ay_code: str) -> dict[str, Any]:
    acct = StudentFeeAccount.objects.filter(institution_id=ctx.inst_id, student_user_id=uid).first()
    invoices = list(
        FeeInvoice.objects.filter(institution_id=ctx.inst_id, student_user_id=uid).order_by(
            "-created_at"
        )
    )
    txns = list(
        PaymentTransaction.objects.select_related("invoice")
        .filter(institution_id=ctx.inst_id, invoice__student_user_id=uid)
        .order_by("-created_at")
    )
    fees_out: list[dict[str, Any]] = []
    total_amt = Decimal("0.00")
    total_paid = Decimal("0.00")
    next_due = ""
    for inv in invoices:
        rem = max(Decimal("0.00"), inv.total_amount - inv.paid_amount)
        total_amt += inv.total_amount
        total_paid += inv.paid_amount
        if rem > 0 and inv.due_date and (not next_due or str(inv.due_date) < next_due):
            next_due = str(inv.due_date)
        fees_out.append(
            {
                "id": str(inv.id),
                "head": inv.invoice_number,
                "description": "Semester Tuition & Academic Fee",
                "academic_year": ay_code,
                "semester": "Semester 5",
                "category": "Tuition",
                "original_amount": float(inv.total_amount),
                "concession_amount": 0,
                "amount": float(inv.total_amount),
                "paid": float(inv.paid_amount),
                "remaining": float(rem),
                "due_date": str(inv.due_date) if inv.due_date else "2027-01-15",
                "display_status": "Paid"
                if rem == 0
                else ("Partial" if inv.paid_amount > 0 else "Due"),
                "allow_partial": True,
            }
        )

    txns_out: list[dict[str, Any]] = []
    for p in txns:
        rcpt = FeeReceipt.objects.filter(institution_id=ctx.inst_id, payment=p).first()
        txns_out.append(
            {
                "id": str(p.id),
                "date": iso_date(p.paid_at or p.created_at),
                "category": "Tuition",
                "method": p.gateway,
                "gateway_ref": p.gateway_payment_id or f"GW-{str(p.id)[:8].upper()}",
                "amount": float(p.amount),
                "status": "Success"
                if p.status == PaymentTransaction.Status.CAPTURED
                else p.status.title(),
                "receipt_no": rcpt.receipt_number if rcpt else f"RCPT-{str(p.id)[:8].upper()}",
            }
        )

    ext = get_portal_ext(ctx.institution)
    fee_requests = [
        r for r in (ext.get("fee_requests") or []) if r.get("student_user_id") == str(uid)
    ]
    outstanding = max(Decimal("0.00"), total_amt - total_paid)
    settled_pct = round(float(total_paid / total_amt * 100), 1) if total_amt > 0 else 100.0
    tp = (
        TransportPass.objects.select_related("route")
        .filter(
            institution_id=ctx.inst_id,
            student_user_id=uid,
            status="ACTIVE",
        )
        .first()
    )
    ha = (
        HostelAllocation.objects.select_related("room")
        .filter(
            institution_id=ctx.inst_id, student_user_id=uid, status=HostelAllocation.Status.ACTIVE
        )
        .first()
    )

    return {
        "ok": True,
        "summary": {
            "total_fees": float(total_amt),
            "total_concession": 0,
            "amount_paid": float(total_paid),
            "settled_pct": settled_pct,
            "outstanding": float(outstanding),
            "next_due_date": next_due or "—",
            "payment_status": "Paid" if outstanding == 0 else "Pending",
            "account_balance": float(acct.balance_due) if acct else float(outstanding),
        },
        "fees": fees_out,
        "transactions": txns_out,
        "scholarships": [],
        "reminders": (
            [
                {
                    "id": "REM-1",
                    "severity": "warning",
                    "title": "Pending Fee Balance",
                    "message": (
                        f"Rs. {float(outstanding):,.2f} due by "
                        f"{next_due or 'semester deadline'}."
                    ),
                }
            ]
            if outstanding > 0
            else []
        ),
        "fee_requests": fee_requests,
        "linked_services": {
            "transport": (
                {
                    "fee_status": "Paid",
                    "route_id": tp.route.route_code,
                    "stop": "Indiranagar",
                    "status": "Active",
                }
                if tp
                else None
            ),
            "hostel": (
                {
                    "fee_status": "Paid",
                    "block_id": ha.room.hostel_name,
                    "room_no": ha.room.room_number,
                    "bed": "Bed A",
                    "status": "Active",
                }
                if ha
                else None
            ),
        },
        "config": {"supported_methods": ["UPI", "Debit Card", "Credit Card", "Net Banking"]},
    }


@student_router.get("/overview", guards=[AllowAny()])
async def student_overview(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            stu = _student_record(ctx)
            meta = _student_meta_dict(ctx, stu, ay_code)
            att_data = _build_attendance_payload(ctx, uid)
            asn_data = _build_assignments_payload(ctx, uid)
            fees_data = _build_fees_payload(ctx, uid, ay_code)
            tt = _build_timetable_list(ctx, uid)
            latest_res = (
                StudentSemesterResult.objects.filter(
                    institution_id=ctx.inst_id, student_user_id=uid
                )
                .order_by("-published_at", "-created_at")
                .first()
            )
            exams = [
                {
                    "id": str(s.id),
                    "name": s.name,
                    "subject_code": sch.course_id,
                    "date": str(sch.exam_date),
                }
                for s in ExamSession.objects.filter(institution_id=ctx.inst_id).order_by(
                    "start_date"
                )[:5]
                for sch in ExamSchedule.objects.filter(institution_id=ctx.inst_id, exam_session=s)[
                    :3
                ]
            ]
            tp = (
                TransportPass.objects.select_related("route")
                .filter(
                    institution_id=ctx.inst_id,
                    student_user_id=uid,
                    status="ACTIVE",
                )
                .first()
            )
            ha = (
                HostelAllocation.objects.select_related("room")
                .filter(
                    institution_id=ctx.inst_id,
                    student_user_id=uid,
                    status=HostelAllocation.Status.ACTIVE,
                )
                .first()
            )

            fee_sum = fees_data["summary"]
            return {
                "ok": True,
                "institution": {"name": ctx.institution.name, "academic_year": ay_code},
                "profile": meta,
                "kpis": {
                    "attendance_pct": att_data["summary"]["overall_pct"],
                    "total_attended": att_data["summary"]["total_attended"],
                    "total_conducted": att_data["summary"]["total_conducted"],
                    "cgpa": float(latest_res.cgpa) if latest_res else None,
                    "enrolled_subjects": len(att_data["records"]),
                    "pending_assignments": asn_data["kpis"]["pending"],
                },
                "timetable": tt,
                "attendance": att_data["records"],
                "exams": exams,
                "assignments": asn_data["assignments"],
                "fee_summary": {
                    "total_payable": fee_sum["total_fees"],
                    "amount_paid": fee_sum["amount_paid"],
                    "outstanding": fee_sum["outstanding"],
                    "settled_pct": fee_sum["settled_pct"],
                },
                "transport": (
                    {"route_name": tp.route.name, "stop": "Indiranagar", "status": "Active"}
                    if tp
                    else None
                ),
                "hostel": (
                    {
                        "hostel_name": ha.room.hostel_name,
                        "room_no": ha.room.room_number,
                        "status": "Active",
                    }
                    if ha
                    else None
                ),
            }

    return await sync_to_async(_run)()


@student_router.get("/profile", guards=[AllowAny()])
async def student_profile(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            stu = _student_record(ctx)
            meta = _student_meta_dict(ctx, stu, ay_code)
            ext = get_portal_ext(ctx.institution)
            stu_ext = dict((ext.get("student_profiles") or {}).get(str(uid)) or {})
            guardians_db = (
                list(StudentGuardian.objects.filter(institution_id=ctx.inst_id, student=stu))
                if stu
                else []
            )
            g1 = guardians_db[0] if len(guardians_db) > 0 else None
            g2 = guardians_db[1] if len(guardians_db) > 1 else None
            docs = list(stu_ext.get("documents") or [])
            req_docs = ["10th Marksheet", "12th Marksheet", "Transfer Certificate", "ID Proof"]
            uploaded_types = {d.get("doc_type") for d in docs}
            missing = [
                {"key": dt, "label": dt, "section": "Documents"}
                for dt in req_docs
                if dt not in uploaded_types
            ]
            done_cnt = len(req_docs) - len(missing)
            pct = round((done_cnt / len(req_docs)) * 100) if req_docs else 100
            return {
                "ok": True,
                "header": meta,
                "profile": meta,
                "personal": {
                    "full_name": meta["name"],
                    "dob": str(stu_ext.get("dob") or "2005-05-14"),
                    "gender": str(stu_ext.get("gender") or "Not Specified"),
                    "admission_category": str(stu_ext.get("admission_category") or "General"),
                    "blood_group": stu_ext.get("blood_group") or "O+",
                    "nationality": stu_ext.get("nationality") or "Indian",
                },
                "contact": {
                    "phone": stu.phone
                    if stu and stu.phone
                    else (getattr(ctx.user, "phone", "") or "+91 9876543210"),
                    "college_email": stu.email if stu else ctx.user.email,
                    "personal_email": stu_ext.get("personal_email") or "",
                    "alternate_phone": stu_ext.get("alternate_phone") or "",
                    "current_address": stu_ext.get("current_address")
                    or "Campus Hostel / City Residence",
                    "permanent_address": stu_ext.get("permanent_address") or "",
                    "city": stu_ext.get("city") or "Bengaluru",
                    "state": stu_ext.get("state") or "Karnataka",
                    "country": stu_ext.get("country") or "India",
                    "pin_code": stu_ext.get("pin_code") or "560001",
                },
                "guardians": {
                    "guardian_1": {
                        "name": g1.name
                        if g1
                        else stu_ext.get("guardian_1_name", "Parent / Guardian"),
                        "relationship": g1.relation if g1 else "Father",
                        "mobile": g1.phone
                        if g1
                        else stu_ext.get("guardian_1_mobile", "+91 9800000001"),
                        "occupation": stu_ext.get("guardian_1_occupation", "Engineer"),
                        "email": g1.email
                        if g1
                        else stu_ext.get("guardian_1_email", "parent@cms.edu"),
                    },
                    "guardian_2": {
                        "name": g2.name if g2 else stu_ext.get("guardian_2_name", ""),
                        "relationship": g2.relation if g2 else "Mother",
                        "mobile": g2.phone if g2 else stu_ext.get("guardian_2_mobile", ""),
                        "occupation": stu_ext.get("guardian_2_occupation", ""),
                        "email": g2.email if g2 else stu_ext.get("guardian_2_email", ""),
                    },
                    "emergency_contact": {
                        "name": stu_ext.get("emergency_name", g1.name if g1 else "Guardian"),
                        "relationship": stu_ext.get("emergency_relationship", "Parent"),
                        "mobile": stu_ext.get(
                            "emergency_mobile", g1.phone if g1 else "+91 9800000001"
                        ),
                    },
                },
                "admission": {
                    "admission_no": meta["admission_no"],
                    "admission_date": iso_date(stu.created_at) if stu else "2024-08-01",
                    "admission_type": "Regular",
                    "admission_category": str(stu_ext.get("admission_category") or "General"),
                    "entry_qualification": "10+2 / Intermediate",
                    "previous_qualification": "Higher Secondary",
                    "previous_institution": "State Board Jr. College",
                    "entrance_exam": "CET / JEE",
                    "joining_year": stu.admission_year if stu else 2024,
                    "admission_status": "Enrolled",
                },
                "academic": meta,
                "documents": docs,
                "required_document_types": req_docs,
                "completion": {
                    "percentage": pct,
                    "completed_count": done_cnt,
                    "total_count": len(req_docs),
                    "sections": [
                        {
                            "key": "documents",
                            "title": "Documents",
                            "completed": done_cnt,
                            "total": len(req_docs),
                            "percentage": pct,
                        }
                    ],
                    "missing": missing,
                },
            }

    return await sync_to_async(_run)()


@student_router.patch("/profile", guards=[AllowAny()])
async def update_student_profile(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        with tenant_atomic(ctx.inst_id):
            stu = _student_record(ctx)
            if stu and payload.get("phone"):
                stu.phone = str(payload["phone"]).strip()
                stu.save(update_fields=["phone", "updated_at"])

        def _mut(ext: dict[str, Any]) -> None:
            profiles = dict(ext.get("student_profiles") or {})
            entry = dict(profiles.get(str(uid)) or {})
            for k, v in payload.items():
                if v is not None:
                    entry[k] = v
            profiles[str(uid)] = entry
            ext["student_profiles"] = profiles

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Profile details updated."}

    return await sync_to_async(_run)()


@student_router.post("/profile/photo", guards=[AllowAny()])
async def upload_student_photo(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        data_url = str(payload.get("data_url") or "")
        if not data_url:
            raise ValidationDomainError("data_url is required")

        def _mut(ext: dict[str, Any]) -> None:
            profiles = dict(ext.get("student_profiles") or {})
            entry = dict(profiles.get(str(uid)) or {})
            entry["photo_url"] = data_url
            profiles[str(uid)] = entry
            ext["student_profiles"] = profiles

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Profile photo updated."}

    return await sync_to_async(_run)()


@student_router.post("/documents", status_code=201, guards=[AllowAny()])
async def upload_student_document(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)

        def _mut(ext: dict[str, Any]) -> None:
            profiles = dict(ext.get("student_profiles") or {})
            entry = dict(profiles.get(str(uid)) or {})
            docs = list(entry.get("documents") or [])
            doc_id = str(payload.get("doc_id") or uuid.uuid4())
            rec = {
                "id": doc_id,
                "doc_type": str(payload.get("doc_type") or "Document"),
                "file_name": str(payload.get("file_name") or "document.pdf"),
                "mime_type": str(payload.get("mime_type") or "application/pdf"),
                "file_type": str(payload.get("mime_type") or "application/pdf"),
                "file_size": len(str(payload.get("data_url") or "")),
                "uploaded_at": timezone.now().isoformat(),
                "status": "Verified",
                "remarks": "",
                "data_url": str(payload.get("data_url") or ""),
            }
            docs = [d for d in docs if d.get("id") != doc_id]
            docs.insert(0, rec)
            entry["documents"] = docs
            profiles[str(uid)] = entry
            ext["student_profiles"] = profiles

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Document uploaded."}

    return await sync_to_async(_run)()


@student_router.get("/academics", guards=[AllowAny()])
async def student_academics(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        with tenant_atomic(ctx.inst_id):
            regs = list(
                CourseRegistration.objects.select_related(
                    "course_offering__course",
                    "course_offering__semester",
                    "course_offering__faculty_user",
                ).filter(institution_id=ctx.inst_id, student_user_id=uid)
            )
            subjects = [
                {
                    "code": r.course_offering.course.code,
                    "name": r.course_offering.course.title,
                    "credits": float(r.credits_snapshot),
                    "type": r.course_offering.course.course_type.title(),
                    "semester": r.course_offering.semester.term_number,
                    "faculty": (
                        r.course_offering.faculty_user.full_name
                        if r.course_offering.faculty_user
                        else "Faculty"
                    ),
                    "status": r.status.title(),
                }
                for r in regs
            ]
            return {"ok": True, "subjects": subjects, "registrations": subjects}

    return await sync_to_async(_run)()


@student_router.get("/attendance", guards=[AllowAny()])
async def student_attendance(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        with tenant_atomic(ctx.inst_id):
            return _build_attendance_payload(ctx, uid)

    return await sync_to_async(_run)()


@student_router.post("/attendance/corrections", status_code=201, guards=[AllowAny()])
async def student_attendance_correction(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("attendance_corrections") or [])
            items.insert(
                0,
                {
                    "id": f"COR-{len(items) + 1}",
                    "student_user_id": str(uid),
                    "submitted_at": timezone.now().isoformat(),
                    "subject_code": str(payload.get("subject_code") or ""),
                    "subject_name": str(payload.get("subject_code") or ""),
                    "session_date": str(payload.get("session_date") or ""),
                    "period": str(payload.get("period") or ""),
                    "existing_status": "Absent",
                    "requested_status": str(payload.get("requested_status") or "Present"),
                    "reason": str(payload.get("reason") or ""),
                    "status": "Pending",
                    "assigned_reviewer": "Faculty",
                    "reviewer_response": "",
                    "last_updated_at": timezone.now().isoformat(),
                },
            )
            ext["attendance_corrections"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Attendance correction request submitted."}

    return await sync_to_async(_run)()


@student_router.get("/assignments", guards=[AllowAny()])
async def student_assignments(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        with tenant_atomic(ctx.inst_id):
            return _build_assignments_payload(ctx, uid)

    return await sync_to_async(_run)()


@student_router.post("/assignments/submit", status_code=201, guards=[AllowAny()])
async def submit_student_assignment(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        asn_id = UUID(str(payload.get("assignment_id")))
        answer_text = str(payload.get("answer_text") or payload.get("notes") or "").strip()
        attachments = list(payload.get("attachments") or [])

        with tenant_atomic(ctx.inst_id):
            asn = Assignment.objects.filter(institution_id=ctx.inst_id, id=asn_id).first()
            if asn is None:
                raise NotFoundError("Assignment not found")
            AssignmentSubmission.objects.update_or_create(
                institution_id=ctx.inst_id,
                assignment=asn,
                student_user_id=uid,
                defaults={
                    "submission_text": answer_text or "Submitted via portal",
                    "submitted_at": timezone.now(),
                },
            )

        def _mut(ext: dict[str, Any]) -> None:
            versions_map = dict(ext.get("assignment_versions") or {})
            files_map = dict(ext.get("assignment_files") or {})
            key = f"{asn_id}:{uid}"
            vlist = list(versions_map.get(key) or [])
            stored_files: list[dict[str, Any]] = []
            for att in attachments:
                fid = str(uuid.uuid4())
                files_map[fid] = {
                    "file_name": str(att.get("file_name") or "file.pdf"),
                    "mime_type": str(att.get("mime_type") or "application/pdf"),
                    "data_url": str(att.get("data_url") or ""),
                }
                stored_files.append(
                    {
                        "id": fid,
                        "file_name": files_map[fid]["file_name"],
                        "size_bytes": int(att.get("size_bytes") or 0),
                    }
                )
            vlist.insert(
                0,
                {
                    "id": str(uuid.uuid4()),
                    "version": len(vlist) + 1,
                    "is_late": timezone.now() > asn.due_at,
                    "submitted_at": timezone.now().isoformat(),
                    "notes": str(payload.get("notes") or ""),
                    "answer_text": answer_text,
                    "files": stored_files,
                },
            )
            versions_map[key] = vlist
            ext["assignment_versions"] = versions_map
            ext["assignment_files"] = files_map

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Assignment submitted successfully."}

    return await sync_to_async(_run)()


@student_router.get("/assignments/file/{file_id}", guards=[AllowAny()])
async def download_assignment_file(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    file_id: str,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        ext = get_portal_ext(ctx.institution)
        file_obj = (ext.get("assignment_files") or {}).get(file_id)
        if not file_obj:
            raise NotFoundError("Attachment not found")
        return {"ok": True, "file": file_obj}

    return await sync_to_async(_run)()


@student_router.get("/timetable", guards=[AllowAny()])
async def student_timetable(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            stu = _student_record(ctx)
            meta = _student_meta_dict(ctx, stu, ay_code)
            att = _build_attendance_payload(ctx, uid)
            return {
                "ok": True,
                "profile": meta,
                "subjects": [
                    {"code": r["subject_code"], "name": r["subject_name"]} for r in att["records"]
                ],
                "timetable": _build_timetable_list(ctx, uid),
            }

    return await sync_to_async(_run)()


@student_router.get("/exams", guards=[AllowAny()])
async def student_exams(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            stu = _student_record(ctx)
            meta = _student_meta_dict(ctx, stu, ay_code)
            att = _build_attendance_payload(ctx, uid)
            fees = _build_fees_payload(ctx, uid, ay_code)
            sessions = list(
                ExamSession.objects.filter(institution_id=ctx.inst_id).order_by("-start_date")
            )
            active_sess = sessions[0] if sessions else None
            ext = get_portal_ext(ctx.institution)
            cycles = list(
                ext.get("exam_cycles")
                or [
                    {
                        "id": "CYC-2026-R",
                        "name": active_sess.name if active_sess else "End Semester Regular Exam",
                        "status": "Open",
                        "reg_open": "2026-12-01",
                        "reg_close": "2027-01-10",
                    }
                ]
            )
            eligibility_out: list[dict[str, Any]] = []
            available_subjs: list[dict[str, Any]] = []
            for r in att["records"]:
                el_ok = r["percentage"] >= 75.0
                eligibility_out.append(
                    {
                        "subject_code": r["subject_code"],
                        "subject_name": r["subject_name"],
                        "subject_type": r["subject_type"],
                        "attendance_pct": r["percentage"],
                        "min_required_pct": 75,
                        "fee_status": "Clear" if fees["summary"]["outstanding"] == 0 else "Pending",
                        "academic_eligible": True,
                        "status": "Eligible" if el_ok else "Ineligible",
                        "reason": "" if el_ok else "Attendance below 75%",
                        "contact_dept": "Academic Office",
                    }
                )
                available_subjs.append(
                    {
                        "subject_code": r["subject_code"],
                        "subject_name": r["subject_name"],
                        "subject_type": r["subject_type"],
                        "exam_fee": 500,
                        "attendance_eligible": el_ok,
                        "status": "Eligible" if el_ok else "Blocked",
                        "reason": "" if el_ok else "Attendance shortage",
                    }
                )

            hts = list(HallTicket.objects.filter(institution_id=ctx.inst_id, student_user_id=uid))
            ht_out = [
                {
                    "id": str(ht.id),
                    "session_name": active_sess.name if active_sess else "End Semester",
                    "semester": meta["semester"],
                    "status": "Issued",
                    "block_reason": "",
                    "responsible_dept": "Examination Cell",
                    "centre": "Main Block",
                    "exam_dates": "2027-01-15 to 2027-01-25",
                    "instructions": "Carry College ID Card and Hall Ticket.",
                    "student": meta,
                    "registered_subjects": [
                        {
                            "id": r["subject_code"],
                            "subject_code": r["subject_code"],
                            "subject_name": r["subject_name"],
                            "status": "Confirmed",
                        }
                        for r in att["records"]
                    ],
                }
                for ht in hts
            ]
            schedules = (
                list(
                    ExamSchedule.objects.filter(
                        institution_id=ctx.inst_id, exam_session=active_sess
                    ).order_by("exam_date")
                )
                if active_sess
                else []
            )
            tt_out = []
            seating_out = []
            for idx, sch in enumerate(schedules):
                subj_code = (
                    att["records"][idx]["subject_code"]
                    if idx < len(att["records"])
                    else f"CS50{idx + 1}"
                )
                subj_name = (
                    att["records"][idx]["subject_name"]
                    if idx < len(att["records"])
                    else f"Subject {idx + 1}"
                )
                tt_out.append(
                    {
                        "id": str(sch.id),
                        "date": str(sch.exam_date),
                        "day": sch.exam_date.strftime("%A"),
                        "subject_code": subj_code,
                        "subject_name": subj_name,
                        "exam_type": "Theory",
                        "session": "FN",
                        "start_time": sch.start_time.strftime("%H:%M"),
                        "end_time": sch.end_time.strftime("%H:%M"),
                        "reporting_time": "09:00",
                        "duration": "3 Hours",
                        "instructions": "No electronic gadgets allowed.",
                        "status": "Scheduled",
                    }
                )
                seating_out.append(
                    {
                        "id": str(sch.id),
                        "date": str(sch.exam_date),
                        "subject_code": subj_code,
                        "subject_name": subj_name,
                        "centre": "Main Block",
                        "block": "Block A",
                        "floor": "2nd Floor",
                        "room_no": "EX-201",
                        "seat_no": hts[0].seat_number if hts else "A-12",
                        "bench": "Row 2",
                        "reporting_instructions": "Be seated 15 minutes before start.",
                    }
                )

            marks_entries = list(
                ExamMarksEntry.objects.filter(institution_id=ctx.inst_id, student_user_id=uid)
            )
            pub_subjs = [
                {
                    "subject_code": f"CS50{i + 1}",
                    "subject_name": f"Course {i + 1}",
                    "marks": float(m.total_marks),
                    "max_marks": 100,
                    "grade": m.grade or "A",
                }
                for i, m in enumerate(marks_entries)
            ]
            revals = [
                {
                    "id": str(rv.id),
                    "subject_code": "CS501",
                    "service_type": "Revaluation",
                    "fee_verified": True,
                    "status": rv.status.title(),
                }
                for rv in RevaluationRequest.objects.filter(
                    institution_id=ctx.inst_id, student_user_id=uid
                )
            ]
            exam_regs = [
                r
                for r in (ext.get("exam_registrations") or [])
                if r.get("student_user_id") == str(uid)
            ]
            grievances = [
                {
                    "id": str(g.id),
                    "category": g.category,
                    "subject_code": "CS501",
                    "assigned_department": "Examination Cell",
                    "status": g.status.title(),
                    "response": g.resolution_notes,
                }
                for g in GrievanceTicket.objects.filter(
                    institution_id=ctx.inst_id, submitted_by_user_id=uid
                )
            ]

            return {
                "ok": True,
                "overview": {
                    "active_session": active_sess.name if active_sess else "End Semester 2026",
                    "academic_year": ay_code,
                    "semester": meta["semester"],
                    "eligibility_status": "Eligible"
                    if all(e["status"] == "Eligible" for e in eligibility_out)
                    else "Check Required",
                    "next_exam_date": tt_out[0]["date"] if tt_out else "2027-01-15",
                    "open_registrations": len(cycles),
                    "upcoming_exams": len(tt_out),
                    "completed_registrations": len(exam_regs),
                    "pending_registrations": max(0, len(available_subjs) - len(exam_regs)),
                    "hall_tickets_available": len(ht_out),
                    "pending_applications": len(revals),
                    "completed_exams": len(marks_entries),
                    "published_results": len(pub_subjs),
                },
                "timetable_version": "v1.0",
                "notifications": [
                    {
                        "id": str(active_sess.id) if active_sess else "EXN-1",
                        "title": (
                            f"{active_sess.name if active_sess else 'Semester Exam'} "
                            "Schedule Published"
                        ),
                        "exam_type": "Regular",
                        "status": "Open",
                        "course": meta["course"],
                        "semester": meta["semester"],
                        "reg_open": "2026-12-01",
                        "reg_close": "2027-01-10",
                        "exam_dates": "2027-01-15 to 2027-01-25",
                        "instructions": "Register eligible subjects before closing date.",
                        "published_by": "Controller of Examinations",
                        "published_at": iso_date(timezone.now()),
                    }
                ],
                "cycles": cycles,
                "eligibility": eligibility_out,
                "registrations": exam_regs,
                "available_subjects": available_subjs,
                "fee_ledger": {
                    "total_due": fees["summary"]["outstanding"],
                    "items": fees["fees"],
                    "transactions": fees["transactions"],
                },
                "hall_tickets": ht_out,
                "timetable": tt_out,
                "seating": seating_out,
                "history": [],
                "revaluation": {
                    "config": {
                        "deadline": "2027-02-10",
                        "window_open": True,
                        "revaluation_fee": 500,
                        "recounting_fee": 250,
                        "photocopy_fee": 300,
                    },
                    "published_subjects": pub_subjs,
                    "requests": revals,
                },
                "supplementary": {
                    "config": {"deadline": "2027-02-15", "fee_per_subject": 600},
                    "backlogs": [],
                    "registrations": list(ext.get("supplementary_registrations") or []),
                },
                "grievances": grievances,
            }

    return await sync_to_async(_run)()


@student_router.post("/exams/register", status_code=201, guards=[AllowAny()])
async def student_exam_register(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        cycle_id = str(payload.get("cycle_id") or "CYC-2026-R")
        codes = [str(c) for c in (payload.get("subject_codes") or [])]

        def _mut(ext: dict[str, Any]) -> None:
            regs = list(ext.get("exam_registrations") or [])
            for code in codes:
                regs.append(
                    {
                        "id": f"EXR-{len(regs) + 1}",
                        "student_user_id": str(uid),
                        "subject_code": code,
                        "subject_name": code,
                        "cycle_id": cycle_id,
                        "fee_amount": 500,
                        "payment_status": "Paid",
                        "status": "Registered",
                    }
                )
            ext["exam_registrations"] = regs

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": f"Registered {len(codes)} subject(s) for {cycle_id}."}

    return await sync_to_async(_run)()


@student_router.post("/exams/pay", guards=[AllowAny()])
async def student_exam_pay(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    return await student_fee_pay(actor, payload)


@student_router.post("/exams/revaluation", status_code=201, guards=[AllowAny()])
async def student_exam_revaluation(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        subj_code = str(payload.get("subject_code") or "").strip()
        with tenant_atomic(ctx.inst_id):
            qs = ExamMarksEntry.objects.select_related("exam_session").filter(
                institution_id=ctx.inst_id, student_user_id=uid
            )
            if subj_code:
                off = CourseOffering.objects.filter(
                    institution_id=ctx.inst_id, course__code=subj_code
                ).first()
                entry = (qs.filter(course_id=off.course_id).first() if off else None) or qs.first()
            else:
                entry = qs.first()
            if entry is not None:
                RevaluationRequest.objects.get_or_create(
                    institution_id=ctx.inst_id,
                    marks_entry=entry,
                    defaults={
                        "exam_session": entry.exam_session,
                        "student_user_id": uid,
                        "reason": str(payload.get("reason") or "Requested via student portal"),
                    },
                )
        return {"ok": True, "message": "Revaluation request submitted."}

    return await sync_to_async(_run)()


@student_router.post("/exams/supplementary", status_code=201, guards=[AllowAny()])
async def student_exam_supplementary(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        codes = [str(c) for c in (payload.get("subject_codes") or [])]

        def _mut(ext: dict[str, Any]) -> None:
            regs = list(ext.get("supplementary_registrations") or [])
            for code in codes:
                regs.append({"subject_code": code, "status": "Registered"})
            ext["supplementary_registrations"] = regs

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Supplementary registration saved."}

    return await sync_to_async(_run)()


@student_router.post("/exams/requests", status_code=201, guards=[AllowAny()])
async def student_exam_requests(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        with tenant_atomic(ctx.inst_id):
            GrievanceTicket.objects.create(
                institution_id=ctx.inst_id,
                ticket_number=f"EXM-{uuid.uuid4().hex[:8].upper()}",
                submitted_by_user_id=uid,
                category=str(payload.get("category") or "Examination"),
                subject=str(payload.get("subject_code") or "Exam Request"),
                description=str(payload.get("description") or ""),
            )
        return {"ok": True, "message": "Examination request submitted."}

    return await sync_to_async(_run)()


@student_router.get("/results", guards=[AllowAny()])
async def student_results(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            sem_results = list(
                StudentSemesterResult.objects.select_related("exam_session")
                .filter(institution_id=ctx.inst_id, student_user_id=uid)
                .order_by("created_at")
            )
            marks = list(
                ExamMarksEntry.objects.filter(institution_id=ctx.inst_id, student_user_id=uid)
            )
            reg = AcademicRegulation.objects.filter(institution_id=ctx.inst_id).first()
            scale = (
                list(reg.grading_scale)
                if reg and reg.grading_scale
                else [
                    {"grade": "O", "points": 10, "range": "90-100"},
                    {"grade": "A+", "points": 9, "range": "80-89"},
                    {"grade": "A", "points": 8, "range": "70-79"},
                    {"grade": "B+", "points": 7, "range": "60-69"},
                    {"grade": "B", "points": 6, "range": "50-59"},
                    {"grade": "C", "points": 5, "range": "40-49"},
                    {"grade": "F", "points": 0, "range": "0-39"},
                ]
            )
            subj_rows = [
                {
                    "id": str(m.id),
                    "subject_code": f"CS50{i + 1}",
                    "subject_name": f"Course {i + 1}",
                    "credits": float(m.credits),
                    "mid1_marks": float(m.internal_marks),
                    "mid2_marks": float(m.internal_marks),
                    "practical_marks": 0,
                    "internal": float(m.internal_marks),
                    "external": float(m.external_marks),
                    "external_marks": float(m.external_marks),
                    "total": float(m.total_marks),
                    "total_marks": float(m.total_marks),
                    "max_marks": 100,
                    "grade": m.grade or "A",
                    "grade_points": float(m.grade_point),
                    "result_status": "PASS" if m.passed else "FAIL",
                }
                for i, m in enumerate(marks)
            ]
            sem_out = [
                {
                    "semester": idx + 1,
                    "academic_year": ay_code,
                    "exam_session": sr.exam_session.name,
                    "sgpa": float(sr.sgpa),
                    "cgpa": float(sr.cgpa),
                    "credits": float(sr.earned_credits),
                    "credits_registered": float(sr.total_credits),
                    "result_status": sr.result_status,
                    "status": "Published",
                    "subjects": subj_rows,
                }
                for idx, sr in enumerate(sem_results)
            ]
            latest = sem_out[-1] if sem_out else None
            return {
                "ok": True,
                "overview": {
                    "academic_status": "Good Standing",
                    "current_cgpa": latest["cgpa"] if latest else 0,
                    "regulation": "R22",
                    "latest_sgpa": latest["sgpa"] if latest else 0,
                    "latest_semester": latest["semester"] if latest else 1,
                    "credits_earned": sum(s["credits"] for s in sem_out),
                    "credits_required": 160,
                    "completed_semesters": len(sem_out),
                    "backlog_count": sum(1 for s in subj_rows if s["result_status"] == "FAIL"),
                },
                "regulation_config": {"grading_scale": scale},
                "current_semester_marks": subj_rows,
                "internal_assessments": [
                    {
                        "id": r["id"],
                        "subject_code": r["subject_code"],
                        "subject_name": r["subject_name"],
                        "component_type": "Mid-Term",
                        "weightage": "40%",
                        "assessment_date": iso_date(timezone.now()),
                        "faculty_name": "Faculty",
                        "published": True,
                        "marks": r["internal"],
                        "max_marks": 40,
                        "status": "Published",
                    }
                    for r in subj_rows
                ],
                "semester_results": sem_out,
                "pending_publications": [],
                "backlogs": [r for r in subj_rows if r["result_status"] == "FAIL"],
                "history": [],
                "revaluation": {"published_subjects": subj_rows, "requests": []},
                "analytics": {
                    "sgpa_trend": [
                        {"semester": s["semester"], "cgpa": s["cgpa"], "sgpa": s["sgpa"]}
                        for s in sem_out
                    ],
                    "grade_distribution": [],
                    "subject_comparison": [
                        {
                            "subject": r["subject_code"],
                            "internal": r["internal"],
                            "external": r["external"],
                            "total": r["total"],
                        }
                        for r in subj_rows
                    ],
                },
            }

    return await sync_to_async(_run)()


@student_router.get("/results/memo/{semester}", guards=[AllowAny()])
async def student_result_memo(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    semester: int,
) -> dict[str, Any]:
    res = await student_results(actor)
    ctx = await sync_to_async(_student_ctx)(actor)
    ay_code, _ = await sync_to_async(current_ay_and_sem)(ctx.inst_id)
    stu = await sync_to_async(_student_record)(ctx)
    meta = await sync_to_async(_student_meta_dict)(ctx, stu, ay_code)
    sem_entry = next(
        (s for s in res["semester_results"] if s["semester"] == semester),
        res["semester_results"][-1] if res["semester_results"] else None,
    )
    if sem_entry is None:
        raise NotFoundError("Result memo not published for this semester")
    return {
        "ok": True,
        "memo": {
            "institution": ctx.institution.name,
            "memo_ref": f"MEMO-{meta['roll_no']}-S{semester}",
            "published_at": iso_date(timezone.now()),
            "student_name": meta["name"],
            "roll_no": meta["roll_no"],
            "student_id": meta["student_id"],
            "course": f"{meta['course']} {meta['branch']}",
            "regulation": meta["regulation"],
            "academic_year": ay_code,
            "semester": semester,
            "exam_session": sem_entry["exam_session"],
            "sgpa": sem_entry["sgpa"],
            "cgpa": sem_entry["cgpa"],
            "credits_earned": sem_entry["credits"],
            "result_status": sem_entry["result_status"],
            "authorized_by": "Controller of Examinations",
            "subjects": sem_entry["subjects"],
        },
    }


@student_router.get("/fees", guards=[AllowAny()])
async def student_fees(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            return _build_fees_payload(ctx, uid, ay_code)

    return await sync_to_async(_run)()


@student_router.post("/fees/pay", guards=[AllowAny()])
async def student_fee_pay(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        fee_id = UUID(str(payload.get("fee_id")))
        outcome = str(payload.get("simulate_outcome") or "Success")
        method = str(payload.get("payment_method") or "UPI")
        idem = str(payload.get("idempotency_key") or uuid.uuid4())
        amount_in = payload.get("amount")

        if outcome in {"Failed", "Cancelled"}:
            raise ValidationDomainError(f"Payment {outcome.lower()} at gateway.")

        def _do_pay() -> dict[str, Any]:
            inv = (
                FeeInvoice.objects.select_for_update()
                .filter(institution_id=ctx.inst_id, id=fee_id)
                .first()
            )
            if inv is None:
                raise NotFoundError("Fee invoice not found")
            rem = max(Decimal("0.00"), inv.total_amount - inv.paid_amount)
            pay_amt = Decimal(str(amount_in)) if amount_in is not None else rem
            if pay_amt <= 0 or pay_amt > rem:
                raise ValidationDomainError("Invalid payment amount")
            txn = PaymentTransaction.objects.create(
                institution_id=ctx.inst_id,
                invoice=inv,
                amount=pay_amt,
                gateway=PaymentTransaction.Gateway.OFFLINE,
                gateway_payment_id=f"{method.upper()}-{uuid.uuid4().hex[:8].upper()}",
                status=PaymentTransaction.Status.CAPTURED,
                webhook_verified=True,
                paid_at=timezone.now(),
            )
            inv.paid_amount += pay_amt
            inv.status = (
                FeeInvoice.Status.PAID
                if inv.paid_amount >= inv.total_amount
                else FeeInvoice.Status.PARTIAL
            )
            inv.save(update_fields=["paid_amount", "status", "updated_at"])
            if inv.fee_account_id:
                StudentFeeAccount.objects.filter(id=inv.fee_account_id).update(
                    total_paid=F("total_paid") + pay_amt,
                    balance_due=F("balance_due") - pay_amt,
                )
            rcpt = FeeReceipt.objects.create(
                institution_id=ctx.inst_id,
                payment=txn,
                invoice=inv,
                amount=pay_amt,
                receipt_number=f"RCPT-{uuid.uuid4().hex[:8].upper()}",
            )
            return {
                "ok": True,
                "message": (
                    f"Payment of Rs. {float(pay_amt):,.2f} recorded. "
                    f"Receipt {rcpt.receipt_number}."
                ),
                "receipt_number": rcpt.receipt_number,
                "transaction_id": str(txn.id),
            }

        _, body, _ = execute_idempotent(
            institution_id=ctx.inst_id,
            scope_key=f"portal.fee.pay:{uid}",
            idempotency_key=idem,
            payload=payload,
            status_code=200,
            fn=_do_pay,
        )
        return body

    return await sync_to_async(_run)()


@student_router.get("/fees/receipt/{txn_id}", guards=[AllowAny()])
async def student_fee_receipt(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    txn_id: UUID,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            stu = _student_record(ctx)
            meta = _student_meta_dict(ctx, stu, ay_code)
            txn = (
                PaymentTransaction.objects.select_related("invoice")
                .filter(institution_id=ctx.inst_id, id=txn_id)
                .first()
            )
            if txn is None:
                raise NotFoundError("Receipt transaction not found")
            rcpt = FeeReceipt.objects.filter(institution_id=ctx.inst_id, payment=txn).first()
            return {
                "ok": True,
                "receipt": {
                    "institution": ctx.institution.name,
                    "receipt_no": rcpt.receipt_number
                    if rcpt
                    else f"RCPT-{str(txn.id)[:8].upper()}",
                    "transaction_id": str(txn.id),
                    "gateway_ref": txn.gateway_payment_id,
                    "payment_date": iso_date(txn.paid_at or txn.created_at),
                    "payment_method": txn.gateway,
                    "method": txn.gateway,
                    "status": txn.status,
                    "student_name": meta["name"],
                    "roll_no": meta["roll_no"],
                    "student_id": meta["student_id"],
                    "course": f"{meta['course']} {meta['branch']}",
                    "academic_year": ay_code,
                    "semester": f"Semester {meta['semester']}",
                    "category": "Tuition",
                    "fee_head": txn.invoice.invoice_number,
                    "fee_description": "College Fee",
                    "amount": float(txn.amount),
                    "amount_paid": float(txn.amount),
                    "authorized_by": "Accounts Officer",
                },
            }

    return await sync_to_async(_run)()


@student_router.post("/fees/requests", status_code=201, guards=[AllowAny()])
async def student_fee_requests(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)

        def _mut(ext: dict[str, Any]) -> None:
            reqs = list(ext.get("fee_requests") or [])
            reqs.insert(
                0,
                {
                    "id": f"FREQ-{len(reqs) + 1}",
                    "student_user_id": str(uid),
                    "category": str(payload.get("category") or "Fee Enquiry"),
                    "transaction_ref": str(payload.get("transaction_ref") or ""),
                    "description": str(payload.get("description") or ""),
                    "status": "Open",
                    "response": "",
                },
            )
            ext["fee_requests"] = reqs

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Fee enquiry submitted."}

    return await sync_to_async(_run)()


@student_router.get("/transport", guards=[AllowAny()])
async def student_transport(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            stu = _student_record(ctx)
            meta = _student_meta_dict(ctx, stu, ay_code)
            routes = list(TransportRoute.objects.filter(institution_id=ctx.inst_id))
            tp = (
                TransportPass.objects.select_related("route")
                .filter(
                    institution_id=ctx.inst_id,
                    student_user_id=uid,
                    status="ACTIVE",
                )
                .first()
            )
            ext = get_portal_ext(ctx.institution)
            avail = [
                {
                    "id": str(r.id),
                    "route_name": r.name,
                    "start_point": "City Center",
                    "destination": "Campus",
                    "stop": "Indiranagar",
                    "pickup": "07:30 AM",
                    "vehicle_type": "AC Bus",
                    "capacity": r.capacity,
                    "occupied": r.occupied_seats,
                    "status": "Available" if r.occupied_seats < r.capacity else "Full",
                    "stops": [
                        {"stop": st, "area": st, "pickup": "07:30 AM", "drop": "05:15 PM"}
                        for st in ["City Center", "MG Road", "Indiranagar", "Campus"]
                    ],
                }
                for r in routes
            ]
            route_obj = (
                {
                    "id": str(tp.route.id),
                    "route_name": tp.route.name,
                    "start_point": "City Center",
                    "destination": "Campus",
                    "pickup": "07:30 AM",
                    "drop": "05:15 PM",
                    "bus_no": tp.route.vehicle_number or "KA-01-F-1024",
                    "vehicle_type": "College Bus",
                    "driver": "Ramesh K",
                    "driver_contact": "+91 9845000011",
                    "stops": [
                        {"stop": st, "area": st, "pickup": "07:30 AM", "drop": "05:15 PM"}
                        for st in ["City Center", "MG Road", "Indiranagar", "Campus"]
                    ],
                }
                if tp
                else None
            )
            alloc_obj = (
                {
                    "id": str(tp.id),
                    "application_id": str(tp.id),
                    "stop": "Indiranagar",
                    "drop_stop": "Indiranagar",
                    "pickup_time": "07:30 AM",
                    "drop_time": "05:15 PM",
                    "start_date": iso_date(tp.created_at),
                    "end_date": str(tp.valid_until),
                    "status": "Active",
                }
                if tp
                else None
            )
            return {
                "ok": True,
                "overview": {
                    "status": "Allocated" if tp else "Not Allocated",
                    "academic_year": ay_code,
                    "pickup_stop": "Indiranagar" if tp else "—",
                    "next_pickup_time": "07:30 AM" if tp else "—",
                    "fee_status": "Paid" if tp else "N/A",
                },
                "student": {
                    "name": meta["name"],
                    "roll_no": meta["roll_no"],
                    "course": f"{meta['course']} {meta['branch']}",
                    "year_semester": f"Sem {meta['semester']}",
                    "academic_year": ay_code,
                },
                "allocation": alloc_obj,
                "route": route_obj,
                "available_routes": avail,
                "applications": [
                    a
                    for a in (ext.get("transport_apps") or [])
                    if a.get("student_user_id") == str(uid)
                ],
                "change_requests": [
                    c
                    for c in (ext.get("transport_changes") or [])
                    if c.get("student_user_id") == str(uid)
                ],
                "complaints": [
                    c
                    for c in (ext.get("transport_complaints") or [])
                    if c.get("student_user_id") == str(uid)
                ],
                "history": [],
                "fee_account": {"total": 12000, "paid": 12000, "outstanding": 0, "fees": []},
                "notifications": [],
            }

    return await sync_to_async(_run)()


@student_router.post("/transport/apply", status_code=201, guards=[AllowAny()])
async def student_transport_apply(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        route_id = str(payload.get("route_id") or "")
        stop = str(payload.get("pickup_stop") or "Main Stop")

        def _mut(ext: dict[str, Any]) -> None:
            apps = list(ext.get("transport_apps") or [])
            apps.insert(
                0,
                {
                    "id": f"TRP-{len(apps) + 1}",
                    "student_user_id": str(uid),
                    "route_id": route_id,
                    "pickup_stop": stop,
                    "status": "Submitted",
                    "remarks": str(payload.get("instructions") or ""),
                },
            )
            ext["transport_apps"] = apps

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Transport application submitted."}

    return await sync_to_async(_run)()


@student_router.post("/transport/change-request", status_code=201, guards=[AllowAny()])
async def student_transport_change(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("transport_changes") or [])
            items.insert(
                0,
                {
                    "id": f"TRPC-{len(items) + 1}",
                    "student_user_id": str(uid),
                    "request_type": str(payload.get("request_type") or "Stop Change"),
                    "requested_change": str(payload.get("requested_change") or ""),
                    "status": "Pending",
                },
            )
            ext["transport_changes"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Transport change request submitted."}

    return await sync_to_async(_run)()


@student_router.post("/transport/complaints", status_code=201, guards=[AllowAny()])
async def student_transport_complaint(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("transport_complaints") or [])
            items.insert(
                0,
                {
                    "id": f"TRPCMP-{len(items) + 1}",
                    "student_user_id": str(uid),
                    "category": str(payload.get("category") or "Route"),
                    "description": str(payload.get("description") or ""),
                    "staff_response": "",
                    "status": "Open",
                },
            )
            ext["transport_complaints"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Transport complaint submitted."}

    return await sync_to_async(_run)()


@student_router.get("/hostel", guards=[AllowAny()])
async def student_hostel(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            stu = _student_record(ctx)
            meta = _student_meta_dict(ctx, stu, ay_code)
            rooms = list(HostelRoom.objects.filter(institution_id=ctx.inst_id))
            ha = (
                HostelAllocation.objects.select_related("room")
                .filter(
                    institution_id=ctx.inst_id,
                    student_user_id=uid,
                    status=HostelAllocation.Status.ACTIVE,
                )
                .first()
            )
            ext = get_portal_ext(ctx.institution)
            blocks_map: dict[str, dict[str, Any]] = {}
            for r in rooms:
                b = blocks_map.setdefault(
                    r.hostel_name,
                    {
                        "id": r.hostel_name,
                        "name": r.hostel_name,
                        "total_beds": 0,
                        "occupied_beds": 0,
                        "location": "North Campus",
                        "warden": "Mr. Suresh Nair",
                        "contact": "+91 9845000022",
                        "timings": "Gate closes 09:30 PM",
                        "rules": "Quiet hours after 10:30 PM",
                        "facilities": ["Wi-Fi", "Mess", "Laundry", "24x7 Security"],
                    },
                )
                b["total_beds"] += r.capacity
                b["occupied_beds"] += r.occupied_count

            alloc_out = (
                {
                    "allocation_letter_ref": f"HST-{str(ha.id)[:8].upper()}",
                    "floor": "1st Floor",
                    "room_no": ha.room.room_number,
                    "bed": "Bed A",
                    "room_type": "Double",
                    "current_occupancy": ha.room.occupied_count,
                    "room_capacity": ha.room.capacity,
                    "check_in_date": iso_date(ha.allocated_at),
                    "expected_checkout": "2027-05-30",
                    "status": "Active",
                }
                if ha
                else None
            )
            block_out = blocks_map.get(ha.room.hostel_name) if ha else None
            notices = list(
                ext.get("hostel_notices")
                or [
                    {
                        "id": "HN-1",
                        "title": "Mess Timings & Gate Curfew Reminder",
                        "category": "General",
                        "body": "Dinner is served 07:30 PM - 09:15 PM.",
                        "acknowledged": False,
                    }
                ]
            )
            return {
                "ok": True,
                "overview": {
                    "status": "Allocated" if ha else "Not Allocated",
                    "assigned_hostel": ha.room.hostel_name if ha else "—",
                    "room_display": ha.room.room_number if ha else "—",
                    "room_type": "Double" if ha else "—",
                    "fee_status": "Paid" if ha else "N/A",
                    "mess_status": "Subscribed" if ha else "N/A",
                    "upcoming_leave": "None",
                },
                "student": {
                    "name": meta["name"],
                    "roll_no": meta["roll_no"],
                    "course": f"{meta['course']} {meta['branch']}",
                    "guardian_contact": "+91 9800000001",
                },
                "allocation": alloc_out,
                "block": block_out,
                "blocks": list(blocks_map.values()),
                "applications": [
                    a
                    for a in (ext.get("hostel_apps") or [])
                    if a.get("student_user_id") == str(uid)
                ],
                "mess": {
                    "mess_name": "Central Dining Hall",
                    "timings": {
                        "breakfast": "07:30 - 09:00",
                        "lunch": "12:30 - 14:00",
                        "snacks": "16:30 - 17:30",
                        "dinner": "19:30 - 21:15",
                    },
                    "weekly_menu": [
                        {
                            "day": "Mon",
                            "breakfast": "Idli & Vada",
                            "lunch": "Meals & Dal",
                            "dinner": "Chapati & Paneer",
                        },
                        {
                            "day": "Tue",
                            "breakfast": "Dosa",
                            "lunch": "Veg Pulao",
                            "dinner": "Roti & Curry",
                        },
                    ],
                },
                "mess_feedback": list(ext.get("hostel_mess_feedback") or []),
                "leaves": [
                    lv
                    for lv in (ext.get("hostel_leaves") or [])
                    if lv.get("student_user_id") == str(uid)
                ],
                "change_requests": [
                    c
                    for c in (ext.get("hostel_changes") or [])
                    if c.get("student_user_id") == str(uid)
                ],
                "complaints": [
                    c
                    for c in (ext.get("hostel_complaints") or [])
                    if c.get("student_user_id") == str(uid)
                ],
                "notices": notices,
                "history": [],
                "fee_account": {"total": 45000, "paid": 45000, "outstanding": 0},
            }

    return await sync_to_async(_run)()


@student_router.post("/hostel/apply", status_code=201, guards=[AllowAny()])
async def student_hostel_apply(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)

        def _mut(ext: dict[str, Any]) -> None:
            apps = list(ext.get("hostel_apps") or [])
            apps.insert(
                0,
                {
                    "id": f"HAPP-{len(apps) + 1}",
                    "student_user_id": str(uid),
                    "block_id": str(payload.get("block_id") or ""),
                    "room_type": str(payload.get("room_type") or "Double"),
                    "status": "Submitted",
                },
            )
            ext["hostel_apps"] = apps

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Hostel application submitted."}

    return await sync_to_async(_run)()


@student_router.post("/hostel/leaves", status_code=201, guards=[AllowAny()])
async def student_hostel_leave(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("hostel_leaves") or [])
            items.insert(
                0,
                {
                    "id": f"HLV-{len(items) + 1}",
                    "student_user_id": str(uid),
                    "leave_type": str(payload.get("leave_type") or "Outpass"),
                    "from_date": str(payload.get("from_date") or ""),
                    "to_date": str(payload.get("to_date") or ""),
                    "reason": str(payload.get("reason") or ""),
                    "warden_comments": "",
                    "status": "Pending",
                },
            )
            ext["hostel_leaves"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Hostel leave request submitted."}

    return await sync_to_async(_run)()


@student_router.post("/hostel/change-request", status_code=201, guards=[AllowAny()])
async def student_hostel_change(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("hostel_changes") or [])
            items.insert(
                0,
                {
                    "id": f"HCHG-{len(items) + 1}",
                    "student_user_id": str(uid),
                    "request_type": str(payload.get("request_type") or "Room Change"),
                    "requested_change": str(payload.get("requested_change") or ""),
                    "status": "Pending",
                },
            )
            ext["hostel_changes"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Room change request submitted."}

    return await sync_to_async(_run)()


@student_router.post("/hostel/complaints", status_code=201, guards=[AllowAny()])
async def student_hostel_complaint(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        with tenant_atomic(ctx.inst_id):
            MaintenanceTicket.objects.create(
                institution_id=ctx.inst_id,
                title=str(payload.get("category") or "Hostel Complaint"),
                description=str(payload.get("description") or ""),
                priority=str(payload.get("priority") or "MEDIUM").upper(),
                reported_by_id=uid,
            )

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("hostel_complaints") or [])
            items.insert(
                0,
                {
                    "id": f"HCMP-{len(items) + 1}",
                    "student_user_id": str(uid),
                    "category": str(payload.get("category") or "Maintenance"),
                    "room_no": "101",
                    "staff_response": "",
                    "status": "Open",
                },
            )
            ext["hostel_complaints"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Hostel complaint logged."}

    return await sync_to_async(_run)()


@student_router.post("/hostel/mess-feedback", status_code=201, guards=[AllowAny()])
async def student_hostel_mess_feedback(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("hostel_mess_feedback") or [])
            items.insert(
                0,
                {
                    "id": f"MF-{len(items) + 1}",
                    "category": str(payload.get("category") or "Quality"),
                    "rating": int(payload.get("rating") or 4),
                    "comments": str(payload.get("comments") or ""),
                },
            )
            ext["hostel_mess_feedback"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Mess feedback recorded."}

    return await sync_to_async(_run)()


@student_router.post("/hostel/notices/{nid}/acknowledge", guards=[AllowAny()])
async def student_hostel_ack_notice(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    nid: str,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)

        def _mut(ext: dict[str, Any]) -> None:
            notices = list(
                ext.get("hostel_notices")
                or [
                    {
                        "id": "HN-1",
                        "title": "Mess Timings & Gate Curfew Reminder",
                        "category": "General",
                        "body": "Dinner is served 07:30 PM - 09:15 PM.",
                        "acknowledged": False,
                    }
                ]
            )
            for n in notices:
                if n.get("id") == nid:
                    n["acknowledged"] = True
            ext["hostel_notices"] = notices

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Notice acknowledged."}

    return await sync_to_async(_run)()


@student_router.get("/library", guards=[AllowAny()])
async def student_library(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            stu = _student_record(ctx)
            meta = _student_meta_dict(ctx, stu, ay_code)
            books = list(LibraryBook.objects.filter(institution_id=ctx.inst_id))
            loans = list(
                LibraryLoan.objects.select_related("book")
                .filter(institution_id=ctx.inst_id, borrower_user_id=uid)
                .order_by("-issued_at")
            )
            ext = get_portal_ext(ctx.institution)
            reservations = [
                r
                for r in (ext.get("library_reservations") or [])
                if r.get("student_user_id") == str(uid)
            ]
            issued_book_ids = {
                str(ln.book_id) for ln in loans if ln.status == LibraryLoan.Status.ISSUED
            }
            reserved_book_ids = {
                str(r.get("book_id")) for r in reservations if r.get("status") == "Reserved"
            }

            catalogue = [
                {
                    "id": str(b.id),
                    "title": b.title,
                    "author": b.author,
                    "edition": "4th",
                    "year": 2024,
                    "isbn": b.isbn,
                    "publisher": "Academic Press",
                    "category": "Computer Science",
                    "department": "CSE",
                    "accession_no": f"ACC-{str(b.id)[:6].upper()}",
                    "format": "Print + Digital",
                    "shelf_location": f"Rack {idx + 1}",
                    "available_copies": b.available_copies,
                    "total_copies": b.total_copies,
                    "availability_status": "Available" if b.available_copies > 0 else "All Issued",
                    "description": f"{b.title} by {b.author}",
                    "restricted": False,
                    "restriction_reason": "",
                    "can_reserve": str(b.id) not in issued_book_ids
                    and str(b.id) not in reserved_book_ids,
                    "already_issued": str(b.id) in issued_book_ids,
                    "already_reserved": str(b.id) in reserved_book_ids,
                    "digital_resource": {"id": f"DIG-{str(b.id)[:6]}"},
                }
                for idx, b in enumerate(books)
            ]
            today = timezone.now().date()
            issued_out = []
            history_out = []
            fine_total = Decimal("0.00")
            for ln in loans:
                rem_days = (ln.due_date - today).days
                fine_total += ln.fine_amount
                if ln.status == LibraryLoan.Status.ISSUED:
                    issued_out.append(
                        {
                            "id": str(ln.id),
                            "title": ln.book.title,
                            "author": ln.book.author,
                            "shelf_location": "Rack 1",
                            "accession_no": f"ACC-{str(ln.book_id)[:6].upper()}",
                            "issue_date": iso_date(ln.issued_at),
                            "due_date": str(ln.due_date),
                            "remaining_days": rem_days,
                            "renewal_count": 0,
                            "max_renewals": 2,
                            "due_status": "Overdue"
                            if rem_days < 0
                            else ("Due Soon" if rem_days <= 3 else "On Time"),
                            "renewal_eligible": rem_days >= 0,
                            "renewal_block_reason": "" if rem_days >= 0 else "Overdue loan",
                        }
                    )
                history_out.append(
                    {
                        "id": str(ln.id),
                        "date": iso_date(ln.issued_at),
                        "transaction_type": "Return" if ln.returned_at else "Issue",
                        "title": ln.book.title,
                        "accession_no": f"ACC-{str(ln.book_id)[:6].upper()}",
                        "academic_year": ay_code,
                        "due_date": str(ln.due_date),
                        "status": ln.status.title(),
                    }
                )

            digitals = [
                {
                    "id": f"DIG-{str(b.id)[:6]}",
                    "title": f"{b.title} (E-Book)",
                    "subject": "CSE",
                    "type": "E-Book",
                    "publisher": "Academic Press",
                    "file_format": "PDF",
                    "access_status": "Available",
                    "eligible": True,
                }
                for b in books[:6]
            ]
            overdue_cnt = sum(1 for i in issued_out if i["remaining_days"] < 0)
            blockers = []
            if issued_out:
                blockers.append(f"{len(issued_out)} book(s) currently issued")
            if fine_total > 0:
                blockers.append(f"Rs. {float(fine_total):.2f} unpaid fine")

            return {
                "ok": True,
                "student": {
                    "name": meta["name"],
                    "roll_no": meta["roll_no"],
                    "library_member_id": f"LIB-{meta['roll_no']}",
                    "course": meta["course"],
                    "branch": meta["branch"],
                    "academic_year": ay_code,
                },
                "overview": {
                    "account_status": "Active",
                    "max_books_allowed": 5,
                    "loan_days": 14,
                    "max_renewals": 2,
                    "fine_per_day": 5,
                    "currently_issued": len(issued_out),
                    "due_soon": sum(1 for i in issued_out if 0 <= i["remaining_days"] <= 3),
                    "overdue": overdue_cnt,
                    "active_reservations": len(
                        [r for r in reservations if r.get("status") == "Reserved"]
                    ),
                    "outstanding_fines": float(fine_total),
                },
                "catalogue": catalogue,
                "issued": issued_out,
                "renewals": list(ext.get("library_renewals") or []),
                "reservations": reservations,
                "history": history_out,
                "fines": {"records": [], "fee_invoices": [], "transactions": []},
                "digital_resources": digitals,
                "announcements": [],
                "no_dues": {
                    "status": "Cleared" if not blockers else "Pending",
                    "certificate_id": f"ND-{meta['roll_no']}" if not blockers else "",
                    "unreturned_books": len(issued_out),
                    "overdue_books": overdue_cnt,
                    "unpaid_fines": float(fine_total),
                    "remarks": "",
                    "blockers": blockers,
                    "cleared_by": "Chief Librarian" if not blockers else "",
                    "eligible_to_request": len(blockers) == 0,
                    "requests": [
                        nd
                        for nd in (ext.get("library_no_dues") or [])
                        if nd.get("student_user_id") == str(uid)
                    ],
                },
                "notifications": [],
            }

    return await sync_to_async(_run)()


@student_router.post("/library/reserve", status_code=201, guards=[AllowAny()])
async def student_library_reserve(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        book_id = str(payload.get("book_id") or "")
        with tenant_atomic(ctx.inst_id):
            book = LibraryBook.objects.filter(institution_id=ctx.inst_id, id=book_id).first()
            if book is None:
                raise NotFoundError("Book not found")

        def _mut(ext: dict[str, Any]) -> None:
            res_list = list(ext.get("library_reservations") or [])
            res_list.insert(
                0,
                {
                    "id": f"RES-{len(res_list) + 1}",
                    "student_user_id": str(uid),
                    "book_id": str(book.id),
                    "book_title": book.title,
                    "catalogue_ref": book.isbn,
                    "collection_desk": str(
                        payload.get("collection_desk") or "Main Circulation Desk"
                    ),
                    "requested_date": iso_date(timezone.now()),
                    "collection_deadline": iso_date(timezone.now() + timedelta(days=3)),
                    "queue_position": 1,
                    "status": "Reserved",
                    "librarian_remarks": str(payload.get("notes") or ""),
                },
            )
            ext["library_reservations"] = res_list

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": f"Reserved '{book.title}'."}

    return await sync_to_async(_run)()


@student_router.post("/library/reservations/{res_id}/cancel", guards=[AllowAny()])
async def student_library_cancel_res(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    res_id: str,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)

        def _mut(ext: dict[str, Any]) -> None:
            res_list = list(ext.get("library_reservations") or [])
            for r in res_list:
                if r.get("id") == res_id:
                    r["status"] = "Cancelled"
            ext["library_reservations"] = res_list

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Reservation cancelled."}

    return await sync_to_async(_run)()


@student_router.post("/library/renew", guards=[AllowAny()])
async def student_library_renew(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        issue_id = UUID(str(payload.get("issue_id")))
        with tenant_atomic(ctx.inst_id):
            ln = (
                LibraryLoan.objects.select_related("book")
                .filter(institution_id=ctx.inst_id, id=issue_id, status=LibraryLoan.Status.ISSUED)
                .first()
            )
            if ln is None:
                raise NotFoundError("Active loan not found")
            prev_due = ln.due_date
            ln.due_date = ln.due_date + timedelta(days=7)
            ln.save(update_fields=["due_date", "updated_at"])

        def _mut(ext: dict[str, Any]) -> None:
            rens = list(ext.get("library_renewals") or [])
            rens.insert(
                0,
                {
                    "id": f"REN-{len(rens) + 1}",
                    "book_title": ln.book.title,
                    "previous_due_date": str(prev_due),
                    "requested_due_date": str(ln.due_date),
                    "status": "Approved",
                    "librarian_remarks": str(payload.get("reason") or "Extended by 7 days"),
                },
            )
            ext["library_renewals"] = rens

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": f"Loan renewed until {ln.due_date}."}

    return await sync_to_async(_run)()


@student_router.get("/library/digital/{res_id}/open", guards=[AllowAny()])
async def student_library_digital_open(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    res_id: str,
) -> dict[str, Any]:
    ctx = await sync_to_async(_student_ctx)(actor)
    return {
        "ok": True,
        "resource": {
            "title": f"Digital Resource {res_id}",
            "license": "Institutional Campus License",
        },
        "viewer_summary": "Authorized institutional PDF access granted.",
        "access_granted_to": ctx.user.email,
        "session_token": uuid.uuid4().hex[:16],
    }


@student_router.post("/library/no-dues/request", status_code=201, guards=[AllowAny()])
async def student_library_no_dues(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("library_no_dues") or [])
            items.insert(
                0,
                {
                    "id": f"NDREQ-{len(items) + 1}",
                    "student_user_id": str(uid),
                    "reason": str(payload.get("reason") or "Clearance request"),
                    "status": "Requested",
                    "requested_at": timezone.now().isoformat(),
                },
            )
            ext["library_no_dues"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Library no-dues clearance request logged."}

    return await sync_to_async(_run)()


@student_router.get("/certificates", guards=[AllowAny()])
async def student_certificates_list(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    ctx = await sync_to_async(_student_ctx)(actor)
    uid = await sync_to_async(_student_target_user_id)(ctx)
    ext = get_portal_ext(ctx.institution)
    certs = [
        c for c in (ext.get("certificate_requests") or []) if c.get("student_user_id") == str(uid)
    ]
    return {"ok": True, "certificates": certs}


@student_router.post("/certificates", status_code=201, guards=[AllowAny()])
async def student_certificates_request(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)

        def _mut(ext: dict[str, Any]) -> None:
            certs = list(ext.get("certificate_requests") or [])
            certs.insert(
                0,
                {
                    "id": f"CERT-{len(certs) + 1}",
                    "student_user_id": str(uid),
                    "student_id": str(uid),
                    "type": str(payload.get("type") or "Bonafide Certificate"),
                    "purpose": str(payload.get("purpose") or ""),
                    "status": "Pending",
                },
            )
            ext["certificate_requests"] = certs

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Certificate request submitted."}

    return await sync_to_async(_run)()


@student_router.get("/leaves", guards=[AllowAny()])
async def student_leaves_list(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    ctx = await sync_to_async(_student_ctx)(actor)
    uid = await sync_to_async(_student_target_user_id)(ctx)
    ext = get_portal_ext(ctx.institution)
    leaves = [
        lv for lv in (ext.get("student_leaves") or []) if lv.get("student_user_id") == str(uid)
    ]
    return {"ok": True, "leaves": leaves}


@student_router.post("/leaves", status_code=201, guards=[AllowAny()])
async def student_leaves_apply(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("student_leaves") or [])
            items.insert(
                0,
                {
                    "id": f"LV-{len(items) + 1}",
                    "student_user_id": str(uid),
                    "from_date": str(payload.get("from_date") or ""),
                    "to_date": str(payload.get("to_date") or ""),
                    "reason": str(payload.get("reason") or ""),
                    "status": "Pending",
                },
            )
            ext["student_leaves"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True, "message": "Leave request submitted."}

    return await sync_to_async(_run)()


@student_router.get("/requests", guards=[AllowAny()])
async def student_requests_list(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        with tenant_atomic(ctx.inst_id):
            reqs = [
                {
                    "id": str(g.id),
                    "category": g.category,
                    "description": g.description,
                    "status": g.status.title(),
                }
                for g in GrievanceTicket.objects.filter(
                    institution_id=ctx.inst_id, submitted_by_user_id=uid
                ).order_by("-created_at")
            ]
            return {"ok": True, "requests": reqs}

    return await sync_to_async(_run)()


@student_router.post("/requests", status_code=201, guards=[AllowAny()])
async def student_requests_create(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        uid = _student_target_user_id(ctx)
        with tenant_atomic(ctx.inst_id):
            GrievanceTicket.objects.create(
                institution_id=ctx.inst_id,
                ticket_number=f"REQ-{uuid.uuid4().hex[:8].upper()}",
                submitted_by_user_id=uid,
                category=str(payload.get("category") or "General"),
                subject=str(payload.get("category") or "Student Request"),
                description=str(payload.get("description") or ""),
            )
        return {"ok": True, "message": "Request submitted."}

    return await sync_to_async(_run)()


@student_router.get("/notifications", guards=[AllowAny()])
async def student_notifications(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = _student_ctx(actor)
        with tenant_atomic(ctx.inst_id):
            circs = [
                {
                    "id": str(c.id),
                    "title": c.title,
                    "message": c.body,
                    "date": iso_date(c.created_at),
                }
                for c in Circular.objects.filter(
                    institution_id=ctx.inst_id, status=Circular.Status.PUBLISHED
                ).order_by("-created_at")[:20]
            ]
            return {"ok": True, "notifications": circs}

    return await sync_to_async(_run)()


@student_router.get("/settings", guards=[AllowAny()])
async def student_settings(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    ctx = await sync_to_async(_student_ctx)(actor)
    return {
        "ok": True,
        "account": {
            "email": ctx.user.email,
            "name": ctx.user.full_name,
            "mfa_enabled": ctx.user.mfa_enabled,
            "role": ctx.portal_role,
        },
    }
