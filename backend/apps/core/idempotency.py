from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any
from uuid import UUID

from django.db import IntegrityError, transaction

from apps.core.errors import ConflictError
from apps.core.models import IdempotencyRecord
from apps.core.rls import tenant_atomic


def compute_request_hash(payload: Any) -> str:
    """Compute a deterministic SHA-256 hash for an idempotent request payload."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def execute_idempotent(
    *,
    institution_id: UUID,
    scope_key: str,
    idempotency_key: str | None,
    payload: Any,
    status_code: int,
    fn: Callable[[], dict[str, Any]],
) -> tuple[int, dict[str, Any], bool]:
    """Execute a mutation once per (institution, scope_key, idempotency_key).

    Returns (http_status, response_body, replayed).
    """
    if not idempotency_key:
        with tenant_atomic(institution_id):
            return status_code, fn(), False

    req_hash = compute_request_hash(payload)
    with tenant_atomic(institution_id):
        existing = (
            IdempotencyRecord.objects.select_for_update()
            .filter(
                institution_id=institution_id,
                scope_key=scope_key,
                idempotency_key=idempotency_key,
            )
            .first()
        )
        if existing is not None:
            if existing.request_hash != req_hash:
                raise ConflictError("Idempotency-Key reused with a different request payload")
            return existing.response_status, dict(existing.response_body), True

        try:
            with transaction.atomic():
                body = fn()
                IdempotencyRecord.objects.create(
                    institution_id=institution_id,
                    scope_key=scope_key,
                    idempotency_key=idempotency_key,
                    request_hash=req_hash,
                    response_status=status_code,
                    response_body=body,
                )
            return status_code, body, False
        except IntegrityError:
            winner = (
                IdempotencyRecord.objects.select_for_update()
                .filter(
                    institution_id=institution_id,
                    scope_key=scope_key,
                    idempotency_key=idempotency_key,
                )
                .first()
            )
            if winner is None:
                raise
            if winner.request_hash != req_hash:
                raise ConflictError(
                    "Idempotency-Key reused with a different request payload"
                ) from None
            return winner.response_status, dict(winner.response_body), True
