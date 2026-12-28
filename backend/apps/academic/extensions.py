from __future__ import annotations

from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.academic.api import academic_router
from apps.academic.models import ElectiveGroup, Programme
from apps.core.errors import NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.system.auth import AuthActor, require_permission, resolve_target_institution


class ElectiveGroupCreateIn(msgspec.Struct):
    programme_id: UUID
    semester_number: int
    name: str
    min_courses: int = 1
    max_courses: int = 2
    course_ids: list[str] = msgspec.field(default_factory=list)


class ElectiveGroupOut(msgspec.Struct):
    id: UUID
    programme_id: UUID
    semester_number: int
    name: str
    min_courses: int
    max_courses: int
    course_ids: list[str]


def _create_eg(
    actor: AuthActor, payload: ElectiveGroupCreateIn, institution_id: UUID | None
) -> ElectiveGroupOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.min_courses > payload.max_courses:
        raise ValidationDomainError("min_courses cannot exceed max_courses")
    with tenant_atomic(inst_id):
        if not Programme.objects.filter(institution_id=inst_id, id=payload.programme_id).exists():
            raise NotFoundError("Programme not found")
        eg = ElectiveGroup.objects.create(
            institution_id=inst_id,
            programme_id=payload.programme_id,
            semester_number=payload.semester_number,
            name=payload.name.strip(),
            min_courses=payload.min_courses,
            max_courses=payload.max_courses,
            course_ids=list(payload.course_ids),
        )
        return ElectiveGroupOut(
            id=eg.id,
            programme_id=eg.programme_id,
            semester_number=eg.semester_number,
            name=eg.name,
            min_courses=eg.min_courses,
            max_courses=eg.max_courses,
            course_ids=list(eg.course_ids or []),
        )


def _list_egs(
    actor: AuthActor, institution_id: UUID | None, programme_id: UUID | None
) -> list[ElectiveGroupOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = ElectiveGroup.objects.filter(institution_id=inst_id)
        if programme_id is not None:
            qs = qs.filter(programme_id=programme_id)
        return [
            ElectiveGroupOut(
                id=eg.id,
                programme_id=eg.programme_id,
                semester_number=eg.semester_number,
                name=eg.name,
                min_courses=eg.min_courses,
                max_courses=eg.max_courses,
                course_ids=list(eg.course_ids or []),
            )
            for eg in qs
        ]


@academic_router.post("/elective-groups", status_code=201, guards=[AllowAny()])
async def create_elective_group(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    payload: ElectiveGroupCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ElectiveGroupOut:
    return await sync_to_async(_create_eg)(actor, payload, institution_id)


@academic_router.get("/elective-groups", guards=[AllowAny()])
async def list_elective_groups(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    programme_id: Annotated[UUID | None, Query()] = None,
) -> list[ElectiveGroupOut]:
    return await sync_to_async(_list_egs)(actor, institution_id, programme_id)
