from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.placement import services
from apps.placement.schemas import (
    DriveApplyIn,
    DriveAppOut,
    DriveAppStatusIn,
    DriveCreateIn,
    DriveOut,
    DriveUpdateIn,
    EmployerCreateIn,
    EmployerOut,
    EmployerUpdateIn,
    InternshipCreateIn,
    InternshipOut,
    OfferIssueIn,
    OfferOut,
)
from apps.system.auth import AuthActor, require_permission

placement_router = Router(prefix="/api/v1/placement", tags=["placement"])


@placement_router.post("/employers", status_code=201, guards=[AllowAny()])
async def create_employer(
    actor: Annotated[AuthActor, Depends(require_permission("placement.manage"))],
    payload: EmployerCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EmployerOut:
    return await sync_to_async(services.create_employer)(
        actor, payload, institution_id=institution_id
    )


@placement_router.get("/employers", guards=[AllowAny()])
async def list_employers(
    actor: Annotated[AuthActor, Depends(require_permission("placement.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    industry: Annotated[str | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
) -> list[EmployerOut]:
    return await sync_to_async(services.list_employers)(
        actor, institution_id=institution_id, industry=industry, is_active=is_active
    )


@placement_router.patch("/employers/{employer_id}", guards=[AllowAny()])
async def update_employer(
    actor: Annotated[AuthActor, Depends(require_permission("placement.manage"))],
    employer_id: UUID,
    payload: EmployerUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EmployerOut:
    return await sync_to_async(services.update_employer)(
        actor, employer_id, payload, institution_id=institution_id
    )


@placement_router.post("/drives", status_code=201, guards=[AllowAny()])
async def create_drive(
    actor: Annotated[AuthActor, Depends(require_permission("placement.manage"))],
    payload: DriveCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DriveOut:
    return await sync_to_async(services.create_drive)(actor, payload, institution_id=institution_id)


@placement_router.get("/drives", guards=[AllowAny()])
async def list_drives(
    actor: Annotated[AuthActor, Depends(require_permission("placement.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    employer_id: Annotated[UUID | None, Query()] = None,
    drive_type: Annotated[str | None, Query()] = None,
    is_open: Annotated[bool | None, Query()] = None,
) -> list[DriveOut]:
    return await sync_to_async(services.list_drives)(
        actor,
        institution_id=institution_id,
        employer_id=employer_id,
        drive_type=drive_type,
        is_open=is_open,
    )


@placement_router.patch("/drives/{drive_id}", guards=[AllowAny()])
async def update_drive(
    actor: Annotated[AuthActor, Depends(require_permission("placement.manage"))],
    drive_id: UUID,
    payload: DriveUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DriveOut:
    return await sync_to_async(services.update_drive)(
        actor, drive_id, payload, institution_id=institution_id
    )


@placement_router.post("/drives/{drive_id}/apply", status_code=201, guards=[AllowAny()])
async def apply_drive(
    actor: Annotated[AuthActor, Depends(require_permission("placement.view"))],
    drive_id: UUID,
    payload: DriveApplyIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DriveAppOut:
    return await sync_to_async(services.apply_drive)(
        actor, drive_id, payload, institution_id=institution_id
    )


@placement_router.get("/applications", guards=[AllowAny()])
async def list_applications(
    actor: Annotated[AuthActor, Depends(require_permission("placement.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    drive_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[DriveAppOut]:
    return await sync_to_async(services.list_applications)(
        actor,
        institution_id=institution_id,
        drive_id=drive_id,
        student_user_id=student_user_id,
        status=status,
    )


@placement_router.patch("/applications/{application_id}/status", guards=[AllowAny()])
async def update_application_status(
    actor: Annotated[AuthActor, Depends(require_permission("placement.manage"))],
    application_id: UUID,
    payload: DriveAppStatusIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DriveAppOut:
    return await sync_to_async(services.update_application_status)(
        actor, application_id, payload, institution_id=institution_id
    )


@placement_router.post("/offers", status_code=201, guards=[AllowAny()])
async def issue_offer(
    actor: Annotated[AuthActor, Depends(require_permission("placement.manage"))],
    payload: OfferIssueIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> OfferOut:
    return await sync_to_async(services.issue_offer)(actor, payload, institution_id=institution_id)


@placement_router.get("/offers", guards=[AllowAny()])
async def list_offers(
    actor: Annotated[AuthActor, Depends(require_permission("placement.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    application_id: Annotated[UUID | None, Query()] = None,
    accepted: Annotated[bool | None, Query()] = None,
) -> list[OfferOut]:
    return await sync_to_async(services.list_offers)(
        actor, institution_id=institution_id, application_id=application_id, accepted=accepted
    )


@placement_router.post("/offers/{offer_id}/accept", guards=[AllowAny()])
async def accept_offer(
    actor: Annotated[AuthActor, Depends(require_permission("placement.view"))],
    offer_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> OfferOut:
    return await sync_to_async(services.accept_offer)(
        actor, offer_id, institution_id=institution_id
    )


@placement_router.post("/internships", status_code=201, guards=[AllowAny()])
async def log_internship(
    actor: Annotated[AuthActor, Depends(require_permission("placement.manage"))],
    payload: InternshipCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> InternshipOut:
    return await sync_to_async(services.log_internship)(
        actor, payload, institution_id=institution_id
    )


@placement_router.get("/internships", guards=[AllowAny()])
async def list_internships(
    actor: Annotated[AuthActor, Depends(require_permission("placement.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    employer_id: Annotated[UUID | None, Query()] = None,
    completed: Annotated[bool | None, Query()] = None,
) -> list[InternshipOut]:
    return await sync_to_async(services.list_internships)(
        actor,
        institution_id=institution_id,
        student_user_id=student_user_id,
        employer_id=employer_id,
        completed=completed,
    )


@placement_router.post("/internships/{internship_id}/complete", guards=[AllowAny()])
async def complete_internship(
    actor: Annotated[AuthActor, Depends(require_permission("placement.manage"))],
    internship_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> InternshipOut:
    return await sync_to_async(services.complete_internship)(
        actor, internship_id, institution_id=institution_id
    )
