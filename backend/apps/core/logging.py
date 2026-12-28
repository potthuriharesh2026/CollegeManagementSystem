from __future__ import annotations

import json
import logging
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

from django.conf import settings
from django_bolt import BaseMiddleware, Request, Response

_request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "new_password",
        "old_password",
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "secret_key",
        "api_key",
        "authorization",
        "otp",
        "totp_code",
        "recovery_code",
        "private_key",
    }
)

SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
    "Cache-Control": "no-store",
}


def get_request_id() -> str:
    """Return the active request ID for the current execution context."""
    return _request_id_ctx.get()


def set_request_id(request_id: str) -> Any:
    """Bind request_id into the contextvar and return its reset token."""
    return _request_id_ctx.set(request_id)


def reset_request_id(token: Any) -> None:
    """Reset the request_id contextvar."""
    _request_id_ctx.reset(token)


def redact_secrets(value: Any) -> Any:
    """Recursively mask sensitive dictionary keys before logging or auditing."""
    if isinstance(value, dict):
        return {
            key: ("[REDACTED]" if str(key).lower() in SENSITIVE_KEYS else redact_secrets(val))
            for key, val in value.items()
        }
    if isinstance(value, list):
        return [redact_secrets(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_secrets(item) for item in value)
    return value


class RequestIdFilter(logging.Filter):
    """Injects the active request_id into every Python log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True


class JsonFormatter(logging.Formatter):
    """Structured JSON log formatter that includes request_id and redacts secrets."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", get_request_id()),
            "message": record.getMessage(),
        }
        extra_data = getattr(record, "extra_data", None)
        if isinstance(extra_data, dict):
            payload["data"] = redact_secrets(extra_data)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class RequestContextMiddleware(BaseMiddleware):
    """Propagates X-Request-ID, attaches security headers, and logs request lifecycle."""

    _logger = logging.getLogger("apps.http")

    async def process_request(self, request: Request) -> Response:
        from apps.core.errors import DomainError, translate_db_or_validation_error

        cors_headers = cors_headers_for_request(request)
        if request.method.upper() == "OPTIONS" and cors_headers:
            return Response("", status_code=204, headers=cors_headers)

        incoming_id = request.headers.get("x-request-id") or request.headers.get("X-Request-ID")
        request_id = (
            incoming_id.strip()[:64] if incoming_id and incoming_id.strip() else str(uuid.uuid4())
        )
        request.state["request_id"] = request_id
        token = set_request_id(request_id)
        started = time.perf_counter()
        try:
            try:
                response = await self.get_response(request)
            except DomainError as exc:
                response = _problem_response(
                    request=request,
                    request_id=request_id,
                    status_code=exc.status_code,
                    detail=str(exc.detail),
                    problem_type=exc.error_type,
                    extra=exc.error_extra,
                )
            except Exception as exc:
                translated = translate_db_or_validation_error(exc)
                if translated is None:
                    raise
                extra_map = translated.extra if isinstance(translated.extra, dict) else {}
                response = _problem_response(
                    request=request,
                    request_id=request_id,
                    status_code=translated.status_code,
                    detail=str(translated.detail),
                    problem_type=str(extra_map.get("error_type", "urn:cmbackend:error:validation")),
                    extra=None,
                )
        finally:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            self._logger.info(
                "request.completed",
                extra={
                    "extra_data": {
                        "method": request.method,
                        "path": request.path,
                        "elapsed_ms": elapsed_ms,
                    }
                },
            )
            reset_request_id(token)

        response.headers["X-Request-ID"] = request_id
        for header_name, header_value in SECURITY_HEADERS.items():
            response.headers.setdefault(header_name, header_value)
        for header_name, header_value in cors_headers.items():
            response.headers[header_name] = header_value
        return response


def cors_headers_for_request(request: Any) -> dict[str, str]:
    """Return explicit CORS response headers when request Origin is allowlisted."""
    headers = getattr(request, "headers", None) or {}
    origin = headers.get("origin") or headers.get("Origin") or ""
    allowed_origins = set(getattr(settings, "CORS_ALLOWED_ORIGINS", []) or [])
    if not origin or origin not in allowed_origins:
        return {}
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
        "Access-Control-Allow-Headers": (
            "Authorization, Content-Type, X-API-Key, X-Request-ID, Idempotency-Key"
        ),
        "Vary": "Origin",
    }


def _problem_response(
    *,
    request: Request,
    request_id: str,
    status_code: int,
    detail: str,
    problem_type: str,
    extra: dict[str, Any] | None = None,
) -> Response:
    from http import HTTPStatus

    try:
        title = HTTPStatus(status_code).phrase
    except ValueError:
        title = "Error"
    body: dict[str, Any] = {
        "type": problem_type,
        "title": title,
        "status": status_code,
        "detail": detail,
        "instance": getattr(request, "path", "") or "/",
        "request_id": request_id,
    }
    if isinstance(extra, dict):
        for k, v in extra.items():
            if k not in body and k != "error_type":
                body[k] = v
    return Response(
        body,
        status_code=status_code,
        media_type="application/problem+json",
        headers={"X-Request-ID": request_id, **SECURITY_HEADERS},
    )
