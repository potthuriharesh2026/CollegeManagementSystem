"""Provider interfaces and factory for web page data and actions."""

from __future__ import annotations

from typing import Any, Protocol

import msgspec
from django.conf import settings


class ActionResult(msgspec.Struct, frozen=True):
    """Standard result returned by provider mutation actions."""

    ok: bool
    message: str
    errors: dict[str, str] = msgspec.field(default_factory=dict)
    record_id: str | None = None


class PageData(msgspec.Struct):
    """Typed envelope passed from providers to page templates."""

    title: str
    subtitle: str
    kpis: list[dict[str, Any]] = msgspec.field(default_factory=list)
    sections: list[dict[str, Any]] = msgspec.field(default_factory=list)
    extra: dict[str, Any] = msgspec.field(default_factory=dict)


class PortalProvider(Protocol):
    """Unified provider contract implemented by fixtures (Phases 1-5) and ORM (Phase 6)."""

    def get_role_section(
        self,
        *,
        tenant_id: str,
        user_id: str,
        role: str,
        section: str,
        subtab: str = "",
        query: dict[str, str] | None = None,
    ) -> dict[str, Any]: ...

    def perform_action(
        self,
        *,
        tenant_id: str,
        user_id: str,
        role: str,
        action: str,
        payload: dict[str, Any],
    ) -> ActionResult: ...

    def get_workflows(self, *, tenant_id: str, user_id: str, role: str) -> dict[str, Any]: ...

    def get_v1_module(
        self, *, tenant_id: str, user_id: str, role: str, module_slug: str
    ) -> dict[str, Any]: ...


def get_provider() -> PortalProvider:
    """Return the active provider implementation based on settings."""
    if getattr(settings, "USE_FIXTURE_PROVIDERS", False):
        from apps.web.providers.fixtures.provider import FixturePortalProvider

        return FixturePortalProvider()
    from apps.web.providers.orm.provider import OrmPortalProvider

    return OrmPortalProvider()
