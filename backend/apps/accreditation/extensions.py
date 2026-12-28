from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.accreditation.api import accred_router
from apps.accreditation.models import AccreditationCycle, ActionTakenReport
from apps.admission.models import StudentRecord
from apps.core.rls import tenant_atomic
from apps.hr.models import Employee
from apps.placement.models import PlacementOffer
from apps.research.models import PatentRecord, Publication
from apps.system.auth import AuthActor, require_permission, resolve_target_institution


class AtrIn(msgspec.Struct):
    cycle_id: UUID
    finding_summary: str
    source: str = "STUDENT_FEEDBACK"
    action_taken: str = ""
    target_date: date | None = None


class AtrOut(msgspec.Struct):
    id: UUID
    cycle_id: UUID
    source: str
    finding_summary: str
    action_taken: str
    status: str
    target_date: date | None


class InstitutionStatsOut(msgspec.Struct):
    total_students: int
    total_employees: int
    total_placement_offers: int
    total_publications: int
    total_patents: int
    total_cycles: int
    total_atrs: int


@accred_router.post("/action-taken-reports", status_code=201, guards=[AllowAny()])
async def create_atr(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.manage"))],
    payload: AtrIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AtrOut:
    def _run() -> AtrOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            atr = ActionTakenReport.objects.create(
                institution_id=inst_id,
                cycle_id=payload.cycle_id,
                source=payload.source.strip().upper(),
                finding_summary=payload.finding_summary.strip(),
                action_taken=payload.action_taken.strip(),
                owner_user_id=actor.user_id,
                target_date=payload.target_date,
            )
            return AtrOut(
                id=atr.id,
                cycle_id=atr.cycle_id,
                source=atr.source,
                finding_summary=atr.finding_summary,
                action_taken=atr.action_taken,
                status=atr.status,
                target_date=atr.target_date,
            )

    return await sync_to_async(_run)()


@accred_router.get("/action-taken-reports", guards=[AllowAny()])
async def list_atrs(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[AtrOut]:
    def _run() -> list[AtrOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                AtrOut(
                    id=a.id,
                    cycle_id=a.cycle_id,
                    source=a.source,
                    finding_summary=a.finding_summary,
                    action_taken=a.action_taken,
                    status=a.status,
                    target_date=a.target_date,
                )
                for a in ActionTakenReport.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@accred_router.get("/reports/institutional-stats", guards=[AllowAny()])
async def get_institutional_stats(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> InstitutionStatsOut:
    def _run() -> InstitutionStatsOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return InstitutionStatsOut(
                total_students=StudentRecord.objects.filter(institution_id=inst_id).count(),
                total_employees=Employee.objects.filter(institution_id=inst_id).count(),
                total_placement_offers=PlacementOffer.objects.filter(
                    institution_id=inst_id
                ).count(),
                total_publications=Publication.objects.filter(institution_id=inst_id).count(),
                total_patents=PatentRecord.objects.filter(institution_id=inst_id).count(),
                total_cycles=AccreditationCycle.objects.filter(institution_id=inst_id).count(),
                total_atrs=ActionTakenReport.objects.filter(institution_id=inst_id).count(),
            )

    return await sync_to_async(_run)()
