"""Composite fixture provider implementing PortalProvider for no-DB dev mode."""

from __future__ import annotations

from typing import Any

from apps.web.nav import ROLE_MENUS, V1_MODULES_BY_SLUG, role_label
from apps.web.providers.base import ActionResult
from apps.web.providers.fixtures.faculty_hod import (
    get_faculty_section,
    get_hod_section,
    perform_faculty_hod_action,
)
from apps.web.providers.fixtures.student import get_student_section, perform_student_action


def _minimal_role_section(role: str, section: str) -> dict[str, Any]:
    sec = section or "overview"
    nav_label = next(
        (item.label for item in ROLE_MENUS.get(role, ()) if item.slug == sec),
        sec.replace("-", " ").title(),
    )
    title = f"{role_label(role)} Dashboard" if sec == "overview" else nav_label
    return {
        "page_title": title,
        "subtitle": f"{role_label(role)} portal (no-DB fixture mode).",
        "kpis": [],
        "sections": [],
    }


class FixturePortalProvider:
    """No-database fixture provider returning portal-shaped data."""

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
        return _minimal_role_section(role, section)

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
        if role == "super_admin":
            return ActionResult(
                False,
                "Super Admin has read-only monitoring access and cannot modify records.",
            )
        if role == "student":
            return perform_student_action(tenant_id=tenant_id, action=action, payload=payload)
        if role in {"faculty", "hod"}:
            return perform_faculty_hod_action(
                tenant_id=tenant_id,
                role=role,
                action=action,
                payload=payload,
            )
        return ActionResult(
            False,
            f"Action '{action}' is unavailable in no-DB mode for role '{role}'.",
        )

    def get_workflows(self, *, tenant_id: str, user_id: str, role: str) -> dict[str, Any]:
        _ = tenant_id, user_id, role
        return {
            "page_title": "Institutional Workflows",
            "subtitle": "Connect PostgreSQL to view live approval queues.",
            "kpis": [],
            "sections": [],
        }

    def get_v1_module(
        self, *, tenant_id: str, user_id: str, role: str, module_slug: str
    ) -> dict[str, Any]:
        _ = tenant_id, user_id, role
        spec = V1_MODULES_BY_SLUG[module_slug]
        return {
            "page_title": f"{spec.title} ({spec.code})",
            "subtitle": spec.description,
            "kpis": [],
            "sections": [],
        }
