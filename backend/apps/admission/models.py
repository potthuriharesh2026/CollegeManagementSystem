from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class AdmissionCycle(TenantScopedModel):
    """Annual/term admission intake cycle."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=128)
    academic_year_id = models.UUIDField(null=True, blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "admission_cycle"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_adm_cycle_inst_code")
        ]


class AdmissionEnquiry(TenantScopedModel):
    """Prospective student lead / enquiry."""

    class Status(models.TextChoices):
        NEW = "NEW", "New"
        CONTACTED = "CONTACTED", "Contacted"
        CONVERTED = "CONVERTED", "Converted"
        LOST = "LOST", "Lost"

    cycle = models.ForeignKey(AdmissionCycle, on_delete=models.CASCADE, related_name="enquiries")
    programme_id = models.UUIDField(null=True, blank=True)
    applicant_name = models.CharField(max_length=255)
    email = models.EmailField()
    phone = models.CharField(max_length=32, blank=True, default="")
    source = models.CharField(max_length=64, default="WEBSITE")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEW)
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "admission_enquiry"


class AdmissionApplication(TenantScopedModel):
    """Formal admission application through merit, verification, and enrolment."""

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        ENTRANCE_SCORED = "ENTRANCE_SCORED", "Entrance Scored"
        MERIT_LISTED = "MERIT_LISTED", "Merit Listed"
        VERIFIED = "VERIFIED", "Verified"
        OFFERED = "OFFERED", "Offered"
        ENROLLED = "ENROLLED", "Enrolled"
        REJECTED = "REJECTED", "Rejected"

    cycle = models.ForeignKey(AdmissionCycle, on_delete=models.PROTECT, related_name="applications")
    application_number = models.CharField(max_length=64)
    programme_id = models.UUIDField(db_index=True)
    applicant_name = models.CharField(max_length=255)
    email = models.EmailField(db_index=True)
    phone = models.CharField(max_length=32, blank=True, default="")
    date_of_birth = models.DateField(null=True, blank=True)
    category = models.CharField(max_length=24, default="GENERAL")
    qualifying_score = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    entrance_score = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    merit_rank = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.SUBMITTED, db_index=True
    )

    class Meta:
        db_table = "admission_application"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "application_number"], name="uq_adm_app_inst_num"
            )
        ]


class EntranceExamScore(TenantScopedModel):
    """Entrance test score linked to an application."""

    application = models.OneToOneField(
        AdmissionApplication, on_delete=models.CASCADE, related_name="entrance_record"
    )
    exam_name = models.CharField(max_length=128)
    roll_number = models.CharField(max_length=64)
    score = models.DecimalField(max_digits=6, decimal_places=2)
    max_score = models.DecimalField(max_digits=6, decimal_places=2, default=100)
    exam_date = models.DateField()

    class Meta:
        db_table = "admission_entrance_score"


class DocumentVerification(TenantScopedModel):
    """Verification status of an uploaded admission document."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        VERIFIED = "VERIFIED", "Verified"
        REJECTED = "REJECTED", "Rejected"

    application = models.ForeignKey(
        AdmissionApplication, on_delete=models.CASCADE, related_name="verifications"
    )
    document_id = models.UUIDField()
    document_type = models.CharField(max_length=64)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    verified_by_id = models.UUIDField(null=True, blank=True)
    remarks = models.TextField(blank=True, default="")
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "admission_document_verification"


class StudentRecord(TenantScopedModel):
    """Master enrolled student record."""

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        ON_HOLD = "ON_HOLD", "On Hold"
        GRADUATED = "GRADUATED", "Graduated"
        DROPPED = "DROPPED", "Dropped"
        ALUMNI = "ALUMNI", "Alumni"

    user = models.ForeignKey(
        "system.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    application = models.OneToOneField(
        AdmissionApplication, on_delete=models.SET_NULL, null=True, blank=True
    )
    admission_number = models.CharField(max_length=64)
    roll_number = models.CharField(max_length=64, blank=True, default="")
    full_name = models.CharField(max_length=255)
    email = models.EmailField(db_index=True)
    phone = models.CharField(max_length=32, blank=True, default="")
    programme_id = models.UUIDField(db_index=True)
    campus_id = models.UUIDField(null=True, blank=True)
    department_id = models.UUIDField(null=True, blank=True)
    admission_year = models.PositiveSmallIntegerField()
    current_semester = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )

    class Meta:
        db_table = "admission_student_record"
        ordering = ["admission_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "admission_number"], name="uq_adm_stu_inst_admnum"
            )
        ]


class SeatMatrix(TenantScopedModel):
    """Intake seat quota and occupancy per cycle, programme, and reservation category."""

    cycle = models.ForeignKey(
        AdmissionCycle, on_delete=models.CASCADE, related_name="seat_matrices"
    )
    programme_id = models.UUIDField(db_index=True)
    category = models.CharField(max_length=24, default="GENERAL")
    total_seats = models.PositiveIntegerField()
    filled_seats = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "admission_seat_matrix"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "cycle", "programme_id", "category"],
                name="uq_adm_seat_inst_cyc_prog_cat",
            )
        ]


class AdmissionOffer(TenantScopedModel):
    """Formal admission offer issued to a verified/merit-listed applicant."""

    class Status(models.TextChoices):
        ISSUED = "ISSUED", "Issued"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"
        EXPIRED = "EXPIRED", "Expired"

    application = models.OneToOneField(
        AdmissionApplication, on_delete=models.CASCADE, related_name="offer"
    )
    offer_number = models.CharField(max_length=64)
    offered_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ISSUED, db_index=True
    )
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "admission_offer"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "offer_number"], name="uq_adm_offer_inst_num"
            )
        ]


class StudentGuardian(TenantScopedModel):
    """Parent/guardian contact linked to a StudentRecord."""

    student = models.ForeignKey(StudentRecord, on_delete=models.CASCADE, related_name="guardians")
    name = models.CharField(max_length=255)
    relation = models.CharField(max_length=32)
    phone = models.CharField(max_length=32)
    email = models.EmailField(blank=True, default="")
    is_primary = models.BooleanField(default=True)

    class Meta:
        db_table = "admission_student_guardian"


class StudentBatch(TenantScopedModel):
    """Batch and section grouping for enrolled students in a programme."""

    programme_id = models.UUIDField(db_index=True)
    academic_year_code = models.CharField(max_length=32)
    section = models.CharField(max_length=16, default="A")
    semester_number = models.PositiveSmallIntegerField(default=1)
    capacity = models.PositiveIntegerField(default=60)
    coordinator_user_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "admission_student_batch"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "programme_id", "academic_year_code", "section"],
                name="uq_adm_batch_inst_prog_yr_sec",
            )
        ]


class StudentStatusTransition(TenantScopedModel):
    """Audit-tracked transfer, withdrawal, or readmission workflow record."""

    class TransitionType(models.TextChoices):
        TRANSFER = "TRANSFER", "Transfer"
        WITHDRAWAL = "WITHDRAWAL", "Withdrawal"
        READMISSION = "READMISSION", "Readmission"

    student = models.ForeignKey(
        StudentRecord, on_delete=models.CASCADE, related_name="status_transitions"
    )
    transition_type = models.CharField(max_length=16, choices=TransitionType.choices)
    effective_date = models.DateField()
    reason = models.TextField(blank=True, default="")
    target_programme_id = models.UUIDField(null=True, blank=True)
    target_institution_name = models.CharField(max_length=255, blank=True, default="")
    approved_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "admission_student_transition"
