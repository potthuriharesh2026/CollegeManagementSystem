from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError
from django.db.models import Q
from django.utils import timezone

from apps.academic.models import (
    AcademicRegulation,
    AcademicYear,
    Course,
    CourseOffering,
    CoursePrerequisite,
    CourseRegistration,
    CurriculumCourse,
    Programme,
    Semester,
)
from apps.academic.schemas import (
    AcademicYearCreateIn,
    AcademicYearOut,
    AcademicYearUpdateIn,
    CourseCreateIn,
    CourseOut,
    CoursePageOut,
    CourseUpdateIn,
    CurriculumAddIn,
    CurriculumCourseOut,
    OfferingCreateIn,
    OfferingOut,
    OfferingUpdateIn,
    PrerequisiteAddIn,
    PrerequisiteOut,
    ProgrammeCreateIn,
    ProgrammeOut,
    ProgrammeUpdateIn,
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

DEFAULT_GRADING_SCALE = [
    {"grade": "O", "min_marks": 90, "max_marks": 100, "grade_point": 10.0, "pass": True},
    {"grade": "A+", "min_marks": 80, "max_marks": 89, "grade_point": 9.0, "pass": True},
    {"grade": "A", "min_marks": 70, "max_marks": 79, "grade_point": 8.0, "pass": True},
    {"grade": "B+", "min_marks": 60, "max_marks": 69, "grade_point": 7.0, "pass": True},
    {"grade": "B", "min_marks": 50, "max_marks": 59, "grade_point": 6.0, "pass": True},
    {"grade": "C", "min_marks": 40, "max_marks": 49, "grade_point": 5.0, "pass": True},
    {"grade": "F", "min_marks": 0, "max_marks": 39, "grade_point": 0.0, "pass": False},
]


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


# --- Programmes ---
def create_programme(
    actor: AuthActor, payload: ProgrammeCreateIn, *, institution_id: UUID | None = None
) -> ProgrammeOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.degree_level not in Programme.DegreeLevel.values:
        raise ValidationDomainError(f"Invalid degree_level: {payload.degree_level}")
    try:
        with tenant_atomic(inst_id):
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
            p.department_id = payload.department_id
        if payload.duration_years is not None:
            p.duration_years = payload.duration_years
        if payload.total_semesters is not None:
            p.total_semesters = payload.total_semesters
        if payload.total_credits_required is not None:
            p.total_credits_required = Decimal(str(payload.total_credits_required))
        if payload.is_active is not None:
            p.is_active = payload.is_active
        p.save()
        return _to_programme_out(p)


# --- Regulations ---
def create_regulation(
    actor: AuthActor, payload: RegulationCreateIn, *, institution_id: UUID | None = None
) -> RegulationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    scale = payload.grading_scale or DEFAULT_GRADING_SCALE
    try:
        with tenant_atomic(inst_id):
            reg = AcademicRegulation.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                programme_id=payload.programme_id,
                effective_from_year=payload.effective_from_year,
                min_attendance_percent=Decimal(str(payload.min_attendance_percent)),
                grading_scale=scale,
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
            r.min_attendance_percent = Decimal(str(payload.min_attendance_percent))
        if payload.grading_scale is not None:
            r.grading_scale = payload.grading_scale
        if payload.is_active is not None:
            r.is_active = payload.is_active
        r.save()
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
        return _to_year_out(y)


def create_semester(
    actor: AuthActor, payload: SemesterCreateIn, *, institution_id: UUID | None = None
) -> SemesterOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.end_date <= payload.start_date:
        raise ValidationDomainError("end_date must be after start_date")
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
        return _to_sem_out(s)


# --- Courses & Prerequisites ---
def create_course(
    actor: AuthActor, payload: CourseCreateIn, *, institution_id: UUID | None = None
) -> CourseOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.course_type not in Course.CourseType.values:
        raise ValidationDomainError(f"Invalid course_type: {payload.course_type}")
    try:
        with tenant_atomic(inst_id):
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
            c.department_id = payload.department_id
        if payload.course_type is not None:
            if payload.course_type not in Course.CourseType.values:
                raise ValidationDomainError(f"Invalid course_type: {payload.course_type}")
            c.course_type = payload.course_type
        if payload.credits is not None:
            c.credits = Decimal(str(payload.credits))
        if payload.max_marks is not None:
            c.max_marks = payload.max_marks
        if payload.pass_marks is not None:
            c.pass_marks = payload.pass_marks
        if payload.is_active is not None:
            c.is_active = payload.is_active
        c.save()
        return _to_course_out(c)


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
            link = CoursePrerequisite.objects.create(
                institution_id=inst_id,
                course=crs,
                prerequisite_course=pre,
                is_mandatory=payload.is_mandatory,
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
    try:
        with tenant_atomic(inst_id):
            prog = Programme.objects.filter(institution_id=inst_id, id=payload.programme_id).first()
            course = Course.objects.filter(institution_id=inst_id, id=payload.course_id).first()
            if prog is None or course is None:
                raise NotFoundError("Programme or course not found")
            entry = CurriculumCourse.objects.create(
                institution_id=inst_id,
                programme=prog,
                regulation_id=payload.regulation_id,
                course=course,
                semester_number=payload.semester_number,
                is_mandatory=payload.is_mandatory,
                elective_group=payload.elective_group,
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
    return {"status": "deleted"}


# --- Offerings & Registrations ---
def create_course_offering(
    actor: AuthActor, payload: OfferingCreateIn, *, institution_id: UUID | None = None
) -> OfferingOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            if not Semester.objects.filter(institution_id=inst_id, id=payload.semester_id).exists():
                raise NotFoundError("Semester not found")
            if not Course.objects.filter(institution_id=inst_id, id=payload.course_id).exists():
                raise NotFoundError("Course not found")
            offering = CourseOffering.objects.create(
                institution_id=inst_id,
                semester_id=payload.semester_id,
                course_id=payload.course_id,
                programme_id=payload.programme_id,
                faculty_user_id=payload.faculty_user_id,
                section=payload.section.strip().upper(),
                max_capacity=payload.max_capacity,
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
        o = CourseOffering.objects.filter(institution_id=inst_id, id=offering_id).first()
        if o is None:
            raise NotFoundError("Course offering not found")
        if payload.faculty_user_id is not None:
            o.faculty_user_id = payload.faculty_user_id
        if payload.max_capacity is not None:
            if payload.max_capacity < o.enrolled_count:
                raise ConflictError("max_capacity cannot be less than current enrolled_count")
            o.max_capacity = payload.max_capacity
        if payload.is_active is not None:
            o.is_active = payload.is_active
        o.save()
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
        if offering.enrolled_count >= offering.max_capacity:
            raise ConflictError("Course offering has reached maximum capacity")
        if CourseRegistration.objects.filter(
            institution_id=inst_id,
            course_offering=offering,
            student_user_id=student_user_id,
            status=CourseRegistration.Status.REGISTERED,
        ).exists():
            raise ConflictError("Student is already registered in this course offering")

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
    with tenant_atomic(inst_id):
        qs = CourseRegistration.objects.filter(institution_id=inst_id)
        if semester_id is not None:
            qs = qs.filter(semester_id=semester_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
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
        return _to_reg_out(reg)


def drop_course_registration(
    actor: AuthActor, registration_id: UUID, *, institution_id: UUID | None = None
) -> RegistrationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        reg = (
            CourseRegistration.objects.select_for_update(of=("self",))
            .select_related("course_offering")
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
        reg.status = CourseRegistration.Status.DROPPED
        reg.dropped_at = timezone.now()
        reg.save(update_fields=["status", "dropped_at", "updated_at"])
        CourseOffering.objects.filter(id=reg.course_offering_id, enrolled_count__gt=0).update(
            enrolled_count=reg.course_offering.enrolled_count - 1
        )
        return _to_reg_out(reg)
