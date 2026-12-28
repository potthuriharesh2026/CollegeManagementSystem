"""Post-process Bolt's generated OpenAPI 3.1 schema for full security and error contracts."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

PUBLIC_OPERATIONS: frozenset[str] = frozenset(
    {
        "/",
        "/health",
        "/ready",
        "/api/v1/meta",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/password/reset-request",
        "/api/v1/auth/password/reset-confirm",
        "/api/auth/login",
    }
)

WEBHOOK_OPERATIONS: frozenset[str] = frozenset({"/api/v1/finance/webhooks/gateway"})

JWT_ONLY_PREFIXES: tuple[str, ...] = (
    "/api/v1/auth/logout",
    "/api/v1/auth/password/change",
    "/api/v1/auth/mfa/",
    "/api/v1/auth/sessions",
)

RATE_LIMITED_PATHS: frozenset[str] = frozenset(
    {
        "/api/v1/auth/login",
        "/api/v1/auth/password/reset-request",
    }
)

STANDARD_PROBLEM_STATUSES: tuple[tuple[str, str], ...] = (
    ("400", "Bad Request - Domain or input error"),
    ("401", "Unauthorized - Invalid or missing credentials"),
    ("403", "Forbidden - Insufficient permissions or tenant scope"),
    ("404", "Not Found - Resource does not exist in tenant scope"),
    ("405", "Method Not Allowed - Unsupported HTTP method for endpoint"),
    ("409", "Conflict - Resource state or uniqueness conflict"),
    ("422", "Validation Error - Request payload or parameter failed validation"),
)

_PROBLEM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["type", "title", "status", "detail", "instance", "request_id"],
    "properties": {
        "type": {"type": "string"},
        "title": {"type": "string"},
        "status": {"type": "integer"},
        "detail": {"type": "string"},
        "instance": {"type": "string"},
        "request_id": {"type": "string"},
        "errors": {"type": "array", "items": {"type": "object"}},
    },
}


def enrich_openapi_dict(schema: dict[str, Any]) -> dict[str, Any]:
    """Attach securitySchemes, per-operation security requirements, and RFC 9457 error responses."""
    out = deepcopy(schema)
    components = out.setdefault("components", {})
    sec_schemes = components.setdefault("securitySchemes", {})
    sec_schemes.setdefault(
        "BearerAuth",
        {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"},
    )
    sec_schemes.setdefault(
        "ApiKeyAuth",
        {"type": "apiKey", "in": "header", "name": "X-API-Key"},
    )
    sec_schemes.setdefault(
        "WebhookSignature",
        {"type": "apiKey", "in": "header", "name": "X-Gateway-Signature"},
    )

    comp_schemas = components.setdefault("schemas", {})
    comp_schemas.setdefault("ApiProblemDetails", _PROBLEM_SCHEMA)

    problem_content = {
        "application/problem+json": {"schema": {"$ref": "#/components/schemas/ApiProblemDetails"}}
    }

    paths = out.get("paths", {})
    http_methods = {"get", "post", "put", "patch", "delete", "options", "head"}
    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if method.lower() not in http_methods or not isinstance(operation, dict):
                continue

            # Attach security requirement cleanly matching runtime auth/guards
            if path in PUBLIC_OPERATIONS:
                operation.pop("security", None)
            elif path in WEBHOOK_OPERATIONS:
                operation["security"] = [{"WebhookSignature": []}]
            elif path.startswith(JWT_ONLY_PREFIXES):
                operation["security"] = [{"BearerAuth": []}]
            else:
                operation["security"] = [{"BearerAuth": []}, {"ApiKeyAuth": []}]

            # Attach RFC 9457 Problem Details error contracts so OpenAPI matches runtime responses
            responses = operation.setdefault("responses", {})
            if path in ("/health", "/ready"):
                responses.setdefault(
                    "503",
                    {"description": "Service Unavailable - Dependency health check failed"},
                )
                responses["405"] = {
                    "description": "Method Not Allowed - Unsupported HTTP method for endpoint",
                    "content": deepcopy(problem_content),
                }
            elif path == "/api/v1/meta":
                responses["405"] = {
                    "description": "Method Not Allowed - Unsupported HTTP method for endpoint",
                    "content": deepcopy(problem_content),
                }
                continue
            else:
                for code, desc in STANDARD_PROBLEM_STATUSES:
                    responses[code] = {
                        "description": desc,
                        "content": deepcopy(problem_content),
                    }
                if path in RATE_LIMITED_PATHS:
                    responses["429"] = {
                        "description": "Too Many Requests - Rate limit exceeded",
                        "content": deepcopy(problem_content),
                    }

    return out


def install_openapi_enrichment() -> None:
    """Wrap Bolt's OpenAPIRouteRegistrar._get_schema once to inject security & error schemas."""
    from django_bolt.openapi.diagnostics import _json_safe_copy, assert_json_safe
    from django_bolt.openapi.plugins import _RenderedSchema
    from django_bolt.openapi.routes import OpenAPIRouteRegistrar
    from django_bolt.openapi.schema_generator import SchemaGenerator

    if getattr(OpenAPIRouteRegistrar._get_schema, "_cmbackend_enriched", False):
        return

    def _enriched_get_schema(self: Any) -> Any:
        schema = self.api._openapi_schema
        if schema is None:
            generator = SchemaGenerator(self.api, self.api._openapi_config)
            openapi = generator.generate()
            raw_dict = _json_safe_copy(openapi.to_schema())
            enriched_dict = _json_safe_copy(enrich_openapi_dict(raw_dict))
            rendered = _RenderedSchema(enriched_dict)
            assert_json_safe(rendered)
            self.api._openapi_schema = rendered
            return rendered
        return schema

    _enriched_get_schema._cmbackend_enriched = True  # type: ignore[attr-defined]
    OpenAPIRouteRegistrar._get_schema = _enriched_get_schema  # type: ignore[method-assign]
