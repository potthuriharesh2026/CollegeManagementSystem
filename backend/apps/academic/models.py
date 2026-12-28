from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class Programme(TenantScopedModel):
    """Academic degree/diploma programme offered by the institution."""

    class DegreeLevel(models.TextChoices):
        UG = "UG", "Undergraduate"
        PG = "PG", "Postgraduate"
        DIPLOMA = "DIPLOMA", "Diploma"
        PHD = "PHD", "Doctorate"

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    degree_level = models.CharField(
        max_length=16, choices=DegreeLevel.choices, default=DegreeLevel.UG
    )
    department = models.ForeignKey(
        "system.Department", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    duration_years = models.PositiveSmallIntegerField(default=4)
    total_semesters = models.PositiveSmallIntegerField(default=8)
    total_credits_required = models.DecimalField(max_digits=6, decimal_places=2, default=160)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "academic_programme"
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_acad_prog_inst_code")
        ]


class AcademicRegulation(TenantScopedModel):
    """Grading scale, attendance threshold, and credit rules."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    programme = models.ForeignKey(
        Programme, on_delete=models.PROTECT, null=True, blank=True, related_name="regulations"
    )
    effective_from_year = models.PositiveSmallIntegerField(default=2026)
    min_attendance_percent = models.DecimalField(max_digits=5, decimal_places=2, default=75.00)
    min_semester_credits = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    max_semester_credits = models.DecimalField(max_digits=5, decimal_places=1, default=32)
    min_cgpa_for_promotion = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    max_backlogs_for_promotion = models.PositiveSmallIntegerField(default=4)
    max_faculty_weekly_hours = models.PositiveSmallIntegerField(default=24)
    grading_scale = models.JSONField(default=list)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "academic_regulation"
        ordering = ["-effective_from_year", "code"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_acad_reg_inst_code")
        ]


class AcademicYear(TenantScopedModel):
    """Academic year calendar boundary."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=128)
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "academic_year"
        ordering = ["-start_date"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_acad_year_inst_code")
        ]


class Semester(TenantScopedModel):
    """Term/semester within an academic year."""

    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.CASCADE, related_name="semesters"
    )
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=128)
    term_number = models.PositiveSmallIntegerField(default=1)
    start_date = models.DateField()
    end_date = models.DateField()
    registration_open = models.BooleanField(default=False)
    is_current = models.BooleanField(default=False, db_index=True)

    class Meta:
        db_table = "academic_semester"
        ordering = ["-start_date"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_acad_sem_inst_code")
        ]


class Course(TenantScopedModel):
    """Course catalog entry with credit and assessment configuration."""

    class CourseType(models.TextChoices):
        CORE = "CORE", "Core"
        ELECTIVE = "ELECTIVE", "Elective"
        LAB = "LAB", "Laboratory"
        PROJECT = "PROJECT", "Project"
        AUDIT = "AUDIT", "Audit"

    code = models.CharField(max_length=32)
    title = models.CharField(max_length=255)
    department = models.ForeignKey(
        "system.Department", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    course_type = models.CharField(
        max_length=16, choices=CourseType.choices, default=CourseType.CORE
    )
    credits = models.DecimalField(max_digits=4, decimal_places=1, default=4.0)
    lecture_hours = models.PositiveSmallIntegerField(default=3)
    tutorial_hours = models.PositiveSmallIntegerField(default=1)
    practical_hours = models.PositiveSmallIntegerField(default=0)
    max_marks = models.PositiveSmallIntegerField(default=100)
    pass_marks = models.PositiveSmallIntegerField(default=40)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "academic_course"
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_acad_course_inst_code")
        ]


class CoursePrerequisite(TenantScopedModel):
    """Defines prerequisite course requirements for enrolling in a target course."""

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="prerequisites")
    prerequisite_course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="required_for"
    )
    is_mandatory = models.BooleanField(default=True)

    class Meta:
        db_table = "academic_course_prerequisite"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "course", "prerequisite_course"],
                name="uq_acad_prereq_inst_crs_pre",
            )
        ]


class CurriculumCourse(TenantScopedModel):
    """Maps courses to a programme curriculum semester."""

    programme = models.ForeignKey(
        Programme, on_delete=models.CASCADE, related_name="curriculum_courses"
    )
    regulation = models.ForeignKey(
        AcademicRegulation, on_delete=models.SET_NULL, null=True, blank=True
    )
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="+")
    semester_number = models.PositiveSmallIntegerField()
    is_mandatory = models.BooleanField(default=True)
    elective_group = models.CharField(max_length=32, blank=True, default="")

    class Meta:
        db_table = "academic_curriculum_course"
        ordering = ["semester_number", "course__code"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "programme", "course", "semester_number"],
                name="uq_acad_curr_prog_course_sem",
            )
        ]


class CourseOffering(TenantScopedModel):
    """Scheduled course section offered in a specific semester."""

    semester = models.ForeignKey(Semester, on_delete=models.CASCADE, related_name="offerings")
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="offerings")
    programme = models.ForeignKey(
        Programme, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    faculty_user = models.ForeignKey(
        "system.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    section = models.CharField(max_length=16, default="A")
    max_capacity = models.PositiveIntegerField(default=60)
    enrolled_count = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "academic_course_offering"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "semester", "course", "section"],
                name="uq_acad_offering_inst_sem_course_sec",
            )
        ]


class CourseRegistration(TenantScopedModel):
    """Student registration for a course offering in a semester."""

    class RegistrationType(models.TextChoices):
        REGULAR = "REGULAR", "Regular"
        BACKLOG = "BACKLOG", "Backlog"
        AUDIT = "AUDIT", "Audit"

    class Status(models.TextChoices):
        REGISTERED = "REGISTERED", "Registered"
        DROPPED = "DROPPED", "Dropped"
        COMPLETED = "COMPLETED", "Completed"

    semester = models.ForeignKey(Semester, on_delete=models.CASCADE, related_name="registrations")
    course_offering = models.ForeignKey(
        CourseOffering, on_delete=models.PROTECT, related_name="registrations"
    )
    student_user = models.ForeignKey(
        "system.User", on_delete=models.CASCADE, related_name="course_registrations"
    )
    student_id = models.UUIDField(null=True, blank=True, db_index=True)
    registration_type = models.CharField(
        max_length=16, choices=RegistrationType.choices, default=RegistrationType.REGULAR
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.REGISTERED, db_index=True
    )
    credits_snapshot = models.DecimalField(max_digits=4, decimal_places=1, default=4.0)
    registered_at = models.DateTimeField(auto_now_add=True)
    dropped_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "academic_course_registration"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "course_offering", "student_user"],
                name="uq_acad_reg_inst_offering_student",
            )
        ]


class AcademicCalendarEvent(TenantScopedModel):
    """Institutional/semester academic calendar milestones, windows, and holidays."""

    class EventType(models.TextChoices):
        HOLIDAY = "HOLIDAY", "Holiday"
        REGISTRATION_WINDOW = "REGISTRATION_WINDOW", "Registration Window"
        ADD_DROP_DEADLINE = "ADD_DROP_DEADLINE", "Add/Drop Deadline"
        CLASSES_START = "CLASSES_START", "Classes Start"
        CLASSES_END = "CLASSES_END", "Classes End"
        EXAM_WINDOW = "EXAM_WINDOW", "Examination Window"
        CONVOCATION = "CONVOCATION", "Convocation"
        OTHER = "OTHER", "Other"

    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.CASCADE, related_name="calendar_events"
    )
    semester = models.ForeignKey(
        Semester, on_delete=models.SET_NULL, null=True, blank=True, related_name="calendar_events"
    )
    title = models.CharField(max_length=255)
    event_type = models.CharField(
        max_length=24, choices=EventType.choices, default=EventType.OTHER, db_index=True
    )
    start_date = models.DateField(db_index=True)
    end_date = models.DateField()
    is_working_day = models.BooleanField(default=True)
    description = models.TextField(blank=True, default="")

    class Meta:
        db_table = "academic_calendar_event"
        ordering = ["start_date", "title"]
        indexes = [
            models.Index(
                fields=["institution", "academic_year", "start_date"],
                name="idx_acad_cal_yr_start",
            ),
        ]


class StudentProgression(TenantScopedModel):
    """Recorded semester-to-semester academic progression decision per student."""

    class Outcome(models.TextChoices):
        PROMOTED = "PROMOTED", "Promoted"
        PROBATION = "PROBATION", "Probation"
        DETAINED = "DETAINED", "Detained"

    student_user_id = models.UUIDField(db_index=True)
    programme = models.ForeignKey(Programme, on_delete=models.PROTECT, related_name="+")
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name="+")
    from_semester = models.PositiveSmallIntegerField()
    to_semester = models.PositiveSmallIntegerField()
    cgpa_snapshot = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    backlog_count = models.PositiveSmallIntegerField(default=0)
    outcome = models.CharField(
        max_length=16, choices=Outcome.choices, default=Outcome.PROMOTED, db_index=True
    )
    remarks = models.TextField(blank=True, default="")
    evaluated_by_id = models.UUIDField(null=True, blank=True)
    evaluated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "academic_student_progression"
        ordering = ["-evaluated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "student_user_id", "academic_year", "from_semester"],
                name="uq_acad_prog_stu_yr_sem",
            )
        ]


class ElectiveGroup(TenantScopedModel):
    """Elective basket/group enforcing min and max course/credit rules per semester."""

    programme = models.ForeignKey(
        Programme, on_delete=models.CASCADE, related_name="elective_groups"
    )
    semester_number = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=128)
    min_courses = models.PositiveSmallIntegerField(default=1)
    max_courses = models.PositiveSmallIntegerField(default=2)
    course_ids = models.JSONField(default=list)

    class Meta:
        db_table = "academic_elective_group"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "programme", "semester_number", "name"],
                name="uq_acad_eg_inst_prog_sem_name",
            )
        ]
