from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.examination import services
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
from apps.system.auth import AuthActor, require_permission

exam_router = Router(prefix="/api/v1/exam", tags=["examination"])


@exam_router.post("/sessions", status_code=201, guards=[AllowAny()])
async def create_session(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    payload: ExamSessionCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ExamSessionOut:
    return await sync_to_async(services.create_exam_session)(
        actor, payload, institution_id=institution_id
    )


@exam_router.get("/sessions", guards=[AllowAny()])
async def list_sessions(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    semester_id: Annotated[UUID | None, Query()] = None,
    exam_type: Annotated[str | None, Query()] = None,
    results_published: Annotated[bool | None, Query()] = None,
    page: Annotated[int, Query()] = 1,
    page_size: Annotated[int, Query()] = 20,
) -> ExamSessionListOut:
    return await sync_to_async(services.list_exam_sessions)(
        actor,
        institution_id=institution_id,
        semester_id=semester_id,
        exam_type=exam_type,
        results_published=results_published,
        page=page,
        page_size=page_size,
    )


@exam_router.get("/sessions/{session_id}", guards=[AllowAny()])
async def get_session(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    session_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ExamSessionOut:
    return await sync_to_async(services.get_exam_session)(
        actor, session_id, institution_id=institution_id
    )


@exam_router.patch("/sessions/{session_id}", guards=[AllowAny()])
async def update_session(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    session_id: UUID,
    payload: ExamSessionUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ExamSessionOut:
    return await sync_to_async(services.update_exam_session)(
        actor, session_id, payload, institution_id=institution_id
    )


@exam_router.post("/schedules", status_code=201, guards=[AllowAny()])
async def create_schedule(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    payload: ExamScheduleCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ExamScheduleOut:
    return await sync_to_async(services.create_exam_schedule)(
        actor, payload, institution_id=institution_id
    )


@exam_router.get("/schedules", guards=[AllowAny()])
async def list_schedules(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    exam_session_id: Annotated[UUID | None, Query()] = None,
    course_id: Annotated[UUID | None, Query()] = None,
    exam_date: Annotated[date | None, Query()] = None,
) -> list[ExamScheduleOut]:
    return await sync_to_async(services.list_exam_schedules)(
        actor,
        institution_id=institution_id,
        exam_session_id=exam_session_id,
        course_id=course_id,
        exam_date=exam_date,
    )


@exam_router.delete("/schedules/{schedule_id}", status_code=204, guards=[AllowAny()])
async def delete_schedule(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    schedule_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> None:
    await sync_to_async(services.delete_exam_schedule)(
        actor, schedule_id, institution_id=institution_id
    )


@exam_router.post("/eligibility", status_code=201, guards=[AllowAny()])
async def evaluate_eligibility(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    payload: EligibilityCheckIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EligibilityOut:
    return await sync_to_async(services.evaluate_eligibility)(
        actor, payload, institution_id=institution_id
    )


@exam_router.get("/eligibility", guards=[AllowAny()])
async def list_eligibility(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    exam_session_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    is_eligible: Annotated[bool | None, Query()] = None,
) -> list[EligibilityOut]:
    return await sync_to_async(services.list_eligibility)(
        actor,
        institution_id=institution_id,
        exam_session_id=exam_session_id,
        student_user_id=student_user_id,
        is_eligible=is_eligible,
    )


@exam_router.post("/hall-tickets", status_code=201, guards=[AllowAny()])
async def issue_hall_ticket(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    payload: HallTicketIssueIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> HallTicketOut:
    return await sync_to_async(services.issue_hall_ticket)(
        actor, payload, institution_id=institution_id
    )


@exam_router.get("/hall-tickets", guards=[AllowAny()])
async def list_hall_tickets(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    exam_session_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
) -> list[HallTicketOut]:
    return await sync_to_async(services.list_hall_tickets)(
        actor,
        institution_id=institution_id,
        exam_session_id=exam_session_id,
        student_user_id=student_user_id,
    )


@exam_router.post("/sessions/{session_id}/seating-plan", guards=[AllowAny()])
async def generate_seating_plan(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    session_id: UUID,
    payload: SeatingPlanIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[HallTicketOut]:
    return await sync_to_async(services.generate_seating_plan)(
        actor, session_id, payload, institution_id=institution_id
    )


@exam_router.post("/marks", status_code=201, guards=[AllowAny()])
async def enter_marks(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    payload: MarksEntryIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> MarksEntryOut:
    return await sync_to_async(services.enter_marks)(actor, payload, institution_id=institution_id)


@exam_router.get("/marks", guards=[AllowAny()])
async def list_marks(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    exam_session_id: Annotated[UUID | None, Query()] = None,
    course_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
) -> list[MarksEntryOut]:
    return await sync_to_async(services.list_marks)(
        actor,
        institution_id=institution_id,
        exam_session_id=exam_session_id,
        course_id=course_id,
        student_user_id=student_user_id,
    )


@exam_router.post("/marks/moderate", guards=[AllowAny()])
async def moderate_marks(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    payload: MarksModerationIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[MarksEntryOut]:
    return await sync_to_async(services.moderate_marks)(
        actor, payload, institution_id=institution_id
    )


@exam_router.post("/sessions/{session_id}/publish", guards=[AllowAny()])
async def publish_results(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    session_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[SemesterResultOut]:
    return await sync_to_async(services.publish_session_results)(
        actor, session_id, institution_id=institution_id
    )


@exam_router.get("/results", guards=[AllowAny()])
async def list_results(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    exam_session_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    result_status: Annotated[str | None, Query()] = None,
) -> list[SemesterResultOut]:
    return await sync_to_async(services.list_semester_results)(
        actor,
        institution_id=institution_id,
        exam_session_id=exam_session_id,
        student_user_id=student_user_id,
        result_status=result_status,
    )


@exam_router.post("/results/{result_id}/status", guards=[AllowAny()])
async def update_result_status(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    result_id: UUID,
    payload: ResultStatusUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> SemesterResultOut:
    return await sync_to_async(services.update_result_status)(
        actor, result_id, payload, institution_id=institution_id
    )


@exam_router.post("/revaluations", status_code=201, guards=[AllowAny()])
async def create_revaluation(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    payload: RevaluationCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RevaluationOut:
    return await sync_to_async(services.create_revaluation_request)(
        actor, payload, institution_id=institution_id
    )


@exam_router.get("/revaluations", guards=[AllowAny()])
async def list_revaluations(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    exam_session_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[RevaluationOut]:
    return await sync_to_async(services.list_revaluation_requests)(
        actor,
        institution_id=institution_id,
        exam_session_id=exam_session_id,
        student_user_id=student_user_id,
        status=status,
    )


@exam_router.post("/revaluations/{reval_id}/resolve", guards=[AllowAny()])
async def resolve_revaluation(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    reval_id: UUID,
    payload: RevaluationResolveIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RevaluationOut:
    return await sync_to_async(services.resolve_revaluation_request)(
        actor, reval_id, payload, institution_id=institution_id
    )


@exam_router.post("/transcripts/{student_user_id}", status_code=201, guards=[AllowAny()])
async def issue_transcript(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    student_user_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> TranscriptOut:
    return await sync_to_async(services.issue_transcript)(
        actor, student_user_id, institution_id=institution_id
    )


@exam_router.get("/transcripts", guards=[AllowAny()])
async def list_transcripts(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
) -> list[TranscriptOut]:
    return await sync_to_async(services.list_transcripts)(
        actor, institution_id=institution_id, student_user_id=student_user_id
    )


@exam_router.get("/transcripts/verify/{verification_hash}", guards=[AllowAny()])
async def verify_transcript(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    verification_hash: str,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> TranscriptVerifyOut:
    return await sync_to_async(services.verify_transcript)(
        actor, verification_hash, institution_id=institution_id
    )
