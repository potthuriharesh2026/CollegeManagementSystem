from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.system.auth import AuthActor, require_permission
from apps.system.schemas import (
    AssignUserRoleIn,
    PermissionOut,
    RoleCreateIn,
    RoleOut,
    RolePermissionsSetIn,
    RoleUpdateIn,
    UserCreateIn,
    UserOut,
    UserPageOut,
    UserRoleOut,
    UserUpdateIn,
)
from apps.system.services import rbac_service

rbac_router = Router(prefix="/api/v1/system", tags=["system-rbac"])


@rbac_router.post("/users", status_code=201, guards=[AllowAny()])
async def create_user(
    actor: Annotated[AuthActor, Depends(require_permission("system.user.manage"))],
    payload: UserCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> UserOut:
    return await sync_to_async(rbac_service.create_tenant_user)(
        actor, payload, institution_id=institution_id
    )


@rbac_router.get("/users", guards=[AllowAny()])
async def list_users(
    actor: Annotated[AuthActor, Depends(require_permission("system.user.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> UserPageOut:
    return await sync_to_async(rbac_service.list_tenant_users)(
        actor, institution_id=institution_id, page=page, page_size=page_size
    )


@rbac_router.get("/users/{user_id}", guards=[AllowAny()])
async def get_user(
    actor: Annotated[AuthActor, Depends(require_permission("system.user.view"))],
    user_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> UserOut:
    return await sync_to_async(rbac_service.get_tenant_user)(
        actor, user_id, institution_id=institution_id
    )


@rbac_router.patch("/users/{user_id}", guards=[AllowAny()])
async def update_user(
    actor: Annotated[AuthActor, Depends(require_permission("system.user.manage"))],
    user_id: UUID,
    payload: UserUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> UserOut:
    return await sync_to_async(rbac_service.update_tenant_user)(
        actor, user_id, payload, institution_id=institution_id
    )


@rbac_router.get("/permissions", guards=[AllowAny()])
async def list_permissions(
    actor: Annotated[AuthActor, Depends(require_permission("system.role.view"))],
) -> list[PermissionOut]:
    return await sync_to_async(rbac_service.list_permissions)()


@rbac_router.post("/roles", status_code=201, guards=[AllowAny()])
async def create_role(
    actor: Annotated[AuthActor, Depends(require_permission("system.role.manage"))],
    payload: RoleCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RoleOut:
    return await sync_to_async(rbac_service.create_role)(
        actor, payload, institution_id=institution_id
    )


@rbac_router.get("/roles", guards=[AllowAny()])
async def list_roles(
    actor: Annotated[AuthActor, Depends(require_permission("system.role.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[RoleOut]:
    return await sync_to_async(rbac_service.list_roles)(actor, institution_id=institution_id)


@rbac_router.patch("/roles/{role_id}", guards=[AllowAny()])
async def update_role(
    actor: Annotated[AuthActor, Depends(require_permission("system.role.manage"))],
    role_id: UUID,
    payload: RoleUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RoleOut:
    return await sync_to_async(rbac_service.update_role)(
        actor, role_id, payload, institution_id=institution_id
    )


@rbac_router.put("/roles/{role_id}/permissions", guards=[AllowAny()])
async def set_role_permissions(
    actor: Annotated[AuthActor, Depends(require_permission("system.role.manage"))],
    role_id: UUID,
    payload: RolePermissionsSetIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RoleOut:
    return await sync_to_async(rbac_service.set_role_permissions)(
        actor, role_id, payload, institution_id=institution_id
    )


@rbac_router.post("/users/{user_id}/roles", status_code=201, guards=[AllowAny()])
async def assign_user_role(
    actor: Annotated[AuthActor, Depends(require_permission("system.role.manage"))],
    user_id: UUID,
    payload: AssignUserRoleIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> UserRoleOut:
    return await sync_to_async(rbac_service.assign_role_to_user)(
        actor, user_id, payload, institution_id=institution_id
    )


@rbac_router.delete("/users/{user_id}/roles/{assignment_id}", guards=[AllowAny()])
async def revoke_user_role(
    actor: Annotated[AuthActor, Depends(require_permission("system.role.manage"))],
    user_id: UUID,
    assignment_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> dict[str, str]:
    return await sync_to_async(rbac_service.revoke_user_role)(
        actor, user_id, assignment_id, institution_id=institution_id
    )
