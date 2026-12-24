from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.system.auth import AuthActor, require_permission, require_platform_admin
from apps.system.schemas import (
    CampusCreateIn,
    CampusOut,
    CampusPageOut,
    CampusUpdateIn,
    DepartmentCreateIn,
    DepartmentOut,
    DepartmentPageOut,
    DepartmentUpdateIn,
    InstitutionCreateIn,
    InstitutionOut,
    InstitutionUpdateIn,
)
from apps.system.services import org_service

org_router = Router(prefix="/api/v1/system", tags=["system-org"])


@org_router.post("/institutions", status_code=201, guards=[AllowAny()])
async def create_institution(
    actor: Annotated[AuthActor, Depends(require_platform_admin)],
    payload: InstitutionCreateIn,
) -> InstitutionOut:
    return await sync_to_async(org_service.create_institution)(actor, payload)


@org_router.get("/institutions", guards=[AllowAny()])
async def list_institutions(
    actor: Annotated[AuthActor, Depends(require_permission("system.institution.view"))],
) -> list[InstitutionOut]:
    return await sync_to_async(org_service.list_institutions)(actor)


@org_router.get("/institutions/{institution_id}", guards=[AllowAny()])
async def get_institution(
    actor: Annotated[AuthActor, Depends(require_permission("system.institution.view"))],
    institution_id: UUID,
) -> InstitutionOut:
    return await sync_to_async(org_service.get_institution)(actor, institution_id)


@org_router.patch("/institutions/{institution_id}", guards=[AllowAny()])
async def update_institution(
    actor: Annotated[AuthActor, Depends(require_permission("system.institution.manage"))],
    institution_id: UUID,
    payload: InstitutionUpdateIn,
) -> InstitutionOut:
    return await sync_to_async(org_service.update_institution)(actor, institution_id, payload)


@org_router.post("/campuses", status_code=201, guards=[AllowAny()])
async def create_campus(
    actor: Annotated[AuthActor, Depends(require_permission("system.campus.manage"))],
    payload: CampusCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CampusOut:
    return await sync_to_async(org_service.create_campus)(
        actor, payload, institution_id=institution_id
    )


@org_router.get("/campuses", guards=[AllowAny()])
async def list_campuses(
    actor: Annotated[AuthActor, Depends(require_permission("system.campus.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    is_active: Annotated[bool | None, Query()] = None,
) -> CampusPageOut:
    return await sync_to_async(org_service.list_campuses)(
        actor,
        institution_id=institution_id,
        page=page,
        page_size=page_size,
        is_active=is_active,
    )


@org_router.patch("/campuses/{campus_id}", guards=[AllowAny()])
async def update_campus(
    actor: Annotated[AuthActor, Depends(require_permission("system.campus.manage"))],
    campus_id: UUID,
    payload: CampusUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CampusOut:
    return await sync_to_async(org_service.update_campus)(
        actor, campus_id, payload, institution_id=institution_id
    )


@org_router.post("/departments", status_code=201, guards=[AllowAny()])
async def create_department(
    actor: Annotated[AuthActor, Depends(require_permission("system.department.manage"))],
    payload: DepartmentCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DepartmentOut:
    return await sync_to_async(org_service.create_department)(
        actor, payload, institution_id=institution_id
    )


@org_router.get("/departments", guards=[AllowAny()])
async def list_departments(
    actor: Annotated[AuthActor, Depends(require_permission("system.department.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    campus_id: Annotated[UUID | None, Query()] = None,
) -> DepartmentPageOut:
    return await sync_to_async(org_service.list_departments)(
        actor,
        institution_id=institution_id,
        page=page,
        page_size=page_size,
        campus_id=campus_id,
    )


@org_router.patch("/departments/{department_id}", guards=[AllowAny()])
async def update_department(
    actor: Annotated[AuthActor, Depends(require_permission("system.department.manage"))],
    department_id: UUID,
    payload: DepartmentUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DepartmentOut:
    return await sync_to_async(org_service.update_department)(
        actor, department_id, payload, institution_id=institution_id
    )
