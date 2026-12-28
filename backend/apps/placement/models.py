from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class Employer(TenantScopedModel):
    """Recruiting company / industry partner."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    industry = models.CharField(max_length=128, blank=True, default="")
    contact_email = models.EmailField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "place_employer"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_place_emp_inst_code")
        ]


class PlacementDrive(TenantScopedModel):
    """Campus placement or internship drive."""

    class DriveType(models.TextChoices):
        FULL_TIME = "FULL_TIME", "Full Time"
        INTERNSHIP = "INTERNSHIP", "Internship"

    employer = models.ForeignKey(Employer, on_delete=models.PROTECT, related_name="drives")
    title = models.CharField(max_length=255)
    drive_type = models.CharField(
        max_length=16, choices=DriveType.choices, default=DriveType.FULL_TIME
    )
    min_cgpa = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    ctc_lpa = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    drive_date = models.DateField()
    is_open = models.BooleanField(default=True)

    class Meta:
        db_table = "place_drive"


class DriveApplication(TenantScopedModel):
    """Student registration for a placement drive with CGPA eligibility check."""

    class Status(models.TextChoices):
        APPLIED = "APPLIED", "Applied"
        SHORTLISTED = "SHORTLISTED", "Shortlisted"
        OFFERED = "OFFERED", "Offered"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"

    drive = models.ForeignKey(PlacementDrive, on_delete=models.CASCADE, related_name="applications")
    student_user_id = models.UUIDField(db_index=True)
    cgpa_snapshot = models.DecimalField(max_digits=4, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.APPLIED)

    class Meta:
        db_table = "place_drive_application"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "drive", "student_user_id"],
                name="uq_place_app_inst_drv_stu",
            )
        ]


class PlacementOffer(TenantScopedModel):
    """Formal job/internship offer issued to a student."""

    application = models.OneToOneField(
        DriveApplication, on_delete=models.CASCADE, related_name="offer"
    )
    role_title = models.CharField(max_length=255)
    ctc_lpa = models.DecimalField(max_digits=8, decimal_places=2)
    joining_date = models.DateField(null=True, blank=True)
    accepted = models.BooleanField(default=False)
    accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "place_offer"


class InternshipLog(TenantScopedModel):
    """Student internship tracking and completion verification."""

    student_user_id = models.UUIDField(db_index=True)
    employer = models.ForeignKey(Employer, on_delete=models.PROTECT, related_name="internships")
    role_title = models.CharField(max_length=255)
    start_date = models.DateField()
    end_date = models.DateField()
    stipend_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    completed = models.BooleanField(default=False)

    class Meta:
        db_table = "place_internship_log"


class TrainingSession(TenantScopedModel):
    """Placement readiness training workshop or mock drive session."""

    title = models.CharField(max_length=255)
    trainer_name = models.CharField(max_length=128, blank=True, default="")
    session_date = models.DateField()
    topics = models.TextField(blank=True, default="")
    attendee_count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "place_training_session"


class StudentResume(TenantScopedModel):
    """Versioned student resume linked to a controlled document."""

    student_user_id = models.UUIDField(db_index=True)
    document_id = models.UUIDField()
    title = models.CharField(max_length=128, default="Primary Resume")
    version = models.PositiveSmallIntegerField(default=1)
    is_default = models.BooleanField(default=True)

    class Meta:
        db_table = "place_student_resume"


class InterviewRound(TenantScopedModel):
    """Scheduled interview round/slot for a drive application."""

    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    application = models.ForeignKey(
        DriveApplication, on_delete=models.CASCADE, related_name="interviews"
    )
    round_name = models.CharField(max_length=64)
    scheduled_at = models.DateTimeField()
    panel_or_link = models.CharField(max_length=255, blank=True, default="")
    outcome = models.CharField(max_length=32, blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SCHEDULED)

    class Meta:
        db_table = "place_interview_round"
