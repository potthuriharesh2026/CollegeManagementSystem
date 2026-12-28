from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError

from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.system.auth import AuthActor, assert_self_or_manage, resolve_target_institution
from apps.teaching.models import (
    Assignment,
    AssignmentSubmission,
    Classroom,
    ClassSession,
    CourseFeedback,
    CourseMaterial,
    Quiz,
    QuizAttempt,
    StudentAttendance,
    TimetableSlot,
)
from apps.teaching.schemas import (
    AssignmentCreateIn,
    AssignmentOut,
    AssignmentUpdateIn,
    AttendanceMarkBatchIn,
    AttendancePercentOut,
    AttendanceRecordOut,
    ClassroomCreateIn,
    ClassroomOut,
    ClassroomUpdateIn,
    ClassSessionCreateIn,
    ClassSessionOut,
    CourseProgressOut,
    FeedbackCreateIn,
    FeedbackOut,
    FeedbackSummaryOut,
    GradeSubmissionIn,
    MaterialCreateIn,
    MaterialOut,
    QuizAttemptIn,
    QuizAttemptOut,
    QuizCreateIn,
    QuizDetailOut,
    QuizOut,
    SubmissionIn,
    SubmissionOut,
    TimetableSlotCreateIn,
    TimetableSlotOut,
)


def _to_room_out(room: Classroom) -> ClassroomOut:
    return ClassroomOut(
        id=room.id,
        campus_id=room.campus_id,
        code=room.code,
        name=room.name,
        building=room.building,
        capacity=room.capacity,
        room_type=room.room_type,
        is_active=room.is_active,
    )


def _to_slot_out(slot: TimetableSlot) -> TimetableSlotOut:
    return TimetableSlotOut(
        id=slot.id,
        course_offering_id=slot.course_offering_id,
        classroom_id=slot.classroom_id,
        day_of_week=slot.day_of_week,
        start_time=slot.start_time,
        end_time=slot.end_time,
        faculty_user_id=slot.faculty_user_id,
    )


def _to_sub_out(sub: AssignmentSubmission) -> SubmissionOut:
    return SubmissionOut(
        id=sub.id,
        assignment_id=sub.assignment_id,
        student_user_id=sub.student_user_id,
        document_id=sub.document_id,
        submission_text=sub.submission_text,
        marks_awarded=float(sub.marks_awarded) if sub.marks_awarded is not None else None,
        feedback=sub.feedback,
        submitted_at=sub.submitted_at,
    )


# --- Classrooms ---
def create_classroom(
    actor: AuthActor, payload: ClassroomCreateIn, *, institution_id: UUID | None = None
) -> ClassroomOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.room_type not in Classroom.RoomType.values:
        raise ValidationDomainError(f"Invalid room_type: {payload.room_type}")
    try:
        with tenant_atomic(inst_id):
            room = Classroom.objects.create(
                institution_id=inst_id,
                campus_id=payload.campus_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                building=payload.building,
                capacity=payload.capacity,
                room_type=payload.room_type,
            )
            return _to_room_out(room)
    except IntegrityError as exc:
        raise ConflictError("Classroom code already exists") from exc


def list_classrooms(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    campus_id: UUID | None = None,
    room_type: str | None = None,
) -> list[ClassroomOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = Classroom.objects.filter(institution_id=inst_id)
        if campus_id is not None:
            qs = qs.filter(campus_id=campus_id)
        if room_type:
            qs = qs.filter(room_type=room_type.strip().upper())
        return [_to_room_out(r) for r in qs]


def update_classroom(
    actor: AuthActor,
    classroom_id: UUID,
    payload: ClassroomUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> ClassroomOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        r = Classroom.objects.filter(institution_id=inst_id, id=classroom_id).first()
        if r is None:
            raise NotFoundError("Classroom not found")
        if payload.name is not None:
            r.name = payload.name.strip()
        if payload.building is not None:
            r.building = payload.building
        if payload.capacity is not None:
            r.capacity = payload.capacity
        if payload.room_type is not None:
            if payload.room_type not in Classroom.RoomType.values:
                raise ValidationDomainError(f"Invalid room_type: {payload.room_type}")
            r.room_type = payload.room_type
        if payload.is_active is not None:
            r.is_active = payload.is_active
        r.save()
        return _to_room_out(r)


# --- Timetable ---
def create_timetable_slot(
    actor: AuthActor, payload: TimetableSlotCreateIn, *, institution_id: UUID | None = None
) -> TimetableSlotOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.day_of_week < 1 or payload.day_of_week > 7:
        raise ValidationDomainError("day_of_week must be between 1 and 7")
    if payload.end_time <= payload.start_time:
        raise ValidationDomainError("end_time must be after start_time")

    with tenant_atomic(inst_id):
        overlap_base = TimetableSlot.objects.filter(
            institution_id=inst_id,
            day_of_week=payload.day_of_week,
            start_time__lt=payload.end_time,
            end_time__gt=payload.start_time,
        )
        if payload.classroom_id and overlap_base.filter(classroom_id=payload.classroom_id).exists():
            raise ConflictError("Classroom is already booked during this time slot")
        if (
            payload.faculty_user_id
            and overlap_base.filter(faculty_user_id=payload.faculty_user_id).exists()
        ):
            raise ConflictError("Faculty member has a conflicting class during this time slot")

        slot = TimetableSlot.objects.create(
            institution_id=inst_id,
            course_offering_id=payload.course_offering_id,
            classroom_id=payload.classroom_id,
            day_of_week=payload.day_of_week,
            start_time=payload.start_time,
            end_time=payload.end_time,
            faculty_user_id=payload.faculty_user_id,
        )
        return _to_slot_out(slot)


def list_timetable_slots(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    course_offering_id: UUID | None = None,
    classroom_id: UUID | None = None,
    faculty_user_id: UUID | None = None,
    day_of_week: int | None = None,
) -> list[TimetableSlotOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = TimetableSlot.objects.filter(institution_id=inst_id)
        if course_offering_id is not None:
            qs = qs.filter(course_offering_id=course_offering_id)
        if classroom_id is not None:
            qs = qs.filter(classroom_id=classroom_id)
        if faculty_user_id is not None:
            qs = qs.filter(faculty_user_id=faculty_user_id)
        if day_of_week is not None:
            qs = qs.filter(day_of_week=day_of_week)
        return [_to_slot_out(s) for s in qs]


def delete_timetable_slot(
    actor: AuthActor, slot_id: UUID, *, institution_id: UUID | None = None
) -> dict[str, str]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        deleted, _ = TimetableSlot.objects.filter(institution_id=inst_id, id=slot_id).delete()
        if deleted == 0:
            raise NotFoundError("Timetable slot not found")
    return {"status": "deleted"}


# --- Sessions & Attendance ---
def create_class_session(
    actor: AuthActor, payload: ClassSessionCreateIn, *, institution_id: UUID | None = None
) -> ClassSessionOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        sess = ClassSession.objects.create(
            institution_id=inst_id,
            course_offering_id=payload.course_offering_id,
            timetable_slot_id=payload.timetable_slot_id,
            session_date=payload.session_date,
            topic=payload.topic.strip(),
            conducted_by_id=actor.user_id,
        )
        return ClassSessionOut(
            id=sess.id,
            course_offering_id=sess.course_offering_id,
            timetable_slot_id=sess.timetable_slot_id,
            session_date=sess.session_date,
            topic=sess.topic,
        )


def list_class_sessions(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    course_offering_id: UUID | None = None,
) -> list[ClassSessionOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = ClassSession.objects.filter(institution_id=inst_id)
        if course_offering_id is not None:
            qs = qs.filter(course_offering_id=course_offering_id)
        return [
            ClassSessionOut(
                id=s.id,
                course_offering_id=s.course_offering_id,
                timetable_slot_id=s.timetable_slot_id,
                session_date=s.session_date,
                topic=s.topic,
            )
            for s in qs
        ]


def mark_session_attendance(
    actor: AuthActor,
    session_id: UUID,
    payload: AttendanceMarkBatchIn,
    *,
    institution_id: UUID | None = None,
) -> dict[str, int]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not ClassSession.objects.filter(institution_id=inst_id, id=session_id).exists():
            raise NotFoundError("Class session not found")
        updated = 0
        for item in payload.entries:
            if item.status not in StudentAttendance.Status.values:
                raise ValidationDomainError(f"Invalid attendance status: {item.status}")
            StudentAttendance.objects.update_or_create(
                institution_id=inst_id,
                class_session_id=session_id,
                student_user_id=item.student_user_id,
                defaults={"status": item.status},
            )
            updated += 1
        return {"marked": updated}


def list_session_attendance(
    actor: AuthActor, session_id: UUID, *, institution_id: UUID | None = None
) -> list[AttendanceRecordOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not ClassSession.objects.filter(institution_id=inst_id, id=session_id).exists():
            raise NotFoundError("Class session not found")
        return [
            AttendanceRecordOut(
                id=a.id,
                class_session_id=a.class_session_id,
                student_user_id=a.student_user_id,
                status=a.status,
            )
            for a in StudentAttendance.objects.filter(
                institution_id=inst_id, class_session_id=session_id
            )
        ]


def get_student_attendance_summary(
    actor: AuthActor,
    course_offering_id: UUID,
    student_user_id: UUID,
    *,
    institution_id: UUID | None = None,
) -> AttendancePercentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        session_ids = list(
            ClassSession.objects.filter(
                institution_id=inst_id, course_offering_id=course_offering_id
            ).values_list("id", flat=True)
        )
        total = len(session_ids)
        if total == 0:
            return AttendancePercentOut(
                student_user_id=student_user_id,
                course_offering_id=course_offering_id,
                total_sessions=0,
                present_count=0,
                percentage=0.0,
            )
        present = StudentAttendance.objects.filter(
            institution_id=inst_id,
            class_session_id__in=session_ids,
            student_user_id=student_user_id,
            status__in=[StudentAttendance.Status.PRESENT, StudentAttendance.Status.LATE],
        ).count()
        pct = round((present / total) * 100, 2)
        return AttendancePercentOut(
            student_user_id=student_user_id,
            course_offering_id=course_offering_id,
            total_sessions=total,
            present_count=present,
            percentage=pct,
        )


# --- Materials ---
def publish_material(
    actor: AuthActor, payload: MaterialCreateIn, *, institution_id: UUID | None = None
) -> MaterialOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        mat = CourseMaterial.objects.create(
            institution_id=inst_id,
            course_offering_id=payload.course_offering_id,
            title=payload.title.strip(),
            description=payload.description,
            document_id=payload.document_id,
            external_url=payload.external_url,
            published_by_id=actor.user_id,
        )
        return MaterialOut(
            id=mat.id,
            course_offering_id=mat.course_offering_id,
            title=mat.title,
            description=mat.description,
            document_id=mat.document_id,
            external_url=mat.external_url,
        )


def list_materials(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    course_offering_id: UUID | None = None,
) -> list[MaterialOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = CourseMaterial.objects.filter(institution_id=inst_id)
        if course_offering_id is not None:
            qs = qs.filter(course_offering_id=course_offering_id)
        return [
            MaterialOut(
                id=m.id,
                course_offering_id=m.course_offering_id,
                title=m.title,
                description=m.description,
                document_id=m.document_id,
                external_url=m.external_url,
            )
            for m in qs
        ]


def delete_material(
    actor: AuthActor, material_id: UUID, *, institution_id: UUID | None = None
) -> dict[str, str]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        deleted, _ = CourseMaterial.objects.filter(institution_id=inst_id, id=material_id).delete()
        if deleted == 0:
            raise NotFoundError("Material not found")
    return {"status": "deleted"}


# --- Assignments ---
def create_assignment(
    actor: AuthActor, payload: AssignmentCreateIn, *, institution_id: UUID | None = None
) -> AssignmentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        a = Assignment.objects.create(
            institution_id=inst_id,
            course_offering_id=payload.course_offering_id,
            title=payload.title.strip(),
            instructions=payload.instructions,
            due_at=payload.due_at,
            max_marks=Decimal(str(payload.max_marks)),
        )
        return AssignmentOut(
            id=a.id,
            course_offering_id=a.course_offering_id,
            title=a.title,
            instructions=a.instructions,
            due_at=a.due_at,
            max_marks=float(a.max_marks),
        )


def list_assignments(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    course_offering_id: UUID | None = None,
) -> list[AssignmentOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = Assignment.objects.filter(institution_id=inst_id)
        if course_offering_id is not None:
            qs = qs.filter(course_offering_id=course_offering_id)
        return [
            AssignmentOut(
                id=a.id,
                course_offering_id=a.course_offering_id,
                title=a.title,
                instructions=a.instructions,
                due_at=a.due_at,
                max_marks=float(a.max_marks),
            )
            for a in qs
        ]


def update_assignment(
    actor: AuthActor,
    assignment_id: UUID,
    payload: AssignmentUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> AssignmentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        a = Assignment.objects.filter(institution_id=inst_id, id=assignment_id).first()
        if a is None:
            raise NotFoundError("Assignment not found")
        if payload.title is not None:
            a.title = payload.title.strip()
        if payload.instructions is not None:
            a.instructions = payload.instructions
        if payload.due_at is not None:
            a.due_at = payload.due_at
        if payload.max_marks is not None:
            a.max_marks = Decimal(str(payload.max_marks))
        a.save()
        return AssignmentOut(
            id=a.id,
            course_offering_id=a.course_offering_id,
            title=a.title,
            instructions=a.instructions,
            due_at=a.due_at,
            max_marks=float(a.max_marks),
        )


def submit_assignment(
    actor: AuthActor,
    assignment_id: UUID,
    payload: SubmissionIn,
    *,
    institution_id: UUID | None = None,
) -> SubmissionOut:
    inst_id = resolve_target_institution(actor, institution_id)
    stu_id = payload.student_user_id or actor.user_id
    if stu_id is None:
        raise ValidationDomainError("student_user_id is required")
    assert_self_or_manage(actor, stu_id, "tl.manage", label="assignment submission")
    with tenant_atomic(inst_id):
        if not Assignment.objects.filter(institution_id=inst_id, id=assignment_id).exists():
            raise NotFoundError("Assignment not found")
        sub, _ = AssignmentSubmission.objects.update_or_create(
            institution_id=inst_id,
            assignment_id=assignment_id,
            student_user_id=stu_id,
            defaults={
                "document_id": payload.document_id,
                "submission_text": payload.submission_text,
            },
        )
        return _to_sub_out(sub)


def list_assignment_submissions(
    actor: AuthActor, assignment_id: UUID, *, institution_id: UUID | None = None
) -> list[SubmissionOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not Assignment.objects.filter(institution_id=inst_id, id=assignment_id).exists():
            raise NotFoundError("Assignment not found")
        return [
            _to_sub_out(s)
            for s in AssignmentSubmission.objects.filter(
                institution_id=inst_id, assignment_id=assignment_id
            )
        ]


def grade_submission(
    actor: AuthActor,
    submission_id: UUID,
    payload: GradeSubmissionIn,
    *,
    institution_id: UUID | None = None,
) -> SubmissionOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        sub = (
            AssignmentSubmission.objects.select_related("assignment")
            .filter(institution_id=inst_id, id=submission_id)
            .first()
        )
        if sub is None:
            raise NotFoundError("Submission not found")
        marks = Decimal(str(payload.marks_awarded))
        if marks < 0 or marks > sub.assignment.max_marks:
            raise ValidationDomainError("marks_awarded out of valid range")
        sub.marks_awarded = marks
        sub.feedback = payload.feedback
        sub.save(update_fields=["marks_awarded", "feedback", "updated_at"])
        return _to_sub_out(sub)


# --- Quizzes ---
def create_quiz(
    actor: AuthActor, payload: QuizCreateIn, *, institution_id: UUID | None = None
) -> QuizOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        q = Quiz.objects.create(
            institution_id=inst_id,
            course_offering_id=payload.course_offering_id,
            title=payload.title.strip(),
            duration_minutes=payload.duration_minutes,
            max_marks=Decimal(str(payload.max_marks)),
            questions=payload.questions,
        )
        return QuizOut(
            id=q.id,
            course_offering_id=q.course_offering_id,
            title=q.title,
            duration_minutes=q.duration_minutes,
            max_marks=float(q.max_marks),
        )


def list_quizzes(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    course_offering_id: UUID | None = None,
) -> list[QuizOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = Quiz.objects.filter(institution_id=inst_id)
        if course_offering_id is not None:
            qs = qs.filter(course_offering_id=course_offering_id)
        return [
            QuizOut(
                id=q.id,
                course_offering_id=q.course_offering_id,
                title=q.title,
                duration_minutes=q.duration_minutes,
                max_marks=float(q.max_marks),
            )
            for q in qs
        ]


def get_quiz_detail(
    actor: AuthActor, quiz_id: UUID, *, institution_id: UUID | None = None
) -> QuizDetailOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        q = Quiz.objects.filter(institution_id=inst_id, id=quiz_id).first()
        if q is None:
            raise NotFoundError("Quiz not found")
        include_answers = actor.has_permission("tl.manage")
        questions = [
            (dict(item) if include_answers else {k: v for k, v in item.items() if k != "correct"})
            for item in (q.questions or [])
        ]
        return QuizDetailOut(
            id=q.id,
            course_offering_id=q.course_offering_id,
            title=q.title,
            duration_minutes=q.duration_minutes,
            max_marks=float(q.max_marks),
            questions=questions,
        )


def submit_quiz_attempt(
    actor: AuthActor,
    quiz_id: UUID,
    payload: QuizAttemptIn,
    *,
    institution_id: UUID | None = None,
) -> QuizAttemptOut:
    inst_id = resolve_target_institution(actor, institution_id)
    stu_id = payload.student_user_id or actor.user_id
    if stu_id is None:
        raise ValidationDomainError("student_user_id is required")
    assert_self_or_manage(actor, stu_id, "tl.manage", label="quiz attempt")
    with tenant_atomic(inst_id):
        quiz = Quiz.objects.filter(institution_id=inst_id, id=quiz_id).first()
        if quiz is None:
            raise NotFoundError("Quiz not found")
        score = Decimal("0")
        for idx, q in enumerate(quiz.questions or []):
            qid = str(q.get("id", idx))
            if payload.answers.get(qid) == q.get("correct"):
                score += Decimal(str(q.get("marks", 1)))
        attempt = QuizAttempt.objects.create(
            institution_id=inst_id,
            quiz=quiz,
            student_user_id=stu_id,
            answers=payload.answers,
            score=score,
        )
        return QuizAttemptOut(
            id=attempt.id,
            quiz_id=attempt.quiz_id,
            student_user_id=attempt.student_user_id,
            score=float(attempt.score),
            submitted_at=attempt.submitted_at,
        )


def list_quiz_attempts(
    actor: AuthActor,
    quiz_id: UUID,
    *,
    student_user_id: UUID | None = None,
    institution_id: UUID | None = None,
) -> list[QuizAttemptOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = QuizAttempt.objects.filter(institution_id=inst_id, quiz_id=quiz_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        return [
            QuizAttemptOut(
                id=a.id,
                quiz_id=a.quiz_id,
                student_user_id=a.student_user_id,
                score=float(a.score),
                submitted_at=a.submitted_at,
            )
            for a in qs
        ]


# --- Feedback & Progress ---
def submit_feedback(
    actor: AuthActor, payload: FeedbackCreateIn, *, institution_id: UUID | None = None
) -> FeedbackOut:
    inst_id = resolve_target_institution(actor, institution_id)
    stu_id = payload.student_user_id or actor.user_id
    if stu_id is None:
        raise ValidationDomainError("student_user_id is required")
    assert_self_or_manage(actor, stu_id, "tl.manage", label="course feedback")
    if payload.rating < 1 or payload.rating > 5:
        raise ValidationDomainError("rating must be between 1 and 5")
    with tenant_atomic(inst_id):
        fb, _ = CourseFeedback.objects.update_or_create(
            institution_id=inst_id,
            course_offering_id=payload.course_offering_id,
            student_user_id=stu_id,
            defaults={"rating": payload.rating, "comments": payload.comments},
        )
        return FeedbackOut(
            id=fb.id,
            course_offering_id=fb.course_offering_id,
            rating=fb.rating,
            comments=fb.comments,
        )


def get_feedback_summary(
    actor: AuthActor, course_offering_id: UUID, *, institution_id: UUID | None = None
) -> FeedbackSummaryOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        rows = list(
            CourseFeedback.objects.filter(
                institution_id=inst_id, course_offering_id=course_offering_id
            )
        )
        avg = round(sum(r.rating for r in rows) / len(rows), 2) if rows else 0.0
        return FeedbackSummaryOut(
            course_offering_id=course_offering_id,
            responses_count=len(rows),
            average_rating=avg,
            items=[
                FeedbackOut(
                    id=r.id,
                    course_offering_id=r.course_offering_id,
                    rating=r.rating,
                    comments=r.comments,
                )
                for r in rows
            ],
        )


def get_course_progress(
    actor: AuthActor,
    *,
    course_offering_id: UUID,
    student_user_id: UUID,
    institution_id: UUID | None = None,
) -> CourseProgressOut:
    att = get_student_attendance_summary(
        actor, course_offering_id, student_user_id, institution_id=institution_id
    )
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        asgn_ids = list(
            Assignment.objects.filter(
                institution_id=inst_id, course_offering_id=course_offering_id
            ).values_list("id", flat=True)
        )
        subs = list(
            AssignmentSubmission.objects.filter(
                institution_id=inst_id,
                assignment_id__in=asgn_ids,
                student_user_id=student_user_id,
            )
        )
        asgn_marks = sum((float(s.marks_awarded) for s in subs if s.marks_awarded is not None), 0.0)

        quiz_ids = list(
            Quiz.objects.filter(
                institution_id=inst_id, course_offering_id=course_offering_id
            ).values_list("id", flat=True)
        )
        attempts = list(
            QuizAttempt.objects.filter(
                institution_id=inst_id, quiz_id__in=quiz_ids, student_user_id=student_user_id
            )
        )
        quiz_marks = sum((float(a.score) for a in attempts), 0.0)
        return CourseProgressOut(
            course_offering_id=course_offering_id,
            student_user_id=student_user_id,
            attendance_percentage=att.percentage,
            assignments_submitted=len(subs),
            assignments_total=len(asgn_ids),
            assignment_marks_obtained=asgn_marks,
            quizzes_attempted=len(attempts),
            quiz_marks_obtained=quiz_marks,
        )
