from __future__ import annotations

from uuid import UUID

from django.db import IntegrityError, transaction

from apps.core.errors import ConflictError, ForbiddenError, NotFoundError, ValidationDomainError
from apps.core.pagination import build_page_meta
from apps.core.rls import tenant_atomic
from apps.system.audit import record_audit
from apps.system.auth import AuthActor, resolve_target_institution
from apps.system.models import Campus, Department, Institution, User, UserRoleAssignment
from apps.system.permissions_catalog import seed_institution_default_roles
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


def _to_institution_out(inst: Institution) -> InstitutionOut:
    return InstitutionOut(
        id=inst.id,
        code=inst.code,
        name=inst.name,
        slug=inst.slug,
        status=inst.status,
        timezone=inst.timezone,
        dpdp_dpo_email=inst.dpdp_dpo_email,
        data_retention_days=inst.data_retention_days,
        settings_json=dict(inst.settings_json or {}),
        created_at=inst.created_at,
    )


def _to_campus_out(campus: Campus) -> CampusOut:
    return CampusOut(
        id=campus.id,
        institution_id=campus.institution_id,
        code=campus.code,
        name=campus.name,
        address=campus.address,
        city=campus.city,
        state=campus.state,
        country=campus.country,
        pincode=campus.pincode,
        is_main=campus.is_main,
        is_active=campus.is_active,
        created_at=campus.created_at,
    )


def _to_department_out(dept: Department) -> DepartmentOut:
    return DepartmentOut(
        id=dept.id,
        institution_id=dept.institution_id,
        campus_id=dept.campus_id,
        parent_id=dept.parent_id,
        code=dept.code,
        name=dept.name,
        department_type=dept.department_type,
        head_user_id=dept.head_user_id,
        is_active=dept.is_active,
        created_at=dept.created_at,
    )


def create_institution(actor: AuthActor, payload: InstitutionCreateIn) -> InstitutionOut:
    """Create a new tenant institution, seed RBAC defaults, and optionally create initial admin."""
    if not actor.is_platform_admin:
        raise ForbiddenError("Only platform administrators can create institutions")
    try:
        with transaction.atomic():
            inst = Institution.objects.create(
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                slug=payload.slug.strip().lower(),
                timezone=payload.timezone,
                dpdp_dpo_email=payload.dpdp_dpo_email.strip().lower(),
                data_retention_days=payload.data_retention_days,
            )
            with tenant_atomic(inst.id):
                admin_role = seed_institution_default_roles(inst)
                if payload.admin_email and payload.admin_password:
                    admin_user = User.objects.create_user(
                        email=payload.admin_email,
                        password=payload.admin_password,
                        full_name=payload.admin_full_name or f"{inst.code} Admin",
                        institution=inst,
                    )
                    UserRoleAssignment.objects.create(
                        institution=inst,
                        user=admin_user,
                        role=admin_role,
                        assigned_by=User.objects.filter(id=actor.user_id).first()
                        if actor.user_id
                        else None,
                    )
                record_audit(
                    institution_id=inst.id,
                    action="institution.created",
                    resource_type="Institution",
                    resource_id=inst.id,
                    actor_user_id=actor.user_id,
                    actor_email=actor.email,
                    ip_address=actor.ip_address,
                    metadata={"code": inst.code},
                )
    except IntegrityError as exc:
        raise ConflictError("Institution code or slug already exists") from exc
    return _to_institution_out(inst)


def list_institutions(actor: AuthActor) -> list[InstitutionOut]:
    if actor.is_platform_admin:
        qs = Institution.objects.all()
    elif actor.institution_id is not None:
        qs = Institution.objects.filter(id=actor.institution_id)
    else:
        return []
    return [_to_institution_out(inst) for inst in qs]


def get_institution(actor: AuthActor, institution_id: UUID) -> InstitutionOut:
    if not actor.is_platform_admin and actor.institution_id != institution_id:
        raise ForbiddenError("Cross-institution access is forbidden")
    inst = Institution.objects.filter(id=institution_id).first()
    if inst is None:
        raise NotFoundError("Institution not found")
    return _to_institution_out(inst)


def update_institution(
    actor: AuthActor, institution_id: UUID, payload: InstitutionUpdateIn
) -> InstitutionOut:
    if not actor.is_platform_admin and actor.institution_id != institution_id:
        raise ForbiddenError("Cross-institution access is forbidden")
    inst = Institution.objects.filter(id=institution_id).first()
    if inst is None:
        raise NotFoundError("Institution not found")

    if payload.status is not None:
        if not actor.is_platform_admin:
            raise ForbiddenError("Only platform administrators can change institution status")
        if payload.status not in Institution.Status.values:
            raise ValidationDomainError(f"Invalid institution status: {payload.status}")
        inst.status = payload.status
    if payload.name is not None:
        inst.name = payload.name.strip()
    if payload.timezone is not None:
        inst.timezone = payload.timezone
    if payload.dpdp_dpo_email is not None:
        inst.dpdp_dpo_email = payload.dpdp_dpo_email.strip().lower()
    if payload.data_retention_days is not None:
        inst.data_retention_days = payload.data_retention_days
    if payload.settings_json is not None:
        inst.settings_json = payload.settings_json

    with tenant_atomic(inst.id):
        inst.save()
        record_audit(
            institution_id=inst.id,
            action="institution.updated",
            resource_type="Institution",
            resource_id=inst.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
    return _to_institution_out(inst)


def create_campus(
    actor: AuthActor, payload: CampusCreateIn, *, institution_id: UUID | None = None
) -> CampusOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            campus = Campus.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                address=payload.address,
                city=payload.city,
                state=payload.state,
                country=payload.country,
                pincode=payload.pincode,
                is_main=payload.is_main,
            )
            record_audit(
                institution_id=inst_id,
                action="campus.created",
                resource_type="Campus",
                resource_id=campus.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
                ip_address=actor.ip_address,
                metadata={"code": campus.code},
            )
            return _to_campus_out(campus)
    except IntegrityError as exc:
        raise ConflictError("Campus code already exists in this institution") from exc


def list_campuses(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    page: int = 1,
    page_size: int = 20,
    is_active: bool | None = None,
) -> CampusPageOut:
    inst_id = resolve_target_institution(actor, institution_id)
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    with tenant_atomic(inst_id):
        qs = Campus.objects.filter(institution_id=inst_id)
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        items = [_to_campus_out(c) for c in qs[offset : offset + safe_size]]
    return CampusPageOut(
        items=items, meta=build_page_meta(page=safe_page, page_size=safe_size, total=total)
    )


def update_campus(
    actor: AuthActor,
    campus_id: UUID,
    payload: CampusUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> CampusOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        campus = Campus.objects.filter(institution_id=inst_id, id=campus_id).first()
        if campus is None:
            raise NotFoundError("Campus not found")
        campus_fields = (
            "name",
            "address",
            "city",
            "state",
            "country",
            "pincode",
            "is_main",
            "is_active",
        )
        for field in campus_fields:
            val = getattr(payload, field)
            if val is not None:
                setattr(campus, field, val)
        campus.save()
        record_audit(
            institution_id=inst_id,
            action="campus.updated",
            resource_type="Campus",
            resource_id=campus.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
        return _to_campus_out(campus)


def create_department(
    actor: AuthActor, payload: DepartmentCreateIn, *, institution_id: UUID | None = None
) -> DepartmentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.department_type not in Department.DepartmentType.values:
        raise ValidationDomainError(f"Invalid department_type: {payload.department_type}")
    try:
        with tenant_atomic(inst_id):
            if (
                payload.campus_id is not None
                and not Campus.objects.filter(institution_id=inst_id, id=payload.campus_id).exists()
            ):
                raise NotFoundError("Referenced campus not found")
            if (
                payload.parent_id is not None
                and not Department.objects.filter(
                    institution_id=inst_id, id=payload.parent_id
                ).exists()
            ):
                raise NotFoundError("Referenced parent department not found")
            dept = Department.objects.create(
                institution_id=inst_id,
                campus_id=payload.campus_id,
                parent_id=payload.parent_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                department_type=payload.department_type,
                head_user_id=payload.head_user_id,
            )
            record_audit(
                institution_id=inst_id,
                action="department.created",
                resource_type="Department",
                resource_id=dept.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
                ip_address=actor.ip_address,
                metadata={"code": dept.code},
            )
            return _to_department_out(dept)
    except IntegrityError as exc:
        raise ConflictError("Department code already exists in this institution") from exc


def list_departments(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    page: int = 1,
    page_size: int = 20,
    campus_id: UUID | None = None,
) -> DepartmentPageOut:
    inst_id = resolve_target_institution(actor, institution_id)
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    with tenant_atomic(inst_id):
        qs = Department.objects.filter(institution_id=inst_id)
        if campus_id is not None:
            qs = qs.filter(campus_id=campus_id)
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        items = [_to_department_out(d) for d in qs[offset : offset + safe_size]]
    return DepartmentPageOut(
        items=items, meta=build_page_meta(page=safe_page, page_size=safe_size, total=total)
    )


def update_department(
    actor: AuthActor,
    department_id: UUID,
    payload: DepartmentUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> DepartmentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        dept = Department.objects.filter(institution_id=inst_id, id=department_id).first()
        if dept is None:
            raise NotFoundError("Department not found")
        if payload.department_type is not None:
            if payload.department_type not in Department.DepartmentType.values:
                raise ValidationDomainError(f"Invalid department_type: {payload.department_type}")
            dept.department_type = payload.department_type
        for field in ("name", "campus_id", "parent_id", "head_user_id", "is_active"):
            val = getattr(payload, field)
            if val is not None:
                setattr(dept, field, val)
        dept.save()
        record_audit(
            institution_id=inst_id,
            action="department.updated",
            resource_type="Department",
            resource_id=dept.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
        return _to_department_out(dept)
