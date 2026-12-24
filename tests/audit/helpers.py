from __future__ import annotations

from apps.system.models import (
    Institution,
    Permission,
    Role,
    RolePermission,
    User,
    UserRoleAssignment,
)
from apps.system.permissions_catalog import seed_institution_default_roles


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def login(client, email: str, password: str, *, totp_code: str = "") -> dict:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password, "totp_code": totp_code},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def setup_two_tenants(prefix: str):
    """Create two isolated institutions with admins and a low-privilege role in inst_a."""
    inst_a = Institution.objects.create(
        code=f"{prefix}A", name=f"Audit Inst A {prefix}", slug=f"audit-a-{prefix.lower()}"
    )
    inst_b = Institution.objects.create(
        code=f"{prefix}B", name=f"Audit Inst B {prefix}", slug=f"audit-b-{prefix.lower()}"
    )
    role_a = seed_institution_default_roles(inst_a)
    role_b = seed_institution_default_roles(inst_b)

    admin_a = User.objects.create_user(
        email=f"admin_a@{prefix.lower()}.edu",
        password="AuditPassword!123",
        full_name="Admin A",
        institution=inst_a,
    )
    UserRoleAssignment.objects.create(institution=inst_a, user=admin_a, role=role_a)

    admin_b = User.objects.create_user(
        email=f"admin_b@{prefix.lower()}.edu",
        password="AuditPassword!123",
        full_name="Admin B",
        institution=inst_b,
    )
    UserRoleAssignment.objects.create(institution=inst_b, user=admin_b, role=role_b)

    # Read-only viewer role with all *.view permissions
    viewer_role = Role.objects.create(
        institution=inst_a, code="VIEWER", name="Read Only Viewer"
    )
    view_perms = list(Permission.objects.filter(code__endswith=".view"))
    RolePermission.objects.bulk_create(
        [RolePermission(institution=inst_a, role=viewer_role, permission=p) for p in view_perms]
    )
    viewer_a = User.objects.create_user(
        email=f"viewer_a@{prefix.lower()}.edu",
        password="AuditPassword!123",
        full_name="Viewer A",
        institution=inst_a,
    )
    UserRoleAssignment.objects.create(institution=inst_a, user=viewer_a, role=viewer_role)

    return inst_a, inst_b, admin_a, admin_b, viewer_a
