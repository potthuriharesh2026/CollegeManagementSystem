from __future__ import annotations

from decimal import InvalidOperation
from http import HTTPStatus
from typing import Any

import msgspec
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import DataError, IntegrityError
from django_bolt import Response
from django_bolt.error_handlers import BoltError, ProblemFieldError, error_schema
from django_bolt.exceptions import HTTPException

from apps.core.logging import get_request_id


class ApiProblemDetails(msgspec.Struct):
    """Standard RFC 9457 Problem Details envelope with request correlation ID."""

    type: str
    title: str
    status: int
    detail: str
    instance: str
    request_id: str
    errors: list[ProblemFieldError] = msgspec.field(default_factory=list)


class DomainError(HTTPException):
    """Base application/domain error raised by service layers."""

    status_code: int = 400
    error_type: str = "urn:cmbackend:error:domain"
    default_detail: str = "Business rule violation"

    def __init__(self, detail: str | None = None, *, extra: dict[str, Any] | None = None) -> None:
        resolved = detail or self.default_detail
        merged_extra = {"error_type": self.error_type, **(extra or {})}
        super().__init__(status_code=self.status_code, detail=resolved, extra=merged_extra)
        self.error_extra = extra

    def to_http_exception(self) -> HTTPException:
        return self


class NotFoundError(DomainError):
    status_code = 404
    error_type = "urn:cmbackend:error:not-found"
    default_detail = "Requested resource was not found"


class ConflictError(DomainError):
    status_code = 409
    error_type = "urn:cmbackend:error:conflict"
    default_detail = "Resource state conflict"


class ForbiddenError(DomainError):
    status_code = 403
    error_type = "urn:cmbackend:error:forbidden"
    default_detail = "You do not have permission to perform this action"


class UnauthorizedError(DomainError):
    status_code = 401
    error_type = "urn:cmbackend:error:unauthorized"
    default_detail = "Authentication credentials were not provided or are invalid"


class ValidationDomainError(DomainError):
    status_code = 422
    error_type = "urn:cmbackend:error:validation"
    default_detail = "Validation failed"


class RateLimitError(DomainError):
    status_code = 429
    error_type = "urn:cmbackend:error:rate-limited"
    default_detail = "Too many requests; please try again later"


def translate_db_or_validation_error(exc: Exception) -> HTTPException | None:
    """Translate raw Django validation or DB constraint errors into safe 4xx HTTPExceptions."""
    if isinstance(exc, InvalidOperation | OverflowError):
        return HTTPException(
            status_code=422,
            detail="Numeric field value is invalid or out of allowed bounds",
            extra={"error_type": "urn:cmbackend:error:validation"},
        )
    if isinstance(exc, DjangoValidationError):
        msg = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
        return HTTPException(
            status_code=422,
            detail=msg[:300] or "Validation failed",
            extra={"error_type": "urn:cmbackend:error:validation"},
        )
    if isinstance(exc, DataError):
        return HTTPException(
            status_code=422,
            detail="Input value out of range or invalid format for field",
            extra={"error_type": "urn:cmbackend:error:validation"},
        )
    if isinstance(exc, IntegrityError):
        cause = getattr(exc, "__cause__", None)
        pgcode = getattr(cause, "pgcode", None)
        msg_lower = str(exc).lower()
        if pgcode == "23505" or "unique" in msg_lower or "duplicate" in msg_lower:
            return HTTPException(
                status_code=409,
                detail="Resource violates a uniqueness constraint",
                extra={"error_type": "urn:cmbackend:error:conflict"},
            )
        if pgcode == "23503" or "foreign key" in msg_lower:
            return HTTPException(
                status_code=422,
                detail="Referenced related resource does not exist",
                extra={"error_type": "urn:cmbackend:error:validation"},
            )
        return HTTPException(
            status_code=422,
            detail="Input violates data integrity constraints",
            extra={"error_type": "urn:cmbackend:error:validation"},
        )
    return None


def _status_title(status_code: int) -> str:
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "Error"


def _resolve_request_id(request: Any) -> str:
    if request is not None:
        state = getattr(request, "state", None)
        if isinstance(state, dict) and state.get("request_id"):
            return str(state["request_id"])
        headers = getattr(request, "headers", None)
        if headers:
            req_id = headers.get("x-request-id") or headers.get("X-Request-ID")
            if req_id:
                return str(req_id)[:64]
    return get_request_id()


@error_schema(ApiProblemDetails, media_type="application/problem+json")
def api_error_formatter(error: BoltError, request: Any) -> Response:
    """Format all Bolt and Python HTTP/validation errors into a consistent RFC 9457 envelope."""
    translated = translate_db_or_validation_error(error.exception) if error.exception else None
    if isinstance(error.exception, DomainError):
        domain_exc = error.exception
        status_code = domain_exc.status_code
        detail = str(domain_exc.detail)
        problem_type = domain_exc.error_type
        extra = domain_exc.error_extra
    elif translated is not None:
        status_code = translated.status_code
        detail = str(translated.detail)
        extra_map = translated.extra if isinstance(translated.extra, dict) else {}
        problem_type = str(extra_map.get("error_type", "urn:cmbackend:error:validation"))
        extra = None
    elif error.exception is None and error.status == 501 and error.kind == "not_implemented":
        status_code = 405
        detail = "Method Not Allowed"
        problem_type = "urn:cmbackend:error:method_not_allowed"
        extra = None
    else:
        status_code = error.status
        detail = error.detail if isinstance(error.detail, str) else _status_title(status_code)
        extra_raw = error.extra if isinstance(error.extra, dict) else {}
        problem_type = str(extra_raw.get("error_type", f"urn:cmbackend:error:{error.kind}"))
        extra = error.extra

    request_id = _resolve_request_id(request)
    instance = getattr(request, "path", "") or "/"
    body: dict[str, Any] = {
        "type": problem_type,
        "title": _status_title(status_code),
        "status": status_code,
        "detail": detail,
        "instance": instance,
        "request_id": request_id,
    }
    if error.errors:
        body["errors"] = error.errors
    if isinstance(extra, dict):
        for key, value in extra.items():
            if key not in body and key != "error_type":
                body[key] = value
    elif extra is not None:
        body["extra"] = extra

    from apps.core.logging import cors_headers_for_request

    headers = {
        "X-Request-ID": request_id,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "no-store",
        **cors_headers_for_request(request),
    }
    return Response(
        body,
        status_code=status_code,
        media_type="application/problem+json",
        headers=headers,
    )
