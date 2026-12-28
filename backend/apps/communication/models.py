from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class Channel(models.TextChoices):
    EMAIL = "EMAIL", "Email"
    SMS = "SMS", "SMS"
    WHATSAPP = "WHATSAPP", "WhatsApp"
    PUSH = "PUSH", "Push Notification"
    IN_APP = "IN_APP", "In-App"


class CommunicationTemplate(TenantScopedModel):
    """Reusable multi-channel message template."""

    code = models.CharField(max_length=64)
    name = models.CharField(max_length=128)
    channel = models.CharField(max_length=16, choices=Channel.choices)
    subject_template = models.CharField(max_length=255, blank=True, default="")
    body_template = models.TextField()
    variables_schema = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "comm_template"
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "code", "channel"],
                name="uq_comm_template_inst_code_chan",
            )
        ]


class Circular(TenantScopedModel):
    """Institutional circulars and announcements."""

    class Category(models.TextChoices):
        GENERAL = "GENERAL", "General"
        ACADEMIC = "ACADEMIC", "Academic"
        EXAM = "EXAM", "Examination"
        FINANCE = "FINANCE", "Finance"
        URGENT = "URGENT", "Urgent"

    class Audience(models.TextChoices):
        ALL = "ALL", "All Users"
        STUDENTS = "STUDENTS", "Students"
        STAFF = "STAFF", "Staff"
        DEPARTMENT = "DEPARTMENT", "Department"
        CAMPUS = "CAMPUS", "Campus"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        ARCHIVED = "ARCHIVED", "Archived"

    title = models.CharField(max_length=255)
    body = models.TextField()
    category = models.CharField(
        max_length=16, choices=Category.choices, default=Category.GENERAL, db_index=True
    )
    target_audience = models.CharField(
        max_length=16, choices=Audience.choices, default=Audience.ALL
    )
    target_campus_id = models.UUIDField(null=True, blank=True)
    target_department_id = models.UUIDField(null=True, blank=True)
    attachment_document_id = models.UUIDField(null=True, blank=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    published_at = models.DateTimeField(null=True, blank=True)
    published_by_id = models.UUIDField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "comm_circular"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["institution", "status", "category"], name="idx_comm_circ_status"),
        ]


class NotificationPreference(TenantScopedModel):
    """Per-user channel/category opt-in preference aligned with DPDP consent."""

    user = models.ForeignKey(
        "system.User", on_delete=models.CASCADE, related_name="notification_preferences"
    )
    channel = models.CharField(max_length=16, choices=Channel.choices)
    category = models.CharField(max_length=32, default="GENERAL")
    is_opted_in = models.BooleanField(default=True)

    class Meta:
        db_table = "comm_preference"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "user", "channel", "category"],
                name="uq_comm_pref_inst_user_chan_cat",
            )
        ]


class NotificationMessage(TenantScopedModel):
    """Outbound notification message with retry tracking."""

    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Queued"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"
        SKIPPED_NO_CONSENT = "SKIPPED_NO_CONSENT", "Skipped (No Consent)"

    channel = models.CharField(max_length=16, choices=Channel.choices, db_index=True)
    category = models.CharField(max_length=32, default="GENERAL")
    recipient_user_id = models.UUIDField(null=True, blank=True, db_index=True)
    recipient_address = models.CharField(max_length=255)
    template = models.ForeignKey(
        CommunicationTemplate, on_delete=models.SET_NULL, null=True, blank=True
    )
    circular = models.ForeignKey(Circular, on_delete=models.SET_NULL, null=True, blank=True)
    subject = models.CharField(max_length=255, blank=True, default="")
    body = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.QUEUED, db_index=True
    )
    attempts = models.PositiveIntegerField(default=0)
    max_attempts = models.PositiveIntegerField(default=3)
    next_retry_at = models.DateTimeField(null=True, blank=True)
    provider_message_id = models.CharField(max_length=128, blank=True, default="")
    last_error = models.TextField(blank=True, default="")
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "comm_message"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["institution", "status", "channel"], name="idx_comm_msg_status"),
        ]


class NotificationDeliveryAttempt(TenantScopedModel):
    """Audit log of each delivery attempt across external communication adapters."""

    message = models.ForeignKey(
        NotificationMessage, on_delete=models.CASCADE, related_name="delivery_attempts"
    )
    attempt_number = models.PositiveIntegerField()
    provider = models.CharField(max_length=64)
    success = models.BooleanField()
    provider_response = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True, default="")
    attempted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "comm_delivery_attempt"
        ordering = ["attempt_number", "attempted_at"]
