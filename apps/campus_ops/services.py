from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError
from django.db.models import F, Q
from django.utils import timezone

from apps.campus_ops.models import (
    Facility,
    FacilityBooking,
    HostelAllocation,
    HostelRoom,
    InventoryItem,
    LibraryBook,
    LibraryLoan,
    MaintenanceTicket,
    TransportPass,
    TransportRoute,
    VisitorLog,
)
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
from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.system.auth import AuthActor, resolve_target_institution


def _facility_out(f: Facility) -> FacilityOut:
    return FacilityOut(
        id=f.id,
        code=f.code,
        name=f.name,
        facility_type=f.facility_type,
        capacity=f.capacity,
        is_active=f.is_active,
    )


def _booking_out(b: FacilityBooking) -> BookingOut:
    return BookingOut(
        id=b.id,
        facility_id=b.facility_id,
        purpose=b.purpose,
        start_at=b.start_at,
        end_at=b.end_at,
        status=b.status,
    )


def _ticket_out(t: MaintenanceTicket) -> TicketOut:
    return TicketOut(
        id=t.id,
        title=t.title,
        priority=t.priority,
        status=t.status,
        facility_id=t.facility_id,
    )


def _visitor_out(v: VisitorLog) -> VisitorOut:
    return VisitorOut(
        id=v.id,
        visitor_name=v.visitor_name,
        purpose=v.purpose,
        checked_in_at=v.checked_in_at,
        checked_out_at=v.checked_out_at,
    )


def _book_out(b: LibraryBook) -> BookOut:
    return BookOut(
        id=b.id,
        isbn=b.isbn,
        title=b.title,
        author=b.author,
        total_copies=b.total_copies,
        available_copies=b.available_copies,
    )


def _loan_out(loan: LibraryLoan) -> LoanOut:
    return LoanOut(
        id=loan.id,
        book_id=loan.book_id,
        borrower_user_id=loan.borrower_user_id,
        due_date=loan.due_date,
        status=loan.status,
        fine_amount=float(loan.fine_amount),
        returned_at=loan.returned_at,
    )


def _room_out(r: HostelRoom) -> HostelRoomOut:
    return HostelRoomOut(
        id=r.id,
        hostel_name=r.hostel_name,
        room_number=r.room_number,
        capacity=r.capacity,
        occupied_count=r.occupied_count,
    )


def _alloc_out(alloc: HostelAllocation) -> HostelAllocationOut:
    return HostelAllocationOut(
        id=alloc.id,
        room_id=alloc.room_id,
        student_user_id=alloc.student_user_id,
        status=alloc.status,
        vacated_at=alloc.vacated_at,
    )


def _route_out(rt: TransportRoute) -> RouteOut:
    return RouteOut(
        id=rt.id,
        route_code=rt.route_code,
        name=rt.name,
        capacity=rt.capacity,
        occupied_seats=rt.occupied_seats,
    )


def _pass_out(tp: TransportPass) -> PassOut:
    return PassOut(
        id=tp.id,
        route_id=tp.route_id,
        student_user_id=tp.student_user_id,
        valid_until=tp.valid_until,
        status=tp.status,
    )


def _inventory_out(item: InventoryItem) -> InventoryOut:
    return InventoryOut(
        id=item.id,
        sku=item.sku,
        name=item.name,
        lab_name=item.lab_name,
        quantity_on_hand=item.quantity_on_hand,
        reorder_level=item.reorder_level,
    )


def create_facility(
    actor: AuthActor, payload: FacilityCreateIn, *, institution_id: UUID | None = None
) -> FacilityOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            f = Facility.objects.create(
                institution_id=inst_id,
                campus_id=payload.campus_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                facility_type=payload.facility_type,
                capacity=payload.capacity,
            )
            return _facility_out(f)
    except IntegrityError as exc:
        raise ConflictError("Facility code already exists") from exc


def list_facilities(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    facility_type: str | None = None,
    is_active: bool | None = None,
) -> list[FacilityOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = Facility.objects.filter(institution_id=inst_id).order_by("code")
        if facility_type is not None:
            qs = qs.filter(facility_type=facility_type)
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return [_facility_out(f) for f in qs]


def update_facility(
    actor: AuthActor,
    facility_id: UUID,
    payload: FacilityUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> FacilityOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        f = (
            Facility.objects.select_for_update()
            .filter(institution_id=inst_id, id=facility_id)
            .first()
        )
        if f is None:
            raise NotFoundError("Facility not found")
        if payload.name is not None:
            f.name = payload.name.strip()
        if payload.capacity is not None:
            f.capacity = payload.capacity
        if payload.is_active is not None:
            f.is_active = payload.is_active
        f.save(update_fields=["name", "capacity", "is_active", "updated_at"])
        return _facility_out(f)


def book_facility(
    actor: AuthActor, payload: BookingCreateIn, *, institution_id: UUID | None = None
) -> BookingOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.end_at <= payload.start_at:
        raise ValidationDomainError("end_at must be after start_at")
    with tenant_atomic(inst_id):
        fac = (
            Facility.objects.select_for_update()
            .filter(institution_id=inst_id, id=payload.facility_id, is_active=True)
            .first()
        )
        if fac is None:
            raise NotFoundError("Facility not found")
        if FacilityBooking.objects.filter(
            institution_id=inst_id,
            facility=fac,
            status=FacilityBooking.Status.CONFIRMED,
            start_at__lt=payload.end_at,
            end_at__gt=payload.start_at,
        ).exists():
            raise ConflictError("Facility already booked for this time range")
        b = FacilityBooking.objects.create(
            institution_id=inst_id,
            facility=fac,
            booked_by_user_id=actor.user_id,
            purpose=payload.purpose,
            start_at=payload.start_at,
            end_at=payload.end_at,
        )
        return _booking_out(b)


def list_bookings(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    facility_id: UUID | None = None,
    status: str | None = None,
) -> list[BookingOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = FacilityBooking.objects.filter(institution_id=inst_id).order_by("start_at")
        if facility_id is not None:
            qs = qs.filter(facility_id=facility_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_booking_out(b) for b in qs]


def cancel_booking(
    actor: AuthActor, booking_id: UUID, *, institution_id: UUID | None = None
) -> BookingOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        b = (
            FacilityBooking.objects.select_for_update()
            .filter(institution_id=inst_id, id=booking_id)
            .first()
        )
        if b is None:
            raise NotFoundError("Facility booking not found")
        if b.status == FacilityBooking.Status.CANCELLED:
            raise ConflictError("Booking is already cancelled")
        b.status = FacilityBooking.Status.CANCELLED
        b.save(update_fields=["status", "updated_at"])
        return _booking_out(b)


def create_ticket(
    actor: AuthActor, payload: TicketCreateIn, *, institution_id: UUID | None = None
) -> TicketOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        t = MaintenanceTicket.objects.create(
            institution_id=inst_id,
            facility_id=payload.facility_id,
            title=payload.title.strip(),
            description=payload.description,
            priority=payload.priority.upper(),
            reported_by_id=actor.user_id,
        )
        return _ticket_out(t)


def list_tickets(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    status: str | None = None,
    priority: str | None = None,
    facility_id: UUID | None = None,
) -> list[TicketOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = MaintenanceTicket.objects.filter(institution_id=inst_id).order_by("-created_at")
        if status is not None:
            qs = qs.filter(status=status)
        if priority is not None:
            qs = qs.filter(priority=priority.upper())
        if facility_id is not None:
            qs = qs.filter(facility_id=facility_id)
        return [_ticket_out(t) for t in qs]


def update_ticket(
    actor: AuthActor,
    ticket_id: UUID,
    payload: TicketUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> TicketOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status is not None and payload.status not in MaintenanceTicket.Status.values:
        raise ValidationDomainError(f"Invalid ticket status: {payload.status}")
    with tenant_atomic(inst_id):
        t = (
            MaintenanceTicket.objects.select_for_update()
            .filter(institution_id=inst_id, id=ticket_id)
            .first()
        )
        if t is None:
            raise NotFoundError("Maintenance ticket not found")
        if payload.priority is not None:
            t.priority = payload.priority.upper()
        if payload.status is not None:
            t.status = payload.status
            if payload.status == MaintenanceTicket.Status.RESOLVED:
                t.resolved_at = timezone.now()
        t.save(update_fields=["priority", "status", "resolved_at", "updated_at"])
        return _ticket_out(t)


def resolve_ticket(
    actor: AuthActor, ticket_id: UUID, *, institution_id: UUID | None = None
) -> TicketOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        t = MaintenanceTicket.objects.filter(institution_id=inst_id, id=ticket_id).first()
        if t is None:
            raise NotFoundError("Maintenance ticket not found")
        t.status = MaintenanceTicket.Status.RESOLVED
        t.resolved_at = timezone.now()
        t.save(update_fields=["status", "resolved_at", "updated_at"])
        return _ticket_out(t)


def checkin_visitor(
    actor: AuthActor, payload: VisitorCheckIn, *, institution_id: UUID | None = None
) -> VisitorOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        v = VisitorLog.objects.create(
            institution_id=inst_id,
            campus_id=payload.campus_id,
            visitor_name=payload.visitor_name.strip(),
            phone=payload.phone,
            purpose=payload.purpose,
            host_name=payload.host_name,
        )
        return _visitor_out(v)


def list_visitors(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    checked_out: bool | None = None,
) -> list[VisitorOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = VisitorLog.objects.filter(institution_id=inst_id).order_by("-checked_in_at")
        if checked_out is True:
            qs = qs.filter(checked_out_at__isnull=False)
        elif checked_out is False:
            qs = qs.filter(checked_out_at__isnull=True)
        return [_visitor_out(v) for v in qs]


def checkout_visitor(
    actor: AuthActor, visitor_id: UUID, *, institution_id: UUID | None = None
) -> VisitorOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        v = VisitorLog.objects.filter(institution_id=inst_id, id=visitor_id).first()
        if v is None:
            raise NotFoundError("Visitor log not found")
        v.checked_out_at = timezone.now()
        v.save(update_fields=["checked_out_at", "updated_at"])
        return _visitor_out(v)


def add_book(
    actor: AuthActor, payload: BookCreateIn, *, institution_id: UUID | None = None
) -> BookOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            b = LibraryBook.objects.create(
                institution_id=inst_id,
                isbn=payload.isbn.strip(),
                title=payload.title.strip(),
                author=payload.author,
                total_copies=payload.total_copies,
                available_copies=payload.total_copies,
            )
            return _book_out(b)
    except IntegrityError as exc:
        raise ConflictError("ISBN already exists in catalog") from exc


def list_books(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    search: str | None = None,
) -> list[BookOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = LibraryBook.objects.filter(institution_id=inst_id).order_by("title")
        if search:
            term = search.strip()
            qs = qs.filter(
                Q(title__icontains=term) | Q(isbn__icontains=term) | Q(author__icontains=term)
            )
        return [_book_out(b) for b in qs]


def issue_book(
    actor: AuthActor, payload: LoanIssueIn, *, institution_id: UUID | None = None
) -> LoanOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        book = (
            LibraryBook.objects.select_for_update()
            .filter(institution_id=inst_id, id=payload.book_id)
            .first()
        )
        if book is None:
            raise NotFoundError("Book not found")
        if book.available_copies <= 0:
            raise ConflictError("No copies available to issue")
        book.available_copies -= 1
        book.save(update_fields=["available_copies", "updated_at"])
        loan = LibraryLoan.objects.create(
            institution_id=inst_id,
            book=book,
            borrower_user_id=payload.borrower_user_id,
            due_date=payload.due_date,
        )
        return _loan_out(loan)


def list_loans(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    borrower_user_id: UUID | None = None,
    status: str | None = None,
) -> list[LoanOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = LibraryLoan.objects.filter(institution_id=inst_id).order_by("-issued_at")
        if borrower_user_id is not None:
            qs = qs.filter(borrower_user_id=borrower_user_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_loan_out(loan) for loan in qs]


def return_book(actor: AuthActor, loan_id: UUID, *, institution_id: UUID | None = None) -> LoanOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        loan = (
            LibraryLoan.objects.select_for_update(of=("self",))
            .select_related("book")
            .filter(institution_id=inst_id, id=loan_id)
            .first()
        )
        if loan is None:
            raise NotFoundError("Library loan not found")
        if loan.status == LibraryLoan.Status.RETURNED:
            raise ConflictError("Book already returned")
        today = timezone.localdate()
        overdue_days = max(0, (today - loan.due_date).days)
        loan.fine_amount = Decimal(overdue_days) * Decimal("5.00")
        loan.status = LibraryLoan.Status.RETURNED
        loan.returned_at = timezone.now()
        loan.save(update_fields=["status", "returned_at", "fine_amount", "updated_at"])
        LibraryBook.objects.filter(id=loan.book_id).update(
            available_copies=loan.book.available_copies + 1
        )
        return _loan_out(loan)


def create_hostel_room(
    actor: AuthActor, payload: HostelRoomCreateIn, *, institution_id: UUID | None = None
) -> HostelRoomOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            r = HostelRoom.objects.create(
                institution_id=inst_id,
                hostel_name=payload.hostel_name.strip(),
                room_number=payload.room_number.strip(),
                capacity=payload.capacity,
            )
            return _room_out(r)
    except IntegrityError as exc:
        raise ConflictError("Hostel room already exists") from exc


def list_hostel_rooms(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    hostel_name: str | None = None,
    available_only: bool = False,
) -> list[HostelRoomOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = HostelRoom.objects.filter(institution_id=inst_id).order_by(
            "hostel_name", "room_number"
        )
        if hostel_name is not None:
            qs = qs.filter(hostel_name__iexact=hostel_name.strip())
        if available_only:
            qs = qs.filter(occupied_count__lt=F("capacity"))
        return [_room_out(r) for r in qs]


def allocate_hostel_room(
    actor: AuthActor, payload: HostelAllocateIn, *, institution_id: UUID | None = None
) -> HostelAllocationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        room = (
            HostelRoom.objects.select_for_update()
            .filter(institution_id=inst_id, id=payload.room_id)
            .first()
        )
        if room is None:
            raise NotFoundError("Hostel room not found")
        if room.occupied_count >= room.capacity:
            raise ConflictError("Hostel room is at full capacity")
        room.occupied_count += 1
        room.save(update_fields=["occupied_count", "updated_at"])
        alloc = HostelAllocation.objects.create(
            institution_id=inst_id,
            room=room,
            student_user_id=payload.student_user_id,
        )
        return _alloc_out(alloc)


def list_hostel_allocations(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    student_user_id: UUID | None = None,
    status: str | None = None,
) -> list[HostelAllocationOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = HostelAllocation.objects.filter(institution_id=inst_id).order_by("-allocated_at")
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_alloc_out(a) for a in qs]


def vacate_hostel_allocation(
    actor: AuthActor, alloc_id: UUID, *, institution_id: UUID | None = None
) -> HostelAllocationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        alloc = (
            HostelAllocation.objects.select_for_update(of=("self",))
            .select_related("room")
            .filter(institution_id=inst_id, id=alloc_id)
            .first()
        )
        if alloc is None:
            raise NotFoundError("Hostel allocation not found")
        if alloc.status == HostelAllocation.Status.VACATED:
            raise ConflictError("Hostel allocation already vacated")
        alloc.status = HostelAllocation.Status.VACATED
        alloc.vacated_at = timezone.now()
        alloc.save(update_fields=["status", "vacated_at", "updated_at"])
        room = HostelRoom.objects.select_for_update().get(id=alloc.room_id)
        room.occupied_count = max(0, room.occupied_count - 1)
        room.save(update_fields=["occupied_count", "updated_at"])
        return _alloc_out(alloc)


def create_transport_route(
    actor: AuthActor, payload: RouteCreateIn, *, institution_id: UUID | None = None
) -> RouteOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            rt = TransportRoute.objects.create(
                institution_id=inst_id,
                route_code=payload.route_code.strip().upper(),
                name=payload.name.strip(),
                vehicle_number=payload.vehicle_number,
                capacity=payload.capacity,
            )
            return _route_out(rt)
    except IntegrityError as exc:
        raise ConflictError("Transport route code already exists") from exc


def list_transport_routes(
    actor: AuthActor, *, institution_id: UUID | None = None
) -> list[RouteOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        return [
            _route_out(rt)
            for rt in TransportRoute.objects.filter(institution_id=inst_id).order_by("route_code")
        ]


def issue_transport_pass(
    actor: AuthActor, payload: PassIssueIn, *, institution_id: UUID | None = None
) -> PassOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        rt = (
            TransportRoute.objects.select_for_update()
            .filter(institution_id=inst_id, id=payload.route_id)
            .first()
        )
        if rt is None:
            raise NotFoundError("Transport route not found")
        if rt.occupied_seats >= rt.capacity:
            raise ConflictError("Transport route has no available seats")
        rt.occupied_seats += 1
        rt.save(update_fields=["occupied_seats", "updated_at"])
        tp = TransportPass.objects.create(
            institution_id=inst_id,
            route=rt,
            student_user_id=payload.student_user_id,
            valid_until=payload.valid_until,
        )
        return _pass_out(tp)


def list_transport_passes(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    route_id: UUID | None = None,
    student_user_id: UUID | None = None,
    status: str | None = None,
) -> list[PassOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = TransportPass.objects.filter(institution_id=inst_id).order_by("-created_at")
        if route_id is not None:
            qs = qs.filter(route_id=route_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_pass_out(p) for p in qs]


def cancel_transport_pass(
    actor: AuthActor, pass_id: UUID, *, institution_id: UUID | None = None
) -> PassOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        tp = (
            TransportPass.objects.select_for_update(of=("self",))
            .select_related("route")
            .filter(institution_id=inst_id, id=pass_id)
            .first()
        )
        if tp is None:
            raise NotFoundError("Transport pass not found")
        if tp.status == "CANCELLED":
            raise ConflictError("Transport pass already cancelled")
        tp.status = "CANCELLED"
        tp.save(update_fields=["status", "updated_at"])
        rt = TransportRoute.objects.select_for_update().get(id=tp.route_id)
        rt.occupied_seats = max(0, rt.occupied_seats - 1)
        rt.save(update_fields=["occupied_seats", "updated_at"])
        return _pass_out(tp)


def upsert_inventory_item(
    actor: AuthActor, payload: InventoryCreateIn, *, institution_id: UUID | None = None
) -> InventoryOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        item, _ = InventoryItem.objects.update_or_create(
            institution_id=inst_id,
            sku=payload.sku.strip().upper(),
            defaults={
                "name": payload.name.strip(),
                "lab_name": payload.lab_name,
                "quantity_on_hand": payload.quantity_on_hand,
                "reorder_level": payload.reorder_level,
            },
        )
        return _inventory_out(item)


def list_inventory_items(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    lab_name: str | None = None,
    low_stock_only: bool = False,
) -> list[InventoryOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = InventoryItem.objects.filter(institution_id=inst_id).order_by("sku")
        if lab_name is not None:
            qs = qs.filter(lab_name__iexact=lab_name.strip())
        if low_stock_only:
            qs = qs.filter(quantity_on_hand__lte=F("reorder_level"))
        return [_inventory_out(i) for i in qs]
