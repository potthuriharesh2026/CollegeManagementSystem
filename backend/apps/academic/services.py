from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import IntegrityError
from django.db.models import F, Q
from django.utils import timezone

from apps.academic.models import (
    AcademicCalendarEvent,
    AcademicRegulation,
    AcademicYear,
    Course,
    CourseOffering,
    CoursePrerequisite,
    CourseRegistration,
    CurriculumCourse,
    Programme,
    Semester,
    StudentProgression,
)
from apps.academic.schemas import (
    AcademicYearCreateIn,
    AcademicYearOut,
    AcademicYearUpdateIn,
    CalendarEventCreateIn,
    CalendarEventOut,
    CalendarEventUpdateIn,
    CourseCreateIn,
    CourseOut,
    CoursePageOut,
    CourseUpdateIn,
    CurriculumAddIn,
    CurriculumCourseOut,
    FacultyCourseItemOut,
    FacultyWorkloadOut,
    OfferingCreateIn,
    OfferingOut,
    OfferingUpdateIn,
    PrerequisiteAddIn,
    PrerequisiteOut,
    ProgrammeCreateIn,
    ProgrammeOut,
    ProgrammeUpdateIn,
    ProgressionEvaluateIn,
    ProgressionOut,
    RegistrationCreateIn,
    RegistrationOut,
    RegistrationSummaryOut,
    RegulationCreateIn,
    RegulationOut,
    RegulationUpdateIn,
    SemesterCreateIn,
    SemesterOut,
    SemesterUpdateIn,
)
from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.pagination import build_page_meta
from apps.core.rls import tenant_atomic
from apps.system.audit import record_audit
from apps.system.auth import AuthActor, assert_self_or_manage, resolve_target_institution
from apps.system.models import Department, User

DEFAULT_GRADING_SCALE = [
    {"grade": "O", "min_marks": 90, "max_marks": 100, "grade_point": 10.0, "pass": True},
    {"grade": "A+", "min_marks": 80, "max_marks": 89, "grade_point": 9.0, "pass": True},
    {"grade": "A", "min_marks": 70, "max_marks": 79, "grade_point": 8.0, "pass": True},
    {"grade": "B+", "min_marks": 60, "max_marks": 69, "grade_point": 7.0, "pass": True},
    {"grade": "B", "min_marks": 50, "max_marks": 59, "grade_point": 6.0, "pass": True},
    {"grade": "C", "min_marks": 40, "max_marks": 49, "grade_point": 5.0, "pass": True},
    {"grade": "F", "min_marks": 0, "max_marks": 39, "grade_point": 0.0, "pass": False},
]


def resolve_grade_for_scale(
    total_marks: Decimal, grading_scale: list[dict[str, Any]] | None = None
) -> tuple[str, Decimal, bool]:
    """Resolve grade letter, point, and pass flag using an explicit or default scale."""
    scale = grading_scale or DEFAULT_GRADING_SCALE
    marks_val = float(total_marks)
    sorted_scale = sorted(scale, key=lambda b: float(str(b["min_marks"])), reverse=True)
    for band in sorted_scale:
        if marks_val >= float(str(band["min_marks"])):
            return (
                str(band["grade"]),
                Decimal(str(band["grade_point"])),
                bool(band.get("pass", True)),
            )
    return "F", Decimal("0.00"), False


def get_student_grading_scale(inst_id: UUID, student_user_id: UUID) -> list[dict[str, Any]] | None:
    """Return active regulation grading scale for student's programme or institution."""
    from apps.admission.models import StudentRecord

    prog_id = (
        StudentRecord.objects.filter(institution_id=inst_id, user_id=student_user_id)
        .values_list("programme_id", flat=True)
        .first()
    )
    reg = _get_applicable_regulation(inst_id, prog_id)
    if reg is not None and reg.grading_scale:
        return list(reg.grading_scale)
    return None


def _validate_grading_scale(scale: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate structure and bounds of regulation grading scale bands."""
    if not isinstance(scale, list) or not scale:
        raise ValidationDomainError("grading_scale must be a non-empty list of grade bands")
    normalized: list[dict[str, Any]] = []
    for idx, band in enumerate(scale):
        if not isinstance(band, dict):
            raise ValidationDomainError(f"grading_scale[{idx}] must be an object")
        grade = str(band.get("grade", "")).strip()
        if not grade:
            raise ValidationDomainError(f"grading_scale[{idx}].grade is required")
        try:
            min_m = float(band["min_marks"])
            max_m = float(band["max_marks"])
            gp = float(band["grade_point"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValidationDomainError(
                f"grading_scale[{idx}] requires numeric min_marks, max_marks, and grade_point"
            ) from exc
        if min_m < 0 or max_m > 100 or min_m > max_m:
            raise ValidationDomainError(
                f"grading_scale[{idx}] requires 0 <= min_marks <= max_marks <= 100"
            )
        if gp < 0 or gp > 10:
            raise ValidationDomainError(
                f"grading_scale[{idx}] grade_point must be between 0 and 10"
            )
        normalized.append(
            {
                "grade": grade,
                "min_marks": min_m,
                "max_marks": max_m,
                "grade_point": gp,
                "pass": bool(band.get("pass", gp > 0)),
            }
        )
    normalized.sort(key=lambda item: item["min_marks"], reverse=True)
    return normalized


def _validate_org_links(
    inst_id: UUID,
    *,
    department_id: UUID | None = None,
    programme_id: UUID | None = None,
    regulation_id: UUID | None = None,
    faculty_user_id: UUID | None = None,
    student_user_id: UUID | None = None,
    student_id: UUID | None = None,
) -> None:
    """Verify optional cross-entity IDs exist inside the target institution."""
    if (
        department_id is not None
        and not Department.objects.filter(institution_id=inst_id, id=department_id).exists()
    ):
        raise NotFoundError("Department not found")
    if (
        programme_id is not None
        and not Programme.objects.filter(institution_id=inst_id, id=programme_id).exists()
    ):
        raise NotFoundError("Programme not found")
    if (
        regulation_id is not None
        and not AcademicRegulation.objects.filter(institution_id=inst_id, id=regulation_id).exists()
    ):
        raise NotFoundError("Regulation not found")
    if (
        faculty_user_id is not None
        and not User.objects.filter(institution_id=inst_id, id=faculty_user_id).exists()
    ):
        raise NotFoundError("Faculty user not found")
    if (
        student_user_id is not None
        and not User.objects.filter(institution_id=inst_id, id=student_user_id).exists()
    ):
        raise NotFoundError("Student user not found")
    if student_id is not None:
        from apps.admission.models import StudentRecord

        if not StudentRecord.objects.filter(institution_id=inst_id, id=student_id).exists():
            raise NotFoundError("Student record not found")


def _get_applicable_regulation(
    inst_id: UUID, programme_id: UUID | None = None
) -> AcademicRegulation | None:
    """Return active programme regulation if configured, falling back to institution-wide rule."""
    if programme_id is not None:
        prog_reg = (
            AcademicRegulation.objects.filter(
                institution_id=inst_id, programme_id=programme_id, is_active=True
            )
            .order_by("-effective_from_year", "-created_at")
            .first()
        )
        if prog_reg is not None:
            return prog_reg
    return (
        AcademicRegulation.objects.filter(
            institution_id=inst_id, programme_id__isnull=True, is_active=True
        )
        .order_by("-effective_from_year", "-created_at")
        .first()
    )


def _check_add_drop_deadline(inst_id: UUID, semester_id: UUID) -> None:
    """Reject registration or drop mutations after a configured ADD_DROP_DEADLINE."""
    if AcademicCalendarEvent.objects.filter(
        institution_id=inst_id,
        semester_id=semester_id,
        event_type=AcademicCalendarEvent.EventType.ADD_DROP_DEADLINE,
        end_date__lt=timezone.localdate(),
    ).exists():
        raise ConflictError("Add/drop deadline has passed for this semester")


def _check_faculty_workload_limit(
    inst_id: UUID,
    semester_id: UUID,
    faculty_user_id: UUID,
    additional_hours: int,
    *,
    programme_id: UUID | None = None,
    exclude_offering_id: UUID | None = None,
) -> None:
    """Verify adding a course offering does not exceed faculty weekly hour cap."""
    reg = _get_applicable_regulation(inst_id, programme_id)
    max_hours = reg.max_faculty_weekly_hours if reg is not None else 24
    qs = CourseOffering.objects.select_related("course").filter(
        institution_id=inst_id,
        semester_id=semester_id,
        faculty_user_id=faculty_user_id,
        is_active=True,
    )
    if exclude_offering_id is not None:
        qs = qs.exclude(id=exclude_offering_id)
    current_hours = sum(
        o.course.lecture_hours + o.course.tutorial_hours + o.course.practical_hours for o in qs
    )
    if current_hours + additional_hours > max_hours:
        total_hrs = current_hours + additional_hours
        raise ConflictError(
            f"Faculty weekly workload ({total_hrs}h) exceeds maximum allowed ({max_hours}h)"
        )


def _to_programme_out(p: Programme) -> ProgrammeOut:
    return ProgrammeOut(
        id=p.id,
        institution_id=p.institution_id,
        code=p.code,
        name=p.name,
        degree_level=p.degree_level,
        department_id=p.department_id,
        duration_years=p.duration_years,
        total_semesters=p.total_semesters,
        total_credits_required=float(p.total_credits_required),
        is_active=p.is_active,
    )


def _to_regulation_out(r: AcademicRegulation) -> RegulationOut:
    return RegulationOut(
        id=r.id,
        institution_id=r.institution_id,
        code=r.code,
        name=r.name,
        programme_id=r.programme_id,
        effective_from_year=r.effective_from_year,
        min_attendance_percent=float(r.min_attendance_percent),
        min_semester_credits=float(r.min_semester_credits),
        max_semester_credits=float(r.max_semester_credits),
        min_cgpa_for_promotion=float(r.min_cgpa_for_promotion),
        max_backlogs_for_promotion=r.max_backlogs_for_promotion,
        max_faculty_weekly_hours=r.max_faculty_weekly_hours,
        grading_scale=list(r.grading_scale or []),
        is_active=r.is_active,
    )


def _to_year_out(y: AcademicYear) -> AcademicYearOut:
    return AcademicYearOut(
        id=y.id,
        institution_id=y.institution_id,
        code=y.code,
        name=y.name,
        start_date=y.start_date,
        end_date=y.end_date,
        is_current=y.is_current,
        is_active=y.is_active,
    )


def _to_sem_out(s: Semester) -> SemesterOut:
    return SemesterOut(
        id=s.id,
        institution_id=s.institution_id,
        academic_year_id=s.academic_year_id,
        code=s.code,
        name=s.name,
        term_number=s.term_number,
        start_date=s.start_date,
        end_date=s.end_date,
        registration_open=s.registration_open,
        is_current=s.is_current,
    )


def _to_course_out(c: Course) -> CourseOut:
    return CourseOut(
        id=c.id,
        institution_id=c.institution_id,
        code=c.code,
        title=c.title,
        department_id=c.department_id,
        course_type=c.course_type,
        credits=float(c.credits),
        max_marks=c.max_marks,
        pass_marks=c.pass_marks,
        is_active=c.is_active,
    )


def _to_offering_out(o: CourseOffering) -> OfferingOut:
    return OfferingOut(
        id=o.id,
        institution_id=o.institution_id,
        semester_id=o.semester_id,
        course_id=o.course_id,
        programme_id=o.programme_id,
        faculty_user_id=o.faculty_user_id,
        section=o.section,
        max_capacity=o.max_capacity,
        enrolled_count=o.enrolled_count,
        is_active=o.is_active,
    )


def _to_reg_out(r: CourseRegistration) -> RegistrationOut:
    return RegistrationOut(
        id=r.id,
        institution_id=r.institution_id,
        semester_id=r.semester_id,
        course_offering_id=r.course_offering_id,
        student_user_id=r.student_user_id,
        student_id=r.student_id,
        registration_type=r.registration_type,
        status=r.status,
        credits_snapshot=float(r.credits_snapshot),
        registered_at=r.registered_at,
    )


def _to_calendar_out(e: AcademicCalendarEvent) -> CalendarEventOut:
    return CalendarEventOut(
        id=e.id,
        institution_id=e.institution_id,
        academic_year_id=e.academic_year_id,
        semester_id=e.semester_id,
        title=e.title,
        event_type=e.event_type,
        start_date=e.start_date,
        end_date=e.end_date,
        is_working_day=e.is_working_day,
        description=e.description,
    )


def _to_progression_out(p: StudentProgression) -> ProgressionOut:
    return ProgressionOut(
        id=p.id,
        institution_id=p.institution_id,
        student_user_id=p.student_user_id,
        programme_id=p.programme_id,
        academic_year_id=p.academic_year_id,
        from_semester=p.from_semester,
        to_semester=p.to_semester,
        cgpa_snapshot=float(p.cgpa_snapshot),
        backlog_count=p.backlog_count,
        outcome=p.outcome,
        remarks=p.remarks,
        evaluated_by_id=p.evaluated_by_id,
        evaluated_at=p.evaluated_at,
    )


# --- Programmes ---
def create_programme(
    actor: AuthActor, payload: ProgrammeCreateIn, *, institution_id: UUID | None = None
) -> ProgrammeOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.degree_level not in Programme.DegreeLevel.values:
        raise ValidationDomainError(f"Invalid degree_level: {payload.degree_level}")
    if (
        payload.duration_years < 1
        or payload.total_semesters < 1
        or payload.total_credits_required <= 0
    ):
        raise ValidationDomainError(
            "duration_years, total_semesters, and total_credits_required must be positive"
        )
    try:
        with tenant_atomic(inst_id):
            _validate_org_links(inst_id, department_id=payload.department_id)
            prog = Programme.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                degree_level=payload.degree_level,
                department_id=payload.department_id,
                duration_years=payload.duration_years,
                total_semesters=payload.total_semesters,
                total_credits_required=Decimal(str(payload.total_credits_required)),
            )
            record_audit(
                institution_id=inst_id,
                action="academic.programme_created",
                resource_type="Programme",
                resource_id=prog.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
            )
            return _to_programme_out(prog)
    except IntegrityError as exc:
        raise ConflictError("Programme code already exists") from exc


def list_programmes(
    actor: AuthActor, *, institution_id: UUID | None = None, is_active: bool | None = None
) -> list[ProgrammeOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = Programme.objects.filter(institution_id=inst_id)
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return [_to_programme_out(p) for p in qs]


def get_programme(
    actor: AuthActor, programme_id: UUID, *, institution_id: UUID | None = None
) -> ProgrammeOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        p = Programme.objects.filter(institution_id=inst_id, id=programme_id).first()
        if p is None:
            raise NotFoundError("Programme not found")
        return _to_programme_out(p)


def update_programme(
    actor: AuthActor,
    programme_id: UUID,
    payload: ProgrammeUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> ProgrammeOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        p = Programme.objects.filter(institution_id=inst_id, id=programme_id).first()
        if p is None:
            raise NotFoundError("Programme not found")
        if payload.name is not None:
            p.name = payload.name.strip()
        if payload.degree_level is not None:
            if payload.degree_level not in Programme.DegreeLevel.values:
                raise ValidationDomainError(f"Invalid degree_level: {payload.degree_level}")
            p.degree_level = payload.degree_level
        if payload.department_id is not None:
            _validate_org_links(inst_id, department_id=payload.department_id)
            p.department_id = payload.department_id
        if payload.duration_years is not None:
            if payload.duration_years < 1:
                raise ValidationDomainError("duration_years must be at least 1")
            p.duration_years = payload.duration_years
        if payload.total_semesters is not None:
            if payload.total_semesters < 1:
                raise ValidationDomainError("total_semesters must be at least 1")
            p.total_semesters = payload.total_semesters
        if payload.total_credits_required is not None:
            if payload.total_credits_required <= 0:
                raise ValidationDomainError("total_credits_required must be positive")
            p.total_credits_required = Decimal(str(payload.total_credits_required))
        if payload.is_active is not None:
            p.is_active = payload.is_active
        p.save()
        record_audit(
            institution_id=inst_id,
            action="academic.programme_updated",
            resource_type="Programme",
            resource_id=p.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_programme_out(p)


# --- Regulations ---
def create_regulation(
    actor: AuthActor, payload: RegulationCreateIn, *, institution_id: UUID | None = None
) -> RegulationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.min_attendance_percent < 0 or payload.min_attendance_percent > 100:
        raise ValidationDomainError("min_attendance_percent must be between 0 and 100")
    if payload.min_semester_credits < 0 or payload.max_semester_credits <= 0:
        raise ValidationDomainError(
            "min_semester_credits >= 0 and max_semester_credits > 0 required"
        )
    if payload.min_semester_credits > payload.max_semester_credits:
        raise ValidationDomainError("min_semester_credits cannot exceed max_semester_credits")
    if payload.min_cgpa_for_promotion < 0 or payload.min_cgpa_for_promotion > 10:
        raise ValidationDomainError("min_cgpa_for_promotion must be between 0 and 10")
    if payload.max_faculty_weekly_hours < 1:
        raise ValidationDomainError("max_faculty_weekly_hours must be at least 1")
    scale = (
        _validate_grading_scale(payload.grading_scale)
        if payload.grading_scale
        else DEFAULT_GRADING_SCALE
    )
    try:
        with tenant_atomic(inst_id):
            _validate_org_links(inst_id, programme_id=payload.programme_id)
            reg = AcademicRegulation.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                programme_id=payload.programme_id,
                effective_from_year=payload.effective_from_year,
                min_attendance_percent=Decimal(str(payload.min_attendance_percent)),
                min_semester_credits=Decimal(str(payload.min_semester_credits)),
                max_semester_credits=Decimal(str(payload.max_semester_credits)),
                min_cgpa_for_promotion=Decimal(str(payload.min_cgpa_for_promotion)),
                max_backlogs_for_promotion=payload.max_backlogs_for_promotion,
                max_faculty_weekly_hours=payload.max_faculty_weekly_hours,
                grading_scale=scale,
            )
            record_audit(
                institution_id=inst_id,
                action="academic.regulation_created",
                resource_type="AcademicRegulation",
                resource_id=reg.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
            )
            return _to_regulation_out(reg)
    except IntegrityError as exc:
        raise ConflictError("Regulation code already exists") from exc


def list_regulations(
    actor: AuthActor, *, institution_id: UUID | None = None, programme_id: UUID | None = None
) -> list[RegulationOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = AcademicRegulation.objects.filter(institution_id=inst_id)
        if programme_id is not None:
            qs = qs.filter(programme_id=programme_id)
        return [_to_regulation_out(r) for r in qs]


def update_regulation(
    actor: AuthActor,
    regulation_id: UUID,
    payload: RegulationUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> RegulationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        r = AcademicRegulation.objects.filter(institution_id=inst_id, id=regulation_id).first()
        if r is None:
            raise NotFoundError("Regulation not found")
        if payload.name is not None:
            r.name = payload.name.strip()
        if payload.min_attendance_percent is not None:
            if payload.min_attendance_percent < 0 or payload.min_attendance_percent > 100:
                raise ValidationDomainError("min_attendance_percent must be between 0 and 100")
            r.min_attendance_percent = Decimal(str(payload.min_attendance_percent))
        if payload.min_semester_credits is not None:
            if payload.min_semester_credits < 0:
                raise ValidationDomainError("min_semester_credits cannot be negative")
            r.min_semester_credits = Decimal(str(payload.min_semester_credits))
        if payload.max_semester_credits is not None:
            if payload.max_semester_credits <= 0:
                raise ValidationDomainError("max_semester_credits must be positive")
            r.max_semester_credits = Decimal(str(payload.max_semester_credits))
        if r.min_semester_credits > r.max_semester_credits:
            raise ValidationDomainError("min_semester_credits cannot exceed max_semester_credits")
        if payload.min_cgpa_for_promotion is not None:
            if payload.min_cgpa_for_promotion < 0 or payload.min_cgpa_for_promotion > 10:
                raise ValidationDomainError("min_cgpa_for_promotion must be between 0 and 10")
            r.min_cgpa_for_promotion = Decimal(str(payload.min_cgpa_for_promotion))
        if payload.max_backlogs_for_promotion is not None:
            r.max_backlogs_for_promotion = payload.max_backlogs_for_promotion
        if payload.max_faculty_weekly_hours is not None:
            if payload.max_faculty_weekly_hours < 1:
                raise ValidationDomainError("max_faculty_weekly_hours must be at least 1")
            r.max_faculty_weekly_hours = payload.max_faculty_weekly_hours
        if payload.grading_scale is not None:
            r.grading_scale = _validate_grading_scale(payload.grading_scale)
        if payload.is_active is not None:
            r.is_active = payload.is_active
        r.save()
        record_audit(
            institution_id=inst_id,
            action="academic.regulation_updated",
            resource_type="AcademicRegulation",
            resource_id=r.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_regulation_out(r)


# --- Academic Years & Semesters ---
def create_academic_year(
    actor: AuthActor, payload: AcademicYearCreateIn, *, institution_id: UUID | None = None
) -> AcademicYearOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.end_date <= payload.start_date:
        raise ValidationDomainError("end_date must be after start_date")
    try:
        with tenant_atomic(inst_id):
            if payload.is_current:
                AcademicYear.objects.filter(institution_id=inst_id, is_current=True).update(
                    is_current=False
                )
            year = AcademicYear.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                start_date=payload.start_date,
                end_date=payload.end_date,
                is_current=payload.is_current,
            )
            record_audit(
                institution_id=inst_id,
                action="academic.year_created",
                resource_type="AcademicYear",
                resource_id=year.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
            )
            return _to_year_out(year)
    except IntegrityError as exc:
        raise ConflictError("Academic year code already exists") from exc


def list_academic_years(
    actor: AuthActor, *, institution_id: UUID | None = None
) -> list[AcademicYearOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        return [_to_year_out(y) for y in AcademicYear.objects.filter(institution_id=inst_id)]


def update_academic_year(
    actor: AuthActor,
    year_id: UUID,
    payload: AcademicYearUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> AcademicYearOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        y = AcademicYear.objects.filter(institution_id=inst_id, id=year_id).first()
        if y is None:
            raise NotFoundError("Academic year not found")
        if payload.name is not None:
            y.name = payload.name.strip()
        if payload.start_date is not None:
            y.start_date = payload.start_date
        if payload.end_date is not None:
            y.end_date = payload.end_date
        if y.end_date <= y.start_date:
            raise ValidationDomainError("end_date must be after start_date")
        if payload.is_current is True:
            AcademicYear.objects.filter(institution_id=inst_id, is_current=True).exclude(
                id=y.id
            ).update(is_current=False)
        if payload.is_current is not None:
            y.is_current = payload.is_current
        if payload.is_active is not None:
            y.is_active = payload.is_active
        y.save()
        record_audit(
            institution_id=inst_id,
            action="academic.year_updated",
            resource_type="AcademicYear",
            resource_id=y.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_year_out(y)


def create_semester(
    actor: AuthActor, payload: SemesterCreateIn, *, institution_id: UUID | None = None
) -> SemesterOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.end_date <= payload.start_date:
        raise ValidationDomainError("end_date must be after start_date")
    if payload.term_number < 1:
        raise ValidationDomainError("term_number must be at least 1")
    try:
        with tenant_atomic(inst_id):
            if not AcademicYear.objects.filter(
                institution_id=inst_id, id=payload.academic_year_id
            ).exists():
                raise NotFoundError("Academic year not found")
            if payload.is_current:
                Semester.objects.filter(institution_id=inst_id, is_current=True).update(
                    is_current=False
                )
            sem = Semester.objects.create(
                institution_id=inst_id,
                academic_year_id=payload.academic_year_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                term_number=payload.term_number,
                start_date=payload.start_date,
                end_date=payload.end_date,
                registration_open=payload.registration_open,
                is_current=payload.is_current,
            )
            record_audit(
                institution_id=inst_id,
                action="academic.semester_created",
                resource_type="Semester",
                resource_id=sem.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
            )
            return _to_sem_out(sem)
    except IntegrityError as exc:
        raise ConflictError("Semester code already exists") from exc


def list_semesters(
    actor: AuthActor, *, institution_id: UUID | None = None, academic_year_id: UUID | None = None
) -> list[SemesterOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = Semester.objects.filter(institution_id=inst_id)
        if academic_year_id is not None:
            qs = qs.filter(academic_year_id=academic_year_id)
        return [_to_sem_out(s) for s in qs]


def update_semester(
    actor: AuthActor,
    semester_id: UUID,
    payload: SemesterUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> SemesterOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        s = Semester.objects.filter(institution_id=inst_id, id=semester_id).first()
        if s is None:
            raise NotFoundError("Semester not found")
        if payload.name is not None:
            s.name = payload.name.strip()
        if payload.start_date is not None:
            s.start_date = payload.start_date
        if payload.end_date is not None:
            s.end_date = payload.end_date
        if s.end_date <= s.start_date:
            raise ValidationDomainError("end_date must be after start_date")
        if payload.registration_open is not None:
            s.registration_open = payload.registration_open
        if payload.is_current is True:
            Semester.objects.filter(institution_id=inst_id, is_current=True).exclude(
                id=s.id
            ).update(is_current=False)
        if payload.is_current is not None:
            s.is_current = payload.is_current
        s.save()
        record_audit(
            institution_id=inst_id,
            action="academic.semester_updated",
            resource_type="Semester",
            resource_id=s.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_sem_out(s)


# --- Courses & Prerequisites ---
def create_course(
    actor: AuthActor, payload: CourseCreateIn, *, institution_id: UUID | None = None
) -> CourseOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.course_type not in Course.CourseType.values:
        raise ValidationDomainError(f"Invalid course_type: {payload.course_type}")
    if payload.credits <= 0:
        raise ValidationDomainError("credits must be positive")
    if payload.max_marks < 1 or payload.pass_marks < 0 or payload.pass_marks > payload.max_marks:
        raise ValidationDomainError(
            "Marks must satisfy max_marks >= 1 and 0 <= pass_marks <= max_marks"
        )
    if payload.lecture_hours < 0 or payload.tutorial_hours < 0 or payload.practical_hours < 0:
        raise ValidationDomainError("Course hours cannot be negative")
    try:
        with tenant_atomic(inst_id):
            _validate_org_links(inst_id, department_id=payload.department_id)
            course = Course.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                title=payload.title.strip(),
                department_id=payload.department_id,
                course_type=payload.course_type,
                credits=Decimal(str(payload.credits)),
                lecture_hours=payload.lecture_hours,
                tutorial_hours=payload.tutorial_hours,
                practical_hours=payload.practical_hours,
                max_marks=payload.max_marks,
                pass_marks=payload.pass_marks,
            )
            record_audit(
                institution_id=inst_id,
                action="academic.course_created",
                resource_type="Course",
                resource_id=course.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
            )
            return _to_course_out(course)
    except IntegrityError as exc:
        raise ConflictError("Course code already exists") from exc


def list_courses(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    department_id: UUID | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> CoursePageOut:
    inst_id = resolve_target_institution(actor, institution_id)
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    with tenant_atomic(inst_id):
        qs = Course.objects.filter(institution_id=inst_id)
        if department_id is not None:
            qs = qs.filter(department_id=department_id)
        if search:
            term = search.strip()
            qs = qs.filter(Q(code__icontains=term) | Q(title__icontains=term))
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        items = [_to_course_out(c) for c in qs[offset : offset + safe_size]]
    return CoursePageOut(
        items=items, meta=build_page_meta(page=safe_page, page_size=safe_size, total=total)
    )


def get_course(
    actor: AuthActor, course_id: UUID, *, institution_id: UUID | None = None
) -> CourseOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        c = Course.objects.filter(institution_id=inst_id, id=course_id).first()
        if c is None:
            raise NotFoundError("Course not found")
        return _to_course_out(c)


def update_course(
    actor: AuthActor,
    course_id: UUID,
    payload: CourseUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> CourseOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        c = Course.objects.filter(institution_id=inst_id, id=course_id).first()
        if c is None:
            raise NotFoundError("Course not found")
        if payload.title is not None:
            c.title = payload.title.strip()
        if payload.department_id is not None:
            _validate_org_links(inst_id, department_id=payload.department_id)
            c.department_id = payload.department_id
        if payload.course_type is not None:
            if payload.course_type not in Course.CourseType.values:
                raise ValidationDomainError(f"Invalid course_type: {payload.course_type}")
            c.course_type = payload.course_type
        if payload.credits is not None:
            if payload.credits <= 0:
                raise ValidationDomainError("credits must be positive")
            c.credits = Decimal(str(payload.credits))
        if payload.max_marks is not None:
            c.max_marks = payload.max_marks
        if payload.pass_marks is not None:
            c.pass_marks = payload.pass_marks
        if c.max_marks < 1 or c.pass_marks < 0 or c.pass_marks > c.max_marks:
            raise ValidationDomainError(
                "Marks must satisfy max_marks >= 1 and 0 <= pass_marks <= max_marks"
            )
        if payload.is_active is not None:
            c.is_active = payload.is_active
        c.save()
        record_audit(
            institution_id=inst_id,
            action="academic.course_updated",
            resource_type="Course",
            resource_id=c.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_course_out(c)


def _creates_prerequisite_cycle(inst_id: UUID, course_id: UUID, prereq_id: UUID) -> bool:
    """Return True if prereq_id transitively depends on course_id."""
    edges: dict[UUID, list[UUID]] = {}
    for cid, pid in CoursePrerequisite.objects.filter(institution_id=inst_id).values_list(
        "course_id", "prerequisite_course_id"
    ):
        edges.setdefault(cid, []).append(pid)
    visited: set[UUID] = set()
    stack: list[UUID] = [prereq_id]
    while stack:
        curr = stack.pop()
        if curr == course_id:
            return True
        if curr in visited:
            continue
        visited.add(curr)
        stack.extend(edges.get(curr, ()))
    return False


def add_prerequisite(
    actor: AuthActor, payload: PrerequisiteAddIn, *, institution_id: UUID | None = None
) -> PrerequisiteOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.course_id == payload.prerequisite_course_id:
        raise ValidationDomainError("A course cannot be a prerequisite of itself")
    try:
        with tenant_atomic(inst_id):
            crs = Course.objects.filter(institution_id=inst_id, id=payload.course_id).first()
            pre = Course.objects.filter(
                institution_id=inst_id, id=payload.prerequisite_course_id
            ).first()
            if crs is None or pre is None:
                raise NotFoundError("Course or prerequisite course not found")
            if _creates_prerequisite_cycle(inst_id, crs.id, pre.id):
                raise ValidationDomainError("Circular prerequisite dependency detected")
            link = CoursePrerequisite.objects.create(
                institution_id=inst_id,
                course=crs,
                prerequisite_course=pre,
                is_mandatory=payload.is_mandatory,
            )
            record_audit(
                institution_id=inst_id,
                action="academic.prerequisite_added",
                resource_type="CoursePrerequisite",
                resource_id=link.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
            )
            return PrerequisiteOut(
                id=link.id,
                course_id=crs.id,
                prerequisite_course_id=pre.id,
                prerequisite_code=pre.code,
                prerequisite_title=pre.title,
                is_mandatory=link.is_mandatory,
            )
    except IntegrityError as exc:
        raise ConflictError("Prerequisite mapping already exists") from exc


def delete_prerequisite(
    actor: AuthActor, prerequisite_id: UUID, *, institution_id: UUID | None = None
) -> dict[str, str]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        deleted, _ = CoursePrerequisite.objects.filter(
            institution_id=inst_id, id=prerequisite_id
        ).delete()
        if deleted == 0:
            raise NotFoundError("Prerequisite mapping not found")
        record_audit(
            institution_id=inst_id,
            action="academic.prerequisite_deleted",
            resource_type="CoursePrerequisite",
            resource_id=prerequisite_id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
    return {"status": "deleted"}


def list_prerequisites(
    actor: AuthActor, course_id: UUID, *, institution_id: UUID | None = None
) -> list[PrerequisiteOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        links = CoursePrerequisite.objects.select_related("prerequisite_course").filter(
            institution_id=inst_id, course_id=course_id
        )
        return [
            PrerequisiteOut(
                id=link.id,
                course_id=link.course_id,
                prerequisite_course_id=link.prerequisite_course_id,
                prerequisite_code=link.prerequisite_course.code,
                prerequisite_title=link.prerequisite_course.title,
                is_mandatory=link.is_mandatory,
            )
            for link in links
        ]


# --- Curriculum ---
def add_curriculum_course(
    actor: AuthActor, payload: CurriculumAddIn, *, institution_id: UUID | None = None
) -> CurriculumCourseOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.semester_number < 1:
        raise ValidationDomainError("semester_number must be at least 1")
    try:
        with tenant_atomic(inst_id):
            prog = Programme.objects.filter(institution_id=inst_id, id=payload.programme_id).first()
            course = Course.objects.filter(institution_id=inst_id, id=payload.course_id).first()
            if prog is None or course is None:
                raise NotFoundError("Programme or course not found")
            _validate_org_links(inst_id, regulation_id=payload.regulation_id)
            entry = CurriculumCourse.objects.create(
                institution_id=inst_id,
                programme=prog,
                regulation_id=payload.regulation_id,
                course=course,
                semester_number=payload.semester_number,
                is_mandatory=payload.is_mandatory,
                elective_group=payload.elective_group.strip(),
            )
            record_audit(
                institution_id=inst_id,
                action="academic.curriculum_added",
                resource_type="CurriculumCourse",
                resource_id=entry.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
            )
            return CurriculumCourseOut(
                id=entry.id,
                programme_id=prog.id,
                course_id=course.id,
                course_code=course.code,
                course_title=course.title,
                credits=float(course.credits),
                semester_number=entry.semester_number,
                is_mandatory=entry.is_mandatory,
                elective_group=entry.elective_group,
            )
    except IntegrityError as exc:
        raise ConflictError("Course already mapped to this programme semester") from exc


def list_curriculum(
    actor: AuthActor, programme_id: UUID, *, institution_id: UUID | None = None
) -> list[CurriculumCourseOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        entries = CurriculumCourse.objects.select_related("course").filter(
            institution_id=inst_id, programme_id=programme_id
        )
        return [
            CurriculumCourseOut(
                id=e.id,
                programme_id=e.programme_id,
                course_id=e.course_id,
                course_code=e.course.code,
                course_title=e.course.title,
                credits=float(e.course.credits),
                semester_number=e.semester_number,
                is_mandatory=e.is_mandatory,
                elective_group=e.elective_group,
            )
            for e in entries
        ]


def delete_curriculum_course(
    actor: AuthActor, entry_id: UUID, *, institution_id: UUID | None = None
) -> dict[str, str]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        deleted, _ = CurriculumCourse.objects.filter(institution_id=inst_id, id=entry_id).delete()
        if deleted == 0:
            raise NotFoundError("Curriculum entry not found")
        record_audit(
            institution_id=inst_id,
            action="academic.curriculum_deleted",
            resource_type="CurriculumCourse",
            resource_id=entry_id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
    return {"status": "deleted"}


# --- Offerings & Registrations ---
def create_course_offering(
    actor: AuthActor, payload: OfferingCreateIn, *, institution_id: UUID | None = None
) -> OfferingOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.max_capacity < 1:
        raise ValidationDomainError("max_capacity must be at least 1")
    try:
        with tenant_atomic(inst_id):
            if not Semester.objects.filter(institution_id=inst_id, id=payload.semester_id).exists():
                raise NotFoundError("Semester not found")
            course = Course.objects.filter(institution_id=inst_id, id=payload.course_id).first()
            if course is None:
                raise NotFoundError("Course not found")
            _validate_org_links(
                inst_id,
                programme_id=payload.programme_id,
                faculty_user_id=payload.faculty_user_id,
            )
            if payload.faculty_user_id is not None:
                course_hours = course.lecture_hours + course.tutorial_hours + course.practical_hours
                _check_faculty_workload_limit(
                    inst_id,
                    payload.semester_id,
                    payload.faculty_user_id,
                    course_hours,
                    programme_id=payload.programme_id,
                )
            offering = CourseOffering.objects.create(
                institution_id=inst_id,
                semester_id=payload.semester_id,
                course_id=payload.course_id,
                programme_id=payload.programme_id,
                faculty_user_id=payload.faculty_user_id,
                section=payload.section.strip().upper(),
                max_capacity=payload.max_capacity,
            )
            record_audit(
                institution_id=inst_id,
                action="academic.offering_created",
                resource_type="CourseOffering",
                resource_id=offering.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
            )
            return _to_offering_out(offering)
    except IntegrityError as exc:
        raise ConflictError("Offering section already exists for this semester and course") from exc


def list_offerings(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    semester_id: UUID | None = None,
    programme_id: UUID | None = None,
    course_id: UUID | None = None,
    faculty_user_id: UUID | None = None,
) -> list[OfferingOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = CourseOffering.objects.filter(institution_id=inst_id)
        if semester_id is not None:
            qs = qs.filter(semester_id=semester_id)
        if programme_id is not None:
            qs = qs.filter(programme_id=programme_id)
        if course_id is not None:
            qs = qs.filter(course_id=course_id)
        if faculty_user_id is not None:
            qs = qs.filter(faculty_user_id=faculty_user_id)
        return [_to_offering_out(o) for o in qs]


def update_offering(
    actor: AuthActor,
    offering_id: UUID,
    payload: OfferingUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> OfferingOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        o = (
            CourseOffering.objects.select_related("course")
            .filter(institution_id=inst_id, id=offering_id)
            .first()
        )
        if o is None:
            raise NotFoundError("Course offering not found")
        next_active = payload.is_active if payload.is_active is not None else o.is_active
        next_faculty = (
            payload.faculty_user_id if payload.faculty_user_id is not None else o.faculty_user_id
        )
        if payload.faculty_user_id is not None:
            _validate_org_links(inst_id, faculty_user_id=payload.faculty_user_id)
        if (
            next_active
            and next_faculty is not None
            and (payload.faculty_user_id is not None or payload.is_active is True)
        ):
            course_hours = (
                o.course.lecture_hours + o.course.tutorial_hours + o.course.practical_hours
            )
            _check_faculty_workload_limit(
                inst_id,
                o.semester_id,
                next_faculty,
                course_hours,
                programme_id=o.programme_id,
                exclude_offering_id=o.id,
            )
        o.faculty_user_id = next_faculty
        if payload.max_capacity is not None:
            if payload.max_capacity < 1:
                raise ValidationDomainError("max_capacity must be at least 1")
            if payload.max_capacity < o.enrolled_count:
                raise ConflictError("max_capacity cannot be less than current enrolled_count")
            o.max_capacity = payload.max_capacity
        o.is_active = next_active
        o.save()
        record_audit(
            institution_id=inst_id,
            action="academic.offering_updated",
            resource_type="CourseOffering",
            resource_id=o.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_offering_out(o)


def register_course(
    actor: AuthActor, payload: RegistrationCreateIn, *, institution_id: UUID | None = None
) -> RegistrationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    student_user_id = payload.student_user_id or actor.user_id
    if student_user_id is None:
        raise ValidationDomainError("student_user_id is required")
    assert_self_or_manage(actor, student_user_id, "academic.manage", label="course registration")
    if payload.registration_type not in CourseRegistration.RegistrationType.values:
        raise ValidationDomainError(f"Invalid registration_type: {payload.registration_type}")

    with tenant_atomic(inst_id):
        _validate_org_links(inst_id, student_user_id=student_user_id, student_id=payload.student_id)
        offering = (
            CourseOffering.objects.select_for_update(of=("self",))
            .select_related("semester", "course")
            .filter(institution_id=inst_id, id=payload.course_offering_id, is_active=True)
            .first()
        )
        if offering is None:
            raise NotFoundError("Course offering not found")
        if not offering.semester.registration_open:
            raise ConflictError("Course registration is closed for this semester")
        _check_add_drop_deadline(inst_id, offering.semester_id)

        existing = (
            CourseRegistration.objects.select_for_update(of=("self",))
            .filter(
                institution_id=inst_id,
                course_offering=offering,
                student_user_id=student_user_id,
            )
            .first()
        )
        if existing is not None and existing.status in (
            CourseRegistration.Status.REGISTERED,
            CourseRegistration.Status.COMPLETED,
        ):
            raise ConflictError("Student is already registered in this course offering")
        if offering.enrolled_count >= offering.max_capacity:
            raise ConflictError("Course offering has reached maximum capacity")

        mandatory_prereqs = list(
            CoursePrerequisite.objects.select_related("prerequisite_course").filter(
                institution_id=inst_id, course=offering.course, is_mandatory=True
            )
        )
        if mandatory_prereqs:
            completed_course_ids = set(
                CourseRegistration.objects.filter(
                    institution_id=inst_id,
                    student_user_id=student_user_id,
                    status=CourseRegistration.Status.COMPLETED,
                ).values_list("course_offering__course_id", flat=True)
            )
            missing = [
                p.prerequisite_course.code
                for p in mandatory_prereqs
                if p.prerequisite_course_id not in completed_course_ids
            ]
            if missing:
                raise ConflictError(
                    f"Missing mandatory prerequisite course(s): {', '.join(missing)}"
                )

        # Resolve effective programme for elective-group & credit-cap checks
        prog_id = offering.programme_id
        if prog_id is None and payload.student_id is not None:
            from apps.admission.models import StudentRecord

            prog_id = (
                StudentRecord.objects.filter(institution_id=inst_id, id=payload.student_id)
                .values_list("programme_id", flat=True)
                .first()
            )
        elif prog_id is None:
            from apps.admission.models import StudentRecord

            prog_id = (
                StudentRecord.objects.filter(institution_id=inst_id, user_id=student_user_id)
                .values_list("programme_id", flat=True)
                .first()
            )

        active_sem_regs = list(
            CourseRegistration.objects.select_related("course_offering").filter(
                institution_id=inst_id,
                semester_id=offering.semester_id,
                student_user_id=student_user_id,
                status=CourseRegistration.Status.REGISTERED,
            )
        )

        # Check elective group mutual exclusivity if configured in CurriculumCourse
        if prog_id is not None:
            curr_entry = (
                CurriculumCourse.objects.filter(
                    institution_id=inst_id,
                    programme_id=prog_id,
                    course_id=offering.course_id,
                )
                .exclude(elective_group="")
                .first()
            )
            if curr_entry is not None and active_sem_regs:
                reg_course_ids = {r.course_offering.course_id for r in active_sem_regs}
                if (
                    CurriculumCourse.objects.filter(
                        institution_id=inst_id,
                        programme_id=prog_id,
                        elective_group=curr_entry.elective_group,
                        course_id__in=reg_course_ids,
                    )
                    .exclude(course_id=offering.course_id)
                    .exists()
                ):
                    grp = curr_entry.elective_group
                    raise ConflictError(
                        f"Already registered for a course in elective group '{grp}'"
                    )

        # Check semester max credit cap against applicable AcademicRegulation
        reg_rule = _get_applicable_regulation(inst_id, prog_id)
        if reg_rule is not None and reg_rule.max_semester_credits > 0:
            current_credits = sum((r.credits_snapshot for r in active_sem_regs), Decimal("0"))
            if current_credits + offering.course.credits > reg_rule.max_semester_credits:
                raise ConflictError(
                    f"Semester credit limit ({reg_rule.max_semester_credits}) exceeded"
                )

        if existing is not None and existing.status == CourseRegistration.Status.DROPPED:
            existing.status = CourseRegistration.Status.REGISTERED
            existing.dropped_at = None
            existing.registration_type = payload.registration_type
            existing.student_id = payload.student_id
            existing.credits_snapshot = offering.course.credits
            existing.save(
                update_fields=[
                    "status",
                    "dropped_at",
                    "registration_type",
                    "student_id",
                    "credits_snapshot",
                    "updated_at",
                ]
            )
            reg = existing
        else:
            reg = CourseRegistration.objects.create(
                institution_id=inst_id,
                semester=offering.semester,
                course_offering=offering,
                student_user_id=student_user_id,
                student_id=payload.student_id,
                registration_type=payload.registration_type,
                credits_snapshot=offering.course.credits,
            )
        offering.enrolled_count += 1
        offering.save(update_fields=["enrolled_count", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="academic.course_registered",
            resource_type="CourseRegistration",
            resource_id=reg.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_reg_out(reg)


def list_registrations(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    semester_id: UUID | None = None,
    student_user_id: UUID | None = None,
    course_offering_id: UUID | None = None,
    status: str | None = None,
) -> list[RegistrationOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    has_manage = "academic.manage" in actor.permissions
    if not has_manage:
        if student_user_id is not None:
            assert_self_or_manage(
                actor, student_user_id, "academic.manage", label="course registrations"
            )
        effective_student_id = actor.user_id
    else:
        effective_student_id = student_user_id

    with tenant_atomic(inst_id):
        qs = CourseRegistration.objects.filter(institution_id=inst_id)
        if semester_id is not None:
            qs = qs.filter(semester_id=semester_id)
        if effective_student_id is not None:
            qs = qs.filter(student_user_id=effective_student_id)
        if course_offering_id is not None:
            qs = qs.filter(course_offering_id=course_offering_id)
        if status:
            qs = qs.filter(status=status.strip().upper())
        return [_to_reg_out(r) for r in qs]


def get_registration_summary(
    actor: AuthActor,
    *,
    semester_id: UUID,
    student_user_id: UUID,
    institution_id: UUID | None = None,
) -> RegistrationSummaryOut:
    inst_id = resolve_target_institution(actor, institution_id)
    assert_self_or_manage(actor, student_user_id, "academic.manage", label="registration summary")
    with tenant_atomic(inst_id):
        regs = list(
            CourseRegistration.objects.filter(
                institution_id=inst_id,
                semester_id=semester_id,
                student_user_id=student_user_id,
                status=CourseRegistration.Status.REGISTERED,
            )
        )
        total_credits = sum((float(r.credits_snapshot) for r in regs), 0.0)
        return RegistrationSummaryOut(
            semester_id=semester_id,
            student_user_id=student_user_id,
            registered_courses=len(regs),
            total_credits=total_credits,
        )


def complete_course_registration(
    actor: AuthActor, registration_id: UUID, *, institution_id: UUID | None = None
) -> RegistrationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        reg = CourseRegistration.objects.filter(institution_id=inst_id, id=registration_id).first()
        if reg is None:
            raise NotFoundError("Course registration not found")
        assert_self_or_manage(
            actor, reg.student_user_id, "academic.manage", label="course registration"
        )
        if reg.status == CourseRegistration.Status.DROPPED:
            raise ConflictError("Cannot complete a dropped course registration")
        reg.status = CourseRegistration.Status.COMPLETED
        reg.save(update_fields=["status", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="academic.course_completed",
            resource_type="CourseRegistration",
            resource_id=reg.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_reg_out(reg)


def drop_course_registration(
    actor: AuthActor, registration_id: UUID, *, institution_id: UUID | None = None
) -> RegistrationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        reg = (
            CourseRegistration.objects.select_for_update(of=("self",))
            .filter(institution_id=inst_id, id=registration_id)
            .first()
        )
        if reg is None:
            raise NotFoundError("Course registration not found")
        assert_self_or_manage(
            actor, reg.student_user_id, "academic.manage", label="course registration"
        )
        if reg.status == CourseRegistration.Status.DROPPED:
            raise ConflictError("Course registration is already dropped")
        _check_add_drop_deadline(inst_id, reg.semester_id)
        offering = (
            CourseOffering.objects.select_for_update(of=("self",))
            .filter(institution_id=inst_id, id=reg.course_offering_id)
            .first()
        )
        reg.status = CourseRegistration.Status.DROPPED
        reg.dropped_at = timezone.now()
        reg.save(update_fields=["status", "dropped_at", "updated_at"])
        if offering is not None and offering.enrolled_count > 0:
            CourseOffering.objects.filter(id=offering.id, enrolled_count__gt=0).update(
                enrolled_count=F("enrolled_count") - 1
            )
        record_audit(
            institution_id=inst_id,
            action="academic.course_dropped",
            resource_type="CourseRegistration",
            resource_id=reg.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_reg_out(reg)


# --- Academic Calendar ---
def create_calendar_event(
    actor: AuthActor, payload: CalendarEventCreateIn, *, institution_id: UUID | None = None
) -> CalendarEventOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.event_type not in AcademicCalendarEvent.EventType.values:
        raise ValidationDomainError(f"Invalid event_type: {payload.event_type}")
    if payload.end_date < payload.start_date:
        raise ValidationDomainError("end_date must be on or after start_date")
    with tenant_atomic(inst_id):
        if not AcademicYear.objects.filter(
            institution_id=inst_id, id=payload.academic_year_id
        ).exists():
            raise NotFoundError("Academic year not found")
        if (
            payload.semester_id is not None
            and not Semester.objects.filter(institution_id=inst_id, id=payload.semester_id).exists()
        ):
            raise NotFoundError("Semester not found")
        ev = AcademicCalendarEvent.objects.create(
            institution_id=inst_id,
            academic_year_id=payload.academic_year_id,
            semester_id=payload.semester_id,
            title=payload.title.strip(),
            event_type=payload.event_type,
            start_date=payload.start_date,
            end_date=payload.end_date,
            is_working_day=payload.is_working_day,
            description=payload.description.strip(),
        )
        record_audit(
            institution_id=inst_id,
            action="academic.calendar_event_created",
            resource_type="AcademicCalendarEvent",
            resource_id=ev.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_calendar_out(ev)


def list_calendar_events(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    academic_year_id: UUID | None = None,
    semester_id: UUID | None = None,
    event_type: str | None = None,
) -> list[CalendarEventOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = AcademicCalendarEvent.objects.filter(institution_id=inst_id)
        if academic_year_id is not None:
            qs = qs.filter(academic_year_id=academic_year_id)
        if semester_id is not None:
            qs = qs.filter(semester_id=semester_id)
        if event_type:
            qs = qs.filter(event_type=event_type.strip().upper())
        return [_to_calendar_out(ev) for ev in qs]


def update_calendar_event(
    actor: AuthActor,
    event_id: UUID,
    payload: CalendarEventUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> CalendarEventOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        ev = AcademicCalendarEvent.objects.filter(institution_id=inst_id, id=event_id).first()
        if ev is None:
            raise NotFoundError("Calendar event not found")
        if payload.title is not None:
            ev.title = payload.title.strip()
        if payload.event_type is not None:
            if payload.event_type not in AcademicCalendarEvent.EventType.values:
                raise ValidationDomainError(f"Invalid event_type: {payload.event_type}")
            ev.event_type = payload.event_type
        if payload.semester_id is not None:
            if not Semester.objects.filter(institution_id=inst_id, id=payload.semester_id).exists():
                raise NotFoundError("Semester not found")
            ev.semester_id = payload.semester_id
        if payload.start_date is not None:
            ev.start_date = payload.start_date
        if payload.end_date is not None:
            ev.end_date = payload.end_date
        if ev.end_date < ev.start_date:
            raise ValidationDomainError("end_date must be on or after start_date")
        if payload.is_working_day is not None:
            ev.is_working_day = payload.is_working_day
        if payload.description is not None:
            ev.description = payload.description.strip()
        ev.save()
        record_audit(
            institution_id=inst_id,
            action="academic.calendar_event_updated",
            resource_type="AcademicCalendarEvent",
            resource_id=ev.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
        return _to_calendar_out(ev)


def delete_calendar_event(
    actor: AuthActor, event_id: UUID, *, institution_id: UUID | None = None
) -> dict[str, str]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        deleted, _ = AcademicCalendarEvent.objects.filter(
            institution_id=inst_id, id=event_id
        ).delete()
        if deleted == 0:
            raise NotFoundError("Calendar event not found")
        record_audit(
            institution_id=inst_id,
            action="academic.calendar_event_deleted",
            resource_type="AcademicCalendarEvent",
            resource_id=event_id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
        )
    return {"status": "deleted"}


# --- Faculty Workload ---
def get_faculty_workload(
    actor: AuthActor,
    *,
    semester_id: UUID,
    faculty_user_id: UUID | None = None,
    institution_id: UUID | None = None,
) -> list[FacultyWorkloadOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not Semester.objects.filter(institution_id=inst_id, id=semester_id).exists():
            raise NotFoundError("Semester not found")
        reg_cache: dict[UUID | None, int] = {}

        def _max_hours_for_prog(pid: UUID | None) -> int:
            if pid not in reg_cache:
                rule = _get_applicable_regulation(inst_id, pid)
                reg_cache[pid] = rule.max_faculty_weekly_hours if rule is not None else 24
            return reg_cache[pid]

        qs = (
            CourseOffering.objects.select_related("course")
            .filter(
                institution_id=inst_id,
                semester_id=semester_id,
                is_active=True,
                faculty_user_id__isnull=False,
            )
            .order_by("course__code", "section")
        )
        if faculty_user_id is not None:
            qs = qs.filter(faculty_user_id=faculty_user_id)

        grouped: dict[UUID, list[FacultyCourseItemOut]] = {}
        hours_by_faculty: dict[UUID, int] = {}
        max_by_faculty: dict[UUID, int] = {}
        for off in qs:
            fid = off.faculty_user_id
            assert fid is not None
            wk = off.course.lecture_hours + off.course.tutorial_hours + off.course.practical_hours
            hours_by_faculty[fid] = hours_by_faculty.get(fid, 0) + wk
            off_limit = _max_hours_for_prog(off.programme_id)
            max_by_faculty[fid] = (
                min(max_by_faculty[fid], off_limit) if fid in max_by_faculty else off_limit
            )
            grouped.setdefault(fid, []).append(
                FacultyCourseItemOut(
                    offering_id=off.id,
                    course_id=off.course_id,
                    course_code=off.course.code,
                    course_title=off.course.title,
                    section=off.section,
                    weekly_hours=wk,
                    credits=float(off.course.credits),
                )
            )

        user_map = {
            u.id: u
            for u in User.objects.filter(institution_id=inst_id, id__in=list(grouped.keys()))
        }
        result: list[FacultyWorkloadOut] = []
        for fid, items in grouped.items():
            user = user_map.get(fid)
            total_hrs = hours_by_faculty.get(fid, 0)
            fac_max = max_by_faculty.get(fid, 24)
            result.append(
                FacultyWorkloadOut(
                    faculty_user_id=fid,
                    faculty_name=user.full_name if user else "",
                    faculty_email=user.email if user else "",
                    semester_id=semester_id,
                    offerings_count=len(items),
                    total_weekly_hours=total_hrs,
                    max_allowed_weekly_hours=fac_max,
                    overloaded=total_hrs > fac_max,
                    offerings=items,
                )
            )
        return result


# --- Student Progression ---
def evaluate_student_progression(
    actor: AuthActor, payload: ProgressionEvaluateIn, *, institution_id: UUID | None = None
) -> list[ProgressionOut]:
    from apps.admission.models import StudentRecord
    from apps.examination.models import ExamMarksEntry, ExamSession, StudentSemesterResult

    inst_id = resolve_target_institution(actor, institution_id)
    if payload.from_semester < 1:
        raise ValidationDomainError("from_semester must be at least 1")

    with tenant_atomic(inst_id):
        prog = Programme.objects.filter(institution_id=inst_id, id=payload.programme_id).first()
        if prog is None:
            raise NotFoundError("Programme not found")
        yr = AcademicYear.objects.filter(
            institution_id=inst_id, id=payload.academic_year_id
        ).first()
        if yr is None:
            raise NotFoundError("Academic year not found")
        if (
            payload.exam_session_id is not None
            and not ExamSession.objects.filter(
                institution_id=inst_id, id=payload.exam_session_id
            ).exists()
        ):
            raise NotFoundError("Exam session not found")

        if payload.student_user_ids:
            student_ids = list(dict.fromkeys(payload.student_user_ids))
            existing_users = set(
                User.objects.filter(institution_id=inst_id, id__in=student_ids).values_list(
                    "id", flat=True
                )
            )
            if len(existing_users) != len(student_ids):
                raise NotFoundError("One or more student users not found")
        else:
            student_ids = list(
                StudentRecord.objects.filter(
                    institution_id=inst_id,
                    programme_id=prog.id,
                    status__in=["ACTIVE", "PROBATION"],
                )
                .values_list("user_id", flat=True)
                .distinct()
            )

        reg_rule = _get_applicable_regulation(inst_id, prog.id)
        min_cgpa = reg_rule.min_cgpa_for_promotion if reg_rule is not None else Decimal("0")
        max_backlogs = reg_rule.max_backlogs_for_promotion if reg_rule is not None else 4

        outcomes: list[ProgressionOut] = []
        for stu_id in student_ids:
            sem_res_qs = StudentSemesterResult.objects.filter(
                institution_id=inst_id, student_user_id=stu_id
            )
            if payload.exam_session_id is not None:
                sem_res_qs = sem_res_qs.filter(exam_session_id=payload.exam_session_id)
            sem_res = sem_res_qs.order_by("-published_at", "-created_at").first()
            cgpa = sem_res.cgpa if sem_res is not None else Decimal("0.00")

            marks_qs = ExamMarksEntry.objects.filter(institution_id=inst_id, student_user_id=stu_id)
            if payload.exam_session_id is not None:
                marks_qs = marks_qs.filter(exam_session_id=payload.exam_session_id)
            latest_by_course: dict[UUID, bool] = {}
            for crs_id, passed_flag in marks_qs.order_by("-created_at").values_list(
                "course_id", "passed"
            ):
                if crs_id not in latest_by_course:
                    latest_by_course[crs_id] = passed_flag
            backlogs = sum(1 for p in latest_by_course.values() if not p)

            if cgpa >= min_cgpa and backlogs <= max_backlogs:
                outcome = StudentProgression.Outcome.PROMOTED
                to_sem = payload.from_semester + 1
            elif backlogs <= max_backlogs:
                outcome = StudentProgression.Outcome.PROBATION
                to_sem = payload.from_semester + 1
            else:
                outcome = StudentProgression.Outcome.DETAINED
                to_sem = payload.from_semester

            rec, _ = StudentProgression.objects.update_or_create(
                institution_id=inst_id,
                student_user_id=stu_id,
                academic_year=yr,
                from_semester=payload.from_semester,
                defaults={
                    "programme": prog,
                    "to_semester": to_sem,
                    "cgpa_snapshot": cgpa,
                    "backlog_count": backlogs,
                    "outcome": outcome,
                    "remarks": payload.remarks.strip(),
                    "evaluated_by_id": actor.user_id,
                },
            )
            record_audit(
                institution_id=inst_id,
                action="academic.progression_evaluated",
                resource_type="StudentProgression",
                resource_id=rec.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
                metadata={"outcome": outcome, "cgpa": float(cgpa), "backlogs": backlogs},
            )
            outcomes.append(_to_progression_out(rec))
        return outcomes


def list_progressions(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    programme_id: UUID | None = None,
    academic_year_id: UUID | None = None,
    student_user_id: UUID | None = None,
    outcome: str | None = None,
) -> list[ProgressionOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    has_manage = "academic.manage" in actor.permissions
    if not has_manage:
        if student_user_id is not None:
            assert_self_or_manage(
                actor, student_user_id, "academic.manage", label="progression records"
            )
        effective_student_id = actor.user_id
    else:
        effective_student_id = student_user_id

    with tenant_atomic(inst_id):
        qs = StudentProgression.objects.filter(institution_id=inst_id)
        if programme_id is not None:
            qs = qs.filter(programme_id=programme_id)
        if academic_year_id is not None:
            qs = qs.filter(academic_year_id=academic_year_id)
        if effective_student_id is not None:
            qs = qs.filter(student_user_id=effective_student_id)
        if outcome:
            qs = qs.filter(outcome=outcome.strip().upper())
        return [_to_progression_out(p) for p in qs]
