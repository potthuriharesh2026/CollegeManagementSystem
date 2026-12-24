from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.system.auth import AuthActor, require_permission
from apps.teaching import services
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

tl_router = Router(prefix="/api/v1/teaching", tags=["teaching-learning"])


# --- Classrooms ---
@tl_router.post("/classrooms", status_code=201, guards=[AllowAny()])
async def create_classroom(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    payload: ClassroomCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ClassroomOut:
    return await sync_to_async(services.create_classroom)(
        actor, payload, institution_id=institution_id
    )


@tl_router.get("/classrooms", guards=[AllowAny()])
async def list_classrooms(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    campus_id: Annotated[UUID | None, Query()] = None,
    room_type: Annotated[str | None, Query()] = None,
) -> list[ClassroomOut]:
    return await sync_to_async(services.list_classrooms)(
        actor, institution_id=institution_id, campus_id=campus_id, room_type=room_type
    )


@tl_router.patch("/classrooms/{classroom_id}", guards=[AllowAny()])
async def update_classroom(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    classroom_id: UUID,
    payload: ClassroomUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ClassroomOut:
    return await sync_to_async(services.update_classroom)(
        actor, classroom_id, payload, institution_id=institution_id
    )


# --- Timetable ---
@tl_router.post("/timetable-slots", status_code=201, guards=[AllowAny()])
async def create_timetable_slot(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    payload: TimetableSlotCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> TimetableSlotOut:
    return await sync_to_async(services.create_timetable_slot)(
        actor, payload, institution_id=institution_id
    )


@tl_router.get("/timetable-slots", guards=[AllowAny()])
async def list_timetable_slots(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    course_offering_id: Annotated[UUID | None, Query()] = None,
    classroom_id: Annotated[UUID | None, Query()] = None,
    faculty_user_id: Annotated[UUID | None, Query()] = None,
    day_of_week: Annotated[int | None, Query()] = None,
) -> list[TimetableSlotOut]:
    return await sync_to_async(services.list_timetable_slots)(
        actor,
        institution_id=institution_id,
        course_offering_id=course_offering_id,
        classroom_id=classroom_id,
        faculty_user_id=faculty_user_id,
        day_of_week=day_of_week,
    )


@tl_router.delete("/timetable-slots/{slot_id}", guards=[AllowAny()])
async def delete_timetable_slot(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    slot_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> dict[str, str]:
    return await sync_to_async(services.delete_timetable_slot)(
        actor, slot_id, institution_id=institution_id
    )


# --- Sessions & Attendance ---
@tl_router.post("/sessions", status_code=201, guards=[AllowAny()])
async def create_class_session(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    payload: ClassSessionCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ClassSessionOut:
    return await sync_to_async(services.create_class_session)(
        actor, payload, institution_id=institution_id
    )


@tl_router.get("/sessions", guards=[AllowAny()])
async def list_class_sessions(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    course_offering_id: Annotated[UUID | None, Query()] = None,
) -> list[ClassSessionOut]:
    return await sync_to_async(services.list_class_sessions)(
        actor, institution_id=institution_id, course_offering_id=course_offering_id
    )


@tl_router.post("/sessions/{session_id}/attendance", guards=[AllowAny()])
async def mark_session_attendance(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    session_id: UUID,
    payload: AttendanceMarkBatchIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> dict[str, int]:
    return await sync_to_async(services.mark_session_attendance)(
        actor, session_id, payload, institution_id=institution_id
    )


@tl_router.get("/sessions/{session_id}/attendance", guards=[AllowAny()])
async def list_session_attendance(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    session_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[AttendanceRecordOut]:
    return await sync_to_async(services.list_session_attendance)(
        actor, session_id, institution_id=institution_id
    )


@tl_router.get("/attendance/summary", guards=[AllowAny()])
async def get_attendance_summary(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    course_offering_id: Annotated[UUID, Query()],
    student_user_id: Annotated[UUID, Query()],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AttendancePercentOut:
    return await sync_to_async(services.get_student_attendance_summary)(
        actor, course_offering_id, student_user_id, institution_id=institution_id
    )


# --- Materials ---
@tl_router.post("/materials", status_code=201, guards=[AllowAny()])
async def publish_material(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    payload: MaterialCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> MaterialOut:
    return await sync_to_async(services.publish_material)(
        actor, payload, institution_id=institution_id
    )


@tl_router.get("/materials", guards=[AllowAny()])
async def list_materials(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    course_offering_id: Annotated[UUID | None, Query()] = None,
) -> list[MaterialOut]:
    return await sync_to_async(services.list_materials)(
        actor, institution_id=institution_id, course_offering_id=course_offering_id
    )


@tl_router.delete("/materials/{material_id}", guards=[AllowAny()])
async def delete_material(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    material_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> dict[str, str]:
    return await sync_to_async(services.delete_material)(
        actor, material_id, institution_id=institution_id
    )


# --- Assignments ---
@tl_router.post("/assignments", status_code=201, guards=[AllowAny()])
async def create_assignment(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    payload: AssignmentCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AssignmentOut:
    return await sync_to_async(services.create_assignment)(
        actor, payload, institution_id=institution_id
    )


@tl_router.get("/assignments", guards=[AllowAny()])
async def list_assignments(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    course_offering_id: Annotated[UUID | None, Query()] = None,
) -> list[AssignmentOut]:
    return await sync_to_async(services.list_assignments)(
        actor, institution_id=institution_id, course_offering_id=course_offering_id
    )


@tl_router.patch("/assignments/{assignment_id}", guards=[AllowAny()])
async def update_assignment(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    assignment_id: UUID,
    payload: AssignmentUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AssignmentOut:
    return await sync_to_async(services.update_assignment)(
        actor, assignment_id, payload, institution_id=institution_id
    )


@tl_router.post("/assignments/{assignment_id}/submit", status_code=201, guards=[AllowAny()])
async def submit_assignment(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    assignment_id: UUID,
    payload: SubmissionIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> SubmissionOut:
    return await sync_to_async(services.submit_assignment)(
        actor, assignment_id, payload, institution_id=institution_id
    )


@tl_router.get("/assignments/{assignment_id}/submissions", guards=[AllowAny()])
async def list_submissions(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    assignment_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[SubmissionOut]:
    return await sync_to_async(services.list_assignment_submissions)(
        actor, assignment_id, institution_id=institution_id
    )


@tl_router.post("/submissions/{submission_id}/grade", guards=[AllowAny()])
async def grade_submission(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    submission_id: UUID,
    payload: GradeSubmissionIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> SubmissionOut:
    return await sync_to_async(services.grade_submission)(
        actor, submission_id, payload, institution_id=institution_id
    )


# --- Quizzes ---
@tl_router.post("/quizzes", status_code=201, guards=[AllowAny()])
async def create_quiz(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    payload: QuizCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> QuizOut:
    return await sync_to_async(services.create_quiz)(actor, payload, institution_id=institution_id)


@tl_router.get("/quizzes", guards=[AllowAny()])
async def list_quizzes(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    course_offering_id: Annotated[UUID | None, Query()] = None,
) -> list[QuizOut]:
    return await sync_to_async(services.list_quizzes)(
        actor, institution_id=institution_id, course_offering_id=course_offering_id
    )


@tl_router.get("/quizzes/{quiz_id}", guards=[AllowAny()])
async def get_quiz(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    quiz_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> QuizDetailOut:
    return await sync_to_async(services.get_quiz_detail)(
        actor, quiz_id, institution_id=institution_id
    )


@tl_router.post("/quizzes/{quiz_id}/attempt", status_code=201, guards=[AllowAny()])
async def attempt_quiz(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    quiz_id: UUID,
    payload: QuizAttemptIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> QuizAttemptOut:
    return await sync_to_async(services.submit_quiz_attempt)(
        actor, quiz_id, payload, institution_id=institution_id
    )


@tl_router.get("/quizzes/{quiz_id}/attempts", guards=[AllowAny()])
async def list_quiz_attempts(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    quiz_id: UUID,
    student_user_id: Annotated[UUID | None, Query()] = None,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[QuizAttemptOut]:
    return await sync_to_async(services.list_quiz_attempts)(
        actor, quiz_id, student_user_id=student_user_id, institution_id=institution_id
    )


# --- Feedback & Progress ---
@tl_router.post("/feedback", status_code=201, guards=[AllowAny()])
async def submit_feedback(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    payload: FeedbackCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> FeedbackOut:
    return await sync_to_async(services.submit_feedback)(
        actor, payload, institution_id=institution_id
    )


@tl_router.get("/feedback", guards=[AllowAny()])
async def get_feedback_summary(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    course_offering_id: Annotated[UUID, Query()],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> FeedbackSummaryOut:
    return await sync_to_async(services.get_feedback_summary)(
        actor, course_offering_id, institution_id=institution_id
    )


@tl_router.get("/progress", guards=[AllowAny()])
async def get_course_progress(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    course_offering_id: Annotated[UUID, Query()],
    student_user_id: Annotated[UUID, Query()],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CourseProgressOut:
    return await sync_to_async(services.get_course_progress)(
        actor,
        course_offering_id=course_offering_id,
        student_user_id=student_user_id,
        institution_id=institution_id,
    )
