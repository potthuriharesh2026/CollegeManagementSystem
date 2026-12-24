from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.accreditation import services
from apps.accreditation.schemas import (
    AccredCycleCreateIn,
    AccredCycleOut,
    AccredCycleSummaryOut,
    AccredCycleUpdateIn,
    AuditReportGenerateIn,
    AuditReportOut,
    EvidenceLinkIn,
    EvidenceOut,
    MetricCreateIn,
    MetricOut,
)
from apps.system.auth import AuthActor, require_permission

accred_router = Router(prefix="/api/v1/accreditation", tags=["accreditation"])


@accred_router.post("/cycles", status_code=201, guards=[AllowAny()])
async def create_cycle(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.manage"))],
    payload: AccredCycleCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AccredCycleOut:
    return await sync_to_async(services.create_cycle)(actor, payload, institution_id=institution_id)


@accred_router.get("/cycles", guards=[AllowAny()])
async def list_cycles(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    framework: Annotated[str | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[AccredCycleOut]:
    return await sync_to_async(services.list_cycles)(
        actor, institution_id=institution_id, framework=framework, status=status
    )


@accred_router.patch("/cycles/{cycle_id}", guards=[AllowAny()])
async def update_cycle(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.manage"))],
    cycle_id: UUID,
    payload: AccredCycleUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AccredCycleOut:
    return await sync_to_async(services.update_cycle)(
        actor, cycle_id, payload, institution_id=institution_id
    )


@accred_router.get("/cycles/{cycle_id}/summary", guards=[AllowAny()])
async def get_cycle_summary(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.view"))],
    cycle_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AccredCycleSummaryOut:
    return await sync_to_async(services.get_cycle_summary)(
        actor, cycle_id, institution_id=institution_id
    )


@accred_router.post("/metrics", status_code=201, guards=[AllowAny()])
async def add_metric(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.manage"))],
    payload: MetricCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> MetricOut:
    return await sync_to_async(services.add_metric)(actor, payload, institution_id=institution_id)


@accred_router.get("/metrics", guards=[AllowAny()])
async def list_metrics(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    cycle_id: Annotated[UUID | None, Query()] = None,
) -> list[MetricOut]:
    return await sync_to_async(services.list_metrics)(
        actor, institution_id=institution_id, cycle_id=cycle_id
    )


@accred_router.post("/evidence", status_code=201, guards=[AllowAny()])
async def link_evidence(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.manage"))],
    payload: EvidenceLinkIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EvidenceOut:
    return await sync_to_async(services.link_evidence)(
        actor, payload, institution_id=institution_id
    )


@accred_router.get("/evidence", guards=[AllowAny()])
async def list_evidence(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    metric_id: Annotated[UUID | None, Query()] = None,
    verified: Annotated[bool | None, Query()] = None,
) -> list[EvidenceOut]:
    return await sync_to_async(services.list_evidence)(
        actor, institution_id=institution_id, metric_id=metric_id, verified=verified
    )


@accred_router.post("/iqac-reports", status_code=201, guards=[AllowAny()])
async def generate_iqac_report(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.manage"))],
    payload: AuditReportGenerateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AuditReportOut:
    return await sync_to_async(services.generate_iqac_report)(
        actor, payload, institution_id=institution_id
    )


@accred_router.get("/iqac-reports", guards=[AllowAny()])
async def list_iqac_reports(
    actor: Annotated[AuthActor, Depends(require_permission("accreditation.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    cycle_id: Annotated[UUID | None, Query()] = None,
) -> list[AuditReportOut]:
    return await sync_to_async(services.list_iqac_reports)(
        actor, institution_id=institution_id, cycle_id=cycle_id
    )
