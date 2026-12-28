from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.admission import services
from apps.admission.schemas import (
    ApplicationCreateIn,
    ApplicationDetailOut,
    ApplicationOut,
    ApplicationPageOut,
    ApplicationUpdateIn,
    CycleCreateIn,
    CycleOut,
    CycleUpdateIn,
    DocVerifyIn,
    DocVerifyOut,
    EnquiryConvertIn,
    EnquiryCreateIn,
    EnquiryOut,
    EnquiryPageOut,
    EnquiryUpdateIn,
    EnrolIn,
    EntranceScoreIn,
    GuardianCreateIn,
    GuardianOut,
    GuardianUpdateIn,
    MeritGenerateIn,
    OfferCreateIn,
    OfferOut,
    OfferRespondIn,
    SeatMatrixOut,
    SeatMatrixUpsertIn,
    StudentDetailOut,
    StudentOut,
    StudentPageOut,
    StudentPromoteIn,
    StudentUpdateIn,
)
from apps.system.auth import AuthActor, require_permission

admission_router = Router(prefix="/api/v1/admission", tags=["admission"])


# --- Cycles ---
@admission_router.post("/cycles", status_code=201, guards=[AllowAny()])
async def create_cycle(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    payload: CycleCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CycleOut:
    return await sync_to_async(services.create_cycle)(actor, payload, institution_id=institution_id)


@admission_router.get("/cycles", guards=[AllowAny()])
async def list_cycles(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
) -> list[CycleOut]:
    return await sync_to_async(services.list_cycles)(
        actor, institution_id=institution_id, is_active=is_active
    )


@admission_router.get("/cycles/{cycle_id}", guards=[AllowAny()])
async def get_cycle(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    cycle_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CycleOut:
    return await sync_to_async(services.get_cycle)(actor, cycle_id, institution_id=institution_id)


@admission_router.patch("/cycles/{cycle_id}", guards=[AllowAny()])
async def update_cycle(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    cycle_id: UUID,
    payload: CycleUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> CycleOut:
    return await sync_to_async(services.update_cycle)(
        actor, cycle_id, payload, institution_id=institution_id
    )


# --- Seat Matrix ---
@admission_router.put("/seat-matrix", guards=[AllowAny()])
async def upsert_seat_matrix(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    payload: SeatMatrixUpsertIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> SeatMatrixOut:
    return await sync_to_async(services.upsert_seat_matrix)(
        actor, payload, institution_id=institution_id
    )


@admission_router.get("/seat-matrix", guards=[AllowAny()])
async def list_seat_matrix(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    cycle_id: Annotated[UUID | None, Query()] = None,
    programme_id: Annotated[UUID | None, Query()] = None,
) -> list[SeatMatrixOut]:
    return await sync_to_async(services.list_seat_matrix)(
        actor, institution_id=institution_id, cycle_id=cycle_id, programme_id=programme_id
    )


# --- Enquiries ---
@admission_router.post("/enquiries", status_code=201, guards=[AllowAny()])
async def create_enquiry(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    payload: EnquiryCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EnquiryOut:
    return await sync_to_async(services.create_enquiry)(
        actor, payload, institution_id=institution_id
    )


@admission_router.get("/enquiries", guards=[AllowAny()])
async def list_enquiries(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    cycle_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EnquiryPageOut:
    return await sync_to_async(services.list_enquiries)(
        actor,
        institution_id=institution_id,
        cycle_id=cycle_id,
        status=status,
        page=page,
        page_size=page_size,
    )


@admission_router.patch("/enquiries/{enquiry_id}", guards=[AllowAny()])
async def update_enquiry(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    enquiry_id: UUID,
    payload: EnquiryUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EnquiryOut:
    return await sync_to_async(services.update_enquiry)(
        actor, enquiry_id, payload, institution_id=institution_id
    )


@admission_router.post("/enquiries/{enquiry_id}/convert", status_code=201, guards=[AllowAny()])
async def convert_enquiry(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    enquiry_id: UUID,
    payload: EnquiryConvertIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ApplicationOut:
    return await sync_to_async(services.convert_enquiry_to_application)(
        actor, enquiry_id, payload, institution_id=institution_id
    )


# --- Applications ---
@admission_router.post("/applications", status_code=201, guards=[AllowAny()])
async def submit_application(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    payload: ApplicationCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ApplicationOut:
    return await sync_to_async(services.submit_application)(
        actor, payload, institution_id=institution_id
    )


@admission_router.get("/applications", guards=[AllowAny()])
async def list_applications(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    cycle_id: Annotated[UUID | None, Query()] = None,
    programme_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ApplicationPageOut:
    return await sync_to_async(services.list_applications)(
        actor,
        institution_id=institution_id,
        cycle_id=cycle_id,
        programme_id=programme_id,
        status=status,
        category=category,
        search=search,
        page=page,
        page_size=page_size,
    )


@admission_router.get("/applications/{application_id}", guards=[AllowAny()])
async def get_application_detail(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    application_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ApplicationDetailOut:
    return await sync_to_async(services.get_application_detail)(
        actor, application_id, institution_id=institution_id
    )


@admission_router.patch("/applications/{application_id}", guards=[AllowAny()])
async def update_application(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    application_id: UUID,
    payload: ApplicationUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ApplicationOut:
    return await sync_to_async(services.update_application)(
        actor, application_id, payload, institution_id=institution_id
    )


# --- Entrance, Merit, Verification ---
@admission_router.post("/applications/{application_id}/entrance-score", guards=[AllowAny()])
async def record_entrance_score(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    application_id: UUID,
    payload: EntranceScoreIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ApplicationOut:
    return await sync_to_async(services.record_entrance_score)(
        actor, application_id, payload, institution_id=institution_id
    )


@admission_router.post("/merit-list", guards=[AllowAny()])
async def generate_merit_list(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    payload: MeritGenerateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[ApplicationOut]:
    return await sync_to_async(services.generate_merit_list)(
        actor, payload, institution_id=institution_id
    )


@admission_router.get("/merit-list", guards=[AllowAny()])
async def list_merit_list(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    cycle_id: Annotated[UUID, Query()],
    programme_id: Annotated[UUID, Query()],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[ApplicationOut]:
    return await sync_to_async(services.list_merit_list)(
        actor, cycle_id=cycle_id, programme_id=programme_id, institution_id=institution_id
    )


@admission_router.post(
    "/applications/{application_id}/verify", status_code=201, guards=[AllowAny()]
)
async def verify_document(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    application_id: UUID,
    payload: DocVerifyIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DocVerifyOut:
    return await sync_to_async(services.verify_document)(
        actor, application_id, payload, institution_id=institution_id
    )


@admission_router.get("/applications/{application_id}/verifications", guards=[AllowAny()])
async def list_verifications(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    application_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[DocVerifyOut]:
    return await sync_to_async(services.list_verifications)(
        actor, application_id, institution_id=institution_id
    )


# --- Offers ---
@admission_router.post("/applications/{application_id}/offer", status_code=201, guards=[AllowAny()])
async def issue_offer(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    application_id: UUID,
    payload: OfferCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> OfferOut:
    return await sync_to_async(services.issue_offer)(
        actor, application_id, payload, institution_id=institution_id
    )


@admission_router.post("/offers/{offer_id}/respond", guards=[AllowAny()])
async def respond_offer(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    offer_id: UUID,
    payload: OfferRespondIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> OfferOut:
    return await sync_to_async(services.respond_to_offer)(
        actor, offer_id, payload, institution_id=institution_id
    )


@admission_router.get("/offers", guards=[AllowAny()])
async def list_offers(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[OfferOut]:
    return await sync_to_async(services.list_offers)(
        actor, institution_id=institution_id, status=status
    )


# --- Enrolment & Students ---
@admission_router.post("/applications/{application_id}/enrol", status_code=201, guards=[AllowAny()])
async def enrol_applicant(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    application_id: UUID,
    payload: EnrolIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> StudentOut:
    return await sync_to_async(services.enrol_applicant)(
        actor, application_id, payload, institution_id=institution_id
    )


@admission_router.get("/students", guards=[AllowAny()])
async def list_students(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    programme_id: Annotated[UUID | None, Query()] = None,
    admission_year: Annotated[int | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> StudentPageOut:
    return await sync_to_async(services.list_students)(
        actor,
        institution_id=institution_id,
        programme_id=programme_id,
        admission_year=admission_year,
        status=status,
        search=search,
        page=page,
        page_size=page_size,
    )


@admission_router.post("/students/promote", guards=[AllowAny()])
async def promote_students(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    payload: StudentPromoteIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> dict[str, int]:
    return await sync_to_async(services.promote_students)(
        actor, payload, institution_id=institution_id
    )


@admission_router.get("/students/{student_id}", guards=[AllowAny()])
async def get_student_detail(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    student_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> StudentDetailOut:
    return await sync_to_async(services.get_student_detail)(
        actor, student_id, institution_id=institution_id
    )


@admission_router.patch("/students/{student_id}", guards=[AllowAny()])
async def update_student(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    student_id: UUID,
    payload: StudentUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> StudentOut:
    return await sync_to_async(services.update_student)(
        actor, student_id, payload, institution_id=institution_id
    )


# --- Guardians ---
@admission_router.post("/students/{student_id}/guardians", status_code=201, guards=[AllowAny()])
async def add_guardian(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    student_id: UUID,
    payload: GuardianCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> GuardianOut:
    return await sync_to_async(services.add_guardian)(
        actor, student_id, payload, institution_id=institution_id
    )


@admission_router.get("/students/{student_id}/guardians", guards=[AllowAny()])
async def list_guardians(
    actor: Annotated[AuthActor, Depends(require_permission("admission.view"))],
    student_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[GuardianOut]:
    return await sync_to_async(services.list_guardians)(
        actor, student_id, institution_id=institution_id
    )


@admission_router.patch("/guardians/{guardian_id}", guards=[AllowAny()])
async def update_guardian(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    guardian_id: UUID,
    payload: GuardianUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> GuardianOut:
    return await sync_to_async(services.update_guardian)(
        actor, guardian_id, payload, institution_id=institution_id
    )


@admission_router.delete("/guardians/{guardian_id}", guards=[AllowAny()])
async def delete_guardian(
    actor: Annotated[AuthActor, Depends(require_permission("admission.manage"))],
    guardian_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> dict[str, str]:
    return await sync_to_async(services.delete_guardian)(
        actor, guardian_id, institution_id=institution_id
    )
