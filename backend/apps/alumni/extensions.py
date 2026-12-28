from __future__ import annotations

from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django.db.models import Sum
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.alumni.api import alumni_router
from apps.alumni.models import (
    AlumniChapter,
    AlumniDonation,
    AlumniEvent,
    AlumniJobReferral,
    AlumniMentorship,
    AlumniProfile,
)
from apps.core.outbox import enqueue_outbox_event
from apps.core.rls import tenant_atomic
from apps.system.auth import AuthActor, require_permission, resolve_target_institution


class ReferralIn(msgspec.Struct):
    alumni_id: UUID
    company_name: str
    role_title: str
    application_url: str = ""
    notes: str = ""


class ReferralOut(msgspec.Struct):
    id: UUID
    alumni_id: UUID
    company_name: str
    role_title: str
    application_url: str
    is_open: bool


class ChapterIn(msgspec.Struct):
    code: str
    name: str
    city: str = ""
    coordinator_id: UUID | None = None
    member_count: int = 0


class ChapterOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    city: str
    member_count: int


class EngagementOut(msgspec.Struct):
    total_profiles: int
    total_mentors: int
    total_mentorships: int
    total_events: int
    total_referrals: int
    total_chapters: int
    total_donations_amount: str


@alumni_router.post("/referrals", status_code=201, guards=[AllowAny()])
async def create_job_referral(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.manage"))],
    payload: ReferralIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ReferralOut:
    def _run() -> ReferralOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            ref = AlumniJobReferral.objects.create(
                institution_id=inst_id,
                alumni_id=payload.alumni_id,
                company_name=payload.company_name.strip(),
                role_title=payload.role_title.strip(),
                application_url=payload.application_url.strip(),
                notes=payload.notes.strip(),
            )
            enqueue_outbox_event(
                institution_id=inst_id,
                event_type="alumni.referral.created",
                aggregate_type="AlumniJobReferral",
                aggregate_id=ref.id,
                payload={"company": ref.company_name, "role": ref.role_title},
            )
            return ReferralOut(
                id=ref.id,
                alumni_id=ref.alumni_id,
                company_name=ref.company_name,
                role_title=ref.role_title,
                application_url=ref.application_url,
                is_open=ref.is_open,
            )

    return await sync_to_async(_run)()


@alumni_router.get("/referrals", guards=[AllowAny()])
async def list_job_referrals(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[ReferralOut]:
    def _run() -> list[ReferralOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                ReferralOut(
                    id=r.id,
                    alumni_id=r.alumni_id,
                    company_name=r.company_name,
                    role_title=r.role_title,
                    application_url=r.application_url,
                    is_open=r.is_open,
                )
                for r in AlumniJobReferral.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@alumni_router.post("/chapters", status_code=201, guards=[AllowAny()])
async def create_chapter(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.manage"))],
    payload: ChapterIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ChapterOut:
    def _run() -> ChapterOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            ch = AlumniChapter.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                city=payload.city.strip(),
                coordinator_id=payload.coordinator_id,
                member_count=payload.member_count,
            )
            return ChapterOut(
                id=ch.id, code=ch.code, name=ch.name, city=ch.city, member_count=ch.member_count
            )

    return await sync_to_async(_run)()


@alumni_router.get("/reports/engagement", guards=[AllowAny()])
async def get_engagement_analytics(
    actor: Annotated[AuthActor, Depends(require_permission("alumni.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EngagementOut:
    def _run() -> EngagementOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            profs = AlumniProfile.objects.filter(institution_id=inst_id)
            d_sum = (
                AlumniDonation.objects.filter(institution_id=inst_id).aggregate(s=Sum("amount"))["s"]
                or 0
            )
            return EngagementOut(
                total_profiles=profs.count(),
                total_mentors=profs.filter(willing_to_mentor=True).count(),
                total_mentorships=AlumniMentorship.objects.filter(institution_id=inst_id).count(),
                total_events=AlumniEvent.objects.filter(institution_id=inst_id).count(),
                total_referrals=AlumniJobReferral.objects.filter(institution_id=inst_id).count(),
                total_chapters=AlumniChapter.objects.filter(institution_id=inst_id).count(),
                total_donations_amount=f"{d_sum:.2f}",
            )

    return await sync_to_async(_run)()
