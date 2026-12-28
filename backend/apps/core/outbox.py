from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta
from typing import Any
from uuid import UUID

from celery import shared_task
from django.db.models import Q
from django.utils import timezone

from apps.core.models import OutboxEvent
from apps.core.rls import tenant_atomic

logger = logging.getLogger(__name__)

OutboxHandler = Callable[[OutboxEvent], None]
_EVENT_HANDLERS: dict[str, list[OutboxHandler]] = {}


def register_outbox_handler(event_type: str, handler: OutboxHandler) -> None:
    """Register an in-process outbox event consumer for a given event_type."""
    handlers = _EVENT_HANDLERS.setdefault(event_type, [])
    if handler not in handlers:
        handlers.append(handler)


def clear_outbox_handlers() -> None:
    """Clear registered outbox handlers (primarily for test isolation)."""
    _EVENT_HANDLERS.clear()


def enqueue_outbox_event(
    *,
    institution_id: UUID,
    event_type: str,
    aggregate_type: str,
    aggregate_id: UUID,
    payload: dict[str, Any],
) -> OutboxEvent:
    """Create an OutboxEvent within the caller's active database transaction."""
    return OutboxEvent.objects.create(
        institution_id=institution_id,
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload=payload,
        next_attempt_at=timezone.now(),
    )


def dispatch_outbox_event(event: OutboxEvent) -> bool:
    """Deliver a single outbox event to registered handlers and update delivery state."""
    handlers = _EVENT_HANDLERS.get(event.event_type, [])
    try:
        for handler in handlers:
            handler(event)
        event.status = OutboxEvent.Status.PUBLISHED
        event.published_at = timezone.now()
        event.last_error = ""
        event.save(update_fields=["status", "published_at", "last_error", "updated_at"])
        return True
    except Exception as exc:
        event.attempts += 1
        backoff_seconds = min(300, 2 ** min(event.attempts, 8))
        event.status = (
            OutboxEvent.Status.FAILED if event.attempts >= 5 else OutboxEvent.Status.PENDING
        )
        event.next_attempt_at = timezone.now() + timedelta(seconds=backoff_seconds)
        event.last_error = str(exc)[:1000]
        event.save(
            update_fields=["attempts", "status", "next_attempt_at", "last_error", "updated_at"]
        )
        logger.exception("Outbox event %s (%s) delivery failed", event.id, event.event_type)
        return False


def _relay_institution_outbox(institution_id: UUID, batch_size: int) -> int:
    """Claim and dispatch due pending outbox events strictly inside tenant RLS context."""
    now = timezone.now()
    processed = 0
    with tenant_atomic(institution_id):
        events = list(
            OutboxEvent.objects.select_for_update(skip_locked=True)
            .filter(
                institution_id=institution_id,
                status=OutboxEvent.Status.PENDING,
            )
            .filter(Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now))
            .order_by("created_at")[:batch_size]
        )
        for event in events:
            event.status = OutboxEvent.Status.PROCESSING
            event.save(update_fields=["status", "updated_at"])
    for event in events:
        with tenant_atomic(institution_id):
            if dispatch_outbox_event(event):
                processed += 1
    return processed


@shared_task(name="apps.core.outbox.relay_pending_outbox_events")
def relay_pending_outbox_events(
    batch_size: int = 100, institution_id: str | UUID | None = None
) -> int:
    """Relay due pending outbox events per tenant so FORCE ROW LEVEL SECURITY stays enforced."""
    if institution_id is not None:
        return _relay_institution_outbox(UUID(str(institution_id)), max(1, batch_size))

    from apps.system.models import Institution

    institution_ids = list(
        Institution.objects.filter(status=Institution.Status.ACTIVE).values_list("id", flat=True)
    )
    processed = 0
    remaining = max(1, batch_size)
    for inst_id in institution_ids:
        if remaining <= 0:
            break
        claimed = _relay_institution_outbox(inst_id, remaining)
        processed += claimed
        remaining -= claimed
    return processed
