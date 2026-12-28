from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError
from django.utils import timezone

from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.outbox import enqueue_outbox_event
from apps.core.rls import tenant_atomic
from apps.placement.models import (
    DriveApplication,
    Employer,
    InternshipLog,
    PlacementDrive,
    PlacementOffer,
)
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
from apps.system.auth import AuthActor, assert_self_or_manage, resolve_target_institution


def _employer_out(emp: Employer) -> EmployerOut:
    return EmployerOut(
        id=emp.id,
        code=emp.code,
        name=emp.name,
        industry=emp.industry,
        contact_email=emp.contact_email,
        is_active=emp.is_active,
    )


def _drive_out(drv: PlacementDrive) -> DriveOut:
    return DriveOut(
        id=drv.id,
        employer_id=drv.employer_id,
        title=drv.title,
        drive_type=drv.drive_type,
        min_cgpa=float(drv.min_cgpa),
        ctc_lpa=float(drv.ctc_lpa),
        drive_date=drv.drive_date,
        is_open=drv.is_open,
    )


def _app_out(app: DriveApplication) -> DriveAppOut:
    return DriveAppOut(
        id=app.id,
        drive_id=app.drive_id,
        student_user_id=app.student_user_id,
        cgpa_snapshot=float(app.cgpa_snapshot),
        status=app.status,
    )


def _offer_out(offer: PlacementOffer) -> OfferOut:
    return OfferOut(
        id=offer.id,
        application_id=offer.application_id,
        role_title=offer.role_title,
        ctc_lpa=float(offer.ctc_lpa),
        accepted=offer.accepted,
    )


def _intern_out(intern: InternshipLog) -> InternshipOut:
    return InternshipOut(
        id=intern.id,
        student_user_id=intern.student_user_id,
        employer_id=intern.employer_id,
        role_title=intern.role_title,
        start_date=intern.start_date,
        end_date=intern.end_date,
        stipend_monthly=float(intern.stipend_monthly),
        completed=intern.completed,
    )


def create_employer(
    actor: AuthActor, payload: EmployerCreateIn, *, institution_id: UUID | None = None
) -> EmployerOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            emp = Employer.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                industry=payload.industry,
                contact_email=payload.contact_email.strip().lower(),
            )
            return _employer_out(emp)
    except IntegrityError as exc:
        raise ConflictError("Employer code already exists") from exc


def list_employers(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    industry: str | None = None,
    is_active: bool | None = None,
) -> list[EmployerOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = Employer.objects.filter(institution_id=inst_id).order_by("name")
        if industry is not None:
            qs = qs.filter(industry__iexact=industry.strip())
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return [_employer_out(e) for e in qs]


def update_employer(
    actor: AuthActor,
    employer_id: UUID,
    payload: EmployerUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> EmployerOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        emp = (
            Employer.objects.select_for_update()
            .filter(institution_id=inst_id, id=employer_id)
            .first()
        )
        if emp is None:
            raise NotFoundError("Employer not found")
        if payload.name is not None:
            emp.name = payload.name.strip()
        if payload.industry is not None:
            emp.industry = payload.industry.strip()
        if payload.contact_email is not None:
            emp.contact_email = payload.contact_email.strip().lower()
        if payload.is_active is not None:
            emp.is_active = payload.is_active
        emp.save(update_fields=["name", "industry", "contact_email", "is_active", "updated_at"])
        return _employer_out(emp)


def create_drive(
    actor: AuthActor, payload: DriveCreateIn, *, institution_id: UUID | None = None
) -> DriveOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.drive_type not in PlacementDrive.DriveType.values:
        raise ValidationDomainError(f"Invalid drive_type: {payload.drive_type}")
    with tenant_atomic(inst_id):
        if not Employer.objects.filter(institution_id=inst_id, id=payload.employer_id).exists():
            raise NotFoundError("Employer not found")
        drv = PlacementDrive.objects.create(
            institution_id=inst_id,
            employer_id=payload.employer_id,
            title=payload.title.strip(),
            drive_type=payload.drive_type,
            min_cgpa=Decimal(str(payload.min_cgpa)),
            ctc_lpa=Decimal(str(payload.ctc_lpa)),
            drive_date=payload.drive_date,
        )
        return _drive_out(drv)


def list_drives(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    employer_id: UUID | None = None,
    drive_type: str | None = None,
    is_open: bool | None = None,
) -> list[DriveOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = PlacementDrive.objects.filter(institution_id=inst_id).order_by("-drive_date")
        if employer_id is not None:
            qs = qs.filter(employer_id=employer_id)
        if drive_type is not None:
            qs = qs.filter(drive_type=drive_type)
        if is_open is not None:
            qs = qs.filter(is_open=is_open)
        return [_drive_out(d) for d in qs]


def update_drive(
    actor: AuthActor,
    drive_id: UUID,
    payload: DriveUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> DriveOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        drv = (
            PlacementDrive.objects.select_for_update()
            .filter(institution_id=inst_id, id=drive_id)
            .first()
        )
        if drv is None:
            raise NotFoundError("Placement drive not found")
        if payload.min_cgpa is not None:
            drv.min_cgpa = Decimal(str(payload.min_cgpa))
        if payload.ctc_lpa is not None:
            drv.ctc_lpa = Decimal(str(payload.ctc_lpa))
        if payload.is_open is not None:
            drv.is_open = payload.is_open
        drv.save(update_fields=["min_cgpa", "ctc_lpa", "is_open", "updated_at"])
        return _drive_out(drv)


def apply_drive(
    actor: AuthActor,
    drive_id: UUID,
    payload: DriveApplyIn,
    *,
    institution_id: UUID | None = None,
) -> DriveAppOut:
    inst_id = resolve_target_institution(actor, institution_id)
    assert_self_or_manage(
        actor, payload.student_user_id, "placement.manage", label="drive application"
    )
    cgpa = Decimal(str(payload.cgpa))
    try:
        with tenant_atomic(inst_id):
            drv = PlacementDrive.objects.filter(
                institution_id=inst_id, id=drive_id, is_open=True
            ).first()
            if drv is None:
                raise NotFoundError("Open placement drive not found")
            if cgpa < drv.min_cgpa:
                raise ValidationDomainError(
                    f"CGPA {cgpa} does not meet minimum requirement {drv.min_cgpa}"
                )
            app = DriveApplication.objects.create(
                institution_id=inst_id,
                drive=drv,
                student_user_id=payload.student_user_id,
                cgpa_snapshot=cgpa,
            )
            return _app_out(app)
    except IntegrityError as exc:
        raise ConflictError("Student has already applied to this drive") from exc


def list_applications(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    drive_id: UUID | None = None,
    student_user_id: UUID | None = None,
    status: str | None = None,
) -> list[DriveAppOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = DriveApplication.objects.filter(institution_id=inst_id).order_by("-created_at")
        if drive_id is not None:
            qs = qs.filter(drive_id=drive_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_app_out(a) for a in qs]


def update_application_status(
    actor: AuthActor,
    application_id: UUID,
    payload: DriveAppStatusIn,
    *,
    institution_id: UUID | None = None,
) -> DriveAppOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in {
        DriveApplication.Status.SHORTLISTED,
        DriveApplication.Status.REJECTED,
    }:
        raise ValidationDomainError(f"Invalid application status transition: {payload.status}")
    with tenant_atomic(inst_id):
        app = (
            DriveApplication.objects.select_for_update()
            .filter(institution_id=inst_id, id=application_id)
            .first()
        )
        if app is None:
            raise NotFoundError("Drive application not found")
        if app.status == DriveApplication.Status.ACCEPTED:
            raise ConflictError("Cannot modify already accepted application")
        app.status = payload.status
        app.save(update_fields=["status", "updated_at"])
        return _app_out(app)


def issue_offer(
    actor: AuthActor, payload: OfferIssueIn, *, institution_id: UUID | None = None
) -> OfferOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        app = DriveApplication.objects.filter(
            institution_id=inst_id, id=payload.application_id
        ).first()
        if app is None:
            raise NotFoundError("Drive application not found")
        offer = PlacementOffer.objects.create(
            institution_id=inst_id,
            application=app,
            role_title=payload.role_title.strip(),
            ctc_lpa=Decimal(str(payload.ctc_lpa)),
            joining_date=payload.joining_date,
        )
        app.status = DriveApplication.Status.OFFERED
        app.save(update_fields=["status", "updated_at"])
        enqueue_outbox_event(
            institution_id=inst_id,
            event_type="placement.offer.issued",
            aggregate_type="PlacementOffer",
            aggregate_id=offer.id,
            payload={"role_title": offer.role_title, "ctc_lpa": str(offer.ctc_lpa)},
        )
        return _offer_out(offer)


def list_offers(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    application_id: UUID | None = None,
    accepted: bool | None = None,
) -> list[OfferOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = PlacementOffer.objects.filter(institution_id=inst_id).order_by("-created_at")
        if application_id is not None:
            qs = qs.filter(application_id=application_id)
        if accepted is not None:
            qs = qs.filter(accepted=accepted)
        return [_offer_out(o) for o in qs]


def accept_offer(
    actor: AuthActor, offer_id: UUID, *, institution_id: UUID | None = None
) -> OfferOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        offer = (
            PlacementOffer.objects.select_related("application")
            .filter(institution_id=inst_id, id=offer_id)
            .first()
        )
        if offer is None:
            raise NotFoundError("Offer not found")
        assert_self_or_manage(
            actor, offer.application.student_user_id, "placement.manage", label="placement offer"
        )
        offer.accepted = True
        offer.accepted_at = timezone.now()
        offer.save(update_fields=["accepted", "accepted_at", "updated_at"])
        offer.application.status = DriveApplication.Status.ACCEPTED
        offer.application.save(update_fields=["status", "updated_at"])
        return _offer_out(offer)


def log_internship(
    actor: AuthActor, payload: InternshipCreateIn, *, institution_id: UUID | None = None
) -> InternshipOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        intern = InternshipLog.objects.create(
            institution_id=inst_id,
            student_user_id=payload.student_user_id,
            employer_id=payload.employer_id,
            role_title=payload.role_title.strip(),
            start_date=payload.start_date,
            end_date=payload.end_date,
            stipend_monthly=Decimal(str(payload.stipend_monthly)),
        )
        return _intern_out(intern)


def list_internships(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    student_user_id: UUID | None = None,
    employer_id: UUID | None = None,
    completed: bool | None = None,
) -> list[InternshipOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = InternshipLog.objects.filter(institution_id=inst_id).order_by("-start_date")
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if employer_id is not None:
            qs = qs.filter(employer_id=employer_id)
        if completed is not None:
            qs = qs.filter(completed=completed)
        return [_intern_out(i) for i in qs]


def complete_internship(
    actor: AuthActor, internship_id: UUID, *, institution_id: UUID | None = None
) -> InternshipOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        intern = (
            InternshipLog.objects.select_for_update()
            .filter(institution_id=inst_id, id=internship_id)
            .first()
        )
        if intern is None:
            raise NotFoundError("Internship log not found")
        intern.completed = True
        intern.save(update_fields=["completed", "updated_at"])
        return _intern_out(intern)
