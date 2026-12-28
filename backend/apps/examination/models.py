from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class ExamSession(TenantScopedModel):
    """Examination cycle for a semester."""

    class ExamType(models.TextChoices):
        REGULAR = "REGULAR", "Regular"
        SUPPLEMENTARY = "SUPPLEMENTARY", "Supplementary"
        REVALUATION = "REVALUATION", "Revaluation"

    semester_id = models.UUIDField(db_index=True)
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=128)
    exam_type = models.CharField(max_length=16, choices=ExamType.choices, default=ExamType.REGULAR)
    start_date = models.DateField()
    end_date = models.DateField()
    results_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "exam_session"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_exam_sess_inst_code")
        ]


class ExamSchedule(TenantScopedModel):
    """Exam timetable entry for a course in an exam session."""

    exam_session = models.ForeignKey(
        ExamSession, on_delete=models.CASCADE, related_name="schedules"
    )
    course_id = models.UUIDField(db_index=True)
    exam_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    max_marks = models.DecimalField(max_digits=6, decimal_places=2, default=100)

    class Meta:
        db_table = "exam_schedule"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "exam_session", "course_id"],
                name="uq_exam_sched_inst_sess_crs",
            )
        ]


class ExamEligibility(TenantScopedModel):
    """Attendance and fee-dues eligibility check per student and course."""

    exam_session = models.ForeignKey(
        ExamSession, on_delete=models.CASCADE, related_name="eligibilities"
    )
    student_user_id = models.UUIDField(db_index=True)
    course_id = models.UUIDField(db_index=True)
    attendance_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    fee_cleared = models.BooleanField(default=True)
    is_eligible = models.BooleanField(default=False)
    override_reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "exam_eligibility"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "exam_session", "student_user_id", "course_id"],
                name="uq_exam_elig_inst_sess_stu_crs",
            )
        ]


class HallTicket(TenantScopedModel):
    """Issued admit card / hall ticket with seating assignment."""

    exam_session = models.ForeignKey(
        ExamSession, on_delete=models.CASCADE, related_name="hall_tickets"
    )
    student_user_id = models.UUIDField(db_index=True)
    ticket_number = models.CharField(max_length=64)
    room_code = models.CharField(max_length=32, blank=True, default="")
    seat_number = models.CharField(max_length=32, blank=True, default="")
    issued_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "exam_hall_ticket"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "ticket_number"], name="uq_exam_ht_inst_num"
            ),
            models.UniqueConstraint(
                fields=["institution", "exam_session", "student_user_id"],
                name="uq_exam_ht_inst_sess_stu",
            ),
        ]


class ExamMarksEntry(TenantScopedModel):
    """Per-course student marks, grade, and grade points."""

    exam_session = models.ForeignKey(
        ExamSession, on_delete=models.CASCADE, related_name="marks_entries"
    )
    course_id = models.UUIDField(db_index=True)
    student_user_id = models.UUIDField(db_index=True)
    internal_marks = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    external_marks = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    total_marks = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    credits = models.DecimalField(max_digits=4, decimal_places=1, default=4.0)
    grade = models.CharField(max_length=4, blank=True, default="")
    grade_point = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    passed = models.BooleanField(default=False)
    moderated = models.BooleanField(default=False)
    locked = models.BooleanField(default=False)

    class Meta:
        db_table = "exam_marks_entry"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "exam_session", "course_id", "student_user_id"],
                name="uq_exam_marks_inst_sess_crs_stu",
            )
        ]


class StudentSemesterResult(TenantScopedModel):
    """Published SGPA/CGPA summary per student for an exam session."""

    class ResultStatus(models.TextChoices):
        PASS = "PASS", "Pass"
        FAIL = "FAIL", "Fail"
        WITHHELD = "WITHHELD", "Withheld"

    exam_session = models.ForeignKey(
        ExamSession, on_delete=models.CASCADE, related_name="semester_results"
    )
    student_user_id = models.UUIDField(db_index=True)
    total_credits = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    earned_credits = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    sgpa = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    cgpa = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    result_status = models.CharField(
        max_length=16, choices=ResultStatus.choices, default=ResultStatus.PASS
    )
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "exam_semester_result"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "exam_session", "student_user_id"],
                name="uq_exam_res_inst_sess_stu",
            )
        ]


class Transcript(TenantScopedModel):
    """Official consolidated transcript with cryptographic verification hash."""

    student_user_id = models.UUIDField(db_index=True)
    transcript_number = models.CharField(max_length=64)
    verification_hash = models.CharField(max_length=64)
    cgpa = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    total_credits_earned = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    semesters_summary = models.JSONField(default=list)
    issued_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "exam_transcript"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "transcript_number"], name="uq_exam_trans_inst_num"
            )
        ]


class RevaluationRequest(TenantScopedModel):
    """Post-publication answer script revaluation / re-totalling workflow."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        NO_CHANGE = "NO_CHANGE", "No Change"
        REJECTED = "REJECTED", "Rejected"

    exam_session = models.ForeignKey(
        ExamSession, on_delete=models.CASCADE, related_name="revaluation_requests"
    )
    marks_entry = models.ForeignKey(
        ExamMarksEntry, on_delete=models.CASCADE, related_name="revaluations"
    )
    student_user_id = models.UUIDField(db_index=True)
    reason = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    revised_external_marks = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    evaluator_remarks = models.TextField(blank=True, default="")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "exam_revaluation_request"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "marks_entry"], name="uq_exam_reval_inst_marks"
            )
        ]


class ExamRegistration(TenantScopedModel):
    """Student registration for a regular or supplementary/backlog examination."""

    class Status(models.TextChoices):
        REGISTERED = "REGISTERED", "Registered"
        FEE_PENDING = "FEE_PENDING", "Fee Pending"
        APPROVED = "APPROVED", "Approved"
        CANCELLED = "CANCELLED", "Cancelled"

    exam_session = models.ForeignKey(
        ExamSession, on_delete=models.CASCADE, related_name="registrations"
    )
    student_user_id = models.UUIDField(db_index=True)
    course_id = models.UUIDField(db_index=True)
    exam_type = models.CharField(
        max_length=16,
        choices=ExamSession.ExamType.choices,
        default=ExamSession.ExamType.REGULAR,
    )
    fee_cleared = models.BooleanField(default=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.REGISTERED)

    class Meta:
        db_table = "exam_registration"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "exam_session", "student_user_id", "course_id"],
                name="uq_exam_reg_inst_sess_stu_crs",
            )
        ]


class InvigilatorAssignment(TenantScopedModel):
    """Invigilator duty allocation for an exam schedule and room."""

    exam_schedule = models.ForeignKey(
        ExamSchedule, on_delete=models.CASCADE, related_name="invigilators"
    )
    faculty_user_id = models.UUIDField(db_index=True)
    room_code = models.CharField(max_length=32)
    duty_role = models.CharField(max_length=32, default="INVIGILATOR")

    class Meta:
        db_table = "exam_invigilator_assignment"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "exam_schedule", "faculty_user_id"],
                name="uq_exam_invig_inst_sched_fac",
            )
        ]


class QuestionPaper(TenantScopedModel):
    """Question paper metadata linked to an encrypted/controlled document."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        APPROVED = "APPROVED", "Approved"
        SEALED = "SEALED", "Sealed"

    exam_schedule = models.ForeignKey(
        ExamSchedule, on_delete=models.CASCADE, related_name="question_papers"
    )
    document_id = models.UUIDField()
    set_code = models.CharField(max_length=16, default="SET-A")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    uploaded_by_id = models.UUIDField(null=True, blank=True)
    approved_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "exam_question_paper"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "exam_schedule", "set_code"],
                name="uq_exam_qp_inst_sched_set",
            )
        ]


class EvaluatorAssignment(TenantScopedModel):
    """Faculty evaluator assignment for grading answer scripts."""

    exam_schedule = models.ForeignKey(
        ExamSchedule, on_delete=models.CASCADE, related_name="evaluators"
    )
    faculty_user_id = models.UUIDField(db_index=True)
    max_scripts = models.PositiveIntegerField(default=60)
    assigned_scripts = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=16, default="ASSIGNED")

    class Meta:
        db_table = "exam_evaluator_assignment"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "exam_schedule", "faculty_user_id"],
                name="uq_exam_eval_inst_sched_fac",
            )
        ]


class AnswerSheetBundle(TenantScopedModel):
    """Anonymous coded answer script bundle tracking through evaluation."""

    class Status(models.TextChoices):
        COLLECTED = "COLLECTED", "Collected"
        ASSIGNED = "ASSIGNED", "Assigned"
        EVALUATED = "EVALUATED", "Evaluated"
        VERIFIED = "VERIFIED", "Verified"

    exam_schedule = models.ForeignKey(
        ExamSchedule, on_delete=models.CASCADE, related_name="answer_bundles"
    )
    bundle_code = models.CharField(max_length=64)
    anonymous_code_prefix = models.CharField(max_length=32, blank=True, default="")
    script_count = models.PositiveIntegerField(default=0)
    evaluator_user_id = models.UUIDField(null=True, blank=True, db_index=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.COLLECTED)

    class Meta:
        db_table = "exam_answer_sheet_bundle"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "bundle_code"], name="uq_exam_bundle_inst_code"
            )
        ]
