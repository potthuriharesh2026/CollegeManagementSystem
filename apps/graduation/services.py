from __future__ import annotations

import hashlib
import uuid
from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError
from django.utils import timezone

from apps.campus_ops.models import HostelAllocation, LibraryLoan
from apps.core.errors import ConflictError, NotFoundError
from apps.core.outbox import enqueue_outbox_event
from apps.core.rls import tenant_atomic
from apps.examination.models import StudentSemesterResult
from apps.finance.models import StudentFeeAccount
from apps.graduation.models import ConvocationEvent, DegreeCertificate, GraduationClearance
from apps.graduation.schemas import (
    CertificateIssueIn,
    CertificateOut,
    CertificateVerifyOut,
    ClearanceOut,
    ClearanceUpdateIn,
    ConvocationCreateIn,
    ConvocationOut,
)
from apps.system.auth import AuthActor, resolve_target_institution


def _clearance_out(clr: GraduationClearance) -> ClearanceOut:
    return ClearanceOut(
        id=clr.id,
        student_user_id=clr.student_user_id,
        library_cleared=clr.library_cleared,
        hostel_cleared=clr.hostel_cleared,
        finance_cleared=clr.finance_cleared,
        lab_cleared=clr.lab_cleared,
        all_cleared=clr.all_cleared,
    )


def _convocation_out(c: ConvocationEvent) -> ConvocationOut:
    return ConvocationOut(
        id=c.id, code=c.code, name=c.name, ceremony_date=c.ceremony_date, venue=c.venue
    )


def _cert_out(cert: DegreeCertificate) -> CertificateOut:
    return CertificateOut(
        id=cert.id,
        student_user_id=cert.student_user_id,
        certificate_number=cert.certificate_number,
        verification_code=cert.verification_code,
        programme_name=cert.programme_name,
        cgpa=float(cert.cgpa),
        award_class=cert.award_class,
        revoked=cert.revoked,
        issued_at=cert.issued_at,
    )


def update_clearance(
    actor: AuthActor, payload: ClearanceUpdateIn, *, institution_id: UUID | None = None
) -> ClearanceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    all_ok = (
        payload.library_cleared
        and payload.hostel_cleared
        and payload.finance_cleared
        and payload.lab_cleared
    )
    with tenant_atomic(inst_id):
        clr, _ = GraduationClearance.objects.update_or_create(
            institution_id=inst_id,
            student_user_id=payload.student_user_id,
            defaults={
                "library_cleared": payload.library_cleared,
                "hostel_cleared": payload.hostel_cleared,
                "finance_cleared": payload.finance_cleared,
                "lab_cleared": payload.lab_cleared,
                "all_cleared": all_ok,
                "cleared_at": timezone.now() if all_ok else None,
            },
        )
        return _clearance_out(clr)


def sync_student_clearance(
    actor: AuthActor, student_user_id: UUID, *, institution_id: UUID | None = None
) -> ClearanceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        has_open_loans = LibraryLoan.objects.filter(
            institution_id=inst_id,
            borrower_user_id=student_user_id,
            status=LibraryLoan.Status.ISSUED,
        ).exists()
        has_active_hostel = HostelAllocation.objects.filter(
            institution_id=inst_id,
            student_user_id=student_user_id,
            status=HostelAllocation.Status.ACTIVE,
        ).exists()
        has_fee_dues = StudentFeeAccount.objects.filter(
            institution_id=inst_id,
            student_user_id=student_user_id,
            balance_due__gt=0,
        ).exists()
        has_academic_hold = StudentSemesterResult.objects.filter(
            institution_id=inst_id,
            student_user_id=student_user_id,
            result_status__in=("FAIL", "WITHHELD"),
        ).exists()

        existing = GraduationClearance.objects.filter(
            institution_id=inst_id, student_user_id=student_user_id
        ).first()
        lab_cleared = existing.lab_cleared if existing is not None else True
        lib_cleared = not has_open_loans
        hostel_cleared = not has_active_hostel
        fin_cleared = not has_fee_dues
        all_ok = (
            lib_cleared
            and hostel_cleared
            and fin_cleared
            and lab_cleared
            and not has_academic_hold
        )

        clr, _ = GraduationClearance.objects.update_or_create(
            institution_id=inst_id,
            student_user_id=student_user_id,
            defaults={
                "library_cleared": lib_cleared,
                "hostel_cleared": hostel_cleared,
                "finance_cleared": fin_cleared,
                "lab_cleared": lab_cleared,
                "all_cleared": all_ok,
                "cleared_at": timezone.now() if all_ok else None,
            },
        )
        return _clearance_out(clr)


def list_clearances(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    student_user_id: UUID | None = None,
    all_cleared: bool | None = None,
) -> list[ClearanceOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = GraduationClearance.objects.filter(institution_id=inst_id).order_by("-updated_at")
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if all_cleared is not None:
            qs = qs.filter(all_cleared=all_cleared)
        return [_clearance_out(c) for c in qs]


def create_convocation(
    actor: AuthActor, payload: ConvocationCreateIn, *, institution_id: UUID | None = None
) -> ConvocationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            c = ConvocationEvent.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                ceremony_date=payload.ceremony_date,
                venue=payload.venue,
            )
            return _convocation_out(c)
    except IntegrityError as exc:
        raise ConflictError("Convocation code already exists") from exc


def list_convocations(
    actor: AuthActor, *, institution_id: UUID | None = None
) -> list[ConvocationOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        return [
            _convocation_out(c)
            for c in ConvocationEvent.objects.filter(institution_id=inst_id).order_by(
                "-ceremony_date"
            )
        ]


def issue_certificate(
    actor: AuthActor, payload: CertificateIssueIn, *, institution_id: UUID | None = None
) -> CertificateOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        clr = GraduationClearance.objects.filter(
            institution_id=inst_id, student_user_id=payload.student_user_id
        ).first()
        if clr is None or not clr.all_cleared:
            raise ConflictError("All graduation clearances must be completed before issuance")

        cert_num = f"DEG-{uuid.uuid4().hex[:10].upper()}"
        vcode = (
            hashlib.sha256(f"{inst_id}:{payload.student_user_id}:{cert_num}".encode())
            .hexdigest()[:24]
            .upper()
        )
        cert = DegreeCertificate.objects.create(
            institution_id=inst_id,
            student_user_id=payload.student_user_id,
            convocation_id=payload.convocation_id,
            certificate_number=cert_num,
            verification_code=vcode,
            programme_name=payload.programme_name.strip(),
            cgpa=Decimal(str(payload.cgpa)),
            award_class=payload.award_class,
        )
        enqueue_outbox_event(
            institution_id=inst_id,
            event_type="graduation.certificate.issued",
            aggregate_type="DegreeCertificate",
            aggregate_id=cert.id,
            payload={"certificate_number": cert.certificate_number, "verification_code": vcode},
        )
        return _cert_out(cert)


def list_certificates(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    student_user_id: UUID | None = None,
    revoked: bool | None = None,
) -> list[CertificateOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = DegreeCertificate.objects.filter(institution_id=inst_id).order_by("-issued_at")
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if revoked is not None:
            qs = qs.filter(revoked=revoked)
        return [_cert_out(c) for c in qs]


def revoke_certificate(
    actor: AuthActor, certificate_id: UUID, *, institution_id: UUID | None = None
) -> CertificateOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        cert = (
            DegreeCertificate.objects.select_for_update()
            .filter(institution_id=inst_id, id=certificate_id)
            .first()
        )
        if cert is None:
            raise NotFoundError("Certificate not found")
        cert.revoked = True
        cert.save(update_fields=["revoked", "updated_at"])
        return _cert_out(cert)


def verify_certificate(
    actor: AuthActor, verification_code: str, *, institution_id: UUID | None = None
) -> CertificateVerifyOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        cert = DegreeCertificate.objects.filter(
            institution_id=inst_id, verification_code=verification_code.strip().upper()
        ).first()
        if cert is None:
            raise NotFoundError("Certificate verification code not found")
        return CertificateVerifyOut(
            valid=not cert.revoked,
            certificate_number=cert.certificate_number,
            programme_name=cert.programme_name,
            cgpa=float(cert.cgpa),
            award_class=cert.award_class,
            issued_at=cert.issued_at,
        )
