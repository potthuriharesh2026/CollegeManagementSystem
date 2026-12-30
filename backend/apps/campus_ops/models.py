from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class Facility(TenantScopedModel):
    """Campus building, auditorium, lab, or sports facility."""

    campus_id = models.UUIDField(null=True, blank=True)
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=128)
    facility_type = models.CharField(max_length=32, default="AUDITORIUM")
    capacity = models.PositiveIntegerField(default=50)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "ops_facility"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_ops_fac_inst_code")
        ]


class FacilityBooking(TenantScopedModel):
    """Time-bound booking for a campus facility."""

    class Status(models.TextChoices):
        CONFIRMED = "CONFIRMED", "Confirmed"
        CANCELLED = "CANCELLED", "Cancelled"

    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="bookings")
    booked_by_user_id = models.UUIDField(null=True, blank=True)
    purpose = models.CharField(max_length=255)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.CONFIRMED)

    class Meta:
        db_table = "ops_facility_booking"


class MaintenanceTicket(TenantScopedModel):
    """Infrastructure/lab maintenance work order."""

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        RESOLVED = "RESOLVED", "Resolved"

    facility = models.ForeignKey(
        Facility, on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets"
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    priority = models.CharField(max_length=16, default="MEDIUM")
    reported_by_id = models.UUIDField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "ops_maintenance_ticket"


class VisitorLog(TenantScopedModel):
    """Campus gate security visitor entry/exit log."""

    campus_id = models.UUIDField(null=True, blank=True)
    visitor_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=32, blank=True, default="")
    purpose = models.CharField(max_length=255)
    host_name = models.CharField(max_length=128, blank=True, default="")
    checked_in_at = models.DateTimeField(auto_now_add=True)
    checked_out_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "ops_visitor_log"


class LibraryBook(TenantScopedModel):
    """Library catalog book stock."""

    class BookType(models.TextChoices):
        TEXTBOOK = "TEXTBOOK", "Textbook"
        REFERENCE = "REFERENCE", "Reference"
        JOURNAL = "JOURNAL", "Journal"
        PERIODICAL = "PERIODICAL", "Periodical"
        FICTION = "FICTION", "Fiction"

    isbn = models.CharField(max_length=32)
    title = models.CharField(max_length=255)
    author = models.CharField(max_length=255, blank=True, default="")
    publisher = models.CharField(max_length=255, blank=True, default="")
    edition = models.CharField(max_length=64, blank=True, default="")
    publication_year = models.PositiveSmallIntegerField(null=True, blank=True)
    category = models.CharField(max_length=64, default="General")
    department_id = models.UUIDField(null=True, blank=True, db_index=True)
    book_type = models.CharField(max_length=24, choices=BookType.choices, default=BookType.TEXTBOOK)
    shelf_location = models.CharField(max_length=64, blank=True, default="")
    description = models.TextField(blank=True, default="")
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)
    is_archived = models.BooleanField(default=False)

    class Meta:
        db_table = "ops_library_book"
        constraints = [
            models.UniqueConstraint(fields=["institution", "isbn"], name="uq_ops_book_inst_isbn")
        ]


class LibraryPolicy(TenantScopedModel):
    """Institution-level configurable library circulation and fine policy."""

    loan_days = models.PositiveSmallIntegerField(default=14)
    max_books_student = models.PositiveSmallIntegerField(default=5)
    max_books_faculty = models.PositiveSmallIntegerField(default=10)
    max_renewals = models.PositiveSmallIntegerField(default=2)
    fine_per_day = models.DecimalField(max_digits=8, decimal_places=2, default=5)
    grace_days = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "ops_library_policy"
        constraints = [
            models.UniqueConstraint(fields=["institution"], name="uq_ops_lib_policy_inst")
        ]


class LibraryBookCopy(TenantScopedModel):
    """Individual physical copy of a library title identified by accession number."""

    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        ISSUED = "ISSUED", "Issued"
        DAMAGED = "DAMAGED", "Damaged"
        LOST = "LOST", "Lost"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    book = models.ForeignKey(LibraryBook, on_delete=models.PROTECT, related_name="copies")
    accession_number = models.CharField(max_length=64)
    shelf_location = models.CharField(max_length=64, blank=True, default="")
    condition = models.CharField(max_length=32, default="Good")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.AVAILABLE)

    class Meta:
        db_table = "ops_library_book_copy"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "accession_number"], name="uq_ops_book_copy_inst_acc"
            )
        ]


class LibraryLoan(TenantScopedModel):
    """Book circulation loan record."""

    class Status(models.TextChoices):
        ISSUED = "ISSUED", "Issued"
        RETURNED = "RETURNED", "Returned"

    book = models.ForeignKey(LibraryBook, on_delete=models.PROTECT, related_name="loans")
    copy = models.ForeignKey(
        LibraryBookCopy, on_delete=models.SET_NULL, null=True, blank=True, related_name="loans"
    )
    borrower_user_id = models.UUIDField(db_index=True)
    issued_at = models.DateTimeField(auto_now_add=True)
    due_date = models.DateField()
    returned_at = models.DateTimeField(null=True, blank=True)
    return_condition = models.CharField(max_length=32, blank=True, default="")
    renewal_count = models.PositiveSmallIntegerField(default=0)
    fine_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    remarks = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ISSUED)

    class Meta:
        db_table = "ops_library_loan"


class LibraryRenewal(TenantScopedModel):
    """Loan renewal request and librarian decision history."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    loan = models.ForeignKey(LibraryLoan, on_delete=models.PROTECT, related_name="renewals")
    requested_by_user_id = models.UUIDField(db_index=True)
    requested_due_date = models.DateField(null=True, blank=True)
    new_due_date = models.DateField(null=True, blank=True)
    reason = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    decided_by_user_id = models.UUIDField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_remarks = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "ops_library_renewal"


class LibraryReservation(TenantScopedModel):
    """Book reservation queue for unavailable titles."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        READY = "READY", "Ready for Collection"
        FULFILLED = "FULFILLED", "Fulfilled"
        CANCELLED = "CANCELLED", "Cancelled"

    book = models.ForeignKey(LibraryBook, on_delete=models.PROTECT, related_name="reservations")
    member_user_id = models.UUIDField(db_index=True)
    queue_position = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    expires_at = models.DateTimeField(null=True, blank=True)
    fulfilled_at = models.DateTimeField(null=True, blank=True)
    remarks = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "ops_library_reservation"


class LibraryFine(TenantScopedModel):
    """Relational library fine record linked to loan and optional Finance invoice."""

    class FineType(models.TextChoices):
        LATE_RETURN = "LATE_RETURN", "Late Return"
        DAMAGED = "DAMAGED", "Damaged Book"
        LOST = "LOST", "Lost Book"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PARTIAL = "PARTIAL", "Partially Paid"
        PAID = "PAID", "Paid"
        WAIVED = "WAIVED", "Waived"

    loan = models.ForeignKey(
        LibraryLoan, on_delete=models.SET_NULL, null=True, blank=True, related_name="fines"
    )
    member_user_id = models.UUIDField(db_index=True)
    fine_type = models.CharField(
        max_length=20, choices=FineType.choices, default=FineType.LATE_RETURN
    )
    assessed_amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    waived_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    outstanding_amount = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=255, blank=True, default="")
    remarks = models.TextField(blank=True, default="")
    finance_invoice_id = models.UUIDField(null=True, blank=True, db_index=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    assessed_by_user_id = models.UUIDField(null=True, blank=True)
    assessed_at = models.DateTimeField(auto_now_add=True)
    waived_by_user_id = models.UUIDField(null=True, blank=True)
    waived_reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "ops_library_fine"


class LibraryNoDues(TenantScopedModel):
    """Library no-dues clearance request synced with GraduationClearance."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CLEARED = "CLEARED", "Cleared"
        REJECTED = "REJECTED", "Rejected"
        CORRECTION_REQUIRED = "CORRECTION_REQUIRED", "Correction Required"

    student_user_id = models.UUIDField(db_index=True)
    reason = models.CharField(max_length=128, default="Graduation Clearance")
    remarks = models.TextField(blank=True, default="")
    active_loans_count = models.PositiveIntegerField(default=0)
    overdue_loans_count = models.PositiveIntegerField(default=0)
    unpaid_fines_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    decided_by_user_id = models.UUIDField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_remarks = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "ops_library_no_dues"


class LibraryDigitalResource(TenantScopedModel):
    """Digital library resource (e-book, journal link, repository item)."""

    title = models.CharField(max_length=255)
    author = models.CharField(max_length=255, blank=True, default="")
    publisher = models.CharField(max_length=255, blank=True, default="")
    category = models.CharField(max_length=64, default="E-Book")
    resource_url = models.URLField(max_length=500)
    access_scope = models.CharField(max_length=64, default="All Members")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "ops_library_digital_resource"


class HostelRoom(TenantScopedModel):
    """Hostel room inventory and occupancy."""

    hostel_name = models.CharField(max_length=128)
    room_number = models.CharField(max_length=32)
    capacity = models.PositiveSmallIntegerField(default=2)
    occupied_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "ops_hostel_room"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "hostel_name", "room_number"],
                name="uq_ops_hostel_inst_name_room",
            )
        ]


class HostelAllocation(TenantScopedModel):
    """Student hostel room allocation."""

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        VACATED = "VACATED", "Vacated"

    room = models.ForeignKey(HostelRoom, on_delete=models.PROTECT, related_name="allocations")
    student_user_id = models.UUIDField(db_index=True)
    allocated_at = models.DateTimeField(auto_now_add=True)
    vacated_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        db_table = "ops_hostel_allocation"


class TransportRoute(TenantScopedModel):
    """College bus/shuttle transport route."""

    route_code = models.CharField(max_length=32)
    name = models.CharField(max_length=128)
    vehicle_number = models.CharField(max_length=32, blank=True, default="")
    capacity = models.PositiveSmallIntegerField(default=40)
    occupied_seats = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "ops_transport_route"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "route_code"], name="uq_ops_route_inst_code"
            )
        ]


class TransportPass(TenantScopedModel):
    """Student/staff transport pass."""

    route = models.ForeignKey(TransportRoute, on_delete=models.PROTECT, related_name="passes")
    student_user_id = models.UUIDField(db_index=True)
    valid_until = models.DateField()
    status = models.CharField(max_length=16, default="ACTIVE")

    class Meta:
        db_table = "ops_transport_pass"


class InventoryItem(TenantScopedModel):
    """Lab equipment and general campus inventory item."""

    sku = models.CharField(max_length=64)
    name = models.CharField(max_length=255)
    lab_name = models.CharField(max_length=128, blank=True, default="")
    quantity_on_hand = models.IntegerField(default=0)
    reorder_level = models.IntegerField(default=5)

    class Meta:
        db_table = "ops_inventory_item"
        constraints = [
            models.UniqueConstraint(fields=["institution", "sku"], name="uq_ops_inv_inst_sku")
        ]


class PurchaseOrder(TenantScopedModel):
    """Procurement purchase order issued to a vendor."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        APPROVED = "APPROVED", "Approved"
        RECEIVED = "RECEIVED", "Received"
        CANCELLED = "CANCELLED", "Cancelled"

    po_number = models.CharField(max_length=64)
    vendor_id = models.UUIDField(db_index=True)
    department_id = models.UUIDField(null=True, blank=True)
    items = models.JSONField(default=list)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    approved_by_id = models.UUIDField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "ops_purchase_order"
        constraints = [
            models.UniqueConstraint(fields=["institution", "po_number"], name="uq_ops_po_inst_num")
        ]


class Asset(TenantScopedModel):
    """Fixed institutional asset lifecycle tracker."""

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        IN_MAINTENANCE = "IN_MAINTENANCE", "In Maintenance"
        DISPOSED = "DISPOSED", "Disposed"

    asset_tag = models.CharField(max_length=64)
    name = models.CharField(max_length=255)
    category = models.CharField(max_length=64, default="EQUIPMENT")
    department_id = models.UUIDField(null=True, blank=True)
    custodian_user_id = models.UUIDField(null=True, blank=True, db_index=True)
    purchase_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    purchase_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        db_table = "ops_asset"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "asset_tag"], name="uq_ops_asset_inst_tag"
            )
        ]


class Laboratory(TenantScopedModel):
    """Dedicated academic/research laboratory resource and booking metadata."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    department_id = models.UUIDField(null=True, blank=True)
    facility_id = models.UUIDField(null=True, blank=True)
    capacity = models.PositiveSmallIntegerField(default=30)
    incharge_user_id = models.UUIDField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "ops_laboratory"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_ops_lab_inst_code")
        ]
