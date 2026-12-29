"""Session authentication interface and role/tenant guards for Django template pages.

In nodb/dev mode (Phases 1-5), `DemoWebAuthBackend` stores only a demo user id,
role, tenant id, expiry timestamp, and token version in Django's signed-cookie
session. It never calls `authenticate()`, `login()`, or any database table.

Phase 6 swaps in an ORM-backed implementation of `WebAuthBackend` without
changing any page handler signature.
"""

from __future__ import annotations

import hmac
import time
from typing import Any, Protocol

import msgspec
from django.conf import settings
from django_bolt.responses import Redirect
from django_bolt.shortcuts import render

SESSION_KEY_USER_ID = "cms_web_uid"
SESSION_KEY_ROLE = "cms_web_role"
SESSION_KEY_TENANT = "cms_web_tenant"
SESSION_KEY_EXPIRES = "cms_web_exp"
SESSION_KEY_SESSION_REV = "cms_web_rev"
SESSION_KEY_EMAIL = "cms_web_email"
SESSION_KEY_NAME = "cms_web_name"
SESSION_KEY_DEPT = "cms_web_dept"

# In-memory token version map for nodb revocation support (per process).
_DEMO_TOKEN_VERSIONS: dict[str, int] = {}

DEFAULT_SESSION_TTL_SECONDS = 60 * 60 * 8  # 8 hours


class WebUser(msgspec.Struct, frozen=True):
    """Authenticated web session user passed to page handlers and templates."""

    id: str
    email: str
    name: str
    role: str
    institution_id: str
    department_id: str | None = None
    token_version: int = 1


class DemoAccount(msgspec.Struct, frozen=True):
    """Demo account record available ONLY when DEMO_AUTH_ENABLED=True."""

    id: str
    email: str
    password: str
    name: str
    role: str
    institution_id: str
    department_id: str | None = None


# Demo accounts match the original Next.js login page verbatim.
DEMO_ACCOUNTS: tuple[DemoAccount, ...] = (
    DemoAccount(
        "USR-STU-1",
        "student@cms.edu",
        "demo123",
        "Aarav Sharma",
        "student",
        "INST-DEMO-1",
        "DEPT-CSE",
    ),
    DemoAccount(
        "USR-FAC-1",
        "faculty@cms.edu",
        "demo123",
        "Dr. Priya Nair",
        "faculty",
        "INST-DEMO-1",
        "DEPT-CSE",
    ),
    DemoAccount(
        "USR-HOD-1", "hod@cms.edu", "demo123", "Dr. Rajesh Verma", "hod", "INST-DEMO-1", "DEPT-CSE"
    ),
    DemoAccount(
        "USR-ACA-1",
        "academic@cms.edu",
        "demo123",
        "Meera Krishnan",
        "academic_admin",
        "INST-DEMO-1",
        "DEPT-ADM",
    ),
    DemoAccount(
        "USR-PRI-1",
        "principal@cms.edu",
        "demo123",
        "Dr. Suresh Menon",
        "principal",
        "INST-DEMO-1",
        None,
    ),
    DemoAccount(
        "USR-PAR-1", "parent@cms.edu", "demo123", "Ramesh Sharma", "parent", "INST-DEMO-1", None
    ),
    DemoAccount(
        "USR-NAAC-1", "naac@cms.edu", "demo123", "Dr. Kavita Rao", "naac", "INST-DEMO-1", "DEPT-ADM"
    ),
    DemoAccount(
        "USR-LIB-1",
        "library@cms.edu",
        "demo123",
        "Anil Kumar",
        "library",
        "INST-DEMO-1",
        "DEPT-LIB",
    ),
    DemoAccount(
        "USR-SA-1",
        "admin@cms.edu",
        "demo123",
        "System Administrator",
        "super_admin",
        "INST-DEMO-1",
        None,
    ),
    DemoAccount(
        "USR-NT-1",
        "staff@cms.edu",
        "demo123",
        "Vikram Singh",
        "non_teaching_staff",
        "INST-DEMO-1",
        "DEPT-TRN",
    ),
    DemoAccount(
        "USR-EXM-1",
        "exam@cms.edu",
        "demo123",
        "Dr. Sunita Joshi",
        "exam_controller",
        "INST-DEMO-1",
        "DEPT-ADM",
    ),
    DemoAccount(
        "USR-ACC-1",
        "accountant@cms.edu",
        "demo123",
        "Deepak Gupta",
        "accountant",
        "INST-DEMO-1",
        "DEPT-ADM",
    ),
)

_DEMO_BY_EMAIL: dict[str, DemoAccount] = {acc.email.lower(): acc for acc in DEMO_ACCOUNTS}
_DEMO_BY_ID: dict[str, DemoAccount] = {acc.id: acc for acc in DEMO_ACCOUNTS}


class WebAuthBackend(Protocol):
    """Auth interface shared between Phase 1-5 demo auth and Phase 6 DB auth."""

    def sign_in(self, request: Any, email: str, password: str) -> WebUser | None: ...

    def get_current_user(self, request: Any) -> WebUser | None: ...

    def sign_out(self, request: Any) -> None: ...

    def revoke_user_sessions(self, user_id: str) -> None: ...

    def request_password_reset(self, email: str) -> str: ...

    def confirm_password_reset(self, token: str, new_password: str) -> tuple[bool, str]: ...


class DemoWebAuthBackend:
    """No-DB signed-cookie session backend for development and Phases 1-5."""

    def sign_in(self, request: Any, email: str, password: str) -> WebUser | None:
        if not getattr(settings, "DEMO_AUTH_ENABLED", False):
            return None
        acc = _DEMO_BY_EMAIL.get(email.strip().lower())
        if acc is None:
            return None
        if not hmac.compare_digest(acc.password, password):
            return None

        tver = _DEMO_TOKEN_VERSIONS.get(acc.id, 1)
        expires = int(time.time()) + int(
            getattr(settings, "SESSION_COOKIE_AGE", DEFAULT_SESSION_TTL_SECONDS)
        )
        # Rotate session on sign-in.
        request.session.flush()
        request.session[SESSION_KEY_USER_ID] = acc.id
        request.session[SESSION_KEY_ROLE] = acc.role
        request.session[SESSION_KEY_TENANT] = acc.institution_id
        request.session[SESSION_KEY_EXPIRES] = expires
        request.session[SESSION_KEY_SESSION_REV] = tver
        request.session[SESSION_KEY_EMAIL] = acc.email
        request.session[SESSION_KEY_NAME] = acc.name
        request.session[SESSION_KEY_DEPT] = acc.department_id
        return WebUser(
            id=acc.id,
            email=acc.email,
            name=acc.name,
            role=acc.role,
            institution_id=acc.institution_id,
            department_id=acc.department_id,
            token_version=tver,
        )

    def get_current_user(self, request: Any) -> WebUser | None:
        if not getattr(settings, "DEMO_AUTH_ENABLED", False):
            return None
        session = getattr(request, "session", None)
        if session is None:
            return None
        uid = session.get(SESSION_KEY_USER_ID)
        role = session.get(SESSION_KEY_ROLE)
        tenant = session.get(SESSION_KEY_TENANT)
        exp = session.get(SESSION_KEY_EXPIRES)
        tver = session.get(SESSION_KEY_SESSION_REV)
        if not uid or not role or not tenant or not exp:
            return None
        if int(time.time()) >= int(exp):
            session.flush()
            return None
        current_ver = _DEMO_TOKEN_VERSIONS.get(str(uid), 1)
        if int(tver or 0) != current_ver:
            session.flush()
            return None
        acc = _DEMO_BY_ID.get(str(uid))
        if acc is None or acc.role != role:
            return None
        return WebUser(
            id=str(uid),
            email=str(session.get(SESSION_KEY_EMAIL) or acc.email),
            name=str(session.get(SESSION_KEY_NAME) or acc.name),
            role=str(role),
            institution_id=str(tenant),
            department_id=session.get(SESSION_KEY_DEPT) or acc.department_id,
            token_version=current_ver,
        )

    def sign_out(self, request: Any) -> None:
        session = getattr(request, "session", None)
        if session is not None:
            session.flush()

    def revoke_user_sessions(self, user_id: str) -> None:
        _DEMO_TOKEN_VERSIONS[user_id] = _DEMO_TOKEN_VERSIONS.get(user_id, 1) + 1

    def request_password_reset(self, email: str) -> str:
        # Never reveal whether the email exists.
        _ = email.strip().lower()
        return "If an account exists for that email, a reset token has been generated."

    def confirm_password_reset(self, token: str, new_password: str) -> tuple[bool, str]:
        tok = token.strip()
        if len(tok) < 8:
            return False, "Reset token must be at least 8 characters."
        if len(new_password) < 12:
            return False, "New password must be at least 12 characters."
        return True, "Password reset confirmed (demo mode). You may now sign in."


class DatabaseWebAuthBackend:
    """Real database-backed session auth using apps.system User model & auth services."""

    def sign_in(self, request: Any, email: str, password: str) -> WebUser | None:
        from apps.portal.common import resolve_portal_role
        from apps.system.auth import load_user_roles_and_permissions
        from apps.system.models import User

        user = (
            User.objects.select_related("institution")
            .filter(email=email.strip().lower(), is_active=True)
            .first()
        )
        if user is None or not user.check_password(password):
            return None
        if not user.institution_id:
            return None

        role_codes, _ = load_user_roles_and_permissions(user)
        portal_role = resolve_portal_role(user, role_codes)
        tver = int(getattr(user, "token_version", 1) or 1)
        expires = int(time.time()) + int(
            getattr(settings, "SESSION_COOKIE_AGE", DEFAULT_SESSION_TTL_SECONDS)
        )
        request.session.flush()
        request.session[SESSION_KEY_USER_ID] = str(user.id)
        request.session[SESSION_KEY_ROLE] = portal_role
        request.session[SESSION_KEY_TENANT] = str(user.institution_id)
        request.session[SESSION_KEY_EXPIRES] = expires
        request.session[SESSION_KEY_SESSION_REV] = tver
        request.session[SESSION_KEY_EMAIL] = user.email
        request.session[SESSION_KEY_NAME] = user.full_name or user.email
        request.session[SESSION_KEY_DEPT] = None
        return WebUser(
            id=str(user.id),
            email=user.email,
            name=user.full_name or user.email,
            role=portal_role,
            institution_id=str(user.institution_id),
            department_id=None,
            token_version=tver,
        )

    def get_current_user(self, request: Any) -> WebUser | None:
        from apps.system.models import User

        session = getattr(request, "session", None)
        if session is None:
            return None
        uid = session.get(SESSION_KEY_USER_ID)
        role = session.get(SESSION_KEY_ROLE)
        tenant = session.get(SESSION_KEY_TENANT)
        exp = session.get(SESSION_KEY_EXPIRES)
        tver = session.get(SESSION_KEY_SESSION_REV)
        if not uid or not role or not tenant or not exp:
            return None
        if int(time.time()) >= int(exp):
            session.flush()
            return None
        user = User.objects.filter(id=uid, is_active=True).first()
        if user is None:
            session.flush()
            return None
        current_ver = int(getattr(user, "token_version", 1) or 1)
        if int(tver or 0) != current_ver:
            session.flush()
            return None
        return WebUser(
            id=str(user.id),
            email=user.email,
            name=user.full_name or user.email,
            role=str(role),
            institution_id=str(user.institution_id),
            department_id=session.get(SESSION_KEY_DEPT),
            token_version=current_ver,
        )

    def sign_out(self, request: Any) -> None:
        session = getattr(request, "session", None)
        if session is not None:
            session.flush()

    def revoke_user_sessions(self, user_id: str) -> None:
        from django.db.models import F

        from apps.system.models import User

        User.objects.filter(id=user_id).update(token_version=F("token_version") + 1)

    def request_password_reset(self, email: str) -> str:
        from apps.system.schemas import PasswordResetRequestIn
        from apps.system.services import auth_service

        auth_service.request_password_reset(PasswordResetRequestIn(email=email.strip().lower()))
        return "If an account exists for that email, a reset token has been generated."

    def confirm_password_reset(self, token: str, new_password: str) -> tuple[bool, str]:
        from apps.core.errors import ValidationDomainError
        from apps.system.schemas import PasswordResetConfirmIn
        from apps.system.services import auth_service

        try:
            auth_service.confirm_password_reset(
                PasswordResetConfirmIn(token=token.strip(), new_password=new_password)
            )
            return True, "Password reset succeeded. You may now sign in."
        except ValidationDomainError as exc:
            return False, str(exc)


def get_web_auth() -> WebAuthBackend:
    """Return the configured web authentication backend."""
    if getattr(settings, "DEMO_AUTH_ENABLED", False):
        return DemoWebAuthBackend()
    return DatabaseWebAuthBackend()


def get_current_web_user(request: Any) -> WebUser | None:
    """Convenience helper to fetch the authenticated web user from a request."""
    return get_web_auth().get_current_user(request)


def require_web_access(
    request: Any,
    allowed_roles: tuple[str, ...] | None = None,
) -> tuple[WebUser | None, Any | None]:
    """Enforce session authentication and optional role RBAC on server handlers.

    Returns ``(user, None)`` when authorized, or ``(None, response)`` with a
    redirect to ``/login`` (anonymous) or a 403 error page (wrong role).
    """
    user = get_current_web_user(request)
    if user is None:
        return None, Redirect("/login", status_code=302)
    if allowed_roles is not None and user.role not in allowed_roles:
        return None, render(
            request,
            "web/errors/403.html",
            {
                "title": "Access Denied",
                "message": "You do not have permission to access this page.",
                "user": user,
            },
            status=403,
        )
    return user, None
