from __future__ import annotations

from datetime import date, datetime
from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django.db.models import Avg, Max, Min
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.core.rls import tenant_atomic
from apps.placement.api import placement_router
from apps.placement.models import (
    DriveApplication,
    InternshipLog,
    InterviewRound,
    PlacementOffer,
    StudentResume,
    TrainingSession,
)
from apps.system.auth import AuthActor, require_permission, resolve_target_institution


class TrainingIn(msgspec.Struct):
    title: str
    session_date: date
    trainer_name: str = ""
    topics: str = ""
    attendee_count: int = 0


class TrainingOut(msgspec.Struct):
    id: UUID
    title: str
    trainer_name: str
    session_date: date
    attendee_count: int


class ResumeIn(msgspec.Struct):
    student_user_id: UUID
    document_id: UUID
    title: str = "Primary Resume"
    version: int = 1


class ResumeOut(msgspec.Struct):
    id: UUID
    student_user_id: UUID
    document_id: UUID
    title: str
    version: int
    is_default: bool


class InterviewIn(msgspec.Struct):
    application_id: UUID
    round_name: str
    scheduled_at: datetime
    panel_or_link: str = ""


class InterviewOut(msgspec.Struct):
    id: UUID
    application_id: UUID
    round_name: str
    scheduled_at: datetime
    panel_or_link: str
    status: str


class PlacementStatsOut(msgspec.Struct):
    total_applications: int
    total_offers: int
    accepted_offers: int
    completed_internships: int
    avg_ctc_lpa: str
    max_ctc_lpa: str
    min_ctc_lpa: str


@placement_router.post("/trainings", status_code=201, guards=[AllowAny()])
async def create_training(
    actor: Annotated[AuthActor, Depends(require_permission("placement.manage"))],
    payload: TrainingIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> TrainingOut:
    def _run() -> TrainingOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            t = TrainingSession.objects.create(
                institution_id=inst_id,
                title=payload.title.strip(),
                trainer_name=payload.trainer_name.strip(),
                session_date=payload.session_date,
                topics=payload.topics.strip(),
                attendee_count=payload.attendee_count,
            )
            return TrainingOut(
                id=t.id,
                title=t.title,
                trainer_name=t.trainer_name,
                session_date=t.session_date,
                attendee_count=t.attendee_count,
            )

    return await sync_to_async(_run)()


@placement_router.get("/trainings", guards=[AllowAny()])
async def list_trainings(
    actor: Annotated[AuthActor, Depends(require_permission("placement.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[TrainingOut]:
    def _run() -> list[TrainingOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                TrainingOut(
                    id=t.id,
                    title=t.title,
                    trainer_name=t.trainer_name,
                    session_date=t.session_date,
                    attendee_count=t.attendee_count,
                )
                for t in TrainingSession.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@placement_router.post("/resumes", status_code=201, guards=[AllowAny()])
async def create_resume(
    actor: Annotated[AuthActor, Depends(require_permission("placement.view"))],
    payload: ResumeIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ResumeOut:
    def _run() -> ResumeOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            r = StudentResume.objects.create(
                institution_id=inst_id,
                student_user_id=payload.student_user_id,
                document_id=payload.document_id,
                title=payload.title.strip(),
                version=payload.version,
            )
            return ResumeOut(
                id=r.id,
                student_user_id=r.student_user_id,
                document_id=r.document_id,
                title=r.title,
                version=r.version,
                is_default=r.is_default,
            )

    return await sync_to_async(_run)()


@placement_router.get("/resumes", guards=[AllowAny()])
async def list_resumes(
    actor: Annotated[AuthActor, Depends(require_permission("placement.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
) -> list[ResumeOut]:
    def _run() -> list[ResumeOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            qs = StudentResume.objects.filter(institution_id=inst_id)
            if student_user_id is not None:
                qs = qs.filter(student_user_id=student_user_id)
            return [
                ResumeOut(
                    id=r.id,
                    student_user_id=r.student_user_id,
                    document_id=r.document_id,
                    title=r.title,
                    version=r.version,
                    is_default=r.is_default,
                )
                for r in qs
            ]

    return await sync_to_async(_run)()


@placement_router.post("/interviews", status_code=201, guards=[AllowAny()])
async def schedule_interview(
    actor: Annotated[AuthActor, Depends(require_permission("placement.manage"))],
    payload: InterviewIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> InterviewOut:
    def _run() -> InterviewOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            iv = InterviewRound.objects.create(
                institution_id=inst_id,
                application_id=payload.application_id,
                round_name=payload.round_name.strip(),
                scheduled_at=payload.scheduled_at,
                panel_or_link=payload.panel_or_link.strip(),
            )
            return InterviewOut(
                id=iv.id,
                application_id=iv.application_id,
                round_name=iv.round_name,
                scheduled_at=iv.scheduled_at,
                panel_or_link=iv.panel_or_link,
                status=iv.status,
            )

    return await sync_to_async(_run)()


@placement_router.get("/reports/statistics", guards=[AllowAny()])
async def get_placement_statistics(
    actor: Annotated[AuthActor, Depends(require_permission("placement.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PlacementStatsOut:
    def _run() -> PlacementStatsOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            offers = PlacementOffer.objects.filter(institution_id=inst_id)
            aggs = offers.aggregate(avg=Avg("ctc_lpa"), mx=Max("ctc_lpa"), mn=Min("ctc_lpa"))
            return PlacementStatsOut(
                total_applications=DriveApplication.objects.filter(institution_id=inst_id).count(),
                total_offers=offers.count(),
                accepted_offers=offers.filter(accepted=True).count(),
                completed_internships=InternshipLog.objects.filter(
                    institution_id=inst_id, completed=True
                ).count(),
                avg_ctc_lpa=f"{(aggs['avg'] or 0):.2f}",
                max_ctc_lpa=f"{(aggs['mx'] or 0):.2f}",
                min_ctc_lpa=f"{(aggs['mn'] or 0):.2f}",
            )

    return await sync_to_async(_run)()
