from __future__ import annotations

import secrets
from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.core.errors import NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.graduation.api import grad_router
from apps.graduation.models import (
    CertificateReissueRequest,
    DegreeCertificate,
    GraduationApplication,
    GraduationClearance,
)
from apps.system.auth import AuthActor, require_permission, resolve_target_institution


class GradAppIn(msgspec.Struct):
    student_user_id: UUID
    programme_id: UUID
    credit_check_passed: bool = False
    remarks: str = ""


class GradAppOut(msgspec.Struct):
    id: UUID
    student_user_id: UUID
    programme_id: UUID
    credit_check_passed: bool
    clearance_passed: bool
    status: str
    remarks: str


class ReissueIn(msgspec.Struct):
    original_certificate_id: UUID
    student_user_id: UUID
    reason: str
    fee_cleared: bool = False


class ReissueOut(msgspec.Struct):
    id: UUID
    original_certificate_id: UUID
    student_user_id: UUID
    reason: str
    fee_cleared: bool
    status: str
    reissued_certificate_id: UUID | None


@grad_router.post("/applications", status_code=201, guards=[AllowAny()])
async def create_graduation_application(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.manage"))],
    payload: GradAppIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> GradAppOut:
    def _run() -> GradAppOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            clr = GraduationClearance.objects.filter(
                institution_id=inst_id, student_user_id=payload.student_user_id
            ).first()
            cleared = bool(clr and clr.all_cleared)
            status = (
                GraduationApplication.Status.APPROVED
                if (cleared and payload.credit_check_passed)
                else GraduationApplication.Status.SUBMITTED
            )
            app = GraduationApplication.objects.create(
                institution_id=inst_id,
                student_user_id=payload.student_user_id,
                programme_id=payload.programme_id,
                credit_check_passed=payload.credit_check_passed,
                clearance_passed=cleared,
                status=status,
                remarks=payload.remarks.strip(),
            )
            return GradAppOut(
                id=app.id,
                student_user_id=app.student_user_id,
                programme_id=app.programme_id,
                credit_check_passed=app.credit_check_passed,
                clearance_passed=app.clearance_passed,
                status=app.status,
                remarks=app.remarks,
            )

    return await sync_to_async(_run)()


@grad_router.get("/applications", guards=[AllowAny()])
async def list_graduation_applications(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[GradAppOut]:
    def _run() -> list[GradAppOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                GradAppOut(
                    id=a.id,
                    student_user_id=a.student_user_id,
                    programme_id=a.programme_id,
                    credit_check_passed=a.credit_check_passed,
                    clearance_passed=a.clearance_passed,
                    status=a.status,
                    remarks=a.remarks,
                )
                for a in GraduationApplication.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@grad_router.post("/certificates/reissue", status_code=201, guards=[AllowAny()])
async def request_certificate_reissue(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.manage"))],
    payload: ReissueIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ReissueOut:
    def _run() -> ReissueOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            orig = DegreeCertificate.objects.select_for_update().filter(
                institution_id=inst_id, id=payload.original_certificate_id
            ).first()
            if orig is None:
                raise NotFoundError("Original certificate not found")
            reissued_id = None
            status = CertificateReissueRequest.Status.PENDING
            if payload.fee_cleared:
                new_cert = DegreeCertificate.objects.create(
                    institution_id=inst_id,
                    student_user_id=orig.student_user_id,
                    convocation=orig.convocation,
                    certificate_type=orig.certificate_type,
                    certificate_number=f"{orig.certificate_number}-R{secrets.token_hex(2).upper()}",
                    verification_code=secrets.token_urlsafe(18),
                    programme_name=orig.programme_name,
                    cgpa=orig.cgpa,
                    award_class=orig.award_class,
                )
                orig.revoked = True
                orig.superseded_by_id = new_cert.id
                orig.save(update_fields=["revoked", "superseded_by_id", "updated_at"])
                reissued_id = new_cert.id
                status = CertificateReissueRequest.Status.ISSUED
            elif not payload.reason.strip():
                raise ValidationDomainError("reason is required for certificate reissue")
            req = CertificateReissueRequest.objects.create(
                institution_id=inst_id,
                original_certificate=orig,
                student_user_id=payload.student_user_id,
                reason=payload.reason.strip(),
                fee_cleared=payload.fee_cleared,
                status=status,
                reissued_certificate_id=reissued_id,
            )
            return ReissueOut(
                id=req.id,
                original_certificate_id=req.original_certificate_id,
                student_user_id=req.student_user_id,
                reason=req.reason,
                fee_cleared=req.fee_cleared,
                status=req.status,
                reissued_certificate_id=req.reissued_certificate_id,
            )

    return await sync_to_async(_run)()
