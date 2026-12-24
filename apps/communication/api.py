from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.communication import services
from apps.communication.schemas import (
    CircularBroadcastOut,
    CircularCreateIn,
    CircularOut,
    CircularPageOut,
    CircularUpdateIn,
    NotificationDetailOut,
    NotificationOut,
    PreferenceOut,
    PreferenceSetIn,
    SendNotificationIn,
    TemplateCreateIn,
    TemplateOut,
)
from apps.system.auth import AuthActor, require_permission

comm_router = Router(prefix="/api/v1/communication", tags=["communication"])


@comm_router.post("/templates", status_code=201, guards=[AllowAny()])
async def create_template(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.manage"))],
    payload: TemplateCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> TemplateOut:
    return await sync_to_async(services.create_template)(
        actor, payload, institution_id=institution_id
    )


@comm_router.get("/templates", guards=[AllowAny()])
async def list_templates(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[TemplateOut]:
    return await sync_to_async(services.list_templates)(actor, institution_id=institution_id)


@comm_router.post("/circulars", status_code=201, guards=[AllowAny()])
async def create_circular(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.manage"))],
    payload: CircularCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CircularOut:
    return await sync_to_async(services.create_circular)(
        actor, payload, institution_id=institution_id
    )


@comm_router.post("/circulars/{circular_id}/publish", guards=[AllowAny()])
async def publish_circular(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.manage"))],
    circular_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CircularOut:
    return await sync_to_async(services.publish_circular)(
        actor, circular_id, institution_id=institution_id
    )


@comm_router.patch("/circulars/{circular_id}", guards=[AllowAny()])
async def update_circular(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.manage"))],
    circular_id: UUID,
    payload: CircularUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CircularOut:
    return await sync_to_async(services.update_circular)(
        actor, circular_id, payload, institution_id=institution_id
    )


@comm_router.post("/circulars/{circular_id}/archive", guards=[AllowAny()])
async def archive_circular(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.manage"))],
    circular_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CircularOut:
    return await sync_to_async(services.archive_circular)(
        actor, circular_id, institution_id=institution_id
    )


@comm_router.post("/circulars/{circular_id}/broadcast", guards=[AllowAny()])
async def broadcast_circular(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.manage"))],
    circular_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CircularBroadcastOut:
    return await sync_to_async(services.broadcast_circular)(
        actor, circular_id, institution_id=institution_id
    )


@comm_router.get("/circulars", guards=[AllowAny()])
async def list_circulars(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CircularPageOut:
    return await sync_to_async(services.list_circulars)(
        actor, institution_id=institution_id, status=status, page=page, page_size=page_size
    )


@comm_router.post("/preferences", guards=[AllowAny()])
async def set_preference(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.view"))],
    payload: PreferenceSetIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PreferenceOut:
    return await sync_to_async(services.set_notification_preference)(
        actor, payload, institution_id=institution_id
    )


@comm_router.post("/notifications/send", status_code=201, guards=[AllowAny()])
async def send_notification(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.manage"))],
    payload: SendNotificationIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> NotificationOut:
    return await sync_to_async(services.send_notification)(
        actor, payload, institution_id=institution_id
    )


@comm_router.post("/notifications/{message_id}/retry", guards=[AllowAny()])
async def retry_notification(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.manage"))],
    message_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> NotificationOut:
    return await sync_to_async(services.retry_notification)(
        actor, message_id, institution_id=institution_id
    )


@comm_router.get("/notifications", guards=[AllowAny()])
async def list_notifications(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[NotificationOut]:
    return await sync_to_async(services.list_notifications)(
        actor, institution_id=institution_id, status=status
    )


@comm_router.get("/notifications/{message_id}", guards=[AllowAny()])
async def get_notification_detail(
    actor: Annotated[AuthActor, Depends(require_permission("comm.circular.view"))],
    message_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> NotificationDetailOut:
    return await sync_to_async(services.get_notification_detail)(
        actor, message_id, institution_id=institution_id
    )
