"""Student dashboard web router (Phase 2 — all 21 modules + sub-tabs + actions)."""

from __future__ import annotations

from typing import Annotated, Any

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Query

from apps.web.auth import require_web_access
from apps.web.middleware import build_web_middleware
from apps.web.pages.common import parse_form_payload, render_dashboard, validate_role_section
from apps.web.providers.base import get_provider

student_web_router = Router(middleware=build_web_middleware(), tags=["web-student"])


@student_web_router.get("/student", guards=[AllowAny()])
async def student_dashboard(
    request: Any,
    section: Annotated[str, Query()] = "overview",
    tab: Annotated[str, Query()] = "",
) -> Any:
    """Render any Student dashboard module and optional sub-tab."""
    user, err = await sync_to_async(require_web_access)(request, allowed_roles=("student",))
    if err is not None:
        return err
    assert user is not None
    sec, sec_err = validate_role_section(request, user, section)
    if sec_err is not None:
        return sec_err
    data = await sync_to_async(get_provider().get_role_section)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role="student",
        section=sec,
        subtab=tab,
    )
    return render_dashboard(
        request,
        user,
        active_section=sec,
        page_title=str(data.get("page_title") or "Student Dashboard"),
        data=data,
    )


@student_web_router.post("/student", guards=[AllowAny()])
async def student_action(
    request: Any,
    section: Annotated[str, Query()] = "overview",
) -> Any:
    """Handle CSRF-protected Student form submissions (certificates, leaves, requests)."""
    user, err = await sync_to_async(require_web_access)(request, allowed_roles=("student",))
    if err is not None:
        return err
    assert user is not None
    sec, sec_err = validate_role_section(request, user, section)
    if sec_err is not None:
        return sec_err
    payload = parse_form_payload(request)
    action = payload.get("action", "")
    result = await sync_to_async(get_provider().perform_action)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role="student",
        action=action,
        payload=payload,
    )
    data = await sync_to_async(get_provider().get_role_section)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role="student",
        section=sec,
    )
    return render_dashboard(
        request,
        user,
        active_section=sec,
        page_title=str(data.get("page_title") or "Student Dashboard"),
        data=data,
        flash_success=result.message if result.ok else "",
        flash_error=result.message if not result.ok else "",
        status=200 if result.ok else 400,
    )
