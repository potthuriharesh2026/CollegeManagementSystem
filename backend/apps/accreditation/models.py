from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class AccreditationCycle(TenantScopedModel):
    """NAAC, NBA, IQAC, or AISHE compliance/accreditation cycle."""

    class Framework(models.TextChoices):
        NAAC = "NAAC", "NAAC"
        NBA = "NBA", "NBA"
        IQAC = "IQAC", "IQAC"
        AISHE = "AISHE", "AISHE"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        SUBMITTED = "SUBMITTED", "Submitted"
        ACCREDITED = "ACCREDITED", "Accredited"

    framework = models.CharField(max_length=16, choices=Framework.choices)
    code = models.CharField(max_length=32)
    title = models.CharField(max_length=255)
    academic_year_code = models.CharField(max_length=32, default="2026-27")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.IN_PROGRESS)

    class Meta:
        db_table = "accred_cycle"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_accred_cyc_inst_code")
        ]


class AccreditationMetric(TenantScopedModel):
    """Criterion / Key Indicator metric score under an accreditation cycle."""

    cycle = models.ForeignKey(AccreditationCycle, on_delete=models.CASCADE, related_name="metrics")
    criterion_code = models.CharField(max_length=32)
    title = models.CharField(max_length=255)
    target_value = models.DecimalField(max_digits=10, decimal_places=2, default=100)
    achieved_value = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    narrative = models.TextField(blank=True, default="")

    class Meta:
        db_table = "accred_metric"


class EvidenceItem(TenantScopedModel):
    """Verified evidence document linked to an accreditation metric."""

    metric = models.ForeignKey(
        AccreditationMetric, on_delete=models.CASCADE, related_name="evidence_items"
    )
    document_id = models.UUIDField()
    title = models.CharField(max_length=255)
    verified = models.BooleanField(default=False)

    class Meta:
        db_table = "accred_evidence_item"


class IqacAuditReport(TenantScopedModel):
    """Internal Quality Assurance Cell (IQAC) academic/administrative audit report."""

    cycle = models.ForeignKey(
        AccreditationCycle, on_delete=models.CASCADE, related_name="audit_reports"
    )
    report_number = models.CharField(max_length=64)
    summary = models.TextField()
    overall_score = models.DecimalField(max_digits=5, decimal_places=2)
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accred_iqac_audit_report"


class ActionTakenReport(TenantScopedModel):
    """Feedback and Action Taken Report (ATR) for continuous quality improvement."""

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        CLOSED = "CLOSED", "Closed"

    cycle = models.ForeignKey(
        AccreditationCycle, on_delete=models.CASCADE, related_name="action_taken_reports"
    )
    source = models.CharField(max_length=64, default="STUDENT_FEEDBACK")
    finding_summary = models.TextField()
    action_taken = models.TextField(blank=True, default="")
    owner_user_id = models.UUIDField(null=True, blank=True)
    target_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)

    class Meta:
        db_table = "accred_action_taken_report"
