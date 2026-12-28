from __future__ import annotations

from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from apps.core.errors import ConflictError, ValidationDomainError
from apps.system.auth import AuthActor
from apps.system.models import Permission, Role
from apps.system.schemas import (
    AssignUserRoleIn,
    RoleCreateIn,
    RolePermissionsSetIn,
    RoleUpdateIn,
    UserCreateIn,
    UserUpdateIn,
)
from apps.system.services import rbac_service


def _admin_actor(inst_id) -> AuthActor:
    return AuthActor(
        user_id=uuid4(),
        email="admin@inst.edu",
        institution_id=inst_id,
        is_platform_admin=False,
        permissions=frozenset({"system.user.manage", "system.role.manage"}),
        role_codes=frozenset({"INSTITUTION_ADMIN"}),
        auth_type="jwt",
    )


def test_create_role_rejects_unknown_permission_codes() -> None:
    inst_id = uuid4()
    actor = _admin_actor(inst_id)
    found_perm = SimpleNamespace(id=uuid4(), code="system.campus.view")

    with (
        patch("apps.system.services.rbac_service.ensure_permissions_seeded"),
        patch(
            "apps.system.services.rbac_service.Permission.objects.filter", return_value=[found_perm]
        ),
        pytest.raises(ValidationDomainError, match="Unknown permission codes: bad.perm.code"),
    ):
        rbac_service.create_role(
            actor,
            RoleCreateIn(
                code="HOD",
                name="Head of Dept",
                permission_codes=["system.campus.view", "bad.perm.code"],
            ),
        )


def test_create_tenant_user_rejects_unknown_or_inactive_role_codes() -> None:
    inst_id = uuid4()
    actor = _admin_actor(inst_id)
    valid_role = SimpleNamespace(id=uuid4(), code="HOD")

    with (
        patch("apps.system.services.rbac_service.validate_password"),
        patch("apps.system.services.rbac_service.tenant_atomic", return_value=nullcontext()),
        patch("apps.system.services.rbac_service.Role.objects.filter", return_value=[valid_role]),
        pytest.raises(ValidationDomainError, match="Unknown or inactive role codes: NOPE"),
    ):
        rbac_service.create_tenant_user(
            actor,
            UserCreateIn(
                email="u@inst.edu",
                full_name="Test User",
                password="VeryStrongPassword!123",
                role_codes=["hod", "nope"],
            ),
        )


def test_update_role_protects_system_role_and_invalidates_tokens_on_toggle() -> None:
    inst_id = uuid4()
    actor = _admin_actor(inst_id)
    sys_role = SimpleNamespace(
        id=uuid4(),
        institution_id=inst_id,
        code="INSTITUTION_ADMIN",
        name="Admin",
        description="",
        is_system_role=True,
        is_active=True,
        save=MagicMock(),
    )

    with (
        patch("apps.system.services.rbac_service.tenant_atomic", return_value=nullcontext()),
        patch("apps.system.services.rbac_service.Role.objects.filter") as mock_filter,
    ):
        mock_filter.return_value.first.return_value = sys_role
        with pytest.raises(ValidationDomainError, match="System roles cannot be deactivated"):
            rbac_service.update_role(actor, sys_role.id, RoleUpdateIn(is_active=False))

    custom_role = SimpleNamespace(
        id=uuid4(),
        institution_id=inst_id,
        code="LIBRARIAN",
        name="Librarian",
        description="",
        is_system_role=False,
        is_active=True,
        save=MagicMock(),
    )
    with (
        patch("apps.system.services.rbac_service.tenant_atomic", return_value=nullcontext()),
        patch("apps.system.services.rbac_service.Role.objects.filter") as mock_filter,
        patch("apps.system.services.rbac_service._invalidate_role_holders_tokens") as mock_inval,
        patch("apps.system.services.rbac_service._to_role_out", return_value=MagicMock()),
    ):
        mock_filter.return_value.first.return_value = custom_role
        rbac_service.update_role(actor, custom_role.id, RoleUpdateIn(is_active=False))
        mock_inval.assert_called_once_with(inst_id, custom_role.id)


def test_set_role_permissions_invalidates_role_holder_tokens() -> None:
    inst_id = uuid4()
    actor = _admin_actor(inst_id)
    role = Role(id=uuid4(), institution_id=inst_id, code="HOD", name="HOD")
    perm = Permission(id=uuid4(), code="system.campus.view", module="system")

    with (
        patch("apps.system.services.rbac_service.ensure_permissions_seeded"),
        patch("apps.system.services.rbac_service.tenant_atomic", return_value=nullcontext()),
        patch("apps.system.services.rbac_service.Role.objects.filter") as mock_role_filter,
        patch("apps.system.services.rbac_service.Permission.objects.filter", return_value=[perm]),
        patch("apps.system.services.rbac_service.RolePermission.objects.filter") as mock_rp_filter,
        patch("apps.system.services.rbac_service.RolePermission.objects.bulk_create"),
        patch("apps.system.services.rbac_service._invalidate_role_holders_tokens") as mock_inval,
        patch("apps.system.services.rbac_service.record_audit"),
        patch("apps.system.services.rbac_service._to_role_out", return_value=MagicMock()),
    ):
        mock_role_filter.return_value.first.return_value = role
        rbac_service.set_role_permissions(
            actor, role.id, RolePermissionsSetIn(permission_codes=["system.campus.view"])
        )
        mock_rp_filter.return_value.delete.assert_called_once()
        mock_inval.assert_called_once_with(inst_id, role.id)


def test_assign_role_validates_campus_department_duplicates_and_bumps_token() -> None:
    inst_id = uuid4()
    actor = _admin_actor(inst_id)
    target_user = SimpleNamespace(id=uuid4(), institution_id=inst_id)
    role = SimpleNamespace(id=uuid4(), institution_id=inst_id, code="HOD", name="HOD")
    campus_id = uuid4()
    other_campus_id = uuid4()
    dept_id = uuid4()

    with (
        patch("apps.system.services.rbac_service.tenant_atomic", return_value=nullcontext()),
        patch("apps.system.services.rbac_service.User.objects.filter") as mock_user_filter,
        patch("apps.system.services.rbac_service.Role.objects.filter") as mock_role_filter,
        patch("apps.system.services.rbac_service.Campus.objects.filter") as mock_campus_filter,
    ):
        mock_user_filter.return_value.first.return_value = target_user
        mock_role_filter.return_value.first.return_value = role
        mock_campus_filter.return_value.exists.return_value = False
        with pytest.raises(ValidationDomainError, match="Campus not found in institution"):
            rbac_service.assign_role_to_user(
                actor,
                target_user.id,
                AssignUserRoleIn(role_id=role.id, campus_id=campus_id),
            )

    # Department belonging to another campus is rejected
    with (
        patch("apps.system.services.rbac_service.tenant_atomic", return_value=nullcontext()),
        patch("apps.system.services.rbac_service.User.objects.filter") as mock_user_filter,
        patch("apps.system.services.rbac_service.Role.objects.filter") as mock_role_filter,
        patch("apps.system.services.rbac_service.Campus.objects.filter") as mock_campus_filter,
        patch("apps.system.services.rbac_service.Department.objects.filter") as mock_dept_filter,
    ):
        mock_user_filter.return_value.first.return_value = target_user
        mock_role_filter.return_value.first.return_value = role
        mock_campus_filter.return_value.exists.return_value = True
        mock_dept_filter.return_value.first.return_value = SimpleNamespace(
            id=dept_id, campus_id=other_campus_id
        )
        with pytest.raises(
            ValidationDomainError, match="Department does not belong to the specified campus"
        ):
            rbac_service.assign_role_to_user(
                actor,
                target_user.id,
                AssignUserRoleIn(role_id=role.id, campus_id=campus_id, department_id=dept_id),
            )

    # Duplicate active assignment is rejected with ConflictError
    with (
        patch("apps.system.services.rbac_service.tenant_atomic", return_value=nullcontext()),
        patch("apps.system.services.rbac_service.User.objects.filter") as mock_user_filter,
        patch("apps.system.services.rbac_service.Role.objects.filter") as mock_role_filter,
        patch("apps.system.services.rbac_service.UserRoleAssignment.objects.filter") as mock_ura,
    ):
        mock_user_filter.return_value.first.return_value = target_user
        mock_role_filter.return_value.first.return_value = role
        mock_ura.return_value.exists.return_value = True
        with pytest.raises(ConflictError, match="Role assignment already exists"):
            rbac_service.assign_role_to_user(
                actor, target_user.id, AssignUserRoleIn(role_id=role.id)
            )

    # Valid assignment bumps target user's token_version
    assignment = SimpleNamespace(
        id=uuid4(),
        user_id=target_user.id,
        role_id=role.id,
        campus_id=None,
        department_id=None,
        expires_at=None,
        is_active=True,
    )
    with (
        patch("apps.system.services.rbac_service.tenant_atomic", return_value=nullcontext()),
        patch("apps.system.services.rbac_service.User.objects.filter") as mock_user_filter,
        patch("apps.system.services.rbac_service.Role.objects.filter") as mock_role_filter,
        patch("apps.system.services.rbac_service.UserRoleAssignment.objects.filter") as mock_ura,
        patch(
            "apps.system.services.rbac_service.UserRoleAssignment.objects.create",
            return_value=assignment,
        ),
        patch("apps.system.services.rbac_service._bump_users_token_version") as mock_bump,
        patch("apps.system.services.rbac_service.record_audit"),
    ):
        mock_user_filter.return_value.first.return_value = target_user
        mock_role_filter.return_value.first.return_value = role
        mock_ura.return_value.exists.return_value = False
        out = rbac_service.assign_role_to_user(
            actor, target_user.id, AssignUserRoleIn(role_id=role.id)
        )
        assert out.role_code == "HOD"
        mock_bump.assert_called_once_with([target_user.id])


def test_revoke_role_and_deactivate_user_invalidate_tokens_and_sessions() -> None:
    inst_id = uuid4()
    actor = _admin_actor(inst_id)
    target_user_id = uuid4()
    assignment = SimpleNamespace(id=uuid4(), is_active=True, save=MagicMock())

    with (
        patch("apps.system.services.rbac_service.tenant_atomic", return_value=nullcontext()),
        patch("apps.system.services.rbac_service.UserRoleAssignment.objects.filter") as mock_ura,
        patch("apps.system.services.rbac_service._bump_users_token_version") as mock_bump,
        patch("apps.system.services.rbac_service.record_audit"),
    ):
        mock_ura.return_value.first.return_value = assignment
        res = rbac_service.revoke_user_role(actor, target_user_id, assignment.id)
        assert res == {"status": "revoked"}
        assert assignment.is_active is False
        mock_bump.assert_called_once_with([target_user_id])

    user = SimpleNamespace(
        id=target_user_id,
        institution_id=inst_id,
        email="u@inst.edu",
        full_name="User",
        phone="",
        is_active=True,
        is_platform_admin=False,
        mfa_enabled=False,
        mfa_enforced=False,
        token_version=2,
        created_at=None,
        save=MagicMock(),
    )
    with (
        patch("apps.system.services.rbac_service.tenant_atomic", return_value=nullcontext()),
        patch("apps.system.services.rbac_service.User.objects.filter") as mock_user_filter,
        patch("apps.system.services.rbac_service.UserSession.objects.filter") as mock_sess_filter,
        patch("apps.system.services.rbac_service.record_audit"),
    ):
        mock_user_filter.return_value.first.return_value = user
        rbac_service.update_tenant_user(actor, target_user_id, UserUpdateIn(is_active=False))
        assert user.is_active is False
        assert user.token_version == 3
        mock_sess_filter.return_value.update.assert_called_once()
