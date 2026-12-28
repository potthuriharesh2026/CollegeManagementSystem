from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.academic import services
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
from apps.system.auth import AuthActor, require_permission

academic_router = Router(prefix="/api/v1/academic", tags=["academic"])


@academic_router.post("/programmes", status_code=201, guards=[AllowAny()])
async def create_programme(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    payload: ProgrammeCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ProgrammeOut:
    return await sync_to_async(services.create_programme)(
        actor, payload, institution_id=institution_id
    )


@academic_router.get("/programmes", guards=[AllowAny()])
async def list_programmes(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
) -> list[ProgrammeOut]:
    return await sync_to_async(services.list_programmes)(
        actor, institution_id=institution_id, is_active=is_active
    )


@academic_router.get("/programmes/{programme_id}", guards=[AllowAny()])
async def get_programme(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    programme_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ProgrammeOut:
    return await sync_to_async(services.get_programme)(
        actor, programme_id, institution_id=institution_id
    )


@academic_router.patch("/programmes/{programme_id}", guards=[AllowAny()])
async def update_programme(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    programme_id: UUID,
    payload: ProgrammeUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ProgrammeOut:
    return await sync_to_async(services.update_programme)(
        actor, programme_id, payload, institution_id=institution_id
    )


@academic_router.post("/regulations", status_code=201, guards=[AllowAny()])
async def create_regulation(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    payload: RegulationCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RegulationOut:
    return await sync_to_async(services.create_regulation)(
        actor, payload, institution_id=institution_id
    )


@academic_router.get("/regulations", guards=[AllowAny()])
async def list_regulations(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    programme_id: Annotated[UUID | None, Query()] = None,
) -> list[RegulationOut]:
    return await sync_to_async(services.list_regulations)(
        actor, institution_id=institution_id, programme_id=programme_id
    )


@academic_router.patch("/regulations/{regulation_id}", guards=[AllowAny()])
async def update_regulation(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    regulation_id: UUID,
    payload: RegulationUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RegulationOut:
    return await sync_to_async(services.update_regulation)(
        actor, regulation_id, payload, institution_id=institution_id
    )


@academic_router.post("/years", status_code=201, guards=[AllowAny()])
async def create_year(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    payload: AcademicYearCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AcademicYearOut:
    return await sync_to_async(services.create_academic_year)(
        actor, payload, institution_id=institution_id
    )


@academic_router.get("/years", guards=[AllowAny()])
async def list_years(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[AcademicYearOut]:
    return await sync_to_async(services.list_academic_years)(actor, institution_id=institution_id)


@academic_router.patch("/years/{year_id}", guards=[AllowAny()])
async def update_year(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    year_id: UUID,
    payload: AcademicYearUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AcademicYearOut:
    return await sync_to_async(services.update_academic_year)(
        actor, year_id, payload, institution_id=institution_id
    )


@academic_router.post("/semesters", status_code=201, guards=[AllowAny()])
async def create_semester(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    payload: SemesterCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> SemesterOut:
    return await sync_to_async(services.create_semester)(
        actor, payload, institution_id=institution_id
    )


@academic_router.get("/semesters", guards=[AllowAny()])
async def list_semesters(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    academic_year_id: Annotated[UUID | None, Query()] = None,
) -> list[SemesterOut]:
    return await sync_to_async(services.list_semesters)(
        actor, institution_id=institution_id, academic_year_id=academic_year_id
    )


@academic_router.patch("/semesters/{semester_id}", guards=[AllowAny()])
async def update_semester(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    semester_id: UUID,
    payload: SemesterUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> SemesterOut:
    return await sync_to_async(services.update_semester)(
        actor, semester_id, payload, institution_id=institution_id
    )


@academic_router.post("/courses", status_code=201, guards=[AllowAny()])
async def create_course(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    payload: CourseCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CourseOut:
    return await sync_to_async(services.create_course)(
        actor, payload, institution_id=institution_id
    )


@academic_router.get("/courses", guards=[AllowAny()])
async def list_courses(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    department_id: Annotated[UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CoursePageOut:
    return await sync_to_async(services.list_courses)(
        actor,
        institution_id=institution_id,
        department_id=department_id,
        search=search,
        page=page,
        page_size=page_size,
    )


@academic_router.get("/courses/{course_id}", guards=[AllowAny()])
async def get_course(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    course_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CourseOut:
    return await sync_to_async(services.get_course)(actor, course_id, institution_id=institution_id)


@academic_router.patch("/courses/{course_id}", guards=[AllowAny()])
async def update_course(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    course_id: UUID,
    payload: CourseUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CourseOut:
    return await sync_to_async(services.update_course)(
        actor, course_id, payload, institution_id=institution_id
    )


@academic_router.post("/prerequisites", status_code=201, guards=[AllowAny()])
async def add_prerequisite(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    payload: PrerequisiteAddIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PrerequisiteOut:
    return await sync_to_async(services.add_prerequisite)(
        actor, payload, institution_id=institution_id
    )


@academic_router.get("/courses/{course_id}/prerequisites", guards=[AllowAny()])
async def list_prerequisites(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    course_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[PrerequisiteOut]:
    return await sync_to_async(services.list_prerequisites)(
        actor, course_id, institution_id=institution_id
    )


@academic_router.delete("/prerequisites/{prerequisite_id}", guards=[AllowAny()])
async def delete_prerequisite(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    prerequisite_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> dict[str, str]:
    return await sync_to_async(services.delete_prerequisite)(
        actor, prerequisite_id, institution_id=institution_id
    )


@academic_router.post("/curriculum", status_code=201, guards=[AllowAny()])
async def add_curriculum_course(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    payload: CurriculumAddIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CurriculumCourseOut:
    return await sync_to_async(services.add_curriculum_course)(
        actor, payload, institution_id=institution_id
    )


@academic_router.get("/programmes/{programme_id}/curriculum", guards=[AllowAny()])
async def list_curriculum(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    programme_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[CurriculumCourseOut]:
    return await sync_to_async(services.list_curriculum)(
        actor, programme_id, institution_id=institution_id
    )


@academic_router.delete("/curriculum/{entry_id}", guards=[AllowAny()])
async def delete_curriculum_course(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    entry_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> dict[str, str]:
    return await sync_to_async(services.delete_curriculum_course)(
        actor, entry_id, institution_id=institution_id
    )


@academic_router.post("/offerings", status_code=201, guards=[AllowAny()])
async def create_offering(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    payload: OfferingCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> OfferingOut:
    return await sync_to_async(services.create_course_offering)(
        actor, payload, institution_id=institution_id
    )


@academic_router.get("/offerings", guards=[AllowAny()])
async def list_offerings(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    semester_id: Annotated[UUID | None, Query()] = None,
    programme_id: Annotated[UUID | None, Query()] = None,
    course_id: Annotated[UUID | None, Query()] = None,
    faculty_user_id: Annotated[UUID | None, Query()] = None,
) -> list[OfferingOut]:
    return await sync_to_async(services.list_offerings)(
        actor,
        institution_id=institution_id,
        semester_id=semester_id,
        programme_id=programme_id,
        course_id=course_id,
        faculty_user_id=faculty_user_id,
    )


@academic_router.patch("/offerings/{offering_id}", guards=[AllowAny()])
async def update_offering(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    offering_id: UUID,
    payload: OfferingUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> OfferingOut:
    return await sync_to_async(services.update_offering)(
        actor, offering_id, payload, institution_id=institution_id
    )


@academic_router.post("/registrations", status_code=201, guards=[AllowAny()])
async def register_course(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    payload: RegistrationCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RegistrationOut:
    return await sync_to_async(services.register_course)(
        actor, payload, institution_id=institution_id
    )


@academic_router.get("/registrations", guards=[AllowAny()])
async def list_registrations(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    semester_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    course_offering_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[RegistrationOut]:
    return await sync_to_async(services.list_registrations)(
        actor,
        institution_id=institution_id,
        semester_id=semester_id,
        student_user_id=student_user_id,
        course_offering_id=course_offering_id,
        status=status,
    )


@academic_router.get("/registrations/summary", guards=[AllowAny()])
async def get_registration_summary(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    semester_id: Annotated[UUID, Query()],
    student_user_id: Annotated[UUID, Query()],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RegistrationSummaryOut:
    return await sync_to_async(services.get_registration_summary)(
        actor,
        semester_id=semester_id,
        student_user_id=student_user_id,
        institution_id=institution_id,
    )


@academic_router.post("/registrations/{registration_id}/complete", guards=[AllowAny()])
async def complete_registration(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    registration_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RegistrationOut:
    return await sync_to_async(services.complete_course_registration)(
        actor, registration_id, institution_id=institution_id
    )


@academic_router.post("/registrations/{registration_id}/drop", guards=[AllowAny()])
async def drop_registration(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    registration_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RegistrationOut:
    return await sync_to_async(services.drop_course_registration)(
        actor, registration_id, institution_id=institution_id
    )


@academic_router.post("/calendar", status_code=201, guards=[AllowAny()])
async def create_calendar_event(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    payload: CalendarEventCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CalendarEventOut:
    return await sync_to_async(services.create_calendar_event)(
        actor, payload, institution_id=institution_id
    )


@academic_router.get("/calendar", guards=[AllowAny()])
async def list_calendar_events(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    semester_id: Annotated[UUID | None, Query()] = None,
    event_type: Annotated[str | None, Query()] = None,
) -> list[CalendarEventOut]:
    return await sync_to_async(services.list_calendar_events)(
        actor,
        institution_id=institution_id,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        event_type=event_type,
    )


@academic_router.patch("/calendar/{event_id}", guards=[AllowAny()])
async def update_calendar_event(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    event_id: UUID,
    payload: CalendarEventUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CalendarEventOut:
    return await sync_to_async(services.update_calendar_event)(
        actor, event_id, payload, institution_id=institution_id
    )


@academic_router.delete("/calendar/{event_id}", guards=[AllowAny()])
async def delete_calendar_event(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    event_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> dict[str, str]:
    return await sync_to_async(services.delete_calendar_event)(
        actor, event_id, institution_id=institution_id
    )


@academic_router.get("/faculty-workload", guards=[AllowAny()])
async def get_faculty_workload(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    semester_id: Annotated[UUID, Query()],
    faculty_user_id: Annotated[UUID | None, Query()] = None,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[FacultyWorkloadOut]:
    return await sync_to_async(services.get_faculty_workload)(
        actor,
        semester_id=semester_id,
        faculty_user_id=faculty_user_id,
        institution_id=institution_id,
    )


@academic_router.post("/progressions/evaluate", status_code=201, guards=[AllowAny()])
async def evaluate_progressions(
    actor: Annotated[AuthActor, Depends(require_permission("academic.manage"))],
    payload: ProgressionEvaluateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[ProgressionOut]:
    return await sync_to_async(services.evaluate_student_progression)(
        actor, payload, institution_id=institution_id
    )


@academic_router.get("/progressions", guards=[AllowAny()])
async def list_progressions(
    actor: Annotated[AuthActor, Depends(require_permission("academic.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    programme_id: Annotated[UUID | None, Query()] = None,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    outcome: Annotated[str | None, Query()] = None,
) -> list[ProgressionOut]:
    return await sync_to_async(services.list_progressions)(
        actor,
        institution_id=institution_id,
        programme_id=programme_id,
        academic_year_id=academic_year_id,
        student_user_id=student_user_id,
        outcome=outcome,
    )
