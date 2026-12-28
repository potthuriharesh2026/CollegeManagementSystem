from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.admission.api import admission_router
from apps.admission.models import StudentBatch, StudentRecord, StudentStatusTransition
from apps.core.errors import NotFoundError, ValidationDomainError
from apps.core.outbox import enqueue_outbox_event
from apps.core.rls import tenant_atomic
from apps.system.auth import AuthActor, require_permission, resolve_target_institution


class BatchCreateIn(msgspec.Struct):
    programme_id: UUID
    academic_year_code: str
    section: str = "A"
    semester_number: int = 1
    capacity: int = 60
    coordinator_user_id: UUID | None = None


class BatchOut(msgspec.Struct):
    id: UUID
    programme_id: UUID
    academic_year_code: str
    section: str
    semester_number: int
    capacity: int
    coordinator_user_id: UUID | None


class StudentTransitionIn(msgspec.Struct):
    effective_date: date
    reason: str = ""
    target_programme_id: UUID | None = None
    target_institution_name: str = ""


class StudentTransitionOut(msgspec.Struct):
    id: UUID
    student_id: UUID
    transition_type: str
    effective_date: date
    reason: str
    target_programme_id: UUID | None
    target_institution_name: str
    approved_by_id: UUID | None
    student_status: str


def _create_batch(
    actor: AuthActor, payload: BatchCreateIn, institution_id: UUID | None
) -> BatchOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        b = StudentBatch.objects.create(
            institution_id=inst_id,
            programme_id=payload.programme_id,
            academic_year_code=payload.academic_year_code.strip(),
            section=payload.section.strip().upper(),
            semester_number=payload.semester_number,
            capacity=payload.capacity,
            coordinator_user_id=payload.coordinator_user_id,
        )
        return BatchOut(
            id=b.id,
            programme_id=b.programme_id,
            academic_year_code=b.academic_year_code,
            section=b.section,
            semester_number=b.semester_number,
            capacity=b.capacity,
            coordinator_user_id=b.coordinator_user_id,
        )


def _list_batches(
    actor: AuthActor, institution_id: UUID | None, programme_id: UUID | None
) -> list[BatchOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = StudentBatch.objects.filter(institution_id=inst_id)
        if programme_id is not None:
            qs = qs.filter(programme_id=programme_id)
        return [
            BatchOut(
                id=b.id,
                programme_id=b.programme_id,
                academic_year_code=b.academic_year_code,
                section=b.section,
                semester_number=b.semester_number,
                capacity=b.capacity,
                coordinator_user_id=b.coordinator_user_id,
            )
            for b in qs
        ]


def _transition_student(
    actor: AuthActor,
    student_id: UUID,
    transition_type: str,
    payload: StudentTransitionIn,
    institution_id: UUID | None,
) -> StudentTransitionOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        stu = StudentRecord.objects.select_for_update().filter(
            institution_id=inst_id, id=student_id
        ).first()
        if stu is None:
            raise NotFoundError("Student record not found")

        if transition_type == StudentStatusTransition.TransitionType.WITHDRAWAL:
            stu.status = StudentRecord.Status.DROPPED
        elif transition_type == StudentStatusTransition.TransitionType.READMISSION:
            stu.status = StudentRecord.Status.ACTIVE
            if payload.target_programme_id is not None:
                stu.programme_id = payload.target_programme_id
        elif transition_type == StudentStatusTransition.TransitionType.TRANSFER:
            if payload.target_institution_name.strip():
                stu.status = StudentRecord.Status.DROPPED
            elif payload.target_programme_id is not None:
                stu.programme_id = payload.target_programme_id
            else:
                raise ValidationDomainError(
                    "Transfer requires target_programme_id or target_institution_name"
                )
        stu.save(update_fields=["status", "programme_id", "updated_at"])

        tr = StudentStatusTransition.objects.create(
            institution_id=inst_id,
            student=stu,
            transition_type=transition_type,
            effective_date=payload.effective_date,
            reason=payload.reason.strip(),
            target_programme_id=payload.target_programme_id,
            target_institution_name=payload.target_institution_name.strip(),
            approved_by_id=actor.user_id,
        )
        enqueue_outbox_event(
            institution_id=inst_id,
            event_type=f"admission.student.{transition_type.lower()}",
            aggregate_type="StudentRecord",
            aggregate_id=stu.id,
            payload={"student_id": str(stu.id), "status": stu.status, "reason": tr.reason},
        )
        return StudentTransitionOut(
            id=tr.id,
            student_id=stu.id,
            transition_type=tr.transition_type,
            effective_date=tr.effective_date,
            reason=tr.reason,
            target_programme_id=tr.target_programme_id,
            target_institution_name=tr.target_institution_name,
            approved_by_id=tr.approved_by_id,
            student_status=stu.status,
        )


def _list_transitions(
    actor: AuthActor, student_id: UUID, institution_id: UUID | None
) -> list[StudentTransitionOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = StudentStatusTransition.objects.select_related("student").filter(
            institution_id=inst_id, student_id=student_id
        )
        return [
            StudentTransitionOut(
                id=tr.id,
                student_id=tr.student_id,
                transition_type=tr.transition_type,
                effective_date=tr.effective_date,
                reason=tr.reason,
                target_programme_id=tr.target_programme_id,
                target_institution_name=tr.target_institution_name,
                approved_by_id=tr.approved_by_id,
                student_status=tr.student.status,
            )
            for tr in qs
        ]


@admission_router.post("/batches", status_code=201, guards=[AllowAny()])
async def create_student_batch(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    payload: BatchCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> BatchOut:
    return await sync_to_async(_create_batch)(actor, payload, institution_id)


@admission_router.get("/batches", guards=[AllowAny()])
async def list_student_batches(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    programme_id: Annotated[UUID | None, Query()] = None,
) -> list[BatchOut]:
    return await sync_to_async(_list_batches)(actor, institution_id, programme_id)


@admission_router.post("/students/{student_id}/transfer", status_code=201, guards=[AllowAny()])
async def transfer_student(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    student_id: UUID,
    payload: StudentTransitionIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> StudentTransitionOut:
    return await sync_to_async(_transition_student)(
        actor, student_id, StudentStatusTransition.TransitionType.TRANSFER, payload, institution_id
    )


@admission_router.post("/students/{student_id}/withdraw", status_code=201, guards=[AllowAny()])
async def withdraw_student(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    student_id: UUID,
    payload: StudentTransitionIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> StudentTransitionOut:
    return await sync_to_async(_transition_student)(
        actor,
        student_id,
        StudentStatusTransition.TransitionType.WITHDRAWAL,
        payload,
        institution_id,
    )


@admission_router.post("/students/{student_id}/readmit", status_code=201, guards=[AllowAny()])
async def readmit_student(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    student_id: UUID,
    payload: StudentTransitionIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> StudentTransitionOut:
    return await sync_to_async(_transition_student)(
        actor,
        student_id,
        StudentStatusTransition.TransitionType.READMISSION,
        payload,
        institution_id,
    )


@admission_router.get("/students/{student_id}/transitions", guards=[AllowAny()])
async def list_student_transitions(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    student_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[StudentTransitionOut]:
    return await sync_to_async(_list_transitions)(actor, student_id, institution_id)
