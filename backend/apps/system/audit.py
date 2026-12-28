from __future__ import annotations

from typing import Any
from uuid import UUID

from apps.core.logging import get_request_id, redact_secrets
from apps.system.models import AuditLog


def record_audit(
    *,
    institution_id: UUID,
    action: str,
    resource_type: str,
    resource_id: str | UUID = "",
    actor_user_id: UUID | None = None,
    actor_email: str = "",
    ip_address: str = "",
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an immutable, secret-redacted audit entry inside the active tenant context."""
    sanitized_meta = redact_secrets(metadata or {})
    return AuditLog.objects.create(
        institution_id=institution_id,
        actor_user_id=actor_user_id,
        actor_email=actor_email,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else "",
        request_id=get_request_id(),
        ip_address=ip_address,
        metadata=sanitized_meta if isinstance(sanitized_meta, dict) else {"value": sanitized_meta},
    )
