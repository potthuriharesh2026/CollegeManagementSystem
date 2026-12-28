from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class ApprovalWorkflow(TenantScopedModel):
    """Configurable multi-step approval workflow template."""

    code = models.CharField(max_length=64)
    name = models.CharField(max_length=128)
    entity_type = models.CharField(max_length=64, db_index=True)
    steps_config = models.JSONField(default=list)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "system_approval_workflow"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "code"], name="uq_approval_workflow_inst_code"
            )
        ]


class ApprovalRequest(TenantScopedModel):
    """Active or completed instance of a multi-step approval workflow."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    workflow = models.ForeignKey(
        ApprovalWorkflow, on_delete=models.PROTECT, related_name="requests"
    )
    entity_type = models.CharField(max_length=64, db_index=True)
    entity_id = models.UUIDField(db_index=True)
    title = models.CharField(max_length=255)
    payload = models.JSONField(default=dict, blank=True)
    requested_by = models.ForeignKey(
        "system.User", on_delete=models.PROTECT, related_name="submitted_approvals"
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    current_step = models.PositiveIntegerField(default=1)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "system_approval_request"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["institution", "status", "entity_type"], name="idx_approval_req_status"
            ),
        ]


class ApprovalDecision(TenantScopedModel):
    """Immutable per-step approval decision record."""

    class Decision(models.TextChoices):
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    approval_request = models.ForeignKey(
        ApprovalRequest, on_delete=models.CASCADE, related_name="decisions"
    )
    step_order = models.PositiveIntegerField()
    decided_by = models.ForeignKey(
        "system.User", on_delete=models.PROTECT, related_name="approval_decisions"
    )
    decision = models.CharField(max_length=16, choices=Decision.choices)
    comment = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "system_approval_decision"
        ordering = ["step_order", "decided_at"]


class AuditLog(TenantScopedModel):
    """Immutable append-only audit log for security and governance actions."""

    actor_user_id = models.UUIDField(null=True, blank=True, db_index=True)
    actor_email = models.CharField(max_length=254, blank=True, default="")
    action = models.CharField(max_length=96, db_index=True)
    resource_type = models.CharField(max_length=64, db_index=True)
    resource_id = models.CharField(max_length=64, blank=True, default="")
    request_id = models.CharField(max_length=64, blank=True, default="")
    ip_address = models.CharField(max_length=64, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "system_audit_log"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["institution", "action", "created_at"], name="idx_audit_action"),
        ]


class Document(TenantScopedModel):
    """Tenant-scoped document metadata backed by S3/MinIO object storage."""

    class ScanStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CLEAN = "CLEAN", "Clean"
        INFECTED = "INFECTED", "Infected"

    title = models.CharField(max_length=255)
    category = models.CharField(max_length=64, default="GENERAL", db_index=True)
    entity_type = models.CharField(max_length=64, blank=True, default="")
    entity_id = models.UUIDField(null=True, blank=True, db_index=True)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=128)
    size_bytes = models.PositiveBigIntegerField()
    sha256_hex = models.CharField(max_length=64, db_index=True)
    object_key = models.CharField(max_length=512, unique=True)
    scan_status = models.CharField(
        max_length=16, choices=ScanStatus.choices, default=ScanStatus.PENDING
    )
    scan_detail = models.CharField(max_length=255, blank=True, default="")
    uploaded_by = models.ForeignKey(
        "system.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="documents"
    )
    is_deleted = models.BooleanField(default=False, db_index=True)

    class Meta:
        db_table = "system_document"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["institution", "category", "is_deleted"], name="idx_doc_inst_cat"),
        ]


class BackupJob(TenantScopedModel):
    """Tracks asynchronous tenant backup / export jobs."""

    class BackupType(models.TextChoices):
        FULL = "FULL", "Full"
        INCREMENTAL = "INCREMENTAL", "Incremental"
        TENANT_EXPORT = "TENANT_EXPORT", "Tenant Export"

    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Queued"
        RUNNING = "RUNNING", "Running"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    backup_type = models.CharField(
        max_length=24, choices=BackupType.choices, default=BackupType.TENANT_EXPORT
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.QUEUED, db_index=True
    )
    requested_by = models.ForeignKey(
        "system.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    storage_key = models.CharField(max_length=512, blank=True, default="")
    checksum_sha256 = models.CharField(max_length=64, blank=True, default="")
    size_bytes = models.PositiveBigIntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, default="")

    class Meta:
        db_table = "system_backup_job"
        ordering = ["-created_at"]


class DpdpConsent(TenantScopedModel):
    """DPDP Act 2023 consent ledger for data principals."""

    user = models.ForeignKey(
        "system.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dpdp_consents",
    )
    subject_email = models.EmailField(db_index=True)
    purpose = models.CharField(max_length=64, db_index=True)
    granted = models.BooleanField(default=True)
    version = models.CharField(max_length=32, default="v1")
    ip_address = models.CharField(max_length=64, blank=True, default="")
    granted_at = models.DateTimeField(auto_now_add=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "system_dpdp_consent"
        ordering = ["-granted_at"]


class DpdpDataRequest(TenantScopedModel):
    """DPDP data principal rights request (Access, Correction, Erasure, Grievance)."""

    class RequestType(models.TextChoices):
        ACCESS = "ACCESS", "Data Access"
        CORRECTION = "CORRECTION", "Data Correction"
        ERASURE = "ERASURE", "Data Erasure"
        GRIEVANCE = "GRIEVANCE", "Grievance"

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        IN_REVIEW = "IN_REVIEW", "In Review"
        COMPLETED = "COMPLETED", "Completed"
        REJECTED = "REJECTED", "Rejected"

    request_type = models.CharField(max_length=16, choices=RequestType.choices)
    subject_user = models.ForeignKey(
        "system.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dpdp_requests",
    )
    subject_email = models.EmailField(db_index=True)
    reason = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.SUBMITTED, db_index=True
    )
    resolution_notes = models.TextField(blank=True, default="")
    export_object_key = models.CharField(max_length=512, blank=True, default="")
    processed_by = models.ForeignKey(
        "system.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "system_dpdp_data_request"
        ordering = ["-created_at"]


class DashboardConfig(TenantScopedModel):
    """Saved dashboard layout and widget configuration scoped to a user or role."""

    user = models.ForeignKey(
        "system.User",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="dashboard_configs",
    )
    role_id = models.UUIDField(null=True, blank=True, db_index=True)
    name = models.CharField(max_length=128, default="Default Dashboard")
    widgets = models.JSONField(default=list)
    is_default = models.BooleanField(default=True)

    class Meta:
        db_table = "system_dashboard_config"
        ordering = ["-updated_at"]
