from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django.db.models import Sum
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.core.rls import tenant_atomic
from apps.research.api import research_router
from apps.research.models import (
    PatentRecord,
    PhdScholar,
    Publication,
    ResearchEvent,
    ResearchGrant,
    ResearchProject,
)
from apps.system.auth import AuthActor, require_permission, resolve_target_institution


class ProjectIn(msgspec.Struct):
    project_code: str
    title: str
    principal_investigator_id: UUID
    start_date: date
    end_date: date | None = None
    department_id: UUID | None = None
    grant_id: UUID | None = None


class ProjectOut(msgspec.Struct):
    id: UUID
    project_code: str
    title: str
    principal_investigator_id: UUID
    status: str


class EventIn(msgspec.Struct):
    title: str
    event_date: date
    event_type: str = "CONFERENCE"
    venue: str = ""
    participant_count: int = 0


class EventOut(msgspec.Struct):
    id: UUID
    title: str
    event_type: str
    event_date: date
    venue: str
    participant_count: int


class ResearchPerfOut(msgspec.Struct):
    total_projects: int
    total_grants: int
    total_sanctioned_amount: str
    total_utilized_amount: str
    total_publications: int
    total_patents: int
    total_phd_scholars: int
    total_events: int


@research_router.post("/projects", status_code=201, guards=[AllowAny()])
async def create_project(
    actor: Annotated[AuthActor, Depends(require_permission("research.manage"))],
    payload: ProjectIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ProjectOut:
    def _run() -> ProjectOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            p = ResearchProject.objects.create(
                institution_id=inst_id,
                project_code=payload.project_code.strip(),
                title=payload.title.strip(),
                department_id=payload.department_id,
                principal_investigator_id=payload.principal_investigator_id,
                grant_id=payload.grant_id,
                start_date=payload.start_date,
                end_date=payload.end_date,
            )
            return ProjectOut(
                id=p.id,
                project_code=p.project_code,
                title=p.title,
                principal_investigator_id=p.principal_investigator_id,
                status=p.status,
            )

    return await sync_to_async(_run)()


@research_router.get("/projects", guards=[AllowAny()])
async def list_projects(
    actor: Annotated[AuthActor, Depends(require_permission("research.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[ProjectOut]:
    def _run() -> list[ProjectOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                ProjectOut(
                    id=p.id,
                    project_code=p.project_code,
                    title=p.title,
                    principal_investigator_id=p.principal_investigator_id,
                    status=p.status,
                )
                for p in ResearchProject.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@research_router.post("/events", status_code=201, guards=[AllowAny()])
async def create_research_event(
    actor: Annotated[AuthActor, Depends(require_permission("research.manage"))],
    payload: EventIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EventOut:
    def _run() -> EventOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            ev = ResearchEvent.objects.create(
                institution_id=inst_id,
                title=payload.title.strip(),
                event_type=payload.event_type.strip().upper(),
                event_date=payload.event_date,
                venue=payload.venue.strip(),
                organizer_user_id=actor.user_id,
                participant_count=payload.participant_count,
            )
            return EventOut(
                id=ev.id,
                title=ev.title,
                event_type=ev.event_type,
                event_date=ev.event_date,
                venue=ev.venue,
                participant_count=ev.participant_count,
            )

    return await sync_to_async(_run)()


@research_router.get("/reports/performance", guards=[AllowAny()])
async def get_research_performance(
    actor: Annotated[AuthActor, Depends(require_permission("research.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ResearchPerfOut:
    def _run() -> ResearchPerfOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            grants = ResearchGrant.objects.filter(institution_id=inst_id)
            aggs = grants.aggregate(s=Sum("sanctioned_amount"), u=Sum("utilized_amount"))
            return ResearchPerfOut(
                total_projects=ResearchProject.objects.filter(institution_id=inst_id).count(),
                total_grants=grants.count(),
                total_sanctioned_amount=f"{(aggs['s'] or 0):.2f}",
                total_utilized_amount=f"{(aggs['u'] or 0):.2f}",
                total_publications=Publication.objects.filter(institution_id=inst_id).count(),
                total_patents=PatentRecord.objects.filter(institution_id=inst_id).count(),
                total_phd_scholars=PhdScholar.objects.filter(institution_id=inst_id).count(),
                total_events=ResearchEvent.objects.filter(institution_id=inst_id).count(),
            )

    return await sync_to_async(_run)()
