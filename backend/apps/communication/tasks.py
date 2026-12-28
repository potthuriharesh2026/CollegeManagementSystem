from __future__ import annotations

from uuid import UUID

from celery import shared_task

from apps.communication.services import deliver_notification_sync


@shared_task(name="apps.communication.tasks.dispatch_notification_task")
def dispatch_notification_task(institution_id: str, message_id: str) -> str:
    """Celery task to deliver a queued NotificationMessage."""
    msg = deliver_notification_sync(UUID(institution_id), UUID(message_id))
    return str(msg.status)
