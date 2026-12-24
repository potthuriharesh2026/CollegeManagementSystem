from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date
from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError
from django.utils import timezone

from apps.academic.services import get_student_grading_scale, resolve_grade_for_scale
from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.outbox import enqueue_outbox_event
from apps.core.pagination import build_page_meta
from apps.core.rls import tenant_atomic
from apps.examination.models import (
    ExamEligibility,
    ExamMarksEntry,
    ExamSchedule,
    ExamSession,
    HallTicket,
    RevaluationRequest,
    StudentSemesterResult,
    Transcript,
)
from apps.examination.schemas import (
    EligibilityCheckIn,
    EligibilityOut,
    ExamScheduleCreateIn,
    ExamScheduleOut,
    ExamSessionCreateIn,
    ExamSessionListOut,
    ExamSessionOut,
    ExamSessionUpdateIn,
    HallTicketIssueIn,
    HallTicketOut,
    MarksEntryIn,
    MarksEntryOut,
    MarksModerationIn,
    ResultStatusUpdateIn,
    RevaluationCreateIn,
    RevaluationOut,
    RevaluationResolveIn,
    SeatingPlanIn,
    SemesterResultOut,
    TranscriptOut,
    TranscriptVerifyOut,
)
from apps.system.audit import record_audit
from apps.system.auth import AuthActor, assert_self_or_manage, resolve_target_institution


def _resolve_grade(
    total_marks: Decimal,
    *,
    institution_id: UUID | None = None,
    student_user_id: UUID | None = None,
) -> tuple[str, Decimal, bool]:
    scale = (
        get_student_grading_scale(institution_id, student_user_id)
        if institution_id is not None and student_user_id is not None
        else None
    )
    return resolve_grade_for_scale(total_marks, scale)


def _session_out(sess: ExamSession) -> ExamSessionOut:
    return ExamSessionOut(
        id=sess.id,
        semester_id=sess.semester_id,
        code=sess.code,
        name=sess.name,
        exam_type=sess.exam_type,
        start_date=sess.start_date,
        end_date=sess.end_date,
        results_published=sess.results_published,
        published_at=sess.published_at,
    )


def _schedule_out(sched: ExamSchedule) -> ExamScheduleOut:
    return ExamScheduleOut(
        id=sched.id,
        exam_session_id=sched.exam_session_id,
        course_id=sched.course_id,
        exam_date=sched.exam_date,
        start_time=sched.start_time,
        end_time=sched.end_time,
        max_marks=float(sched.max_marks),
    )


def _eligibility_out(obj: ExamEligibility) -> EligibilityOut:
    return EligibilityOut(
        id=obj.id,
        exam_session_id=obj.exam_session_id,
        student_user_id=obj.student_user_id,
        course_id=obj.course_id,
        attendance_percent=float(obj.attendance_percent),
        fee_cleared=obj.fee_cleared,
        is_eligible=obj.is_eligible,
        override_reason=obj.override_reason,
    )


def _ticket_out(ticket: HallTicket) -> HallTicketOut:
    return HallTicketOut(
        id=ticket.id,
        exam_session_id=ticket.exam_session_id,
        student_user_id=ticket.student_user_id,
        ticket_number=ticket.ticket_number,
        room_code=ticket.room_code,
        seat_number=ticket.seat_number,
        issued_at=ticket.issued_at,
    )


def _marks_out(entry: ExamMarksEntry) -> MarksEntryOut:
    return MarksEntryOut(
        id=entry.id,
        exam_session_id=entry.exam_session_id,
        course_id=entry.course_id,
        student_user_id=entry.student_user_id,
        internal_marks=float(entry.internal_marks),
        external_marks=float(entry.external_marks),
        total_marks=float(entry.total_marks),
        credits=float(entry.credits),
        grade=entry.grade,
        grade_point=float(entry.grade_point),
        passed=entry.passed,
        moderated=entry.moderated,
        locked=entry.locked,
    )


def _result_out(res: StudentSemesterResult) -> SemesterResultOut:
    return SemesterResultOut(
        id=res.id,
        exam_session_id=res.exam_session_id,
        student_user_id=res.student_user_id,
        total_credits=float(res.total_credits),
        earned_credits=float(res.earned_credits),
        sgpa=float(res.sgpa),
        cgpa=float(res.cgpa),
        result_status=res.result_status,
        published_at=res.published_at,
    )


def _reval_out(rev: RevaluationRequest) -> RevaluationOut:
    return RevaluationOut(
        id=rev.id,
        exam_session_id=rev.exam_session_id,
        marks_entry_id=rev.marks_entry_id,
        student_user_id=rev.student_user_id,
        reason=rev.reason,
        status=rev.status,
        revised_external_marks=(
            float(rev.revised_external_marks) if rev.revised_external_marks is not None else None
        ),
        evaluator_remarks=rev.evaluator_remarks,
        resolved_at=rev.resolved_at,
    )


def _transcript_out(tr: Transcript) -> TranscriptOut:
    return TranscriptOut(
        id=tr.id,
        student_user_id=tr.student_user_id,
        transcript_number=tr.transcript_number,
        verification_hash=tr.verification_hash,
        cgpa=float(tr.cgpa),
        total_credits_earned=float(tr.total_credits_earned),
        semesters_summary=list(tr.semesters_summary),
        issued_at=tr.issued_at,
    )


def _recompute_student_result(
    *, inst_id: UUID, sess: ExamSession, stu_id: UUID, now: object
) -> StudentSemesterResult:
    entries = list(
        ExamMarksEntry.objects.filter(
            institution_id=inst_id, exam_session=sess, student_user_id=stu_id
        )
    )
    total_credits = sum((e.credits for e in entries), Decimal("0"))
    earned_credits = sum((e.credits for e in entries if e.passed), Decimal("0"))
    weighted_gp = sum((e.credits * e.grade_point for e in entries), Decimal("0"))
    sgpa = (
        (weighted_gp / total_credits).quantize(Decimal("0.01"))
        if total_credits > 0
        else Decimal("0.00")
    )
    prev_results = list(
        StudentSemesterResult.objects.filter(
            institution_id=inst_id, student_user_id=stu_id
        ).exclude(exam_session=sess)
    )
    all_gp = weighted_gp + sum((r.sgpa * r.total_credits for r in prev_results), Decimal("0"))
    all_cr = total_credits + sum((r.total_credits for r in prev_results), Decimal("0"))
    cgpa = (all_gp / all_cr).quantize(Decimal("0.01")) if all_cr > 0 else sgpa
    status = (
        StudentSemesterResult.ResultStatus.PASS
        if all(e.passed for e in entries)
        else StudentSemesterResult.ResultStatus.FAIL
    )
    res, _ = StudentSemesterResult.objects.update_or_create(
        institution_id=inst_id,
        exam_session=sess,
        student_user_id=stu_id,
        defaults={
            "total_credits": total_credits,
            "earned_credits": earned_credits,
            "sgpa": sgpa,
            "cgpa": cgpa,
            "result_status": status,
            "published_at": now,
        },
    )
    return res


def create_exam_session(
    actor: AuthActor, payload: ExamSessionCreateIn, *, institution_id: UUID | None = None
) -> ExamSessionOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.exam_type not in ExamSession.ExamType.values:
        raise ValidationDomainError(f"Invalid exam_type: {payload.exam_type}")
    try:
        with tenant_atomic(inst_id):
            sess = ExamSession.objects.create(
                institution_id=inst_id,
                semester_id=payload.semester_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                exam_type=payload.exam_type,
                start_date=payload.start_date,
                end_date=payload.end_date,
            )
            return _session_out(sess)
    except IntegrityError as exc:
        raise ConflictError("Exam session code already exists") from exc


def list_exam_sessions(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    semester_id: UUID | None = None,
    exam_type: str | None = None,
    results_published: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> ExamSessionListOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = ExamSession.objects.filter(institution_id=inst_id).order_by("-start_date")
        if semester_id is not None:
            qs = qs.filter(semester_id=semester_id)
        if exam_type is not None:
            qs = qs.filter(exam_type=exam_type)
        if results_published is not None:
            qs = qs.filter(results_published=results_published)
        total = qs.count()
        offset = (page - 1) * page_size
        items = [_session_out(s) for s in qs[offset : offset + page_size]]
        return ExamSessionListOut(
            items=items, meta=build_page_meta(page=page, page_size=page_size, total=total)
        )


def get_exam_session(
    actor: AuthActor, session_id: UUID, *, institution_id: UUID | None = None
) -> ExamSessionOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        sess = ExamSession.objects.filter(institution_id=inst_id, id=session_id).first()
        if sess is None:
            raise NotFoundError("Exam session not found")
        return _session_out(sess)


def update_exam_session(
    actor: AuthActor,
    session_id: UUID,
    payload: ExamSessionUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> ExamSessionOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        sess = (
            ExamSession.objects.select_for_update()
            .filter(institution_id=inst_id, id=session_id)
            .first()
        )
        if sess is None:
            raise NotFoundError("Exam session not found")
        if payload.name is not None:
            sess.name = payload.name.strip()
        if payload.start_date is not None:
            sess.start_date = payload.start_date
        if payload.end_date is not None:
            sess.end_date = payload.end_date
        if sess.end_date < sess.start_date:
            raise ValidationDomainError("end_date must be on or after start_date")
        sess.save(update_fields=["name", "start_date", "end_date", "updated_at"])
        return _session_out(sess)


def create_exam_schedule(
    actor: AuthActor, payload: ExamScheduleCreateIn, *, institution_id: UUID | None = None
) -> ExamScheduleOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            sched = ExamSchedule.objects.create(
                institution_id=inst_id,
                exam_session_id=payload.exam_session_id,
                course_id=payload.course_id,
                exam_date=payload.exam_date,
                start_time=payload.start_time,
                end_time=payload.end_time,
                max_marks=Decimal(str(payload.max_marks)),
            )
            return _schedule_out(sched)
    except IntegrityError as exc:
        raise ConflictError("Course already scheduled in this exam session") from exc


def list_exam_schedules(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    exam_session_id: UUID | None = None,
    course_id: UUID | None = None,
    exam_date: date | None = None,
) -> list[ExamScheduleOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = ExamSchedule.objects.filter(institution_id=inst_id).order_by("exam_date", "start_time")
        if exam_session_id is not None:
            qs = qs.filter(exam_session_id=exam_session_id)
        if course_id is not None:
            qs = qs.filter(course_id=course_id)
        if exam_date is not None:
            qs = qs.filter(exam_date=exam_date)
        return [_schedule_out(s) for s in qs]


def delete_exam_schedule(
    actor: AuthActor, schedule_id: UUID, *, institution_id: UUID | None = None
) -> None:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        sched = (
            ExamSchedule.objects.select_related("exam_session")
            .filter(institution_id=inst_id, id=schedule_id)
            .first()
        )
        if sched is None:
            raise NotFoundError("Exam schedule not found")
        if sched.exam_session.results_published:
            raise ConflictError("Cannot delete schedule after results publication")
        sched.delete()


def evaluate_eligibility(
    actor: AuthActor, payload: EligibilityCheckIn, *, institution_id: UUID | None = None
) -> EligibilityOut:
    inst_id = resolve_target_institution(actor, institution_id)
    eligible = (
        payload.attendance_percent >= payload.min_attendance_percent and payload.fee_cleared
    ) or bool(payload.override_reason.strip())
    with tenant_atomic(inst_id):
        obj, _ = ExamEligibility.objects.update_or_create(
            institution_id=inst_id,
            exam_session_id=payload.exam_session_id,
            student_user_id=payload.student_user_id,
            course_id=payload.course_id,
            defaults={
                "attendance_percent": Decimal(str(payload.attendance_percent)),
                "fee_cleared": payload.fee_cleared,
                "is_eligible": eligible,
                "override_reason": payload.override_reason,
            },
        )
        return _eligibility_out(obj)


def list_eligibility(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    exam_session_id: UUID | None = None,
    student_user_id: UUID | None = None,
    is_eligible: bool | None = None,
) -> list[EligibilityOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = ExamEligibility.objects.filter(institution_id=inst_id).order_by("created_at")
        if exam_session_id is not None:
            qs = qs.filter(exam_session_id=exam_session_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if is_eligible is not None:
            qs = qs.filter(is_eligible=is_eligible)
        return [_eligibility_out(o) for o in qs]


def issue_hall_ticket(
    actor: AuthActor, payload: HallTicketIssueIn, *, institution_id: UUID | None = None
) -> HallTicketOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        eligs = list(
            ExamEligibility.objects.filter(
                institution_id=inst_id,
                exam_session_id=payload.exam_session_id,
                student_user_id=payload.student_user_id,
            )
        )
        if not eligs or not all(e.is_eligible for e in eligs):
            raise ConflictError("Student is not eligible for hall ticket issuance")
        ticket, _ = HallTicket.objects.get_or_create(
            institution_id=inst_id,
            exam_session_id=payload.exam_session_id,
            student_user_id=payload.student_user_id,
            defaults={
                "ticket_number": f"HT-{uuid.uuid4().hex[:8].upper()}",
                "room_code": payload.room_code,
                "seat_number": payload.seat_number,
            },
        )
        return _ticket_out(ticket)


def list_hall_tickets(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    exam_session_id: UUID | None = None,
    student_user_id: UUID | None = None,
) -> list[HallTicketOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = HallTicket.objects.filter(institution_id=inst_id).order_by("room_code", "seat_number")
        if exam_session_id is not None:
            qs = qs.filter(exam_session_id=exam_session_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        return [_ticket_out(t) for t in qs]


def generate_seating_plan(
    actor: AuthActor,
    session_id: UUID,
    payload: SeatingPlanIn,
    *,
    institution_id: UUID | None = None,
) -> list[HallTicketOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    if not payload.rooms or any(r.capacity <= 0 for r in payload.rooms):
        raise ValidationDomainError("Rooms must have positive capacity")
    with tenant_atomic(inst_id):
        sess = ExamSession.objects.filter(institution_id=inst_id, id=session_id).first()
        if sess is None:
            raise NotFoundError("Exam session not found")
        eligs = list(
            ExamEligibility.objects.filter(institution_id=inst_id, exam_session=sess).order_by(
                "student_user_id"
            )
        )
        eligible_by_stu: dict[UUID, list[bool]] = {}
        for row in eligs:
            eligible_by_stu.setdefault(row.student_user_id, []).append(row.is_eligible)
        eligible_students = [
            stu_id for stu_id, flags in eligible_by_stu.items() if flags and all(flags)
        ]
        total_cap = sum(r.capacity for r in payload.rooms)
        if len(eligible_students) > total_cap:
            raise ConflictError("Insufficient room capacity for all eligible students")

        seat_slots: list[tuple[str, str]] = []
        for room in payload.rooms:
            code = room.room_code.strip().upper()
            for idx in range(1, room.capacity + 1):
                seat_slots.append((code, f"{code}-{idx:03d}"))

        tickets: list[HallTicketOut] = []
        for idx, stu_id in enumerate(eligible_students):
            room_code, seat_num = seat_slots[idx]
            existing = HallTicket.objects.filter(
                institution_id=inst_id, exam_session=sess, student_user_id=stu_id
            ).first()
            ticket_num = (
                existing.ticket_number
                if existing is not None
                else f"HT-{uuid.uuid4().hex[:8].upper()}"
            )
            ticket, _ = HallTicket.objects.update_or_create(
                institution_id=inst_id,
                exam_session=sess,
                student_user_id=stu_id,
                defaults={
                    "ticket_number": ticket_num,
                    "room_code": room_code,
                    "seat_number": seat_num,
                },
            )
            tickets.append(_ticket_out(ticket))
        return tickets


def enter_marks(
    actor: AuthActor, payload: MarksEntryIn, *, institution_id: UUID | None = None
) -> MarksEntryOut:
    inst_id = resolve_target_institution(actor, institution_id)
    total = Decimal(str(payload.internal_marks)) + Decimal(str(payload.external_marks))
    if total < 0 or total > 100:
        raise ValidationDomainError("Total marks must be between 0 and 100")

    with tenant_atomic(inst_id):
        grade, gp, passed = _resolve_grade(
            total, institution_id=inst_id, student_user_id=payload.student_user_id
        )
        existing = ExamMarksEntry.objects.filter(
            institution_id=inst_id,
            exam_session_id=payload.exam_session_id,
            course_id=payload.course_id,
            student_user_id=payload.student_user_id,
        ).first()
        if existing is not None and existing.locked:
            raise ConflictError("Marks are locked after publication")

        entry, _ = ExamMarksEntry.objects.update_or_create(
            institution_id=inst_id,
            exam_session_id=payload.exam_session_id,
            course_id=payload.course_id,
            student_user_id=payload.student_user_id,
            defaults={
                "internal_marks": Decimal(str(payload.internal_marks)),
                "external_marks": Decimal(str(payload.external_marks)),
                "total_marks": total,
                "credits": Decimal(str(payload.credits)),
                "grade": grade,
                "grade_point": gp,
                "passed": passed,
            },
        )
        return _marks_out(entry)


def list_marks(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    exam_session_id: UUID | None = None,
    course_id: UUID | None = None,
    student_user_id: UUID | None = None,
) -> list[MarksEntryOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = ExamMarksEntry.objects.filter(institution_id=inst_id).order_by("created_at")
        if exam_session_id is not None:
            qs = qs.filter(exam_session_id=exam_session_id)
        if course_id is not None:
            qs = qs.filter(course_id=course_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        return [_marks_out(e) for e in qs]


def moderate_marks(
    actor: AuthActor, payload: MarksModerationIn, *, institution_id: UUID | None = None
) -> list[MarksEntryOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    grace = Decimal(str(payload.grace_marks))
    if grace < 0 or grace > 20:
        raise ValidationDomainError("Moderation grace_marks must be between 0 and 20")
    with tenant_atomic(inst_id):
        entries = list(
            ExamMarksEntry.objects.select_for_update().filter(
                institution_id=inst_id,
                exam_session_id=payload.exam_session_id,
                course_id=payload.course_id,
            )
        )
        if not entries:
            raise NotFoundError("No marks entries found for course in exam session")
        updated: list[MarksEntryOut] = []
        for entry in entries:
            if entry.locked:
                raise ConflictError("Cannot moderate locked marks")
            new_ext = min(Decimal("100") - entry.internal_marks, entry.external_marks + grace)
            new_total = min(Decimal("100"), entry.internal_marks + new_ext)
            grade, gp, passed = _resolve_grade(
                new_total, institution_id=inst_id, student_user_id=entry.student_user_id
            )
            entry.external_marks = new_ext
            entry.total_marks = new_total
            entry.grade = grade
            entry.grade_point = gp
            entry.passed = passed
            entry.moderated = True
            entry.save(
                update_fields=[
                    "external_marks",
                    "total_marks",
                    "grade",
                    "grade_point",
                    "passed",
                    "moderated",
                    "updated_at",
                ]
            )
            updated.append(_marks_out(entry))
        return updated


def publish_session_results(
    actor: AuthActor, session_id: UUID, *, institution_id: UUID | None = None
) -> list[SemesterResultOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        sess = (
            ExamSession.objects.select_for_update()
            .filter(institution_id=inst_id, id=session_id)
            .first()
        )
        if sess is None:
            raise NotFoundError("Exam session not found")

        marks_rows = list(ExamMarksEntry.objects.filter(institution_id=inst_id, exam_session=sess))
        student_ids = sorted({row.student_user_id for row in marks_rows})

        now = timezone.now()
        results = [
            _result_out(
                _recompute_student_result(inst_id=inst_id, sess=sess, stu_id=stu_id, now=now)
            )
            for stu_id in student_ids
        ]

        ExamMarksEntry.objects.filter(institution_id=inst_id, exam_session=sess).update(locked=True)
        sess.results_published = True
        sess.published_at = now
        sess.save(update_fields=["results_published", "published_at", "updated_at"])
        enqueue_outbox_event(
            institution_id=inst_id,
            event_type="exam.results.published",
            aggregate_type="ExamSession",
            aggregate_id=sess.id,
            payload={"session_code": sess.code, "students_count": len(results)},
        )
        record_audit(
            institution_id=inst_id,
            action="exam.results_published",
            resource_type="ExamSession",
            resource_id=sess.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return results


def list_semester_results(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    exam_session_id: UUID | None = None,
    student_user_id: UUID | None = None,
    result_status: str | None = None,
) -> list[SemesterResultOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = StudentSemesterResult.objects.filter(institution_id=inst_id).order_by("-created_at")
        if exam_session_id is not None:
            qs = qs.filter(exam_session_id=exam_session_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if result_status is not None:
            qs = qs.filter(result_status=result_status)
        return [_result_out(r) for r in qs]


def update_result_status(
    actor: AuthActor,
    result_id: UUID,
    payload: ResultStatusUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> SemesterResultOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        res = (
            StudentSemesterResult.objects.select_for_update(of=("self",))
            .select_related("exam_session")
            .filter(institution_id=inst_id, id=result_id)
            .first()
        )
        if res is None:
            raise NotFoundError("Semester result not found")
        if payload.withhold:
            res.result_status = StudentSemesterResult.ResultStatus.WITHHELD
            res.save(update_fields=["result_status", "updated_at"])
            return _result_out(res)
        released = _recompute_student_result(
            inst_id=inst_id,
            sess=res.exam_session,
            stu_id=res.student_user_id,
            now=res.published_at or timezone.now(),
        )
        return _result_out(released)


def create_revaluation_request(
    actor: AuthActor, payload: RevaluationCreateIn, *, institution_id: UUID | None = None
) -> RevaluationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            entry = ExamMarksEntry.objects.filter(
                institution_id=inst_id, id=payload.marks_entry_id
            ).first()
            if entry is None:
                raise NotFoundError("Marks entry not found")
            assert_self_or_manage(
                actor, entry.student_user_id, "exam.manage", label="revaluation request"
            )
            if not entry.locked:
                raise ConflictError("Revaluation can only be requested after results publication")
            rev = RevaluationRequest.objects.create(
                institution_id=inst_id,
                exam_session_id=entry.exam_session_id,
                marks_entry=entry,
                student_user_id=entry.student_user_id,
                reason=payload.reason.strip(),
            )
            return _reval_out(rev)
    except IntegrityError as exc:
        raise ConflictError("Revaluation already requested for this marks entry") from exc


def list_revaluation_requests(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    exam_session_id: UUID | None = None,
    student_user_id: UUID | None = None,
    status: str | None = None,
) -> list[RevaluationOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = RevaluationRequest.objects.filter(institution_id=inst_id).order_by("-created_at")
        if exam_session_id is not None:
            qs = qs.filter(exam_session_id=exam_session_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_reval_out(r) for r in qs]


def resolve_revaluation_request(
    actor: AuthActor,
    reval_id: UUID,
    payload: RevaluationResolveIn,
    *,
    institution_id: UUID | None = None,
) -> RevaluationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in {
        RevaluationRequest.Status.APPROVED,
        RevaluationRequest.Status.NO_CHANGE,
        RevaluationRequest.Status.REJECTED,
    }:
        raise ValidationDomainError(f"Invalid revaluation resolution status: {payload.status}")
    with tenant_atomic(inst_id):
        rev = (
            RevaluationRequest.objects.select_for_update(of=("self",))
            .select_related("marks_entry", "exam_session")
            .filter(institution_id=inst_id, id=reval_id)
            .first()
        )
        if rev is None:
            raise NotFoundError("Revaluation request not found")
        if rev.status != RevaluationRequest.Status.PENDING:
            raise ConflictError("Revaluation request already resolved")

        now = timezone.now()
        if payload.status == RevaluationRequest.Status.APPROVED:
            if payload.revised_external_marks is None:
                raise ValidationDomainError("revised_external_marks required when APPROVED")
            entry = rev.marks_entry
            new_ext = Decimal(str(payload.revised_external_marks))
            new_total = entry.internal_marks + new_ext
            if new_total < 0 or new_total > 100:
                raise ValidationDomainError("Revised total marks must be between 0 and 100")
            grade, gp, passed = _resolve_grade(
                new_total, institution_id=inst_id, student_user_id=rev.student_user_id
            )
            entry.external_marks = new_ext
            entry.total_marks = new_total
            entry.grade = grade
            entry.grade_point = gp
            entry.passed = passed
            entry.moderated = True
            entry.save(
                update_fields=[
                    "external_marks",
                    "total_marks",
                    "grade",
                    "grade_point",
                    "passed",
                    "moderated",
                    "updated_at",
                ]
            )
            rev.revised_external_marks = new_ext
            _recompute_student_result(
                inst_id=inst_id, sess=rev.exam_session, stu_id=rev.student_user_id, now=now
            )

        rev.status = payload.status
        rev.evaluator_remarks = payload.evaluator_remarks
        rev.resolved_at = now
        rev.save(
            update_fields=[
                "status",
                "revised_external_marks",
                "evaluator_remarks",
                "resolved_at",
                "updated_at",
            ]
        )
        return _reval_out(rev)


def issue_transcript(
    actor: AuthActor, student_user_id: UUID, *, institution_id: UUID | None = None
) -> TranscriptOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        sem_results = list(
            StudentSemesterResult.objects.select_related("exam_session")
            .filter(institution_id=inst_id, student_user_id=student_user_id)
            .order_by("created_at")
        )
        if not sem_results:
            raise NotFoundError("No published semester results found for student")
        summary = [
            {
                "session_code": r.exam_session.code,
                "sgpa": float(r.sgpa),
                "cgpa": float(r.cgpa),
                "earned_credits": float(r.earned_credits),
                "status": r.result_status,
            }
            for r in sem_results
        ]
        latest = sem_results[-1]
        total_earned = sum((r.earned_credits for r in sem_results), Decimal("0"))
        trans_num = f"TR-{uuid.uuid4().hex[:10].upper()}"
        digest_input = json.dumps(
            {
                "institution_id": str(inst_id),
                "student_user_id": str(student_user_id),
                "transcript_number": trans_num,
                "cgpa": str(latest.cgpa),
                "summary": summary,
            },
            sort_keys=True,
        ).encode("utf-8")
        vhash = hashlib.sha256(digest_input).hexdigest()
        tr = Transcript.objects.create(
            institution_id=inst_id,
            student_user_id=student_user_id,
            transcript_number=trans_num,
            verification_hash=vhash,
            cgpa=latest.cgpa,
            total_credits_earned=total_earned,
            semesters_summary=summary,
        )
        return _transcript_out(tr)


def list_transcripts(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    student_user_id: UUID | None = None,
) -> list[TranscriptOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = Transcript.objects.filter(institution_id=inst_id).order_by("-issued_at")
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        return [_transcript_out(tr) for tr in qs]


def verify_transcript(
    actor: AuthActor, verification_hash: str, *, institution_id: UUID | None = None
) -> TranscriptVerifyOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        tr = Transcript.objects.filter(
            institution_id=inst_id, verification_hash=verification_hash
        ).first()
        if tr is None:
            raise NotFoundError("Transcript verification hash not found")
        return TranscriptVerifyOut(
            valid=True,
            transcript_number=tr.transcript_number,
            student_user_id=tr.student_user_id,
            cgpa=float(tr.cgpa),
            issued_at=tr.issued_at,
        )
