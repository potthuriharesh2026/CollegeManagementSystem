from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.campus_ops import services
from apps.campus_ops.schemas import (
    BookCreateIn,
    BookingCreateIn,
    BookingOut,
    BookOut,
    FacilityCreateIn,
    FacilityOut,
    FacilityUpdateIn,
    HostelAllocateIn,
    HostelAllocationOut,
    HostelRoomCreateIn,
    HostelRoomOut,
    InventoryCreateIn,
    InventoryOut,
    LoanIssueIn,
    LoanOut,
    PassIssueIn,
    PassOut,
    RouteCreateIn,
    RouteOut,
    TicketCreateIn,
    TicketOut,
    TicketUpdateIn,
    VisitorCheckIn,
    VisitorOut,
)
from apps.system.auth import AuthActor, require_permission

campus_ops_router = Router(prefix="/api/v1/campus-ops", tags=["campus-ops"])


@campus_ops_router.post("/facilities", status_code=201, guards=[AllowAny()])
async def create_facility(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: FacilityCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> FacilityOut:
    return await sync_to_async(services.create_facility)(
        actor, payload, institution_id=institution_id
    )


@campus_ops_router.get("/facilities", guards=[AllowAny()])
async def list_facilities(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    facility_type: Annotated[str | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
) -> list[FacilityOut]:
    return await sync_to_async(services.list_facilities)(
        actor, institution_id=institution_id, facility_type=facility_type, is_active=is_active
    )


@campus_ops_router.patch("/facilities/{facility_id}", guards=[AllowAny()])
async def update_facility(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    facility_id: UUID,
    payload: FacilityUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> FacilityOut:
    return await sync_to_async(services.update_facility)(
        actor, facility_id, payload, institution_id=institution_id
    )


@campus_ops_router.post("/bookings", status_code=201, guards=[AllowAny()])
async def book_facility(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: BookingCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> BookingOut:
    return await sync_to_async(services.book_facility)(
        actor, payload, institution_id=institution_id
    )


@campus_ops_router.get("/bookings", guards=[AllowAny()])
async def list_bookings(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    facility_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[BookingOut]:
    return await sync_to_async(services.list_bookings)(
        actor, institution_id=institution_id, facility_id=facility_id, status=status
    )


@campus_ops_router.post("/bookings/{booking_id}/cancel", guards=[AllowAny()])
async def cancel_booking(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    booking_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> BookingOut:
    return await sync_to_async(services.cancel_booking)(
        actor, booking_id, institution_id=institution_id
    )


@campus_ops_router.post("/maintenance/tickets", status_code=201, guards=[AllowAny()])
async def create_ticket(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    payload: TicketCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> TicketOut:
    return await sync_to_async(services.create_ticket)(
        actor, payload, institution_id=institution_id
    )


@campus_ops_router.get("/maintenance/tickets", guards=[AllowAny()])
async def list_tickets(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    priority: Annotated[str | None, Query()] = None,
    facility_id: Annotated[UUID | None, Query()] = None,
) -> list[TicketOut]:
    return await sync_to_async(services.list_tickets)(
        actor,
        institution_id=institution_id,
        status=status,
        priority=priority,
        facility_id=facility_id,
    )


@campus_ops_router.patch("/maintenance/tickets/{ticket_id}", guards=[AllowAny()])
async def update_ticket(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    ticket_id: UUID,
    payload: TicketUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> TicketOut:
    return await sync_to_async(services.update_ticket)(
        actor, ticket_id, payload, institution_id=institution_id
    )


@campus_ops_router.post("/maintenance/tickets/{ticket_id}/resolve", guards=[AllowAny()])
async def resolve_ticket(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    ticket_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> TicketOut:
    return await sync_to_async(services.resolve_ticket)(
        actor, ticket_id, institution_id=institution_id
    )


@campus_ops_router.post("/security/visitors/checkin", status_code=201, guards=[AllowAny()])
async def checkin_visitor(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: VisitorCheckIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> VisitorOut:
    return await sync_to_async(services.checkin_visitor)(
        actor, payload, institution_id=institution_id
    )


@campus_ops_router.get("/security/visitors", guards=[AllowAny()])
async def list_visitors(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    checked_out: Annotated[bool | None, Query()] = None,
) -> list[VisitorOut]:
    return await sync_to_async(services.list_visitors)(
        actor, institution_id=institution_id, checked_out=checked_out
    )


@campus_ops_router.post("/security/visitors/{visitor_id}/checkout", guards=[AllowAny()])
async def checkout_visitor(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    visitor_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> VisitorOut:
    return await sync_to_async(services.checkout_visitor)(
        actor, visitor_id, institution_id=institution_id
    )


@campus_ops_router.post("/library/books", status_code=201, guards=[AllowAny()])
async def add_book(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: BookCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> BookOut:
    return await sync_to_async(services.add_book)(actor, payload, institution_id=institution_id)


@campus_ops_router.get("/library/books", guards=[AllowAny()])
async def list_books(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[BookOut]:
    return await sync_to_async(services.list_books)(
        actor, institution_id=institution_id, search=search
    )


@campus_ops_router.post("/library/loans", status_code=201, guards=[AllowAny()])
async def issue_book(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: LoanIssueIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> LoanOut:
    return await sync_to_async(services.issue_book)(actor, payload, institution_id=institution_id)


@campus_ops_router.get("/library/loans", guards=[AllowAny()])
async def list_loans(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    borrower_user_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[LoanOut]:
    return await sync_to_async(services.list_loans)(
        actor, institution_id=institution_id, borrower_user_id=borrower_user_id, status=status
    )


@campus_ops_router.post("/library/loans/{loan_id}/return", guards=[AllowAny()])
async def return_book(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    loan_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> LoanOut:
    return await sync_to_async(services.return_book)(actor, loan_id, institution_id=institution_id)


@campus_ops_router.post("/hostel/rooms", status_code=201, guards=[AllowAny()])
async def create_hostel_room(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: HostelRoomCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> HostelRoomOut:
    return await sync_to_async(services.create_hostel_room)(
        actor, payload, institution_id=institution_id
    )


@campus_ops_router.get("/hostel/rooms", guards=[AllowAny()])
async def list_hostel_rooms(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    hostel_name: Annotated[str | None, Query()] = None,
    available_only: Annotated[bool, Query()] = False,
) -> list[HostelRoomOut]:
    return await sync_to_async(services.list_hostel_rooms)(
        actor,
        institution_id=institution_id,
        hostel_name=hostel_name,
        available_only=available_only,
    )


@campus_ops_router.post("/hostel/allocations", status_code=201, guards=[AllowAny()])
async def allocate_hostel_room(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: HostelAllocateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> HostelAllocationOut:
    return await sync_to_async(services.allocate_hostel_room)(
        actor, payload, institution_id=institution_id
    )


@campus_ops_router.get("/hostel/allocations", guards=[AllowAny()])
async def list_hostel_allocations(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[HostelAllocationOut]:
    return await sync_to_async(services.list_hostel_allocations)(
        actor, institution_id=institution_id, student_user_id=student_user_id, status=status
    )


@campus_ops_router.post("/hostel/allocations/{alloc_id}/vacate", guards=[AllowAny()])
async def vacate_hostel_allocation(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    alloc_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> HostelAllocationOut:
    return await sync_to_async(services.vacate_hostel_allocation)(
        actor, alloc_id, institution_id=institution_id
    )


@campus_ops_router.post("/transport/routes", status_code=201, guards=[AllowAny()])
async def create_transport_route(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: RouteCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> RouteOut:
    return await sync_to_async(services.create_transport_route)(
        actor, payload, institution_id=institution_id
    )


@campus_ops_router.get("/transport/routes", guards=[AllowAny()])
async def list_transport_routes(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[RouteOut]:
    return await sync_to_async(services.list_transport_routes)(actor, institution_id=institution_id)


@campus_ops_router.post("/transport/passes", status_code=201, guards=[AllowAny()])
async def issue_transport_pass(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: PassIssueIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PassOut:
    return await sync_to_async(services.issue_transport_pass)(
        actor, payload, institution_id=institution_id
    )


@campus_ops_router.get("/transport/passes", guards=[AllowAny()])
async def list_transport_passes(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    route_id: Annotated[UUID | None, Query()] = None,
    student_user_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[PassOut]:
    return await sync_to_async(services.list_transport_passes)(
        actor,
        institution_id=institution_id,
        route_id=route_id,
        student_user_id=student_user_id,
        status=status,
    )


@campus_ops_router.post("/transport/passes/{pass_id}/cancel", guards=[AllowAny()])
async def cancel_transport_pass(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    pass_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PassOut:
    return await sync_to_async(services.cancel_transport_pass)(
        actor, pass_id, institution_id=institution_id
    )


@campus_ops_router.post("/inventory", status_code=201, guards=[AllowAny()])
async def upsert_inventory_item(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: InventoryCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> InventoryOut:
    return await sync_to_async(services.upsert_inventory_item)(
        actor, payload, institution_id=institution_id
    )


@campus_ops_router.get("/inventory", guards=[AllowAny()])
async def list_inventory_items(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    lab_name: Annotated[str | None, Query()] = None,
    low_stock_only: Annotated[bool, Query()] = False,
) -> list[InventoryOut]:
    return await sync_to_async(services.list_inventory_items)(
        actor, institution_id=institution_id, lab_name=lab_name, low_stock_only=low_stock_only
    )
