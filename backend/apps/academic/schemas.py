from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import msgspec

from apps.core.pagination import PageMeta


class ProgrammeCreateIn(msgspec.Struct):
    code: str
    name: str
    degree_level: str = "UG"
    department_id: UUID | None = None
    duration_years: int = 4
    total_semesters: int = 8
    total_credits_required: float = 160.0


class ProgrammeUpdateIn(msgspec.Struct):
    name: str | None = None
    degree_level: str | None = None
    department_id: UUID | None = None
    duration_years: int | None = None
    total_semesters: int | None = None
    total_credits_required: float | None = None
    is_active: bool | None = None


class ProgrammeOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    code: str
    name: str
    degree_level: str
    department_id: UUID | None
    duration_years: int
    total_semesters: int
    total_credits_required: float
    is_active: bool


class RegulationCreateIn(msgspec.Struct):
    code: str
    name: str
    programme_id: UUID | None = None
    effective_from_year: int = 2026
    min_attendance_percent: float = 75.0
    min_semester_credits: float = 0.0
    max_semester_credits: float = 32.0
    min_cgpa_for_promotion: float = 0.0
    max_backlogs_for_promotion: int = 4
    max_faculty_weekly_hours: int = 24
    grading_scale: list[dict[str, Any]] = []


class RegulationUpdateIn(msgspec.Struct):
    name: str | None = None
    min_attendance_percent: float | None = None
    min_semester_credits: float | None = None
    max_semester_credits: float | None = None
    min_cgpa_for_promotion: float | None = None
    max_backlogs_for_promotion: int | None = None
    max_faculty_weekly_hours: int | None = None
    grading_scale: list[dict[str, Any]] | None = None
    is_active: bool | None = None


class RegulationOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    code: str
    name: str
    programme_id: UUID | None
    effective_from_year: int
    min_attendance_percent: float
    min_semester_credits: float
    max_semester_credits: float
    min_cgpa_for_promotion: float
    max_backlogs_for_promotion: int
    max_faculty_weekly_hours: int
    grading_scale: list[dict[str, Any]]
    is_active: bool


class AcademicYearCreateIn(msgspec.Struct):
    code: str
    name: str
    start_date: date
    end_date: date
    is_current: bool = False


class AcademicYearUpdateIn(msgspec.Struct):
    name: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool | None = None
    is_active: bool | None = None


class AcademicYearOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    code: str
    name: str
    start_date: date
    end_date: date
    is_current: bool
    is_active: bool


class SemesterCreateIn(msgspec.Struct):
    academic_year_id: UUID
    code: str
    name: str
    term_number: int
    start_date: date
    end_date: date
    registration_open: bool = False
    is_current: bool = False


class SemesterUpdateIn(msgspec.Struct):
    name: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    registration_open: bool | None = None
    is_current: bool | None = None


class SemesterOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    academic_year_id: UUID
    code: str
    name: str
    term_number: int
    start_date: date
    end_date: date
    registration_open: bool
    is_current: bool


class CourseCreateIn(msgspec.Struct):
    code: str
    title: str
    department_id: UUID | None = None
    course_type: str = "CORE"
    credits: float = 4.0
    lecture_hours: int = 3
    tutorial_hours: int = 1
    practical_hours: int = 0
    max_marks: int = 100
    pass_marks: int = 40


class CourseUpdateIn(msgspec.Struct):
    title: str | None = None
    department_id: UUID | None = None
    course_type: str | None = None
    credits: float | None = None
    max_marks: int | None = None
    pass_marks: int | None = None
    is_active: bool | None = None


class CourseOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    code: str
    title: str
    department_id: UUID | None
    course_type: str
    credits: float
    max_marks: int
    pass_marks: int
    is_active: bool


class CoursePageOut(msgspec.Struct):
    items: list[CourseOut]
    meta: PageMeta


class PrerequisiteAddIn(msgspec.Struct):
    course_id: UUID
    prerequisite_course_id: UUID
    is_mandatory: bool = True


class PrerequisiteOut(msgspec.Struct):
    id: UUID
    course_id: UUID
    prerequisite_course_id: UUID
    prerequisite_code: str
    prerequisite_title: str
    is_mandatory: bool


class CurriculumAddIn(msgspec.Struct):
    programme_id: UUID
    course_id: UUID
    semester_number: int
    regulation_id: UUID | None = None
    is_mandatory: bool = True
    elective_group: str = ""


class CurriculumCourseOut(msgspec.Struct):
    id: UUID
    programme_id: UUID
    course_id: UUID
    course_code: str
    course_title: str
    credits: float
    semester_number: int
    is_mandatory: bool
    elective_group: str


class OfferingCreateIn(msgspec.Struct):
    semester_id: UUID
    course_id: UUID
    programme_id: UUID | None = None
    faculty_user_id: UUID | None = None
    section: str = "A"
    max_capacity: int = 60


class OfferingUpdateIn(msgspec.Struct):
    faculty_user_id: UUID | None = None
    max_capacity: int | None = None
    is_active: bool | None = None


class OfferingOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    semester_id: UUID
    course_id: UUID
    programme_id: UUID | None
    faculty_user_id: UUID | None
    section: str
    max_capacity: int
    enrolled_count: int
    is_active: bool


class RegistrationCreateIn(msgspec.Struct):
    course_offering_id: UUID
    student_user_id: UUID | None = None
    student_id: UUID | None = None
    registration_type: str = "REGULAR"


class RegistrationOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    semester_id: UUID
    course_offering_id: UUID
    student_user_id: UUID
    student_id: UUID | None
    registration_type: str
    status: str
    credits_snapshot: float
    registered_at: datetime


class RegistrationSummaryOut(msgspec.Struct):
    semester_id: UUID
    student_user_id: UUID
    registered_courses: int
    total_credits: float


class CalendarEventCreateIn(msgspec.Struct):
    academic_year_id: UUID
    title: str
    start_date: date
    end_date: date
    semester_id: UUID | None = None
    event_type: str = "OTHER"
    is_working_day: bool = True
    description: str = ""


class CalendarEventUpdateIn(msgspec.Struct):
    title: str | None = None
    event_type: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    semester_id: UUID | None = None
    is_working_day: bool | None = None
    description: str | None = None


class CalendarEventOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    academic_year_id: UUID
    semester_id: UUID | None
    title: str
    event_type: str
    start_date: date
    end_date: date
    is_working_day: bool
    description: str


class FacultyCourseItemOut(msgspec.Struct):
    offering_id: UUID
    course_id: UUID
    course_code: str
    course_title: str
    section: str
    weekly_hours: int
    credits: float


class FacultyWorkloadOut(msgspec.Struct):
    faculty_user_id: UUID
    faculty_name: str
    faculty_email: str
    semester_id: UUID
    offerings_count: int
    total_weekly_hours: int
    max_allowed_weekly_hours: int
    overloaded: bool
    offerings: list[FacultyCourseItemOut]


class ProgressionEvaluateIn(msgspec.Struct):
    programme_id: UUID
    academic_year_id: UUID
    from_semester: int
    exam_session_id: UUID | None = None
    student_user_ids: list[UUID] = []
    remarks: str = ""


class ProgressionOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    student_user_id: UUID
    programme_id: UUID
    academic_year_id: UUID
    from_semester: int
    to_semester: int
    cgpa_snapshot: float
    backlog_count: int
    outcome: str
    remarks: str
    evaluated_by_id: UUID | None
    evaluated_at: datetime


def decimal_to_float(val: Decimal) -> float:
    return float(val)
