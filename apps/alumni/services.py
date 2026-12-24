from __future__ import annotations

import uuid
from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError

from apps.alumni.models import AlumniDonation, AlumniEvent, AlumniMentorship, AlumniProfile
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
from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.system.auth import AuthActor, resolve_target_institution


def _alumni_out(a: AlumniProfile) -> AlumniOut:
    return AlumniOut(
        id=a.id,
        full_name=a.full_name,
        email=a.email,
        graduation_year=a.graduation_year,
        programme_name=a.programme_name,
        current_company=a.current_company,
        designation=a.designation,
        willing_to_mentor=a.willing_to_mentor,
    )


def _mentorship_out(m: AlumniMentorship) -> MentorshipOut:
    return MentorshipOut(
        id=m.id,
        alumni_id=m.alumni_id,
        student_user_id=m.student_user_id,
        topic=m.topic,
        status=m.status,
    )


def _event_out(e: AlumniEvent) -> AlumniEventOut:
    return AlumniEventOut(
        id=e.id,
        title=e.title,
        event_date=e.event_date,
        location=e.location,
        rsvp_count=e.rsvp_count,
    )


def _donation_out(d: AlumniDonation) -> DonationOut:
    return DonationOut(
        id=d.id,
        alumni_id=d.alumni_id,
        amount=float(d.amount),
        purpose=d.purpose,
        receipt_reference=d.receipt_reference,
        donated_at=d.donated_at,
    )


def create_alumni_profile(
    actor: AuthActor, payload: AlumniCreateIn, *, institution_id: UUID | None = None
) -> AlumniOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            a = AlumniProfile.objects.create(
                institution_id=inst_id,
                user_id=payload.user_id,
                full_name=payload.full_name.strip(),
                email=payload.email.strip().lower(),
                graduation_year=payload.graduation_year,
                programme_name=payload.programme_name.strip(),
                current_company=payload.current_company,
                designation=payload.designation,
                willing_to_mentor=payload.willing_to_mentor,
            )
            return _alumni_out(a)
    except IntegrityError as exc:
        raise ConflictError("Alumni profile already exists for this email") from exc


def list_alumni(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    graduation_year: int | None = None,
    willing_to_mentor: bool | None = None,
    programme_name: str | None = None,
) -> list[AlumniOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = AlumniProfile.objects.filter(institution_id=inst_id).order_by("-graduation_year")
        if graduation_year is not None:
            qs = qs.filter(graduation_year=graduation_year)
        if willing_to_mentor is not None:
            qs = qs.filter(willing_to_mentor=willing_to_mentor)
        if programme_name is not None:
            qs = qs.filter(programme_name__iexact=programme_name.strip())
        return [_alumni_out(a) for a in qs]


def update_alumni_profile(
    actor: AuthActor,
    profile_id: UUID,
    payload: AlumniUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> AlumniOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        a = (
            AlumniProfile.objects.select_for_update()
            .filter(institution_id=inst_id, id=profile_id)
            .first()
        )
        if a is None:
            raise NotFoundError("Alumni profile not found")
        if payload.current_company is not None:
            a.current_company = payload.current_company.strip()
        if payload.designation is not None:
            a.designation = payload.designation.strip()
        if payload.willing_to_mentor is not None:
            a.willing_to_mentor = payload.willing_to_mentor
        a.save(update_fields=["current_company", "designation", "willing_to_mentor", "updated_at"])
        return _alumni_out(a)


def create_mentorship(
    actor: AuthActor, payload: MentorshipCreateIn, *, institution_id: UUID | None = None
) -> MentorshipOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not AlumniProfile.objects.filter(institution_id=inst_id, id=payload.alumni_id).exists():
            raise NotFoundError("Alumni profile not found")
        m = AlumniMentorship.objects.create(
            institution_id=inst_id,
            alumni_id=payload.alumni_id,
            student_user_id=payload.student_user_id,
            topic=payload.topic.strip(),
        )
        return _mentorship_out(m)


def list_mentorships(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    alumni_id: UUID | None = None,
    student_user_id: UUID | None = None,
    status: str | None = None,
) -> list[MentorshipOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = AlumniMentorship.objects.filter(institution_id=inst_id).order_by("-created_at")
        if alumni_id is not None:
            qs = qs.filter(alumni_id=alumni_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_mentorship_out(m) for m in qs]


def create_event(
    actor: AuthActor, payload: AlumniEventCreateIn, *, institution_id: UUID | None = None
) -> AlumniEventOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        e = AlumniEvent.objects.create(
            institution_id=inst_id,
            title=payload.title.strip(),
            event_date=payload.event_date,
            location=payload.location,
        )
        return _event_out(e)


def list_events(actor: AuthActor, *, institution_id: UUID | None = None) -> list[AlumniEventOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        return [
            _event_out(e)
            for e in AlumniEvent.objects.filter(institution_id=inst_id).order_by("-event_date")
        ]


def rsvp_event(
    actor: AuthActor, event_id: UUID, *, institution_id: UUID | None = None
) -> AlumniEventOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        e = (
            AlumniEvent.objects.select_for_update()
            .filter(institution_id=inst_id, id=event_id)
            .first()
        )
        if e is None:
            raise NotFoundError("Alumni event not found")
        e.rsvp_count += 1
        e.save(update_fields=["rsvp_count", "updated_at"])
        return _event_out(e)


def record_donation(
    actor: AuthActor, payload: DonationCreateIn, *, institution_id: UUID | None = None
) -> DonationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    amt = Decimal(str(payload.amount))
    if amt <= 0:
        raise ValidationDomainError("Donation amount must be positive")
    with tenant_atomic(inst_id):
        if not AlumniProfile.objects.filter(institution_id=inst_id, id=payload.alumni_id).exists():
            raise NotFoundError("Alumni profile not found")
        d = AlumniDonation.objects.create(
            institution_id=inst_id,
            alumni_id=payload.alumni_id,
            amount=amt,
            purpose=payload.purpose.strip(),
            receipt_reference=f"ALUM-{uuid.uuid4().hex[:8].upper()}",
        )
        return _donation_out(d)


def list_donations(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    alumni_id: UUID | None = None,
) -> list[DonationOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = AlumniDonation.objects.filter(institution_id=inst_id).order_by("-donated_at")
        if alumni_id is not None:
            qs = qs.filter(alumni_id=alumni_id)
        return [_donation_out(d) for d in qs]
