"""Authentication web routes: root redirect, login, logout, password reset."""

from __future__ import annotations

from typing import Annotated, Any

from asgiref.sync import sync_to_async
from django.conf import settings
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Form
from django_bolt.responses import Redirect
from django_bolt.shortcuts import render

from apps.web.auth import (
    DEMO_ACCOUNTS,
    get_current_web_user,
    get_web_auth,
)
from apps.web.middleware import build_web_middleware
from apps.web.nav import dashboard_path_for_role, role_label
from apps.web.pages.common import apply_security_headers

auth_web_router = Router(middleware=build_web_middleware(), tags=["web-auth"])


def _show_demo_credentials() -> bool:
    return bool(
        getattr(settings, "SHOW_DEMO_CREDENTIALS", False)
        or getattr(settings, "DEMO_AUTH_ENABLED", False)
    )


def _demo_account_view_items() -> list[dict[str, str]]:
    return [
        {
            "role_label": role_label(acc.role),
            "email": acc.email,
            "password": acc.password,
        }
        for acc in DEMO_ACCOUNTS
    ]


@auth_web_router.get("/", guards=[AllowAny()])
async def root_redirect(request: Any) -> Any:
    """Redirect authenticated users to their role portal, others to /login."""
    user = await sync_to_async(get_current_web_user)(request)
    if user is None:
        return apply_security_headers(Redirect("/login", status_code=302))
    return apply_security_headers(Redirect(dashboard_path_for_role(user.role), status_code=302))


@auth_web_router.get("/login", guards=[AllowAny()])
async def login_page(request: Any) -> Any:
    """Render the sign-in page (redirects if already signed in)."""
    user = await sync_to_async(get_current_web_user)(request)
    if user is not None:
        return apply_security_headers(Redirect(dashboard_path_for_role(user.role), status_code=302))
    show_demo = _show_demo_credentials()
    return apply_security_headers(
        render(
            request,
            "auth/login.html",
            {
                "show_demo_credentials": show_demo,
                "demo_accounts": _demo_account_view_items() if show_demo else [],
            },
        )
    )


@auth_web_router.post("/login", guards=[AllowAny()])
async def login_submit(
    request: Any,
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
) -> Any:
    """Validate credentials via WebAuthBackend and start an HttpOnly signed session."""
    user = await sync_to_async(get_web_auth().sign_in)(request, email.strip(), password)
    if user is None:
        show_demo = _show_demo_credentials()
        return apply_security_headers(
            render(
                request,
                "auth/login.html",
                {
                    "error": "Invalid email or password.",
                    "prefill_email": email.strip(),
                    "show_demo_credentials": show_demo,
                    "demo_accounts": _demo_account_view_items() if show_demo else [],
                },
                status=401,
            )
        )
    return apply_security_headers(Redirect(dashboard_path_for_role(user.role), status_code=302))


@auth_web_router.post("/logout", guards=[AllowAny()])
async def logout_submit(request: Any) -> Any:
    """Clear the web session and redirect to /login."""
    await sync_to_async(get_web_auth().sign_out)(request)
    return apply_security_headers(Redirect("/login", status_code=302))


@auth_web_router.get("/password-reset", guards=[AllowAny()])
async def password_reset_page(request: Any) -> Any:
    """Render the password reset request/confirm page."""
    return apply_security_headers(render(request, "auth/password_reset.html", {}))


@auth_web_router.post("/password-reset", guards=[AllowAny()])
async def password_reset_submit(
    request: Any,
    step: Annotated[str, Form()],
    email: Annotated[str, Form()] = "",
    token: Annotated[str, Form()] = "",
    new_password: Annotated[str, Form()] = "",
) -> Any:
    """Handle password reset request or confirmation with CSRF protection."""
    auth = get_web_auth()
    if step == "request":
        if not email.strip() or "@" not in email:
            return apply_security_headers(
                render(
                    request,
                    "auth/password_reset.html",
                    {"error": "Please enter a valid email address."},
                    status=400,
                )
            )
        msg = await sync_to_async(auth.request_password_reset)(email)
        return apply_security_headers(render(request, "auth/password_reset.html", {"message": msg}))
    if step == "confirm":
        ok, msg = await sync_to_async(auth.confirm_password_reset)(token, new_password)
        ctx = {"message": msg} if ok else {"error": msg}
        return apply_security_headers(
            render(request, "auth/password_reset.html", ctx, status=200 if ok else 400)
        )
    return apply_security_headers(
        render(
            request,
            "auth/password_reset.html",
            {"error": "Invalid password reset action."},
            status=400,
        )
    )
