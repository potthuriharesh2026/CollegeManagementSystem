"""Thread-safe in-memory per-tenant fixture state for Phases 1-5."""

from __future__ import annotations

import copy
import threading
import uuid
from typing import Any

_LOCK = threading.Lock()
_TENANT_STATE: dict[str, dict[str, list[dict[str, Any]]]] = {}


def get_tenant_bucket(
    tenant_id: str, key: str, default: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Return a copy of a tenant-scoped list bucket, initializing from default if absent."""
    with _LOCK:
        bucket = _TENANT_STATE.setdefault(tenant_id, {})
        if key not in bucket:
            bucket[key] = copy.deepcopy(default)
        return copy.deepcopy(bucket[key])


def append_tenant_item(
    tenant_id: str,
    key: str,
    item: dict[str, Any],
    default: list[dict[str, Any]],
) -> dict[str, Any]:
    """Append a new record to a tenant-scoped bucket and return it."""
    record = copy.deepcopy(item)
    record.setdefault("id", f"{key[:3].upper()}-{uuid.uuid4().hex[:6].upper()}")
    with _LOCK:
        bucket = _TENANT_STATE.setdefault(tenant_id, {})
        if key not in bucket:
            bucket[key] = copy.deepcopy(default)
        bucket[key].insert(0, record)
    return record


def update_tenant_item(
    tenant_id: str,
    key: str,
    item_id: str,
    updates: dict[str, Any],
    default: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Update a matching record in a tenant-scoped bucket."""
    with _LOCK:
        bucket = _TENANT_STATE.setdefault(tenant_id, {})
        if key not in bucket:
            bucket[key] = copy.deepcopy(default)
        for row in bucket[key]:
            if str(row.get("id")) == str(item_id):
                row.update(updates)
                return copy.deepcopy(row)
    return None


def reset_fixture_store() -> None:
    """Clear all fixture mutations (used by unit tests)."""
    with _LOCK:
        _TENANT_STATE.clear()
