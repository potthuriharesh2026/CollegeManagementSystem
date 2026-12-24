from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.alumni import services
from apps.alumni.schemas import (
    AlumniCreateIn,
    AlumniEventCreateIn,
    AlumniEventOut,
    AlumniOut,
    AlumniUpdateIn,
    DonationCreateIn,
    DonationOut,
    MentorshipCreateIn,
    MentorshipOut,
)
from apps.system.auth import AuthActor, require_permission

alumni_router = Router(prefix="/api/v1/alumni", tags=["alumni"])


@alumni_router.post("/profiles", status_code=201, guards=[AllowAny()])
async def create_profile(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.manage"))],
    payload: AlumniCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AlumniOut:
    return await sync_to_async(services.create_alumni_profile)(
        actor, payload, institution_id=institution_id
    )


@alumni_router.get("/profiles", guards=[AllowAny()])
async def list_profiles(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    graduation_year: Annotated[int | None, Query()] = None,
    willing_to_mentor: Annotated[bool | None, Query()] = None,
    programme_name: Annotated[str | None, Query()] = None,
) -> list[AlumniOut]:
    return await sync_to_async(services.list_alumni)(
        actor,
        institution_id=institution_id,
        graduation_year=graduation_year,
        willing_to_mentor=willing_to_mentor,
        programme_name=programme_name,
    )


@alumni_router.patch("/profiles/{profile_id}", guards=[AllowAny()])
async def update_profile(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.manage"))],
    profile_id: UUID,
    payload: AlumniUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AlumniOut:
    return await sync_to_async(services.update_alumni_profile)(
        actor, profile_id, payload, institution_id=institution_id
    )


@alumni_router.post("/mentorships", status_code=201, guards=[AllowAny()])
async def create_mentorship(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.manage"))],
    payload: MentorshipCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> MentorshipOut:
    return await sync_to_async(services.create_mentorship)(
        actor, payload, institution_id=institution_id
    )


@alumni_router.get("/mentorships", guards=[AllowAny()])
async def list_mentorships(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    alumni_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[MentorshipOut]:
    return await sync_to_async(services.list_mentorships)(
        actor,
        institution_id=institution_id,
        alumni_id=alumni_id,
        student_user_id=student_user_id,
        status=status,
    )


@alumni_router.post("/events", status_code=201, guards=[AllowAny()])
async def create_event(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.manage"))],
    payload: AlumniEventCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AlumniEventOut:
    return await sync_to_async(services.create_event)(actor, payload, institution_id=institution_id)


@alumni_router.get("/events", guards=[AllowAny()])
async def list_events(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[AlumniEventOut]:
    return await sync_to_async(services.list_events)(actor, institution_id=institution_id)


@alumni_router.post("/events/{event_id}/rsvp", guards=[AllowAny()])
async def rsvp_event(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.view"))],
    event_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AlumniEventOut:
    return await sync_to_async(services.rsvp_event)(actor, event_id, institution_id=institution_id)


@alumni_router.post("/donations", status_code=201, guards=[AllowAny()])
async def record_donation(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.manage"))],
    payload: DonationCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DonationOut:
    return await sync_to_async(services.record_donation)(
        actor, payload, institution_id=institution_id
    )


@alumni_router.get("/donations", guards=[AllowAny()])
async def list_donations(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    alumni_id: Annotated[UUID | None, Query()] = None,
) -> list[DonationOut]:
    return await sync_to_async(services.list_donations)(
        actor, institution_id=institution_id, alumni_id=alumni_id
    )
