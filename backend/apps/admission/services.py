from __future__ import annotations

import secrets
import uuid
from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError
from django.db.models import Q
from django.utils import timezone

from apps.admission.models import (
    AdmissionApplication,
    AdmissionCycle,
    AdmissionEnquiry,
    AdmissionOffer,
    DocumentVerification,
    EntranceExamScore,
    SeatMatrix,
    StudentGuardian,
    StudentRecord,
)
from apps.admission.schemas import (
    ApplicationCreateIn,
    ApplicationDetailOut,
    ApplicationOut,
    ApplicationPageOut,
    ApplicationUpdateIn,
    CycleCreateIn,
    CycleOut,
    CycleUpdateIn,
    DocVerifyIn,
    DocVerifyOut,
    EnquiryConvertIn,
    EnquiryCreateIn,
    EnquiryOut,
    EnquiryPageOut,
    EnquiryUpdateIn,
    EnrolIn,
    EntranceScoreIn,
    EntranceScoreOut,
    GuardianCreateIn,
    GuardianOut,
    GuardianUpdateIn,
    MeritGenerateIn,
    OfferCreateIn,
    OfferOut,
    OfferRespondIn,
    SeatMatrixOut,
    SeatMatrixUpsertIn,
    StudentDetailOut,
    StudentOut,
    StudentPageOut,
    StudentPromoteIn,
    StudentUpdateIn,
)
from apps.core.errors import ConflictError, ForbiddenError, NotFoundError, ValidationDomainError
from apps.core.outbox import enqueue_outbox_event
from apps.core.pagination import build_page_meta
from apps.core.rls import tenant_atomic
from apps.system.audit import record_audit
from apps.system.auth import AuthActor, resolve_target_institution
from apps.system.models import User


def _to_cycle_out(c: AdmissionCycle) -> CycleOut:
    return CycleOut(
        id=c.id,
        code=c.code,
        name=c.name,
        academic_year_id=c.academic_year_id,
        start_date=c.start_date,
        end_date=c.end_date,
        is_active=c.is_active,
    )


def _to_seat_out(s: SeatMatrix) -> SeatMatrixOut:
    return SeatMatrixOut(
        id=s.id,
        cycle_id=s.cycle_id,
        programme_id=s.programme_id,
        category=s.category,
        total_seats=s.total_seats,
        filled_seats=s.filled_seats,
        available_seats=max(0, s.total_seats - s.filled_seats),
    )


def _to_enquiry_out(e: AdmissionEnquiry) -> EnquiryOut:
    return EnquiryOut(
        id=e.id,
        cycle_id=e.cycle_id,
        programme_id=e.programme_id,
        applicant_name=e.applicant_name,
        email=e.email,
        phone=e.phone,
        source=e.source,
        status=e.status,
        notes=e.notes,
        created_at=e.created_at,
    )


def _to_app_out(a: AdmissionApplication) -> ApplicationOut:
    return ApplicationOut(
        id=a.id,
        application_number=a.application_number,
        cycle_id=a.cycle_id,
        programme_id=a.programme_id,
        applicant_name=a.applicant_name,
        email=a.email,
        phone=a.phone,
        category=a.category,
        qualifying_score=float(a.qualifying_score),
        entrance_score=float(a.entrance_score),
        merit_rank=a.merit_rank,
        status=a.status,
        created_at=a.created_at,
    )


def _to_verify_out(v: DocumentVerification) -> DocVerifyOut:
    return DocVerifyOut(
        id=v.id,
        application_id=v.application_id,
        document_id=v.document_id,
        document_type=v.document_type,
        status=v.status,
        remarks=v.remarks,
        verified_at=v.verified_at,
    )


def _to_offer_out(o: AdmissionOffer) -> OfferOut:
    return OfferOut(
        id=o.id,
        application_id=o.application_id,
        offer_number=o.offer_number,
        status=o.status,
        offered_at=o.offered_at,
        expires_at=o.expires_at,
        remarks=o.remarks,
    )


def _to_student_out(s: StudentRecord) -> StudentOut:
    return StudentOut(
        id=s.id,
        institution_id=s.institution_id,
        admission_number=s.admission_number,
        roll_number=s.roll_number,
        full_name=s.full_name,
        email=s.email,
        phone=s.phone,
        programme_id=s.programme_id,
        campus_id=s.campus_id,
        department_id=s.department_id,
        admission_year=s.admission_year,
        current_semester=s.current_semester,
        status=s.status,
        user_id=s.user_id,
    )


def _to_guardian_out(g: StudentGuardian) -> GuardianOut:
    return GuardianOut(
        id=g.id,
        student_id=g.student_id,
        name=g.name,
        relation=g.relation,
        phone=g.phone,
        email=g.email,
        is_primary=g.is_primary,
    )


# --- Cycles ---
def create_cycle(
    actor: AuthActor, payload: CycleCreateIn, *, institution_id: UUID | None = None
) -> CycleOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.end_date < payload.start_date:
        raise ValidationDomainError("end_date cannot be before start_date")
    try:
        with tenant_atomic(inst_id):
            c = AdmissionCycle.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                academic_year_id=payload.academic_year_id,
                start_date=payload.start_date,
                end_date=payload.end_date,
            )
            return _to_cycle_out(c)
    except IntegrityError as exc:
        raise ConflictError("Admission cycle code already exists") from exc


def list_cycles(
    actor: AuthActor, *, institution_id: UUID | None = None, is_active: bool | None = None
) -> list[CycleOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = AdmissionCycle.objects.filter(institution_id=inst_id).order_by("-start_date")
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return [_to_cycle_out(c) for c in qs]


def get_cycle(actor: AuthActor, cycle_id: UUID, *, institution_id: UUID | None = None) -> CycleOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        c = AdmissionCycle.objects.filter(institution_id=inst_id, id=cycle_id).first()
        if c is None:
            raise NotFoundError("Admission cycle not found")
        return _to_cycle_out(c)


def update_cycle(
    actor: AuthActor,
    cycle_id: UUID,
    payload: CycleUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> CycleOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        c = AdmissionCycle.objects.filter(institution_id=inst_id, id=cycle_id).first()
        if c is None:
            raise NotFoundError("Admission cycle not found")
        if payload.name is not None:
            c.name = payload.name.strip()
        if payload.start_date is not None:
            c.start_date = payload.start_date
        if payload.end_date is not None:
            c.end_date = payload.end_date
        if payload.is_active is not None:
            c.is_active = payload.is_active
        if c.end_date < c.start_date:
            raise ValidationDomainError("end_date cannot be before start_date")
        c.save()
        return _to_cycle_out(c)


# --- Seat Matrix ---
def upsert_seat_matrix(
    actor: AuthActor, payload: SeatMatrixUpsertIn, *, institution_id: UUID | None = None
) -> SeatMatrixOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.total_seats < 0:
        raise ValidationDomainError("total_seats must be >= 0")
    with tenant_atomic(inst_id):
        if not AdmissionCycle.objects.filter(institution_id=inst_id, id=payload.cycle_id).exists():
            raise NotFoundError("Admission cycle not found")
        sm, _ = SeatMatrix.objects.update_or_create(
            institution_id=inst_id,
            cycle_id=payload.cycle_id,
            programme_id=payload.programme_id,
            category=payload.category.strip().upper(),
            defaults={"total_seats": payload.total_seats},
        )
        if sm.filled_seats > sm.total_seats:
            raise ConflictError("total_seats cannot be less than already filled_seats")
        return _to_seat_out(sm)


def list_seat_matrix(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    cycle_id: UUID | None = None,
    programme_id: UUID | None = None,
) -> list[SeatMatrixOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = SeatMatrix.objects.filter(institution_id=inst_id)
        if cycle_id is not None:
            qs = qs.filter(cycle_id=cycle_id)
        if programme_id is not None:
            qs = qs.filter(programme_id=programme_id)
        return [_to_seat_out(s) for s in qs]


# --- Enquiries ---
def create_enquiry(
    actor: AuthActor, payload: EnquiryCreateIn, *, institution_id: UUID | None = None
) -> EnquiryOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not AdmissionCycle.objects.filter(institution_id=inst_id, id=payload.cycle_id).exists():
            raise NotFoundError("Admission cycle not found")
        e = AdmissionEnquiry.objects.create(
            institution_id=inst_id,
            cycle_id=payload.cycle_id,
            programme_id=payload.programme_id,
            applicant_name=payload.applicant_name.strip(),
            email=payload.email.strip().lower(),
            phone=payload.phone,
            source=payload.source,
            notes=payload.notes,
        )
        return _to_enquiry_out(e)


def list_enquiries(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    cycle_id: UUID | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> EnquiryPageOut:
    inst_id = resolve_target_institution(actor, institution_id)
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    with tenant_atomic(inst_id):
        qs = AdmissionEnquiry.objects.filter(institution_id=inst_id).order_by("-created_at")
        if cycle_id is not None:
            qs = qs.filter(cycle_id=cycle_id)
        if status:
            qs = qs.filter(status=status.strip().upper())
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        items = [_to_enquiry_out(e) for e in qs[offset : offset + safe_size]]
    return EnquiryPageOut(
        items=items, meta=build_page_meta(page=safe_page, page_size=safe_size, total=total)
    )


def update_enquiry(
    actor: AuthActor,
    enquiry_id: UUID,
    payload: EnquiryUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> EnquiryOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        e = AdmissionEnquiry.objects.filter(institution_id=inst_id, id=enquiry_id).first()
        if e is None:
            raise NotFoundError("Admission enquiry not found")
        if payload.status is not None:
            if payload.status not in AdmissionEnquiry.Status.values:
                raise ValidationDomainError(f"Invalid enquiry status: {payload.status}")
            e.status = payload.status
        if payload.notes is not None:
            e.notes = payload.notes
        if payload.programme_id is not None:
            e.programme_id = payload.programme_id
        e.save()
        return _to_enquiry_out(e)


def convert_enquiry_to_application(
    actor: AuthActor,
    enquiry_id: UUID,
    payload: EnquiryConvertIn,
    *,
    institution_id: UUID | None = None,
) -> ApplicationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        e = (
            AdmissionEnquiry.objects.select_for_update()
            .filter(institution_id=inst_id, id=enquiry_id)
            .first()
        )
        if e is None:
            raise NotFoundError("Admission enquiry not found")
        if e.status == AdmissionEnquiry.Status.CONVERTED:
            raise ConflictError("Enquiry has already been converted to an application")
        prog_id = payload.programme_id or e.programme_id
        if prog_id is None:
            raise ValidationDomainError("programme_id is required to convert enquiry")

        app = AdmissionApplication.objects.create(
            institution_id=inst_id,
            cycle_id=e.cycle_id,
            application_number=f"APP-{uuid.uuid4().hex[:10].upper()}",
            programme_id=prog_id,
            applicant_name=e.applicant_name,
            email=e.email,
            phone=e.phone,
            category=payload.category.strip().upper(),
            qualifying_score=Decimal(str(payload.qualifying_score)),
        )
        e.status = AdmissionEnquiry.Status.CONVERTED
        e.programme_id = prog_id
        e.save(update_fields=["status", "programme_id", "updated_at"])
        return _to_app_out(app)


# --- Applications ---
def submit_application(
    actor: AuthActor, payload: ApplicationCreateIn, *, institution_id: UUID | None = None
) -> ApplicationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not AdmissionCycle.objects.filter(
            institution_id=inst_id, id=payload.cycle_id, is_active=True
        ).exists():
            raise NotFoundError("Active admission cycle not found")
        app = AdmissionApplication.objects.create(
            institution_id=inst_id,
            cycle_id=payload.cycle_id,
            application_number=f"APP-{uuid.uuid4().hex[:10].upper()}",
            programme_id=payload.programme_id,
            applicant_name=payload.applicant_name.strip(),
            email=payload.email.strip().lower(),
            phone=payload.phone,
            date_of_birth=payload.date_of_birth,
            category=payload.category.strip().upper(),
            qualifying_score=Decimal(str(payload.qualifying_score)),
        )
        return _to_app_out(app)


def list_applications(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    cycle_id: UUID | None = None,
    programme_id: UUID | None = None,
    status: str | None = None,
    category: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> ApplicationPageOut:
    inst_id = resolve_target_institution(actor, institution_id)
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    with tenant_atomic(inst_id):
        qs = AdmissionApplication.objects.filter(institution_id=inst_id)
        if cycle_id is not None:
            qs = qs.filter(cycle_id=cycle_id)
        if programme_id is not None:
            qs = qs.filter(programme_id=programme_id)
        if status:
            qs = qs.filter(status=status.strip().upper())
        if category:
            qs = qs.filter(category=category.strip().upper())
        if search:
            term = search.strip()
            qs = qs.filter(
                Q(applicant_name__icontains=term)
                | Q(email__icontains=term)
                | Q(application_number__icontains=term)
            )
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        items = [_to_app_out(a) for a in qs[offset : offset + safe_size]]
    return ApplicationPageOut(
        items=items, meta=build_page_meta(page=safe_page, page_size=safe_size, total=total)
    )


def get_application_detail(
    actor: AuthActor, application_id: UUID, *, institution_id: UUID | None = None
) -> ApplicationDetailOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        app = AdmissionApplication.objects.filter(institution_id=inst_id, id=application_id).first()
        if app is None:
            raise NotFoundError("Application not found")
        ent = EntranceExamScore.objects.filter(institution_id=inst_id, application=app).first()
        vers = list(DocumentVerification.objects.filter(institution_id=inst_id, application=app))
        offer = AdmissionOffer.objects.filter(institution_id=inst_id, application=app).first()
        return ApplicationDetailOut(
            application=_to_app_out(app),
            entrance_score=(
                EntranceScoreOut(
                    id=ent.id,
                    exam_name=ent.exam_name,
                    roll_number=ent.roll_number,
                    score=float(ent.score),
                    max_score=float(ent.max_score),
                    exam_date=ent.exam_date,
                )
                if ent
                else None
            ),
            verifications=[_to_verify_out(v) for v in vers],
            offer=_to_offer_out(offer) if offer else None,
        )


def update_application(
    actor: AuthActor,
    application_id: UUID,
    payload: ApplicationUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> ApplicationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        app = AdmissionApplication.objects.filter(institution_id=inst_id, id=application_id).first()
        if app is None:
            raise NotFoundError("Application not found")
        if payload.phone is not None:
            app.phone = payload.phone
        if payload.category is not None:
            app.category = payload.category.strip().upper()
        if payload.qualifying_score is not None:
            app.qualifying_score = Decimal(str(payload.qualifying_score))
        if payload.status is not None:
            if payload.status not in AdmissionApplication.Status.values:
                raise ValidationDomainError(f"Invalid application status: {payload.status}")
            app.status = payload.status
        app.save()
        return _to_app_out(app)


# --- Entrance, Merit & Verification ---
def record_entrance_score(
    actor: AuthActor,
    application_id: UUID,
    payload: EntranceScoreIn,
    *,
    institution_id: UUID | None = None,
) -> ApplicationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        app = AdmissionApplication.objects.filter(institution_id=inst_id, id=application_id).first()
        if app is None:
            raise NotFoundError("Application not found")
        score = Decimal(str(payload.score))
        EntranceExamScore.objects.update_or_create(
            institution_id=inst_id,
            application=app,
            defaults={
                "exam_name": payload.exam_name,
                "roll_number": payload.roll_number,
                "score": score,
                "max_score": Decimal(str(payload.max_score)),
                "exam_date": payload.exam_date,
            },
        )
        app.entrance_score = score
        app.status = AdmissionApplication.Status.ENTRANCE_SCORED
        app.save(update_fields=["entrance_score", "status", "updated_at"])
        return _to_app_out(app)


def generate_merit_list(
    actor: AuthActor, payload: MeritGenerateIn, *, institution_id: UUID | None = None
) -> list[ApplicationOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        apps = list(
            AdmissionApplication.objects.filter(
                institution_id=inst_id,
                cycle_id=payload.cycle_id,
                programme_id=payload.programme_id,
            ).exclude(status=AdmissionApplication.Status.REJECTED)
        )
        apps.sort(
            key=lambda a: (a.entrance_score + a.qualifying_score, a.entrance_score),
            reverse=True,
        )
        selected = apps[: max(1, payload.top_n)]
        for rank, app in enumerate(selected, start=1):
            app.merit_rank = rank
            if app.status in (
                AdmissionApplication.Status.SUBMITTED,
                AdmissionApplication.Status.ENTRANCE_SCORED,
            ):
                app.status = AdmissionApplication.Status.MERIT_LISTED
            app.save(update_fields=["merit_rank", "status", "updated_at"])
        return [_to_app_out(a) for a in selected]


def list_merit_list(
    actor: AuthActor,
    *,
    cycle_id: UUID,
    programme_id: UUID,
    institution_id: UUID | None = None,
) -> list[ApplicationOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = AdmissionApplication.objects.filter(
            institution_id=inst_id,
            cycle_id=cycle_id,
            programme_id=programme_id,
            merit_rank__isnull=False,
        ).order_by("merit_rank")
        return [_to_app_out(a) for a in qs]


def verify_document(
    actor: AuthActor,
    application_id: UUID,
    payload: DocVerifyIn,
    *,
    institution_id: UUID | None = None,
) -> DocVerifyOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in DocumentVerification.Status.values:
        raise ValidationDomainError(f"Invalid verification status: {payload.status}")
    with tenant_atomic(inst_id):
        app = AdmissionApplication.objects.filter(institution_id=inst_id, id=application_id).first()
        if app is None:
            raise NotFoundError("Application not found")
        ver = DocumentVerification.objects.create(
            institution_id=inst_id,
            application=app,
            document_id=payload.document_id,
            document_type=payload.document_type.strip().upper(),
            status=payload.status,
            verified_by_id=actor.user_id,
            remarks=payload.remarks,
            verified_at=timezone.now(),
        )
        if payload.status == DocumentVerification.Status.VERIFIED:
            app.status = AdmissionApplication.Status.VERIFIED
            app.save(update_fields=["status", "updated_at"])
        return _to_verify_out(ver)


def list_verifications(
    actor: AuthActor, application_id: UUID, *, institution_id: UUID | None = None
) -> list[DocVerifyOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not AdmissionApplication.objects.filter(
            institution_id=inst_id, id=application_id
        ).exists():
            raise NotFoundError("Application not found")
        return [
            _to_verify_out(v)
            for v in DocumentVerification.objects.filter(
                institution_id=inst_id, application_id=application_id
            )
        ]


# --- Offers ---
def issue_offer(
    actor: AuthActor,
    application_id: UUID,
    payload: OfferCreateIn,
    *,
    institution_id: UUID | None = None,
) -> OfferOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        app = (
            AdmissionApplication.objects.select_for_update()
            .filter(institution_id=inst_id, id=application_id)
            .first()
        )
        if app is None:
            raise NotFoundError("Application not found")
        if app.status in (
            AdmissionApplication.Status.REJECTED,
            AdmissionApplication.Status.ENROLLED,
        ):
            raise ConflictError(f"Cannot issue offer for application in status {app.status}")
        if AdmissionOffer.objects.filter(institution_id=inst_id, application=app).exists():
            raise ConflictError("Offer already issued for this application")

        seat = (
            SeatMatrix.objects.select_for_update()
            .filter(
                institution_id=inst_id,
                cycle_id=app.cycle_id,
                programme_id=app.programme_id,
                category=app.category,
            )
            .first()
        )
        active_reserved = (
            AdmissionOffer.objects.filter(
                institution_id=inst_id,
                application__cycle_id=app.cycle_id,
                application__programme_id=app.programme_id,
                application__category=app.category,
                status__in=(AdmissionOffer.Status.ISSUED, AdmissionOffer.Status.ACCEPTED),
            )
            .exclude(application__status=AdmissionApplication.Status.ENROLLED)
            .count()
        )
        if seat is not None and (seat.filled_seats + active_reserved) >= seat.total_seats:
            raise ConflictError(f"No seats available for programme in category {app.category}")

        offer = AdmissionOffer.objects.create(
            institution_id=inst_id,
            application=app,
            offer_number=f"OFR-{uuid.uuid4().hex[:10].upper()}",
            expires_at=payload.expires_at,
            remarks=payload.remarks,
        )
        app.status = AdmissionApplication.Status.OFFERED
        app.save(update_fields=["status", "updated_at"])
        enqueue_outbox_event(
            institution_id=inst_id,
            event_type="admission.offer.issued",
            aggregate_type="AdmissionOffer",
            aggregate_id=offer.id,
            payload={"offer_number": offer.offer_number, "email": app.email},
        )
        return _to_offer_out(offer)


def respond_to_offer(
    actor: AuthActor,
    offer_id: UUID,
    payload: OfferRespondIn,
    *,
    institution_id: UUID | None = None,
) -> OfferOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.decision not in (AdmissionOffer.Status.ACCEPTED, AdmissionOffer.Status.DECLINED):
        raise ValidationDomainError("decision must be ACCEPTED or DECLINED")
    with tenant_atomic(inst_id):
        offer = (
            AdmissionOffer.objects.select_for_update(of=("self",))
            .select_related("application")
            .filter(institution_id=inst_id, id=offer_id)
            .first()
        )
        if offer is None:
            raise NotFoundError("Admission offer not found")
        if (
            not actor.has_permission("admission.manage")
            and offer.application.email.strip().lower() != actor.email.strip().lower()
        ):
            raise ForbiddenError(
                "Permission 'admission.manage' is required to respond to another applicant's offer"
            )
        if offer.status != AdmissionOffer.Status.ISSUED:
            raise ConflictError(f"Offer is already {offer.status}")
        offer.status = payload.decision
        if payload.remarks:
            offer.remarks = payload.remarks
        offer.save(update_fields=["status", "remarks", "updated_at"])
        return _to_offer_out(offer)


def list_offers(
    actor: AuthActor, *, institution_id: UUID | None = None, status: str | None = None
) -> list[OfferOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = AdmissionOffer.objects.filter(institution_id=inst_id)
        if status:
            qs = qs.filter(status=status.strip().upper())
        return [_to_offer_out(o) for o in qs]


# --- Enrolment & Student Records ---
def enrol_applicant(
    actor: AuthActor,
    application_id: UUID,
    payload: EnrolIn,
    *,
    institution_id: UUID | None = None,
) -> StudentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        app = (
            AdmissionApplication.objects.select_for_update()
            .filter(institution_id=inst_id, id=application_id)
            .first()
        )
        if app is None:
            raise NotFoundError("Application not found")
        if app.status == AdmissionApplication.Status.ENROLLED:
            raise ConflictError("Applicant is already enrolled")
        if app.status == AdmissionApplication.Status.REJECTED:
            raise ConflictError("Cannot enrol a rejected application")

        seat = (
            SeatMatrix.objects.select_for_update()
            .filter(
                institution_id=inst_id,
                cycle_id=app.cycle_id,
                programme_id=app.programme_id,
                category=app.category,
            )
            .first()
        )
        if seat is not None:
            if seat.filled_seats >= seat.total_seats:
                raise ConflictError(f"Seat quota exhausted for category {app.category}")
            seat.filled_seats += 1
            seat.save(update_fields=["filled_seats", "updated_at"])

        user = User.objects.filter(email=app.email).first()
        if user is not None and user.institution_id != inst_id:
            raise ConflictError("Applicant email is already registered under another institution")
        if user is None and payload.create_user_account:
            raw_pwd = payload.password or secrets.token_urlsafe(18)
            user = User.objects.create_user(
                email=app.email,
                password=raw_pwd,
                full_name=app.applicant_name,
                institution_id=inst_id,
                phone=app.phone,
            )

        stu = StudentRecord.objects.create(
            institution_id=inst_id,
            user=user,
            application=app,
            admission_number=f"ADM-{payload.admission_year}-{uuid.uuid4().hex[:6].upper()}",
            roll_number=payload.roll_number,
            full_name=app.applicant_name,
            email=app.email,
            phone=app.phone,
            programme_id=app.programme_id,
            campus_id=payload.campus_id,
            department_id=payload.department_id,
            admission_year=payload.admission_year,
        )
        app.status = AdmissionApplication.Status.ENROLLED
        app.save(update_fields=["status", "updated_at"])
        enqueue_outbox_event(
            institution_id=inst_id,
            event_type="admission.student.enrolled",
            aggregate_type="StudentRecord",
            aggregate_id=stu.id,
            payload={"admission_number": stu.admission_number, "email": stu.email},
        )
        record_audit(
            institution_id=inst_id,
            action="admission.student_enrolled",
            resource_type="StudentRecord",
            resource_id=stu.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_student_out(stu)


def list_students(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    programme_id: UUID | None = None,
    admission_year: int | None = None,
    status: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> StudentPageOut:
    inst_id = resolve_target_institution(actor, institution_id)
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    with tenant_atomic(inst_id):
        qs = StudentRecord.objects.filter(institution_id=inst_id)
        if programme_id is not None:
            qs = qs.filter(programme_id=programme_id)
        if admission_year is not None:
            qs = qs.filter(admission_year=admission_year)
        if status:
            qs = qs.filter(status=status.strip().upper())
        if search:
            term = search.strip()
            qs = qs.filter(
                Q(full_name__icontains=term)
                | Q(email__icontains=term)
                | Q(admission_number__icontains=term)
                | Q(roll_number__icontains=term)
            )
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        items = [_to_student_out(s) for s in qs[offset : offset + safe_size]]
    return StudentPageOut(
        items=items, meta=build_page_meta(page=safe_page, page_size=safe_size, total=total)
    )


def get_student_detail(
    actor: AuthActor, student_id: UUID, *, institution_id: UUID | None = None
) -> StudentDetailOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        stu = StudentRecord.objects.filter(institution_id=inst_id, id=student_id).first()
        if stu is None:
            raise NotFoundError("Student record not found")
        guardians = list(StudentGuardian.objects.filter(institution_id=inst_id, student=stu))
        return StudentDetailOut(
            student=_to_student_out(stu),
            guardians=[_to_guardian_out(g) for g in guardians],
        )


def update_student(
    actor: AuthActor,
    student_id: UUID,
    payload: StudentUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> StudentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        stu = StudentRecord.objects.filter(institution_id=inst_id, id=student_id).first()
        if stu is None:
            raise NotFoundError("Student record not found")
        if payload.roll_number is not None:
            stu.roll_number = payload.roll_number.strip()
        if payload.full_name is not None:
            stu.full_name = payload.full_name.strip()
        if payload.phone is not None:
            stu.phone = payload.phone.strip()
        if payload.campus_id is not None:
            stu.campus_id = payload.campus_id
        if payload.department_id is not None:
            stu.department_id = payload.department_id
        if payload.current_semester is not None:
            if payload.current_semester < 1:
                raise ValidationDomainError("current_semester must be >= 1")
            stu.current_semester = payload.current_semester
        if payload.status is not None:
            if payload.status not in StudentRecord.Status.values:
                raise ValidationDomainError(f"Invalid student status: {payload.status}")
            stu.status = payload.status
        stu.save()
        return _to_student_out(stu)


def promote_students(
    actor: AuthActor, payload: StudentPromoteIn, *, institution_id: UUID | None = None
) -> dict[str, int]:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.to_semester <= payload.from_semester:
        raise ValidationDomainError("to_semester must be greater than from_semester")
    with tenant_atomic(inst_id):
        updated = StudentRecord.objects.filter(
            institution_id=inst_id,
            programme_id=payload.programme_id,
            current_semester=payload.from_semester,
            status=StudentRecord.Status.ACTIVE,
        ).update(current_semester=payload.to_semester)
        return {"promoted": updated}


# --- Guardians ---
def add_guardian(
    actor: AuthActor,
    student_id: UUID,
    payload: GuardianCreateIn,
    *,
    institution_id: UUID | None = None,
) -> GuardianOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not StudentRecord.objects.filter(institution_id=inst_id, id=student_id).exists():
            raise NotFoundError("Student record not found")
        g = StudentGuardian.objects.create(
            institution_id=inst_id,
            student_id=student_id,
            name=payload.name.strip(),
            relation=payload.relation.strip(),
            phone=payload.phone.strip(),
            email=payload.email.strip().lower(),
            is_primary=payload.is_primary,
        )
        return _to_guardian_out(g)


def list_guardians(
    actor: AuthActor, student_id: UUID, *, institution_id: UUID | None = None
) -> list[GuardianOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not StudentRecord.objects.filter(institution_id=inst_id, id=student_id).exists():
            raise NotFoundError("Student record not found")
        return [
            _to_guardian_out(g)
            for g in StudentGuardian.objects.filter(institution_id=inst_id, student_id=student_id)
        ]


def update_guardian(
    actor: AuthActor,
    guardian_id: UUID,
    payload: GuardianUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> GuardianOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        g = StudentGuardian.objects.filter(institution_id=inst_id, id=guardian_id).first()
        if g is None:
            raise NotFoundError("Guardian record not found")
        if payload.name is not None:
            g.name = payload.name.strip()
        if payload.relation is not None:
            g.relation = payload.relation.strip()
        if payload.phone is not None:
            g.phone = payload.phone.strip()
        if payload.email is not None:
            g.email = payload.email.strip().lower()
        if payload.is_primary is not None:
            g.is_primary = payload.is_primary
        g.save()
        return _to_guardian_out(g)


def delete_guardian(
    actor: AuthActor, guardian_id: UUID, *, institution_id: UUID | None = None
) -> dict[str, str]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        deleted, _ = StudentGuardian.objects.filter(institution_id=inst_id, id=guardian_id).delete()
        if deleted == 0:
            raise NotFoundError("Guardian record not found")
    return {"status": "deleted"}
