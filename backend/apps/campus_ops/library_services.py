"""Shared library business services reused by /api/v1, /api/library, and OrmPortalProvider.

All functions execute inside `tenant_atomic(inst_id)` so PostgreSQL RLS stays active.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import IntegrityError
from django.db.models import F, Q, Sum
from django.utils import timezone

from apps.campus_ops.models import (
    LibraryBook,
    LibraryBookCopy,
    LibraryDigitalResource,
    LibraryFine,
    LibraryLoan,
    LibraryNoDues,
    LibraryPolicy,
    LibraryRenewal,
    LibraryReservation,
)
from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.graduation.models import GraduationClearance


def get_policy(inst_id: UUID) -> LibraryPolicy:
    """Return the institution's library policy, creating defaults if missing."""
    policy, _ = LibraryPolicy.objects.get_or_create(institution_id=inst_id)
    return policy


def _generate_accession_number(inst_id: UUID, isbn: str, seq: int) -> str:
    clean = "".join(ch for ch in isbn.upper() if ch.isalnum())[-6:] or "BOOK"
    candidate = f"ACC-{clean}-{seq:03d}"
    while LibraryBookCopy.objects.filter(
        institution_id=inst_id, accession_number=candidate
    ).exists():
        seq += 1
        candidate = f"ACC-{clean}-{seq:03d}"
    return candidate


def _recalc_book_counts(book: LibraryBook) -> None:
    copies = LibraryBookCopy.objects.filter(book_id=book.id)
    if copies.exists():
        total = copies.exclude(status=LibraryBookCopy.Status.WITHDRAWN).count()
        avail = copies.filter(status=LibraryBookCopy.Status.AVAILABLE).count()
        book.total_copies = total
        book.available_copies = avail
        book.save(update_fields=["total_copies", "available_copies", "updated_at"])


def create_book(
    inst_id: UUID,
    *,
    isbn: str,
    title: str,
    author: str = "",
    publisher: str = "",
    edition: str = "",
    publication_year: int | None = None,
    category: str = "General",
    department_id: UUID | None = None,
    book_type: str = LibraryBook.BookType.TEXTBOOK,
    shelf_location: str = "",
    description: str = "",
    total_copies: int = 1,
) -> LibraryBook:
    """Create a catalogue title and generate unique physical copy records."""
    if not title.strip():
        raise ValidationDomainError("Book title is required.")
    if total_copies < 1:
        raise ValidationDomainError("Total copies must be at least 1.")
    clean_isbn = isbn.strip() or f"ISBN-{uuid.uuid4().hex[:10].upper()}"
    valid_type = (
        book_type
        if book_type in LibraryBook.BookType.values
        else LibraryBook.BookType.TEXTBOOK
    )
    try:
        with tenant_atomic(inst_id):
            book = LibraryBook.objects.create(
                institution_id=inst_id,
                isbn=clean_isbn,
                title=title.strip(),
                author=author.strip(),
                publisher=publisher.strip(),
                edition=edition.strip(),
                publication_year=publication_year,
                category=(category or "General").strip(),
                department_id=department_id,
                book_type=valid_type,
                shelf_location=shelf_location.strip(),
                description=description.strip(),
                total_copies=total_copies,
                available_copies=total_copies,
            )
            for idx in range(1, total_copies + 1):
                LibraryBookCopy.objects.create(
                    institution_id=inst_id,
                    book=book,
                    accession_number=_generate_accession_number(inst_id, clean_isbn, idx),
                    shelf_location=book.shelf_location,
                )
            return book
    except IntegrityError as exc:
        raise ConflictError("ISBN already exists in catalog.") from exc


def update_book(
    inst_id: UUID,
    book_id: UUID,
    *,
    title: str | None = None,
    author: str | None = None,
    publisher: str | None = None,
    edition: str | None = None,
    category: str | None = None,
    shelf_location: str | None = None,
    description: str | None = None,
    is_archived: bool | None = None,
) -> LibraryBook:
    """Update catalogue metadata or archive a title without deleting loan history."""
    with tenant_atomic(inst_id):
        book = (
            LibraryBook.objects.select_for_update()
            .filter(institution_id=inst_id, id=book_id)
            .first()
        )
        if book is None:
            raise NotFoundError("Book not found.")
        update_fields = ["updated_at"]
        for field_name, val in (
            ("title", title),
            ("author", author),
            ("publisher", publisher),
            ("edition", edition),
            ("category", category),
            ("shelf_location", shelf_location),
            ("description", description),
        ):
            if val is not None:
                setattr(book, field_name, val.strip())
                update_fields.append(field_name)
        if is_archived is not None:
            book.is_archived = is_archived
            update_fields.append("is_archived")
        book.save(update_fields=update_fields)
        return book


def add_copies(
    inst_id: UUID,
    book_id: UUID,
    *,
    count: int = 1,
    shelf_location: str = "",
) -> list[LibraryBookCopy]:
    """Add new physical copies to an existing catalogue title."""
    if count < 1:
        raise ValidationDomainError("Copy count must be at least 1.")
    with tenant_atomic(inst_id):
        book = (
            LibraryBook.objects.select_for_update()
            .filter(institution_id=inst_id, id=book_id)
            .first()
        )
        if book is None:
            raise NotFoundError("Book not found.")
        existing = LibraryBookCopy.objects.filter(book_id=book.id).count()
        created: list[LibraryBookCopy] = []
        loc = shelf_location.strip() or book.shelf_location
        for offset in range(1, count + 1):
            created.append(
                LibraryBookCopy.objects.create(
                    institution_id=inst_id,
                    book=book,
                    accession_number=_generate_accession_number(
                        inst_id, book.isbn, existing + offset
                    ),
                    shelf_location=loc,
                )
            )
        _recalc_book_counts(book)
        return created


def update_copy_status(
    inst_id: UUID,
    copy_id: UUID,
    *,
    status: str,
    condition: str | None = None,
) -> LibraryBookCopy:
    """Update physical copy status (e.g. DAMAGED/LOST/WITHDRAWN/AVAILABLE)."""
    if status not in LibraryBookCopy.Status.values:
        raise ValidationDomainError(f"Invalid copy status: {status}")
    with tenant_atomic(inst_id):
        copy = (
            LibraryBookCopy.objects.select_for_update(of=("self",))
            .select_related("book")
            .filter(institution_id=inst_id, id=copy_id)
            .first()
        )
        if copy is None:
            raise NotFoundError("Book copy not found.")
        if copy.status == LibraryBookCopy.Status.ISSUED and status != LibraryBookCopy.Status.ISSUED:
            raise ConflictError("Return the active loan before changing this copy's status.")
        copy.status = status
        update_fields = ["status", "updated_at"]
        if condition is not None:
            copy.condition = condition.strip()
            update_fields.append("condition")
        copy.save(update_fields=update_fields)
        _recalc_book_counts(copy.book)
        return copy


def issue_book_loan(
    inst_id: UUID,
    *,
    book_id: UUID,
    borrower_user_id: UUID,
    due_date: date | None = None,
    accession_number: str = "",
    max_books_limit: int | None = None,
    remarks: str = "",
) -> LibraryLoan:
    """Issue an available physical copy to a member in a single locked transaction."""
    with tenant_atomic(inst_id):
        policy = get_policy(inst_id)
        limit = max_books_limit if max_books_limit is not None else policy.max_books_student
        active_loans = LibraryLoan.objects.filter(
            institution_id=inst_id,
            borrower_user_id=borrower_user_id,
            status=LibraryLoan.Status.ISSUED,
        ).count()
        if active_loans >= limit:
            raise ConflictError(f"Borrowing limit reached ({active_loans}/{limit} active books).")

        book = (
            LibraryBook.objects.select_for_update()
            .filter(institution_id=inst_id, id=book_id, is_archived=False)
            .first()
        )
        if book is None:
            raise NotFoundError("Book not found or archived.")

        copy: LibraryBookCopy | None = None
        if accession_number.strip():
            copy = (
                LibraryBookCopy.objects.select_for_update()
                .filter(
                    institution_id=inst_id,
                    book=book,
                    accession_number__iexact=accession_number.strip(),
                )
                .first()
            )
            if copy is None:
                raise NotFoundError("Accession number not found for this title.")
            if copy.status != LibraryBookCopy.Status.AVAILABLE:
                raise ConflictError("Selected physical copy is not available.")
        else:
            copy = (
                LibraryBookCopy.objects.select_for_update()
                .filter(institution_id=inst_id, book=book, status=LibraryBookCopy.Status.AVAILABLE)
                .order_by("accession_number")
                .first()
            )

        if copy is None and book.available_copies <= 0:
            raise ConflictError("No copies available to issue.")

        resolved_due = due_date or (timezone.localdate() + timedelta(days=policy.loan_days))
        loan = LibraryLoan.objects.create(
            institution_id=inst_id,
            book=book,
            copy=copy,
            borrower_user_id=borrower_user_id,
            due_date=resolved_due,
            remarks=remarks.strip(),
        )
        if copy is not None:
            copy.status = LibraryBookCopy.Status.ISSUED
            copy.save(update_fields=["status", "updated_at"])
        book.available_copies = max(0, book.available_copies - 1)
        book.save(update_fields=["available_copies", "updated_at"])
        return loan


def return_book_loan(
    inst_id: UUID,
    loan_id: UUID,
    *,
    expected_member_id: UUID | None = None,
    return_condition: str = "Good",
    assessed_by_user_id: UUID | None = None,
) -> tuple[LibraryLoan, LibraryFine | None]:
    """Return an active loan with strict borrower verification and policy-based fine."""
    with tenant_atomic(inst_id):
        loan = (
            LibraryLoan.objects.select_for_update(of=("self",))
            .select_related("book", "copy")
            .filter(institution_id=inst_id, id=loan_id)
            .first()
        )
        if loan is None:
            raise NotFoundError("Library loan not found.")
        if expected_member_id is not None and loan.borrower_user_id != expected_member_id:
            raise ValidationDomainError("Loan does not belong to the specified member.")
        if loan.status == LibraryLoan.Status.RETURNED:
            raise ConflictError("Book already returned.")

        policy = get_policy(inst_id)
        today = timezone.localdate()
        raw_overdue = max(0, (today - loan.due_date).days)
        chargeable_days = max(0, raw_overdue - policy.grace_days)
        fine_amount = (Decimal(chargeable_days) * policy.fine_per_day).quantize(Decimal("0.01"))

        loan.status = LibraryLoan.Status.RETURNED
        loan.returned_at = timezone.now()
        loan.return_condition = return_condition.strip() or "Good"
        loan.fine_amount = fine_amount
        loan.save(
            update_fields=["status", "returned_at", "return_condition", "fine_amount", "updated_at"]
        )

        cond_upper = loan.return_condition.upper()
        if loan.copy is not None:
            if cond_upper == "LOST":
                loan.copy.status = LibraryBookCopy.Status.LOST
            elif cond_upper == "DAMAGED":
                loan.copy.status = LibraryBookCopy.Status.DAMAGED
            else:
                loan.copy.status = LibraryBookCopy.Status.AVAILABLE
            loan.copy.condition = loan.return_condition
            loan.copy.save(update_fields=["status", "condition", "updated_at"])
            _recalc_book_counts(loan.book)
        elif cond_upper not in {"LOST", "DAMAGED"}:
            LibraryBook.objects.filter(id=loan.book_id).update(
                available_copies=F("available_copies") + 1
            )

        fine_record: LibraryFine | None = None
        if fine_amount > 0:
            fine_record = LibraryFine.objects.create(
                institution_id=inst_id,
                loan=loan,
                member_user_id=loan.borrower_user_id,
                fine_type=LibraryFine.FineType.LATE_RETURN,
                assessed_amount=fine_amount,
                outstanding_amount=fine_amount,
                reason=f"Overdue by {raw_overdue} day(s) ({chargeable_days} chargeable).",
                assessed_by_user_id=assessed_by_user_id,
            )

        if cond_upper not in {"LOST", "DAMAGED"}:
            next_res = (
                LibraryReservation.objects.filter(
                    institution_id=inst_id,
                    book_id=loan.book_id,
                    status=LibraryReservation.Status.PENDING,
                )
                .order_by("queue_position", "created_at")
                .first()
            )
            if next_res is not None:
                next_res.status = LibraryReservation.Status.READY
                next_res.expires_at = timezone.now() + timedelta(days=3)
                next_res.save(update_fields=["status", "expires_at", "updated_at"])

        return loan, fine_record


def decide_renewal(
    inst_id: UUID,
    renewal_id: UUID,
    *,
    decision: str,
    decided_by_user_id: UUID,
    remarks: str = "",
) -> LibraryRenewal:
    """Approve or reject a loan renewal request under policy and reservation checks."""
    norm = decision.strip().upper()
    if norm not in {LibraryRenewal.Status.APPROVED, LibraryRenewal.Status.REJECTED}:
        raise ValidationDomainError("Decision must be APPROVED or REJECTED.")
    with tenant_atomic(inst_id):
        req = (
            LibraryRenewal.objects.select_for_update(of=("self",))
            .select_related("loan")
            .filter(institution_id=inst_id, id=renewal_id)
            .first()
        )
        if req is None:
            raise NotFoundError("Renewal request not found.")
        if req.status != LibraryRenewal.Status.PENDING:
            raise ConflictError("Renewal request has already been decided.")

        if norm == LibraryRenewal.Status.APPROVED:
            policy = get_policy(inst_id)
            if req.loan.status != LibraryLoan.Status.ISSUED:
                raise ConflictError("Cannot renew a returned loan.")
            if req.loan.renewal_count >= policy.max_renewals:
                raise ConflictError(f"Maximum renewals ({policy.max_renewals}) reached.")
            has_queue = LibraryReservation.objects.filter(
                institution_id=inst_id,
                book_id=req.loan.book_id,
                status__in=[
                    LibraryReservation.Status.PENDING,
                    LibraryReservation.Status.READY,
                ],
            ).exists()
            if has_queue:
                raise ConflictError("Book has pending reservations; cannot renew.")
            new_due = req.requested_due_date or (
                max(req.loan.due_date, timezone.localdate()) + timedelta(days=policy.loan_days)
            )
            req.new_due_date = new_due
            req.loan.due_date = new_due
            req.loan.renewal_count += 1
            req.loan.save(update_fields=["due_date", "renewal_count", "updated_at"])

        req.status = norm
        req.decided_by_user_id = decided_by_user_id
        req.decided_at = timezone.now()
        req.decision_remarks = remarks.strip()
        req.save(
            update_fields=[
                "status",
                "new_due_date",
                "decided_by_user_id",
                "decided_at",
                "decision_remarks",
                "updated_at",
            ]
        )
        return req


def create_reservation(
    inst_id: UUID,
    *,
    book_id: UUID,
    member_user_id: UUID,
    remarks: str = "",
) -> LibraryReservation:
    """Place a member into the reservation queue for a book title."""
    with tenant_atomic(inst_id):
        book = LibraryBook.objects.filter(institution_id=inst_id, id=book_id).first()
        if book is None:
            raise NotFoundError("Book not found.")
        dup = LibraryReservation.objects.filter(
            institution_id=inst_id,
            book=book,
            member_user_id=member_user_id,
            status__in=[LibraryReservation.Status.PENDING, LibraryReservation.Status.READY],
        ).exists()
        if dup:
            raise ConflictError("An active reservation already exists for this member and title.")
        pos = (
            LibraryReservation.objects.filter(
                institution_id=inst_id,
                book=book,
                status__in=[LibraryReservation.Status.PENDING, LibraryReservation.Status.READY],
            ).count()
            + 1
        )
        return LibraryReservation.objects.create(
            institution_id=inst_id,
            book=book,
            member_user_id=member_user_id,
            queue_position=pos,
            remarks=remarks.strip(),
        )


def update_reservation(
    inst_id: UUID,
    reservation_id: UUID,
    *,
    action: str,
) -> LibraryReservation:
    """Fulfil or cancel a reservation."""
    norm = action.strip().upper()
    if norm not in {"FULFILLED", "CANCELLED"}:
        raise ValidationDomainError("Action must be FULFILLED or CANCELLED.")
    with tenant_atomic(inst_id):
        res = (
            LibraryReservation.objects.select_for_update()
            .filter(institution_id=inst_id, id=reservation_id)
            .first()
        )
        if res is None:
            raise NotFoundError("Reservation not found.")
        if res.status in {
            LibraryReservation.Status.FULFILLED,
            LibraryReservation.Status.CANCELLED,
        }:
            raise ConflictError("Reservation is already closed.")
        res.status = norm
        if norm == "FULFILLED":
            res.fulfilled_at = timezone.now()
        res.save(update_fields=["status", "fulfilled_at", "updated_at"])
        return res


def assess_fine(
    inst_id: UUID,
    *,
    member_user_id: UUID,
    amount: Decimal,
    fine_type: str = LibraryFine.FineType.OTHER,
    loan_id: UUID | None = None,
    reason: str = "",
    remarks: str = "",
    assessed_by_user_id: UUID | None = None,
    finance_invoice_id: UUID | None = None,
) -> LibraryFine:
    """Create a relational fine record (never a JSON blob)."""
    if amount <= 0:
        raise ValidationDomainError("Fine amount must be positive.")
    norm_type = fine_type.strip().upper().replace(" ", "_")
    if norm_type not in LibraryFine.FineType.values:
        norm_type = LibraryFine.FineType.OTHER
    with tenant_atomic(inst_id):
        return LibraryFine.objects.create(
            institution_id=inst_id,
            loan_id=loan_id,
            member_user_id=member_user_id,
            fine_type=norm_type,
            assessed_amount=amount.quantize(Decimal("0.01")),
            outstanding_amount=amount.quantize(Decimal("0.01")),
            reason=reason.strip(),
            remarks=remarks.strip(),
            assessed_by_user_id=assessed_by_user_id,
            finance_invoice_id=finance_invoice_id,
        )


def waive_fine(
    inst_id: UUID,
    fine_id: UUID,
    *,
    waive_amount: Decimal,
    waived_by_user_id: UUID,
    reason: str,
) -> LibraryFine:
    """Apply an auditable waiver adjustment (never marks a fine PAID without payment)."""
    if waive_amount <= 0:
        raise ValidationDomainError("Waiver amount must be positive.")
    if not reason.strip():
        raise ValidationDomainError("Waiver reason is required.")
    with tenant_atomic(inst_id):
        fine = (
            LibraryFine.objects.select_for_update()
            .filter(institution_id=inst_id, id=fine_id)
            .first()
        )
        if fine is None:
            raise NotFoundError("Library fine not found.")
        if fine.outstanding_amount <= 0:
            raise ConflictError("Fine has no outstanding balance.")
        applied = min(waive_amount, fine.outstanding_amount).quantize(Decimal("0.01"))
        fine.waived_amount += applied
        fine.outstanding_amount = max(
            Decimal("0.00"), fine.assessed_amount - fine.paid_amount - fine.waived_amount
        )
        fine.waived_by_user_id = waived_by_user_id
        fine.waived_reason = reason.strip()
        if fine.outstanding_amount == 0:
            fine.status = (
                LibraryFine.Status.WAIVED if fine.paid_amount == 0 else LibraryFine.Status.PAID
            )
        else:
            fine.status = LibraryFine.Status.PARTIAL
        fine.save(
            update_fields=[
                "waived_amount",
                "outstanding_amount",
                "waived_by_user_id",
                "waived_reason",
                "status",
                "updated_at",
            ]
        )
        return fine


def record_fine_payment(
    inst_id: UUID,
    fine_id: UUID,
    *,
    paid_amount: Decimal,
    finance_invoice_id: UUID | None = None,
) -> LibraryFine:
    """Update fine balance from a verified Finance payment transaction."""
    if paid_amount <= 0:
        raise ValidationDomainError("Payment amount must be positive.")
    with tenant_atomic(inst_id):
        fine = (
            LibraryFine.objects.select_for_update()
            .filter(institution_id=inst_id, id=fine_id)
            .first()
        )
        if fine is None:
            raise NotFoundError("Library fine not found.")
        if fine.outstanding_amount <= 0:
            raise ConflictError("Fine is already settled.")
        applied = min(paid_amount, fine.outstanding_amount).quantize(Decimal("0.01"))
        fine.paid_amount += applied
        fine.outstanding_amount = max(
            Decimal("0.00"), fine.assessed_amount - fine.paid_amount - fine.waived_amount
        )
        if finance_invoice_id is not None:
            fine.finance_invoice_id = finance_invoice_id
        fine.status = (
            LibraryFine.Status.PAID
            if fine.outstanding_amount == 0
            else LibraryFine.Status.PARTIAL
        )
        fine.save(
            update_fields=[
                "paid_amount",
                "outstanding_amount",
                "finance_invoice_id",
                "status",
                "updated_at",
            ]
        )
        return fine


def compute_student_clearance_checks(inst_id: UUID, student_user_id: UUID) -> dict[str, Any]:
    """Calculate live student library obligations directly from relational tables."""
    today = timezone.localdate()
    active_qs = LibraryLoan.objects.filter(
        institution_id=inst_id,
        borrower_user_id=student_user_id,
        status=LibraryLoan.Status.ISSUED,
    )
    active_count = active_qs.count()
    overdue_count = active_qs.filter(due_date__lt=today).count()
    unpaid_fines = (
        LibraryFine.objects.filter(
            institution_id=inst_id,
            member_user_id=student_user_id,
            outstanding_amount__gt=0,
        ).aggregate(total=Sum("outstanding_amount"))["total"]
        or Decimal("0.00")
    )
    return {
        "active_loans_count": active_count,
        "overdue_loans_count": overdue_count,
        "unpaid_fines_amount": unpaid_fines.quantize(Decimal("0.01")),
        "eligible": active_count == 0 and overdue_count == 0 and unpaid_fines == 0,
    }


def decide_no_dues(
    inst_id: UUID,
    *,
    student_user_id: UUID,
    decision: str,
    decided_by_user_id: UUID,
    remarks: str = "",
    no_dues_id: UUID | None = None,
) -> LibraryNoDues:
    """Approve/reject/flag student library clearance and sync GraduationClearance."""
    norm = decision.strip().upper()
    if norm not in {
        LibraryNoDues.Status.CLEARED,
        LibraryNoDues.Status.REJECTED,
        LibraryNoDues.Status.CORRECTION_REQUIRED,
    }:
        raise ValidationDomainError(
            "Decision must be CLEARED, REJECTED, or CORRECTION_REQUIRED."
        )
    with tenant_atomic(inst_id):
        checks = compute_student_clearance_checks(inst_id, student_user_id)
        if norm == LibraryNoDues.Status.CLEARED and not checks["eligible"]:
            raise ConflictError(
                f"Cannot clear student: {checks['active_loans_count']} active loan(s), "
                f"₹{checks['unpaid_fines_amount']} unpaid fine(s)."
            )

        if no_dues_id is not None:
            nd = (
                LibraryNoDues.objects.select_for_update()
                .filter(institution_id=inst_id, id=no_dues_id)
                .first()
            )
            if nd is None:
                raise NotFoundError("No-dues request not found.")
        else:
            nd = (
                LibraryNoDues.objects.select_for_update()
                .filter(
                    institution_id=inst_id,
                    student_user_id=student_user_id,
                    status=LibraryNoDues.Status.PENDING,
                )
                .order_by("-created_at")
                .first()
            )
            if nd is None:
                nd = LibraryNoDues.objects.create(
                    institution_id=inst_id,
                    student_user_id=student_user_id,
                )

        nd.active_loans_count = checks["active_loans_count"]
        nd.overdue_loans_count = checks["overdue_loans_count"]
        nd.unpaid_fines_amount = checks["unpaid_fines_amount"]
        nd.status = norm
        nd.decided_by_user_id = decided_by_user_id
        nd.decided_at = timezone.now()
        nd.decision_remarks = remarks.strip()
        nd.save(
            update_fields=[
                "active_loans_count",
                "overdue_loans_count",
                "unpaid_fines_amount",
                "status",
                "decided_by_user_id",
                "decided_at",
                "decision_remarks",
                "updated_at",
            ]
        )

        # Sync authoritative clearance status with GraduationClearance.
        clr, _ = GraduationClearance.objects.get_or_create(
            institution_id=inst_id,
            student_user_id=student_user_id,
        )
        clr.library_cleared = norm == LibraryNoDues.Status.CLEARED
        clr.all_cleared = (
            clr.library_cleared
            and clr.hostel_cleared
            and clr.finance_cleared
            and clr.lab_cleared
        )
        clr.cleared_at = timezone.now() if clr.all_cleared else None
        clr.save(update_fields=["library_cleared", "all_cleared", "cleared_at", "updated_at"])
        return nd


def add_digital_resource(
    inst_id: UUID,
    *,
    title: str,
    resource_url: str,
    author: str = "",
    publisher: str = "",
    category: str = "E-Book",
    access_scope: str = "All Members",
) -> LibraryDigitalResource:
    """Create a digital library resource record."""
    if not title.strip() or not resource_url.strip():
        raise ValidationDomainError("Title and resource URL are required.")
    with tenant_atomic(inst_id):
        return LibraryDigitalResource.objects.create(
            institution_id=inst_id,
            title=title.strip(),
            author=author.strip(),
            publisher=publisher.strip(),
            category=(category or "E-Book").strip(),
            resource_url=resource_url.strip(),
            access_scope=(access_scope or "All Members").strip(),
        )


def list_catalog(inst_id: UUID, *, search: str = "", category: str = "") -> list[LibraryBook]:
    """List library books with optional search and category filter."""
    qs = LibraryBook.objects.filter(institution_id=inst_id).order_by("title")
    if search.strip():
        term = search.strip()
        qs = qs.filter(
            Q(title__icontains=term)
            | Q(isbn__icontains=term)
            | Q(author__icontains=term)
            | Q(publisher__icontains=term)
        )
    if category.strip():
        qs = qs.filter(category__iexact=category.strip())
    return list(qs)
