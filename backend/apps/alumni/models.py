from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class AlumniProfile(TenantScopedModel):
    """Alumni directory profile."""

    user_id = models.UUIDField(null=True, blank=True, db_index=True)
    full_name = models.CharField(max_length=255)
    email = models.EmailField()
    graduation_year = models.PositiveSmallIntegerField(db_index=True)
    programme_name = models.CharField(max_length=128)
    current_company = models.CharField(max_length=128, blank=True, default="")
    designation = models.CharField(max_length=128, blank=True, default="")
    willing_to_mentor = models.BooleanField(default=False)

    class Meta:
        db_table = "alum_profile"
        constraints = [
            models.UniqueConstraint(fields=["institution", "email"], name="uq_alum_prof_inst_email")
        ]


class AlumniMentorship(TenantScopedModel):
    """Alumni-to-student mentorship pairing."""

    alumni = models.ForeignKey(AlumniProfile, on_delete=models.CASCADE, related_name="mentorships")
    student_user_id = models.UUIDField(db_index=True)
    topic = models.CharField(max_length=255)
    status = models.CharField(max_length=16, default="ACTIVE")

    class Meta:
        db_table = "alum_mentorship"


class AlumniEvent(TenantScopedModel):
    """Alumni chapter meetup or reunion event."""

    title = models.CharField(max_length=255)
    event_date = models.DateField()
    location = models.CharField(max_length=255, blank=True, default="")
    rsvp_count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "alum_event"


class AlumniDonation(TenantScopedModel):
    """Endowment or scholarship donation pledged/received from alumni."""

    alumni = models.ForeignKey(AlumniProfile, on_delete=models.PROTECT, related_name="donations")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    purpose = models.CharField(max_length=255, default="SCHOLARSHIP_FUND")
    receipt_reference = models.CharField(max_length=64)
    donated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "alum_donation"


class AlumniJobReferral(TenantScopedModel):
    """Job/internship referral posted by an alumnus (bridges to placement)."""

    alumni = models.ForeignKey(AlumniProfile, on_delete=models.CASCADE, related_name="referrals")
    company_name = models.CharField(max_length=255)
    role_title = models.CharField(max_length=255)
    application_url = models.CharField(max_length=512, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    is_open = models.BooleanField(default=True)

    class Meta:
        db_table = "alum_job_referral"


class AlumniChapter(TenantScopedModel):
    """Regional or batch alumni association chapter."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    city = models.CharField(max_length=128, blank=True, default="")
    coordinator = models.ForeignKey(
        AlumniProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    member_count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "alum_chapter"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_alum_chap_inst_code")
        ]
