from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.graduation import services
from apps.graduation.schemas import (
    CertificateIssueIn,
    CertificateOut,
    CertificateVerifyOut,
    ClearanceOut,
    ClearanceUpdateIn,
    ConvocationCreateIn,
    ConvocationOut,
)
from apps.system.auth import AuthActor, require_permission

grad_router = Router(prefix="/api/v1/graduation", tags=["graduation"])


@grad_router.post("/clearances", status_code=201, guards=[AllowAny()])
async def update_clearance(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.manage"))],
    payload: ClearanceUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ClearanceOut:
    return await sync_to_async(services.update_clearance)(
        actor, payload, institution_id=institution_id
    )


@grad_router.post("/clearances/{student_user_id}/sync", guards=[AllowAny()])
async def sync_clearance(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.manage"))],
    student_user_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ClearanceOut:
    return await sync_to_async(services.sync_student_clearance)(
        actor, student_user_id, institution_id=institution_id
    )


@grad_router.get("/clearances", guards=[AllowAny()])
async def list_clearances(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    all_cleared: Annotated[bool | None, Query()] = None,
) -> list[ClearanceOut]:
    return await sync_to_async(services.list_clearances)(
        actor,
        institution_id=institution_id,
        student_user_id=student_user_id,
        all_cleared=all_cleared,
    )


@grad_router.post("/convocations", status_code=201, guards=[AllowAny()])
async def create_convocation(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.manage"))],
    payload: ConvocationCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ConvocationOut:
    return await sync_to_async(services.create_convocation)(
        actor, payload, institution_id=institution_id
    )


@grad_router.get("/convocations", guards=[AllowAny()])
async def list_convocations(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[ConvocationOut]:
    return await sync_to_async(services.list_convocations)(actor, institution_id=institution_id)


@grad_router.post("/certificates", status_code=201, guards=[AllowAny()])
async def issue_certificate(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.manage"))],
    payload: CertificateIssueIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CertificateOut:
    return await sync_to_async(services.issue_certificate)(
        actor, payload, institution_id=institution_id
    )


@grad_router.get("/certificates", guards=[AllowAny()])
async def list_certificates(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    revoked: Annotated[bool | None, Query()] = None,
) -> list[CertificateOut]:
    return await sync_to_async(services.list_certificates)(
        actor, institution_id=institution_id, student_user_id=student_user_id, revoked=revoked
    )


@grad_router.post("/certificates/{certificate_id}/revoke", guards=[AllowAny()])
async def revoke_certificate(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.manage"))],
    certificate_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CertificateOut:
    return await sync_to_async(services.revoke_certificate)(
        actor, certificate_id, institution_id=institution_id
    )


@grad_router.get("/certificates/verify/{verification_code}", guards=[AllowAny()])
async def verify_certificate(
    actor: Annotated[AuthActor, Depends(require_permission("graduation.view"))],
    verification_code: str,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CertificateVerifyOut:
    return await sync_to_async(services.verify_certificate)(
        actor, verification_code, institution_id=institution_id
    )
