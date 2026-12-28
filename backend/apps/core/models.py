import uuid

from django.db import models


class TimestampedUUIDModel(models.Model):
    """Abstract base model with UUID primary key and audit timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class TenantScopedModel(TimestampedUUIDModel):
    """Abstract base model for all institution-owned (tenant-scoped) tables."""

    institution = models.ForeignKey(
        "system.Institution",
        on_delete=models.PROTECT,
        related_name="+",
        db_index=True,
    )

    class Meta:
        abstract = True


class OutboxEvent(TimestampedUUIDModel):
    """Transactional outbox record for reliable cross-module domain events."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        PUBLISHED = "PUBLISHED", "Published"
        FAILED = "FAILED", "Failed"

    institution_id = models.UUIDField(db_index=True)
    event_type = models.CharField(max_length=128, db_index=True)
    aggregate_type = models.CharField(max_length=64)
    aggregate_id = models.UUIDField()
    payload = models.JSONField(default=dict)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    attempts = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField(null=True, blank=True, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")

    class Meta:
        db_table = "core_outbox_event"
        indexes = [
            models.Index(fields=["status", "next_attempt_at"], name="idx_outbox_status_next"),
            models.Index(fields=["institution_id", "event_type"], name="idx_outbox_inst_type"),
        ]

    def __str__(self) -> str:
        return f"{self.event_type} ({self.status})"


class IdempotencyRecord(TimestampedUUIDModel):
    """Stores idempotent mutation results keyed by institution, endpoint scope, and key."""

    institution_id = models.UUIDField(db_index=True)
    scope_key = models.CharField(max_length=128)
    idempotency_key = models.CharField(max_length=128)
    request_hash = models.CharField(max_length=64)
    response_status = models.PositiveSmallIntegerField()
    response_body = models.JSONField(default=dict)

    class Meta:
        db_table = "core_idempotency_record"
        constraints = [
            models.UniqueConstraint(
                fields=["institution_id", "scope_key", "idempotency_key"],
                name="uq_idempotency_inst_scope_key",
            )
        ]

    def __str__(self) -> str:
        return f"{self.scope_key}:{self.idempotency_key}"
