from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class GraduationClearance(TenantScopedModel):
    """No-dues clearance checklist across library, hostel, finance, and lab."""

    student_user_id = models.UUIDField(db_index=True)
    library_cleared = models.BooleanField(default=False)
    hostel_cleared = models.BooleanField(default=False)
    finance_cleared = models.BooleanField(default=False)
    lab_cleared = models.BooleanField(default=False)
    all_cleared = models.BooleanField(default=False)
    cleared_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "grad_clearance"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "student_user_id"], name="uq_grad_clr_inst_stu"
            )
        ]


class ConvocationEvent(TenantScopedModel):
    """Annual convocation ceremony."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    ceremony_date = models.DateField()
    venue = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "grad_convocation_event"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_grad_conv_inst_code")
        ]


class DegreeCertificate(TenantScopedModel):
    """Issued degree/provisional/migration/transfer/consolidated certificate."""

    class CertificateType(models.TextChoices):
        DEGREE = "DEGREE", "Degree Certificate"
        PROVISIONAL = "PROVISIONAL", "Provisional Certificate"
        MIGRATION = "MIGRATION", "Migration Certificate"
        TRANSFER = "TRANSFER", "Transfer Certificate"
        CONSOLIDATED_MARKSHEET = "CONSOLIDATED_MARKSHEET", "Consolidated Marksheet"

    student_user_id = models.UUIDField(db_index=True)
    convocation = models.ForeignKey(
        ConvocationEvent, on_delete=models.SET_NULL, null=True, blank=True
    )
    certificate_type = models.CharField(
        max_length=32, choices=CertificateType.choices, default=CertificateType.DEGREE
    )
    certificate_number = models.CharField(max_length=64)
    verification_code = models.CharField(max_length=64, unique=True)
    programme_name = models.CharField(max_length=255)
    cgpa = models.DecimalField(max_digits=4, decimal_places=2)
    award_class = models.CharField(max_length=64, default="First Class with Distinction")
    issued_at = models.DateTimeField(auto_now_add=True)
    revoked = models.BooleanField(default=False)
    superseded_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "grad_certificate"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "certificate_number"], name="uq_grad_cert_inst_num"
            )
        ]


class GraduationApplication(TenantScopedModel):
    """Student-initiated graduation application checking eligibility and clearances."""

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        UNDER_REVIEW = "UNDER_REVIEW", "Under Review"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    student_user_id = models.UUIDField(db_index=True)
    programme_id = models.UUIDField(db_index=True)
    credit_check_passed = models.BooleanField(default=False)
    clearance_passed = models.BooleanField(default=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUBMITTED)
    remarks = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "grad_application"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "student_user_id", "programme_id"],
                name="uq_grad_app_inst_stu_prog",
            )
        ]


class CertificateReissueRequest(TenantScopedModel):
    """Duplicate/reissue certificate workflow after loss or correction."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        ISSUED = "ISSUED", "Issued"
        REJECTED = "REJECTED", "Rejected"

    original_certificate = models.ForeignKey(
        DegreeCertificate, on_delete=models.PROTECT, related_name="reissue_requests"
    )
    student_user_id = models.UUIDField(db_index=True)
    reason = models.TextField()
    fee_cleared = models.BooleanField(default=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    reissued_certificate = models.ForeignKey(
        DegreeCertificate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        db_table = "grad_certificate_reissue"
