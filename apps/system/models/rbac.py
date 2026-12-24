from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel, TimestampedUUIDModel


class Permission(TimestampedUUIDModel):
    """Global platform permission catalog referenced by tenant roles."""

    code = models.CharField(max_length=96, unique=True)
    module = models.CharField(max_length=32, db_index=True)
    description = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "system_permission"
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class Role(TenantScopedModel):
    """Tenant-scoped RBAC role."""

    code = models.CharField(max_length=64)
    name = models.CharField(max_length=128)
    description = models.CharField(max_length=255, blank=True, default="")
    is_system_role = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "system_role"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_role_inst_code")
        ]

    def __str__(self) -> str:
        return f"{self.code} ({self.name})"


class RolePermission(TenantScopedModel):
    """Join table granting a catalog Permission to a tenant Role."""

    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="role_permissions")
    permission = models.ForeignKey(
        Permission, on_delete=models.CASCADE, related_name="role_assignments"
    )

    class Meta:
        db_table = "system_role_permission"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "role", "permission"],
                name="uq_role_perm_inst_role_perm",
            )
        ]


class UserRoleAssignment(TenantScopedModel):
    """Assigns a tenant Role to a User with optional campus/department scope."""

    user = models.ForeignKey(
        "system.User", on_delete=models.CASCADE, related_name="role_assignments"
    )
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="user_assignments")
    campus = models.ForeignKey(
        "system.Campus", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    department = models.ForeignKey(
        "system.Department", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    assigned_by = models.ForeignKey(
        "system.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "system_user_role"
        indexes = [
            models.Index(fields=["institution", "user", "is_active"], name="idx_userrole_lookup"),
        ]
