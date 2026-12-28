from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

import msgspec

from apps.core.pagination import PageMeta


class TemplateCreateIn(msgspec.Struct):
    code: str
    name: str
    channel: str
    subject_template: str = ""
    body_template: str = ""
    variables_schema: list[str] = []


class TemplateOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    code: str
    name: str
    channel: str
    subject_template: str
    body_template: str
    variables_schema: list[str]
    is_active: bool
    created_at: datetime


class CircularCreateIn(msgspec.Struct):
    title: str
    body: str
    category: str = "GENERAL"
    target_audience: str = "ALL"
    target_campus_id: UUID | None = None
    target_department_id: UUID | None = None
    attachment_document_id: UUID | None = None
    expires_at: datetime | None = None


class CircularUpdateIn(msgspec.Struct):
    title: str | None = None
    body: str | None = None
    category: str | None = None
    target_audience: str | None = None
    status: str | None = None


class CircularBroadcastOut(msgspec.Struct):
    circular_id: UUID
    dispatched_count: int


class CircularOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    title: str
    body: str
    category: str
    target_audience: str
    target_campus_id: UUID | None
    target_department_id: UUID | None
    attachment_document_id: UUID | None
    status: str
    published_at: datetime | None
    expires_at: datetime | None
    created_at: datetime


class CircularPageOut(msgspec.Struct):
    items: list[CircularOut]
    meta: PageMeta


class SendNotificationIn(msgspec.Struct):
    channel: str
    recipient_address: str
    recipient_user_id: UUID | None = None
    category: str = "GENERAL"
    template_code: str = ""
    variables: dict[str, Any] = {}
    subject: str = ""
    body: str = ""
    metadata: dict[str, Any] = {}


class NotificationOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    channel: str
    category: str
    recipient_user_id: UUID | None
    recipient_address: str
    subject: str
    body: str
    status: str
    attempts: int
    provider_message_id: str
    last_error: str
    sent_at: datetime | None
    created_at: datetime


class DeliveryAttemptOut(msgspec.Struct):
    id: UUID
    attempt_number: int
    provider: str
    success: bool
    error_message: str
    attempted_at: datetime


class NotificationDetailOut(msgspec.Struct):
    message: NotificationOut
    delivery_attempts: list[DeliveryAttemptOut]


class PreferenceSetIn(msgspec.Struct):
    channel: str
    category: str = "GENERAL"
    is_opted_in: bool = True
    user_id: UUID | None = None


class PreferenceOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    user_id: UUID
    channel: str
    category: str
    is_opted_in: bool
