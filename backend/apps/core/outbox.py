from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta
from typing import Any
from uuid import UUID

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from apps.core.models import OutboxEvent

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


@shared_task(name="apps.core.outbox.relay_pending_outbox_events")
def relay_pending_outbox_events(batch_size: int = 100) -> int:
    """Relay due pending outbox events using row-level locking."""
    now = timezone.now()
    processed = 0
    with transaction.atomic():
        events = list(
            OutboxEvent.objects.select_for_update(skip_locked=True)
            .filter(status=OutboxEvent.Status.PENDING, next_attempt_at__lte=now)
            .order_by("created_at")[:batch_size]
        )
        for event in events:
            event.status = OutboxEvent.Status.PROCESSING
            event.save(update_fields=["status", "updated_at"])
    for event in events:
        if dispatch_outbox_event(event):
            processed += 1
    return processed
