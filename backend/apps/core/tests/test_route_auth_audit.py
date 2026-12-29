from __future__ import annotations

import inspect

from config.api import api

# Explicitly public endpoints that do not require an authenticated caller.
EXPLICIT_PUBLIC_PATHS = frozenset(
    {
        "/",
        "/api/status",
        "/health",
        "/ready",
        "/login",
        "/logout",
        "/password-reset",
        "/api/auth/login",
        "/api/v1/meta",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/password/reset-request",
        "/api/v1/auth/password/reset-confirm",
        "/api/v1/finance/webhooks/gateway",
        "/api/v1/exam/transcripts/verify/{verification_hash}",
        "/api/v1/graduation/certificates/verify/{verification_code}",
    }
)


def _has_auth_dependency(handler: object) -> bool:
    """Return True when the endpoint enforces auth/permission via Depends, actor, or web guard."""
    mod = getattr(handler, "__module__", "")
    if mod.startswith("apps.web.pages."):
        return True
    sig = inspect.signature(handler)  # type: ignore[arg-type]
    for param_name, param in sig.parameters.items():
        if param_name == "actor":
            return True
        ann = str(param.annotation)
        if any(
            marker in ann
            for marker in (
                "require_permission",
                "require_platform_admin",
                "resolve_actor",
                "AuthActor",
            )
        ):
            return True
    return False


def test_all_non_public_routes_enforce_auth() -> None:
    """Ensure no API endpoint accidentally omits auth/RBAC enforcement under AllowAny."""
    missing: list[str] = []
    for route in api._routes:
        if len(route) >= 4:
            method, path, _handler_id, handler = route[0], route[1], route[2], route[3]
        else:
            continue
        if handler is None or path in EXPLICIT_PUBLIC_PATHS:
            continue
        if path.startswith("/docs"):
            continue
        if not _has_auth_dependency(handler):
            missing.append(f"{method} {path}")
    assert not missing, f"Routes missing auth dependency: {missing}"
