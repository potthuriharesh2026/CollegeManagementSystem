"""Shared context builder and security header helper for web pages."""

from __future__ import annotations

from typing import Any
from urllib.parse import parse_qs

from django.conf import settings
from django_bolt.shortcuts import render

from apps.web.auth import WebUser
from apps.web.nav import ROLE_MENUS, dashboard_path_for_role, modules_for_role, role_label


def parse_form_payload(request: Any) -> dict[str, str]:
    """Parse URL-encoded form body safely on both Bolt async and Django requests."""
    post_data = getattr(request, "POST", None)
    if post_data:
        return {str(k): str(v) for k, v in post_data.items()}
    raw_body = getattr(request, "body", b"")
    if isinstance(raw_body, bytes) and raw_body:
        parsed = parse_qs(raw_body.decode("utf-8", errors="ignore"), keep_blank_values=True)
        return {k: vals[-1] if vals else "" for k, vals in parsed.items()}
    return {}


def apply_security_headers(response: Any) -> Any:
    """Attach baseline security headers to HTML responses."""
    headers = getattr(response, "headers", None)
    if isinstance(headers, dict):
        headers.setdefault("X-Content-Type-Options", "nosniff")
        headers.setdefault("X-Frame-Options", "DENY")
        headers.setdefault("Referrer-Policy", "same-origin")
        headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
    return response


def render_dashboard(
    request: Any,
    user: WebUser,
    *,
    template_name: str = "web/dashboard/section.html",
    active_section: str = "overview",
    active_module: str = "",
    page_title: str = "Dashboard",
    data: dict[str, Any] | None = None,
    flash_success: str = "",
    flash_error: str = "",
    status: int = 200,
) -> Any:
    """Render a dashboard page with unified shell context and security headers."""
    context: dict[str, Any] = {
        "user": user,
        "role_label": role_label(user.role),
        "base_url": dashboard_path_for_role(user.role),
        "nav_items": ROLE_MENUS.get(user.role, ()),
        "v1_modules": modules_for_role(user.role),
        "active_section": active_section,
        "active_module": active_module,
        "page_title": page_title,
        "demo_mode": bool(getattr(settings, "DEMO_AUTH_ENABLED", False)),
        "flash_success": flash_success,
        "flash_error": flash_error,
    }
    if data:
        context.update(data)
    return apply_security_headers(render(request, template_name, context, status=status))
