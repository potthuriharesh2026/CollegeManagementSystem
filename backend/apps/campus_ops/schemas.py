from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

import msgspec


class FacilityCreateIn(msgspec.Struct):
    code: str
    name: str
    facility_type: str = "AUDITORIUM"
    capacity: int = 50
    campus_id: UUID | None = None


class FacilityUpdateIn(msgspec.Struct):
    name: str | None = None
    capacity: int | None = None
    is_active: bool | None = None


class FacilityOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    facility_type: str
    capacity: int
    is_active: bool = True


class BookingCreateIn(msgspec.Struct):
    facility_id: UUID
    purpose: str
    start_at: datetime
    end_at: datetime


class BookingOut(msgspec.Struct):
    id: UUID
    facility_id: UUID
    purpose: str
    start_at: datetime
    end_at: datetime
    status: str


class TicketCreateIn(msgspec.Struct):
    title: str
    description: str = ""
    priority: str = "MEDIUM"
    facility_id: UUID | None = None


class TicketUpdateIn(msgspec.Struct):
    status: str | None = None
    priority: str | None = None


class TicketOut(msgspec.Struct):
    id: UUID
    title: str
    priority: str
    status: str
    facility_id: UUID | None = None


class VisitorCheckIn(msgspec.Struct):
    visitor_name: str
    purpose: str
    phone: str = ""
    host_name: str = ""
    campus_id: UUID | None = None


class VisitorOut(msgspec.Struct):
    id: UUID
    visitor_name: str
    purpose: str
    checked_in_at: datetime
    checked_out_at: datetime | None


class BookCreateIn(msgspec.Struct):
    isbn: str
    title: str
    author: str = ""
    total_copies: int = 1


class BookOut(msgspec.Struct):
    id: UUID
    isbn: str
    title: str
    author: str
    total_copies: int
    available_copies: int


class LoanIssueIn(msgspec.Struct):
    book_id: UUID
    borrower_user_id: UUID
    due_date: date


class LoanOut(msgspec.Struct):
    id: UUID
    book_id: UUID
    borrower_user_id: UUID
    due_date: date
    status: str
    fine_amount: float = 0.0
    returned_at: datetime | None = None


class HostelRoomCreateIn(msgspec.Struct):
    hostel_name: str
    room_number: str
    capacity: int = 2


class HostelRoomOut(msgspec.Struct):
    id: UUID
    hostel_name: str
    room_number: str
    capacity: int
    occupied_count: int


class HostelAllocateIn(msgspec.Struct):
    room_id: UUID
    student_user_id: UUID


class HostelAllocationOut(msgspec.Struct):
    id: UUID
    room_id: UUID
    student_user_id: UUID
    status: str
    vacated_at: datetime | None = None


class RouteCreateIn(msgspec.Struct):
    route_code: str
    name: str
    vehicle_number: str = ""
    capacity: int = 40


class RouteOut(msgspec.Struct):
    id: UUID
    route_code: str
    name: str
    capacity: int
    occupied_seats: int


class PassIssueIn(msgspec.Struct):
    route_id: UUID
    student_user_id: UUID
    valid_until: date


class PassOut(msgspec.Struct):
    id: UUID
    route_id: UUID
    student_user_id: UUID
    valid_until: date
    status: str


class InventoryCreateIn(msgspec.Struct):
    sku: str
    name: str
    lab_name: str = ""
    quantity_on_hand: int = 0
    reorder_level: int = 5


class InventoryOut(msgspec.Struct):
    id: UUID
    sku: str
    name: str
    lab_name: str
    quantity_on_hand: int
    reorder_level: int
