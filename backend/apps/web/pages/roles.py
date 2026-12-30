"""Remaining 9 role dashboards, workflows, and generic /api/v1 module workspaces (Phase 4)."""

from __future__ import annotations

from typing import Annotated, Any

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Query
from django_bolt.shortcuts import render

from apps.web.auth import require_web_access
from apps.web.middleware import build_web_middleware
from apps.web.nav import ROLE_ROUTES, V1_MODULES_BY_SLUG, role_label
from apps.web.pages.common import (
    apply_security_headers,
    parse_form_payload,
    render_dashboard,
    validate_role_section,
)
from apps.web.providers.base import get_provider

other_roles_web_router = Router(middleware=build_web_middleware(), tags=["web-roles"])

_REMAINING_ROLES = (
    "academic_admin",
    "accountant",
    "exam_controller",
    "library",
    "naac",
    "non_teaching_staff",
    "parent",
    "principal",
    "super_admin",
)


def _register_role_routes(role: str) -> None:
    path = ROLE_ROUTES[role]

    @other_roles_web_router.get(path, guards=[AllowAny()])
    async def _get_view(
        request: Any,
        section: Annotated[str, Query()] = "overview",
        q: Annotated[str, Query()] = "",
        category: Annotated[str, Query()] = "",
        _role: str = role,
    ) -> Any:
        user, err = await sync_to_async(require_web_access)(request, allowed_roles=(_role,))
        if err is not None:
            return err
        assert user is not None
        sec, sec_err = validate_role_section(request, user, section)
        if sec_err is not None:
            return sec_err
        data = await sync_to_async(get_provider().get_role_section)(
            tenant_id=user.institution_id,
            user_id=user.id,
            role=_role,
            section=sec,
            query={"q": q, "category": category},
        )
        return render_dashboard(
            request,
            user,
            template_name=data.get("template_override"),
            active_section=sec,
            page_title=str(data.get("page_title") or f"{role_label(_role)} Dashboard"),
            data=data,
        )

    @other_roles_web_router.post(path, guards=[AllowAny()])
    async def _post_view(
        request: Any,
        section: Annotated[str, Query()] = "overview",
        _role: str = role,
    ) -> Any:
        user, err = await sync_to_async(require_web_access)(request, allowed_roles=(_role,))
        if err is not None:
            return err
        assert user is not None
        if user.role == "super_admin":
            return apply_security_headers(
                render(
                    request,
                    "errors/403.html",
                    {
                        "title": "Read-Only Role",
                        "message": (
                            "Super Admin has read-only monitoring access "
                            "and cannot modify records."
                        ),
                    },
                    status=403,
                )
            )
        sec, sec_err = validate_role_section(request, user, section)
        if sec_err is not None:
            return sec_err
        payload = parse_form_payload(request)
        result = await sync_to_async(get_provider().perform_action)(
            tenant_id=user.institution_id,
            user_id=user.id,
            role=_role,
            action=payload.get("action", ""),
            payload=payload,
        )
        data = await sync_to_async(get_provider().get_role_section)(
            tenant_id=user.institution_id,
            user_id=user.id,
            role=_role,
            section=sec,
        )
        return render_dashboard(
            request,
            user,
            template_name=data.get("template_override"),
            active_section=sec,
            page_title=str(data.get("page_title") or f"{role_label(_role)} Dashboard"),
            data=data,
            flash_success=result.message if result.ok else "",
            flash_error=result.message if not result.ok else "",
            status=200 if result.ok else 400,
        )

    _get_view.__name__ = f"{role}_dashboard"
    _post_view.__name__ = f"{role}_action"


for _r in _REMAINING_ROLES:
    _register_role_routes(_r)


@other_roles_web_router.get("/workflows", guards=[AllowAny()])
async def workflows_page(request: Any) -> Any:
    """Render shared institutional workflows page for any authenticated role."""
    user, err = await sync_to_async(require_web_access)(request)
    if err is not None:
        return err
    assert user is not None
    data = await sync_to_async(get_provider().get_workflows)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role=user.role,
    )
    return render_dashboard(
        request,
        user,
        template_name="dashboard/section.html",
        active_section="workflows",
        page_title=str(data.get("page_title") or "Institutional Workflows"),
        data=data,
    )


@other_roles_web_router.post("/workflows", guards=[AllowAny()])
async def workflows_action(request: Any) -> Any:
    """Handle CSRF-protected workflow approve/reject decisions."""
    user, err = await sync_to_async(require_web_access)(request)
    if err is not None:
        return err
    assert user is not None
    if user.role == "super_admin":
        return apply_security_headers(
            render(
                request,
                "errors/403.html",
                {
                    "title": "Read-Only Role",
                    "message": (
                        "Super Admin has read-only monitoring access and cannot decide workflows."
                    ),
                },
                status=403,
            )
        )
    payload = parse_form_payload(request)
    result = await sync_to_async(get_provider().perform_action)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role=user.role,
        action=payload.get("action", ""),
        payload=payload,
    )
    data = await sync_to_async(get_provider().get_workflows)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role=user.role,
    )
    return render_dashboard(
        request,
        user,
        template_name="dashboard/section.html",
        active_section="workflows",
        page_title=str(data.get("page_title") or "Institutional Workflows"),
        data=data,
        flash_success=result.message if result.ok else "",
        flash_error=result.message if not result.ok else "",
        status=200 if result.ok else 400,
    )


@other_roles_web_router.get("/modules/{module_slug}", guards=[AllowAny()])
async def v1_module_workspace(request: Any, module_slug: str) -> Any:
    """Render a generic /api/v1 module workspace enforcing role access."""
    user, err = await sync_to_async(require_web_access)(request)
    if err is not None:
        return err
    assert user is not None
    spec = V1_MODULES_BY_SLUG.get(module_slug)
    if spec is None:
        return apply_security_headers(
            render(
                request,
                "errors/404.html",
                {"title": "Module Not Found", "message": "Unknown module workspace."},
                status=404,
            )
        )
    if user.role not in spec.allowed_roles:
        return apply_security_headers(
            render(
                request,
                "errors/403.html",
                {
                    "title": "Access Denied",
                    "message": f"Your role ({role_label(user.role)}) cannot access {spec.title}.",
                },
                status=403,
            )
        )
    data = await sync_to_async(get_provider().get_v1_module)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role=user.role,
        module_slug=module_slug,
    )
    return render_dashboard(
        request,
        user,
        template_name="dashboard/section.html",
        active_section="",
        active_module=module_slug,
        page_title=str(data.get("page_title") or spec.title),
        data=data,
    )


@other_roles_web_router.post("/modules/{module_slug}", guards=[AllowAny()])
async def v1_module_action(request: Any, module_slug: str) -> Any:
    """Handle CSRF-protected create actions on generic /api/v1 module workspaces."""
    user, err = await sync_to_async(require_web_access)(request)
    if err is not None:
        return err
    assert user is not None
    if user.role == "super_admin":
        return apply_security_headers(
            render(
                request,
                "errors/403.html",
                {
                    "title": "Read-Only Role",
                    "message": (
                        "Super Admin has read-only monitoring access and cannot modify modules."
                    ),
                },
                status=403,
            )
        )
    spec = V1_MODULES_BY_SLUG.get(module_slug)
    if spec is None:
        return apply_security_headers(
            render(
                request,
                "errors/404.html",
                {"title": "Module Not Found", "message": "Unknown module workspace."},
                status=404,
            )
        )
    if user.role not in spec.allowed_roles:
        return apply_security_headers(
            render(
                request,
                "errors/403.html",
                {
                    "title": "Access Denied",
                    "message": f"Your role ({role_label(user.role)}) cannot modify {spec.title}.",
                },
                status=403,
            )
        )
    payload = parse_form_payload(request)
    result = await sync_to_async(get_provider().perform_action)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role=user.role,
        action=f"v1-create:{module_slug}",
        payload=payload,
    )
    data = await sync_to_async(get_provider().get_v1_module)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role=user.role,
        module_slug=module_slug,
    )
    return render_dashboard(
        request,
        user,
        template_name="dashboard/section.html",
        active_section="",
        active_module=module_slug,
        page_title=str(data.get("page_title") or spec.title),
        data=data,
        flash_success=result.message if result.ok else "",
        flash_error=result.message if not result.ok else "",
        status=200 if result.ok else 400,
    )
