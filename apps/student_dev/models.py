from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class CounsellingSession(TenantScopedModel):
    """Student counselling appointment and confidential notes."""

    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    student_user_id = models.UUIDField(db_index=True)
    counsellor_user_id = models.UUIDField(db_index=True)
    scheduled_at = models.DateTimeField()
    topic = models.CharField(max_length=255)
    confidential_notes = models.TextField(blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SCHEDULED)

    class Meta:
        db_table = "sdev_counselling_session"


class MentoringLog(TenantScopedModel):
    """Faculty mentor-mentee check-in record."""

    mentor_user_id = models.UUIDField(db_index=True)
    student_user_id = models.UUIDField(db_index=True)
    meeting_date = models.DateField()
    summary = models.TextField()
    action_items = models.TextField(blank=True, default="")

    class Meta:
        db_table = "sdev_mentoring_log"


class GrievanceTicket(TenantScopedModel):
    """Student grievance redressal ticket."""

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        INVESTIGATING = "INVESTIGATING", "Investigating"
        RESOLVED = "RESOLVED", "Resolved"
        CLOSED = "CLOSED", "Closed"

    ticket_number = models.CharField(max_length=64)
    submitted_by_user_id = models.UUIDField(null=True, blank=True)
    category = models.CharField(max_length=32, default="GENERAL")
    subject = models.CharField(max_length=255)
    description = models.TextField()
    is_anonymous = models.BooleanField(default=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    resolution_notes = models.TextField(blank=True, default="")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "sdev_grievance_ticket"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "ticket_number"], name="uq_sdev_grv_inst_num"
            )
        ]


class AntiRaggingIncident(TenantScopedModel):
    """Statutory anti-ragging incident report and inquiry status."""

    class Status(models.TextChoices):
        REPORTED = "REPORTED", "Reported"
        INQUIRY = "INQUIRY", "Inquiry"
        ACTION_TAKEN = "ACTION_TAKEN", "Action Taken"
        CLOSED = "CLOSED", "Closed"

    incident_number = models.CharField(max_length=64)
    reported_by_user_id = models.UUIDField(null=True, blank=True)
    location = models.CharField(max_length=255)
    incident_date = models.DateField()
    description = models.TextField()
    severity = models.CharField(max_length=16, default="HIGH")
    committee_action = models.TextField(blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.REPORTED)

    class Meta:
        db_table = "sdev_anti_ragging_incident"


class DisciplinaryAction(TenantScopedModel):
    """Disciplinary action issued against a student."""

    student_user_id = models.UUIDField(db_index=True)
    incident_summary = models.TextField()
    action_taken = models.CharField(max_length=255)
    penalty_type = models.CharField(max_length=32, default="WARNING")
    issued_by_id = models.UUIDField(null=True, blank=True)
    issued_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "sdev_disciplinary_action"


class StudentSurvey(TenantScopedModel):
    """Institutional student satisfaction or welfare survey."""

    title = models.CharField(max_length=255)
    questions = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "sdev_survey"


class SurveyResponse(TenantScopedModel):
    """Survey submission."""

    survey = models.ForeignKey(StudentSurvey, on_delete=models.CASCADE, related_name="responses")
    respondent_user_id = models.UUIDField(db_index=True)
    answers = models.JSONField(default=dict)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "sdev_survey_response"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "survey", "respondent_user_id"],
                name="uq_sdev_surv_inst_user",
            )
        ]


class WelfareApplication(TenantScopedModel):
    """Student scholarship/financial aid/welfare support application."""

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        APPROVED = "APPROVED", "Approved"
        DISBURSED = "DISBURSED", "Disbursed"
        REJECTED = "REJECTED", "Rejected"

    student_user_id = models.UUIDField(db_index=True)
    scheme_name = models.CharField(max_length=255)
    amount_requested = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUBMITTED)

    class Meta:
        db_table = "sdev_welfare_application"
