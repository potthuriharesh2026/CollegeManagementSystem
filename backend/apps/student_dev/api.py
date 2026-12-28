from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.student_dev import services
from apps.student_dev.schemas import (
    AntiRaggingCreateIn,
    AntiRaggingOut,
    AntiRaggingUpdateIn,
    CounsellingCreateIn,
    CounsellingOut,
    CounsellingUpdateIn,
    DisciplinaryCreateIn,
    DisciplinaryOut,
    GrievanceCreateIn,
    GrievanceOut,
    GrievanceResolveIn,
    MentoringCreateIn,
    MentoringOut,
    SurveyAnalyticsOut,
    SurveyCreateIn,
    SurveyOut,
    SurveyRespondIn,
    SurveyResponseOut,
    WelfareCreateIn,
    WelfareOut,
)
from apps.system.auth import AuthActor, require_permission

sdev_router = Router(prefix="/api/v1/student-dev", tags=["student-development"])


@sdev_router.post("/counselling", status_code=201, guards=[AllowAny()])
async def create_counselling(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.manage"))],
    payload: CounsellingCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CounsellingOut:
    return await sync_to_async(services.create_counselling_session)(
        actor, payload, institution_id=institution_id
    )


@sdev_router.get("/counselling", guards=[AllowAny()])
async def list_counselling(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    counsellor_user_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[CounsellingOut]:
    return await sync_to_async(services.list_counselling_sessions)(
        actor,
        institution_id=institution_id,
        student_user_id=student_user_id,
        counsellor_user_id=counsellor_user_id,
        status=status,
    )


@sdev_router.patch("/counselling/{session_id}", guards=[AllowAny()])
async def update_counselling(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.manage"))],
    session_id: UUID,
    payload: CounsellingUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CounsellingOut:
    return await sync_to_async(services.update_counselling_session)(
        actor, session_id, payload, institution_id=institution_id
    )


@sdev_router.post("/mentoring", status_code=201, guards=[AllowAny()])
async def log_mentoring(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.manage"))],
    payload: MentoringCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> MentoringOut:
    return await sync_to_async(services.log_mentoring)(
        actor, payload, institution_id=institution_id
    )


@sdev_router.get("/mentoring", guards=[AllowAny()])
async def list_mentoring(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    mentor_user_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
) -> list[MentoringOut]:
    return await sync_to_async(services.list_mentoring_logs)(
        actor,
        institution_id=institution_id,
        mentor_user_id=mentor_user_id,
        student_user_id=student_user_id,
    )


@sdev_router.post("/grievances", status_code=201, guards=[AllowAny()])
async def submit_grievance(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.view"))],
    payload: GrievanceCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> GrievanceOut:
    return await sync_to_async(services.submit_grievance)(
        actor, payload, institution_id=institution_id
    )


@sdev_router.get("/grievances", guards=[AllowAny()])
async def list_grievances(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[GrievanceOut]:
    return await sync_to_async(services.list_grievances)(
        actor, institution_id=institution_id, category=category, status=status
    )


@sdev_router.post("/grievances/{grievance_id}/resolve", guards=[AllowAny()])
async def resolve_grievance(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.manage"))],
    grievance_id: UUID,
    payload: GrievanceResolveIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> GrievanceOut:
    return await sync_to_async(services.resolve_grievance)(
        actor, grievance_id, payload, institution_id=institution_id
    )


@sdev_router.post("/anti-ragging", status_code=201, guards=[AllowAny()])
async def report_anti_ragging(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.view"))],
    payload: AntiRaggingCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AntiRaggingOut:
    return await sync_to_async(services.report_anti_ragging)(
        actor, payload, institution_id=institution_id
    )


@sdev_router.get("/anti-ragging", guards=[AllowAny()])
async def list_anti_ragging(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    severity: Annotated[str | None, Query()] = None,
) -> list[AntiRaggingOut]:
    return await sync_to_async(services.list_anti_ragging)(
        actor, institution_id=institution_id, status=status, severity=severity
    )


@sdev_router.patch("/anti-ragging/{incident_id}", guards=[AllowAny()])
async def update_anti_ragging(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.manage"))],
    incident_id: UUID,
    payload: AntiRaggingUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AntiRaggingOut:
    return await sync_to_async(services.update_anti_ragging)(
        actor, incident_id, payload, institution_id=institution_id
    )


@sdev_router.post("/discipline", status_code=201, guards=[AllowAny()])
async def issue_disciplinary(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.manage"))],
    payload: DisciplinaryCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DisciplinaryOut:
    return await sync_to_async(services.issue_disciplinary_action)(
        actor, payload, institution_id=institution_id
    )


@sdev_router.get("/discipline", guards=[AllowAny()])
async def list_disciplinary(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    penalty_type: Annotated[str | None, Query()] = None,
) -> list[DisciplinaryOut]:
    return await sync_to_async(services.list_disciplinary_actions)(
        actor,
        institution_id=institution_id,
        student_user_id=student_user_id,
        penalty_type=penalty_type,
    )


@sdev_router.post("/surveys", status_code=201, guards=[AllowAny()])
async def create_survey(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.manage"))],
    payload: SurveyCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> SurveyOut:
    return await sync_to_async(services.create_survey)(
        actor, payload, institution_id=institution_id
    )


@sdev_router.get("/surveys", guards=[AllowAny()])
async def list_surveys(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
) -> list[SurveyOut]:
    return await sync_to_async(services.list_surveys)(
        actor, institution_id=institution_id, is_active=is_active
    )


@sdev_router.post("/surveys/{survey_id}/respond", status_code=201, guards=[AllowAny()])
async def respond_survey(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.view"))],
    survey_id: UUID,
    payload: SurveyRespondIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> SurveyResponseOut:
    return await sync_to_async(services.respond_survey)(
        actor, survey_id, payload, institution_id=institution_id
    )


@sdev_router.get("/surveys/{survey_id}/analytics", guards=[AllowAny()])
async def get_survey_analytics(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.manage"))],
    survey_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> SurveyAnalyticsOut:
    return await sync_to_async(services.get_survey_analytics)(
        actor, survey_id, institution_id=institution_id
    )


@sdev_router.post("/welfare", status_code=201, guards=[AllowAny()])
async def apply_welfare(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.view"))],
    payload: WelfareCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> WelfareOut:
    return await sync_to_async(services.apply_welfare)(
        actor, payload, institution_id=institution_id
    )


@sdev_router.get("/welfare", guards=[AllowAny()])
async def list_welfare(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[WelfareOut]:
    return await sync_to_async(services.list_welfare)(
        actor, institution_id=institution_id, student_user_id=student_user_id, status=status
    )


@sdev_router.post("/welfare/{welfare_id}/approve", guards=[AllowAny()])
async def approve_welfare(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.manage"))],
    welfare_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> WelfareOut:
    return await sync_to_async(services.approve_welfare)(
        actor, welfare_id, institution_id=institution_id
    )


@sdev_router.post("/welfare/{welfare_id}/disburse", guards=[AllowAny()])
async def disburse_welfare(
    actor: Annotated[AuthActor, Depends(require_permission("student_dev.manage"))],
    welfare_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> WelfareOut:
    return await sync_to_async(services.disburse_welfare)(
        actor, welfare_id, institution_id=institution_id
    )
