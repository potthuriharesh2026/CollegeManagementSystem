"""Faculty and HOD dashboard web routers (Phase 3)."""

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

faculty_web_router = Router(middleware=build_web_middleware(), tags=["web-faculty"])
hod_web_router = Router(middleware=build_web_middleware(), tags=["web-hod"])


@faculty_web_router.get("/faculty", guards=[AllowAny()])
async def faculty_dashboard(
    request: Any,
    section: Annotated[str, Query()] = "overview",
) -> Any:
    """Render Faculty dashboard modules."""
    user, err = await sync_to_async(require_web_access)(request, allowed_roles=("faculty",))
    if err is not None:
        return err
    assert user is not None
    sec, sec_err = validate_role_section(request, user, section)
    if sec_err is not None:
        return sec_err
    data = await sync_to_async(get_provider().get_role_section)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role="faculty",
        section=sec,
    )
    return render_dashboard(
        request,
        user,
        active_section=sec,
        page_title=str(data.get("page_title") or "Faculty Dashboard"),
        data=data,
    )


@faculty_web_router.post("/faculty", guards=[AllowAny()])
async def faculty_action(
    request: Any,
    section: Annotated[str, Query()] = "overview",
) -> Any:
    """Handle CSRF-protected Faculty form submissions."""
    user, err = await sync_to_async(require_web_access)(request, allowed_roles=("faculty",))
    if err is not None:
        return err
    assert user is not None
    sec, sec_err = validate_role_section(request, user, section)
    if sec_err is not None:
        return sec_err
    payload = parse_form_payload(request)
    result = await sync_to_async(get_provider().perform_action)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role="faculty",
        action=payload.get("action", ""),
        payload=payload,
    )
    data = await sync_to_async(get_provider().get_role_section)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role="faculty",
        section=sec,
    )
    return render_dashboard(
        request,
        user,
        active_section=sec,
        page_title=str(data.get("page_title") or "Faculty Dashboard"),
        data=data,
        flash_success=result.message if result.ok else "",
        flash_error=result.message if not result.ok else "",
        status=200 if result.ok else 400,
    )


@hod_web_router.get("/hod", guards=[AllowAny()])
async def hod_dashboard(
    request: Any,
    section: Annotated[str, Query()] = "overview",
) -> Any:
    """Render HOD dashboard modules."""
    user, err = await sync_to_async(require_web_access)(request, allowed_roles=("hod",))
    if err is not None:
        return err
    assert user is not None
    sec, sec_err = validate_role_section(request, user, section)
    if sec_err is not None:
        return sec_err
    data = await sync_to_async(get_provider().get_role_section)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role="hod",
        section=sec,
    )
    return render_dashboard(
        request,
        user,
        active_section=sec,
        page_title=str(data.get("page_title") or "HOD Dashboard"),
        data=data,
    )


@hod_web_router.post("/hod", guards=[AllowAny()])
async def hod_action(
    request: Any,
    section: Annotated[str, Query()] = "overview",
) -> Any:
    """Handle CSRF-protected HOD form submissions."""
    user, err = await sync_to_async(require_web_access)(request, allowed_roles=("hod",))
    if err is not None:
        return err
    assert user is not None
    sec, sec_err = validate_role_section(request, user, section)
    if sec_err is not None:
        return sec_err
    payload = parse_form_payload(request)
    result = await sync_to_async(get_provider().perform_action)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role="hod",
        action=payload.get("action", ""),
        payload=payload,
    )
    data = await sync_to_async(get_provider().get_role_section)(
        tenant_id=user.institution_id,
        user_id=user.id,
        role="hod",
        section=sec,
    )
    return render_dashboard(
        request,
        user,
        active_section=sec,
        page_title=str(data.get("page_title") or "HOD Dashboard"),
        data=data,
        flash_success=result.message if result.ok else "",
        flash_error=result.message if not result.ok else "",
        status=200 if result.ok else 400,
    )
