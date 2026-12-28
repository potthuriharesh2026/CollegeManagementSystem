from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class Campus(TenantScopedModel):
    """Physical or virtual campus belonging to an institution."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    address = models.TextField(blank=True, default="")
    city = models.CharField(max_length=128, blank=True, default="")
    state = models.CharField(max_length=128, blank=True, default="")
    country = models.CharField(max_length=64, default="India")
    pincode = models.CharField(max_length=16, blank=True, default="")
    is_main = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "system_campus"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_campus_inst_code")
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class School(TenantScopedModel):
    """College, school, or faculty grouping between Campus and Department."""

    campus = models.ForeignKey(
        Campus, on_delete=models.PROTECT, null=True, blank=True, related_name="schools"
    )
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    dean_user = models.ForeignKey(
        "system.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="headed_schools",
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "system_school"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_school_inst_code")
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class Department(TenantScopedModel):
    """Academic, administrative, or support department within an institution."""

    class DepartmentType(models.TextChoices):
        ACADEMIC = "ACADEMIC", "Academic"
        ADMIN = "ADMIN", "Administrative"
        SUPPORT = "SUPPORT", "Support"

    campus = models.ForeignKey(
        Campus, on_delete=models.PROTECT, null=True, blank=True, related_name="departments"
    )
    school = models.ForeignKey(
        School, on_delete=models.SET_NULL, null=True, blank=True, related_name="departments"
    )
    parent = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="children"
    )
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    department_type = models.CharField(
        max_length=16, choices=DepartmentType.choices, default=DepartmentType.ACADEMIC
    )
    head_user = models.ForeignKey(
        "system.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="headed_departments",
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "system_department"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_dept_inst_code")
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"
