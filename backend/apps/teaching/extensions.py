from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.core.errors import NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.system.auth import AuthActor, require_permission, resolve_target_institution
from apps.teaching.api import tl_router
from apps.teaching.models import StudentLeaveRequest


class StudentLeaveCreateIn(msgspec.Struct):
    student_user_id: UUID
    from_date: date
    to_date: date
    reason: str


class StudentLeaveDecideIn(msgspec.Struct):
    status: str  # APPROVED or REJECTED
    remarks: str = ""


class StudentLeaveOut(msgspec.Struct):
    id: UUID
    student_user_id: UUID
    from_date: date
    to_date: date
    reason: str
    status: str
    decided_by_id: UUID | None
    remarks: str


def _to_out(lv: StudentLeaveRequest) -> StudentLeaveOut:
    return StudentLeaveOut(
        id=lv.id,
        student_user_id=lv.student_user_id,
        from_date=lv.from_date,
        to_date=lv.to_date,
        reason=lv.reason,
        status=lv.status,
        decided_by_id=lv.decided_by_id,
        remarks=lv.remarks,
    )


def _create_leave(
    actor: AuthActor, payload: StudentLeaveCreateIn, institution_id: UUID | None
) -> StudentLeaveOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.to_date < payload.from_date:
        raise ValidationDomainError("to_date cannot be before from_date")
    with tenant_atomic(inst_id):
        lv = StudentLeaveRequest.objects.create(
            institution_id=inst_id,
            student_user_id=payload.student_user_id,
            from_date=payload.from_date,
            to_date=payload.to_date,
            reason=payload.reason.strip(),
        )
        return _to_out(lv)


def _list_leaves(
    actor: AuthActor, institution_id: UUID | None, student_user_id: UUID | None
) -> list[StudentLeaveOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = StudentLeaveRequest.objects.filter(institution_id=inst_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        return [_to_out(lv) for lv in qs]


def _decide_leave(
    actor: AuthActor, leave_id: UUID, payload: StudentLeaveDecideIn, institution_id: UUID | None
) -> StudentLeaveOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in {
        StudentLeaveRequest.Status.APPROVED,
        StudentLeaveRequest.Status.REJECTED,
    }:
        raise ValidationDomainError("status must be APPROVED or REJECTED")
    with tenant_atomic(inst_id):
        lv = StudentLeaveRequest.objects.select_for_update().filter(
            institution_id=inst_id, id=leave_id
        ).first()
        if lv is None:
            raise NotFoundError("Student leave request not found")
        lv.status = payload.status
        lv.decided_by_id = actor.user_id
        lv.remarks = payload.remarks.strip()
        lv.save(update_fields=["status", "decided_by_id", "remarks", "updated_at"])
        return _to_out(lv)


@tl_router.post("/leave-requests", status_code=201, guards=[AllowAny()])
async def create_student_leave(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    payload: StudentLeaveCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> StudentLeaveOut:
    return await sync_to_async(_create_leave)(actor, payload, institution_id)


@tl_router.get("/leave-requests", guards=[AllowAny()])
async def list_student_leaves(
    actor: Annotated[AuthActor, Depends(require_permission("tl.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
) -> list[StudentLeaveOut]:
    return await sync_to_async(_list_leaves)(actor, institution_id, student_user_id)


@tl_router.post("/leave-requests/{leave_id}/decide", guards=[AllowAny()])
async def decide_student_leave(
    actor: Annotated[AuthActor, Depends(require_permission("tl.manage"))],
    leave_id: UUID,
    payload: StudentLeaveDecideIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> StudentLeaveOut:
    return await sync_to_async(_decide_leave)(actor, leave_id, payload, institution_id)
