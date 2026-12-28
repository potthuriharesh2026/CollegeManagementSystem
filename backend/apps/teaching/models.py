from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class Classroom(TenantScopedModel):
    """Physical classroom or lab space."""

    class RoomType(models.TextChoices):
        LECTURE = "LECTURE", "Lecture Hall"
        LAB = "LAB", "Laboratory"
        SEMINAR = "SEMINAR", "Seminar Room"
        AUDITORIUM = "AUDITORIUM", "Auditorium"

    campus_id = models.UUIDField(null=True, blank=True)
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=128)
    building = models.CharField(max_length=128, blank=True, default="")
    capacity = models.PositiveIntegerField(default=60)
    room_type = models.CharField(max_length=16, choices=RoomType.choices, default=RoomType.LECTURE)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "tl_classroom"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_tl_room_inst_code")
        ]


class TimetableSlot(TenantScopedModel):
    """Recurring weekly timetable slot with room & faculty conflict checking."""

    course_offering_id = models.UUIDField(db_index=True)
    classroom = models.ForeignKey(
        Classroom, on_delete=models.SET_NULL, null=True, blank=True, related_name="slots"
    )
    day_of_week = models.PositiveSmallIntegerField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    faculty_user_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "tl_timetable_slot"
        ordering = ["day_of_week", "start_time"]


class ClassSession(TenantScopedModel):
    """Actual conducted lecture/lab session."""

    timetable_slot = models.ForeignKey(
        TimetableSlot, on_delete=models.SET_NULL, null=True, blank=True
    )
    course_offering_id = models.UUIDField(db_index=True)
    session_date = models.DateField(db_index=True)
    topic = models.CharField(max_length=255)
    conducted_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "tl_class_session"
        ordering = ["-session_date"]


class StudentAttendance(TenantScopedModel):
    """Per-student attendance entry for a class session."""

    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        LATE = "LATE", "Late"
        EXCUSED = "EXCUSED", "Excused"

    class_session = models.ForeignKey(
        ClassSession, on_delete=models.CASCADE, related_name="attendance_entries"
    )
    student_user_id = models.UUIDField(db_index=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PRESENT)

    class Meta:
        db_table = "tl_student_attendance"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "class_session", "student_user_id"],
                name="uq_tl_att_inst_sess_stu",
            )
        ]


class CourseMaterial(TenantScopedModel):
    """Learning material attached to a course offering."""

    course_offering_id = models.UUIDField(db_index=True)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    document_id = models.UUIDField(null=True, blank=True)
    external_url = models.URLField(blank=True, default="")
    published_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "tl_course_material"


class Assignment(TenantScopedModel):
    """Course assignment with due date and max marks."""

    course_offering_id = models.UUIDField(db_index=True)
    title = models.CharField(max_length=255)
    instructions = models.TextField(blank=True, default="")
    due_at = models.DateTimeField()
    max_marks = models.DecimalField(max_digits=6, decimal_places=2, default=100)

    class Meta:
        db_table = "tl_assignment"


class AssignmentSubmission(TenantScopedModel):
    """Student submission and grading record for an assignment."""

    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name="submissions")
    student_user_id = models.UUIDField(db_index=True)
    document_id = models.UUIDField(null=True, blank=True)
    submission_text = models.TextField(blank=True, default="")
    submitted_at = models.DateTimeField(auto_now_add=True)
    marks_awarded = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True, default="")

    class Meta:
        db_table = "tl_assignment_submission"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "assignment", "student_user_id"],
                name="uq_tl_sub_inst_assign_stu",
            )
        ]


class Quiz(TenantScopedModel):
    """Auto-graded online quiz."""

    course_offering_id = models.UUIDField(db_index=True)
    title = models.CharField(max_length=255)
    duration_minutes = models.PositiveSmallIntegerField(default=30)
    max_marks = models.DecimalField(max_digits=6, decimal_places=2, default=10)
    questions = models.JSONField(default=list)

    class Meta:
        db_table = "tl_quiz"


class QuizAttempt(TenantScopedModel):
    """Student quiz attempt and auto-computed score."""

    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    student_user_id = models.UUIDField(db_index=True)
    answers = models.JSONField(default=dict)
    score = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tl_quiz_attempt"


class CourseFeedback(TenantScopedModel):
    """End-term or mid-term course feedback from a student."""

    course_offering_id = models.UUIDField(db_index=True)
    student_user_id = models.UUIDField(db_index=True)
    rating = models.PositiveSmallIntegerField()
    comments = models.TextField(blank=True, default="")

    class Meta:
        db_table = "tl_course_feedback"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "course_offering_id", "student_user_id"],
                name="uq_tl_fb_inst_off_stu",
            )
        ]


class StudentLeaveRequest(TenantScopedModel):
    """Student leave application with approval workflow."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    student_user_id = models.UUIDField(db_index=True)
    from_date = models.DateField()
    to_date = models.DateField()
    reason = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    decided_by_id = models.UUIDField(null=True, blank=True)
    remarks = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "tl_student_leave_request"
