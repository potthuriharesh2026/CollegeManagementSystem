from __future__ import annotations

from uuid import UUID

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError

from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.pagination import build_page_meta
from apps.core.rls import tenant_atomic
from apps.system.audit import record_audit
from apps.system.auth import AuthActor, resolve_target_institution
from apps.system.models import Permission, Role, RolePermission, User, UserRoleAssignment
from apps.system.permissions_catalog import ensure_permissions_seeded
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


def _to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        institution_id=user.institution_id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        is_active=user.is_active,
        is_platform_admin=user.is_platform_admin,
        mfa_enabled=user.mfa_enabled,
        mfa_enforced=user.mfa_enforced,
        created_at=user.created_at,
    )


def _to_role_out(role: Role) -> RoleOut:
    perms = sorted(
        RolePermission.objects.filter(institution_id=role.institution_id, role=role).values_list(
            "permission__code", flat=True
        )
    )
    return RoleOut(
        id=role.id,
        institution_id=role.institution_id,
        code=role.code,
        name=role.name,
        description=role.description,
        is_system_role=role.is_system_role,
        is_active=role.is_active,
        permissions=perms,
    )


def create_tenant_user(
    actor: AuthActor, payload: UserCreateIn, *, institution_id: UUID | None = None
) -> UserOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        validate_password(payload.password)
    except DjangoValidationError as exc:
        raise ValidationDomainError("; ".join(exc.messages)) from exc

    try:
        with tenant_atomic(inst_id):
            user = User.objects.create_user(
                email=payload.email,
                password=payload.password,
                full_name=payload.full_name.strip(),
                institution_id=inst_id,
                phone=payload.phone.strip(),
                mfa_enforced=payload.mfa_enforced,
            )
            if payload.role_codes:
                roles = list(
                    Role.objects.filter(
                        institution_id=inst_id, code__in=payload.role_codes, is_active=True
                    )
                )
                for role in roles:
                    UserRoleAssignment.objects.create(
                        institution_id=inst_id,
                        user=user,
                        role=role,
                        assigned_by_id=actor.user_id,
                    )
            record_audit(
                institution_id=inst_id,
                action="user.created",
                resource_type="User",
                resource_id=user.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
                ip_address=actor.ip_address,
                metadata={"email": user.email, "role_codes": payload.role_codes},
            )
            return _to_user_out(user)
    except IntegrityError as exc:
        raise ConflictError("A user with this email already exists") from exc


def list_tenant_users(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> UserPageOut:
    inst_id = resolve_target_institution(actor, institution_id)
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    qs = User.objects.filter(institution_id=inst_id, deleted_at__isnull=True).order_by(
        "-created_at"
    )
    total = qs.count()
    offset = (safe_page - 1) * safe_size
    items = [_to_user_out(u) for u in qs[offset : offset + safe_size]]
    return UserPageOut(
        items=items, meta=build_page_meta(page=safe_page, page_size=safe_size, total=total)
    )


def get_tenant_user(
    actor: AuthActor, user_id: UUID, *, institution_id: UUID | None = None
) -> UserOut:
    inst_id = resolve_target_institution(actor, institution_id)
    user = User.objects.filter(id=user_id, institution_id=inst_id, deleted_at__isnull=True).first()
    if user is None:
        raise NotFoundError("User not found")
    return _to_user_out(user)


def update_tenant_user(
    actor: AuthActor,
    user_id: UUID,
    payload: UserUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> UserOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        user = User.objects.filter(
            id=user_id, institution_id=inst_id, deleted_at__isnull=True
        ).first()
        if user is None:
            raise NotFoundError("User not found")
        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()
        if payload.phone is not None:
            user.phone = payload.phone.strip()
        if payload.is_active is not None:
            user.is_active = payload.is_active
        if payload.mfa_enforced is not None:
            user.mfa_enforced = payload.mfa_enforced
        user.save()
        record_audit(
            institution_id=inst_id,
            action="user.updated",
            resource_type="User",
            resource_id=user.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
        return _to_user_out(user)


def list_permissions() -> list[PermissionOut]:
    perms = ensure_permissions_seeded()
    return [
        PermissionOut(id=p.id, code=p.code, module=p.module, description=p.description)
        for p in perms
    ]


def create_role(
    actor: AuthActor, payload: RoleCreateIn, *, institution_id: UUID | None = None
) -> RoleOut:
    inst_id = resolve_target_institution(actor, institution_id)
    ensure_permissions_seeded()
    try:
        with tenant_atomic(inst_id):
            role = Role.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                description=payload.description.strip(),
            )
            if payload.permission_codes:
                perms = list(Permission.objects.filter(code__in=payload.permission_codes))
                RolePermission.objects.bulk_create(
                    [
                        RolePermission(institution_id=inst_id, role=role, permission=p)
                        for p in perms
                    ],
                    ignore_conflicts=True,
                )
            record_audit(
                institution_id=inst_id,
                action="role.created",
                resource_type="Role",
                resource_id=role.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
                ip_address=actor.ip_address,
                metadata={"code": role.code},
            )
            return _to_role_out(role)
    except IntegrityError as exc:
        raise ConflictError("Role code already exists in this institution") from exc


def list_roles(actor: AuthActor, *, institution_id: UUID | None = None) -> list[RoleOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        roles = list(Role.objects.filter(institution_id=inst_id))
        return [_to_role_out(r) for r in roles]


def update_role(
    actor: AuthActor,
    role_id: UUID,
    payload: RoleUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> RoleOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        role = Role.objects.filter(institution_id=inst_id, id=role_id).first()
        if role is None:
            raise NotFoundError("Role not found")
        if payload.name is not None:
            role.name = payload.name.strip()
        if payload.description is not None:
            role.description = payload.description.strip()
        if payload.is_active is not None:
            role.is_active = payload.is_active
        role.save(update_fields=["name", "description", "is_active", "updated_at"])
        return _to_role_out(role)


def set_role_permissions(
    actor: AuthActor,
    role_id: UUID,
    payload: RolePermissionsSetIn,
    *,
    institution_id: UUID | None = None,
) -> RoleOut:
    inst_id = resolve_target_institution(actor, institution_id)
    ensure_permissions_seeded()
    with tenant_atomic(inst_id):
        role = Role.objects.filter(institution_id=inst_id, id=role_id).first()
        if role is None:
            raise NotFoundError("Role not found")
        perms = list(Permission.objects.filter(code__in=payload.permission_codes))
        found_codes = {p.code for p in perms}
        missing = sorted(set(payload.permission_codes) - found_codes)
        if missing:
            raise ValidationDomainError(f"Unknown permission codes: {', '.join(missing)}")

        RolePermission.objects.filter(institution_id=inst_id, role=role).delete()
        RolePermission.objects.bulk_create(
            [RolePermission(institution_id=inst_id, role=role, permission=p) for p in perms]
        )
        record_audit(
            institution_id=inst_id,
            action="role.permissions_updated",
            resource_type="Role",
            resource_id=role.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"permissions": sorted(found_codes)},
        )
        return _to_role_out(role)


def assign_role_to_user(
    actor: AuthActor,
    user_id: UUID,
    payload: AssignUserRoleIn,
    *,
    institution_id: UUID | None = None,
) -> UserRoleOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        target_user = User.objects.filter(
            id=user_id, institution_id=inst_id, deleted_at__isnull=True
        ).first()
        if target_user is None:
            raise NotFoundError("User not found in institution")
        role = Role.objects.filter(
            institution_id=inst_id, id=payload.role_id, is_active=True
        ).first()
        if role is None:
            raise NotFoundError("Role not found")

        assignment = UserRoleAssignment.objects.create(
            institution_id=inst_id,
            user=target_user,
            role=role,
            campus_id=payload.campus_id,
            department_id=payload.department_id,
            assigned_by_id=actor.user_id,
            expires_at=payload.expires_at,
        )
        record_audit(
            institution_id=inst_id,
            action="role.assigned",
            resource_type="UserRoleAssignment",
            resource_id=assignment.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"target_user_id": str(target_user.id), "role_code": role.code},
        )
        return UserRoleOut(
            id=assignment.id,
            user_id=assignment.user_id,
            role_id=assignment.role_id,
            role_code=role.code,
            role_name=role.name,
            campus_id=assignment.campus_id,
            department_id=assignment.department_id,
            expires_at=assignment.expires_at,
            is_active=assignment.is_active,
        )


def revoke_user_role(
    actor: AuthActor,
    user_id: UUID,
    assignment_id: UUID,
    *,
    institution_id: UUID | None = None,
) -> dict[str, str]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        assignment = UserRoleAssignment.objects.filter(
            institution_id=inst_id, id=assignment_id, user_id=user_id, is_active=True
        ).first()
        if assignment is None:
            raise NotFoundError("Role assignment not found")
        assignment.is_active = False
        assignment.save(update_fields=["is_active", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="role.revoked",
            resource_type="UserRoleAssignment",
            resource_id=assignment.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"target_user_id": str(user_id)},
        )
    return {"status": "revoked"}
