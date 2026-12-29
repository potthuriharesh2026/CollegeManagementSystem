"""Composite fixture provider implementing PortalProvider for Phases 1-5."""

from __future__ import annotations

from typing import Any

from apps.web.providers.base import ActionResult
from apps.web.providers.fixtures.faculty_hod import (
    get_faculty_section,
    get_hod_section,
    perform_faculty_hod_action,
)
from apps.web.providers.fixtures.other_roles import (
    get_other_role_section,
    get_v1_module_data,
    get_workflows_data,
    perform_other_role_action,
)
from apps.web.providers.fixtures.student import get_student_section, perform_student_action


class FixturePortalProvider:
    """No-database fixture provider returning exact portal-shaped data."""

    def get_role_section(
        self,
        *,
        tenant_id: str,
        user_id: str,
        role: str,
        section: str,
        subtab: str = "",
        query: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        _ = query
        if role == "student":
            return get_student_section(
                tenant_id=tenant_id,
                user_id=user_id,
                section=section,
                subtab=subtab,
            )
        if role == "faculty":
            return get_faculty_section(tenant_id=tenant_id, section=section)
        if role == "hod":
            return get_hod_section(tenant_id=tenant_id, section=section)
        return get_other_role_section(tenant_id=tenant_id, role=role, section=section)

    def perform_action(
        self,
        *,
        tenant_id: str,
        user_id: str,
        role: str,
        action: str,
        payload: dict[str, Any],
    ) -> ActionResult:
        _ = user_id
        if role == "student":
            return perform_student_action(tenant_id=tenant_id, action=action, payload=payload)
        if role in {"faculty", "hod"}:
            return perform_faculty_hod_action(
                tenant_id=tenant_id,
                role=role,
                action=action,
                payload=payload,
            )
        return perform_other_role_action(
            tenant_id=tenant_id,
            role=role,
            action=action,
            payload=payload,
        )

    def get_workflows(self, *, tenant_id: str, user_id: str, role: str) -> dict[str, Any]:
        _ = user_id, role
        return get_workflows_data(tenant_id=tenant_id)

    def get_v1_module(
        self, *, tenant_id: str, user_id: str, role: str, module_slug: str
    ) -> dict[str, Any]:
        _ = user_id, role
        return get_v1_module_data(module_slug=module_slug, tenant_id=tenant_id)
