"""Real PostgreSQL ORM provider handlers for the Library Dashboard (all 5 tabs + actions).

All mutations delegate to `apps.campus_ops.library_services` (single source of truth).
"""

from __future__ import annotations

import uuid
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db.models import Sum
from django.utils import timezone

from apps.admission.models import StudentRecord
from apps.campus_ops import library_services
from apps.campus_ops.models import (
    LibraryBook,
    LibraryBookCopy,
    LibraryDigitalResource,
    LibraryFine,
    LibraryLoan,
    LibraryNoDues,
    LibraryRenewal,
    LibraryReservation,
)
from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.system.models import User
from apps.web.providers.base import ActionResult


def _fmt_date(val: Any) -> str:
    if val is None:
        return "-"
    return val.isoformat()[:10] if hasattr(val, "isoformat") else str(val)


def _fmt_money(val: Any) -> str:
    try:
        return f"₹{Decimal(str(val or 0)):,.2f}"
    except (InvalidOperation, ValueError):
        return "₹0.00"


def _resolve_member_uuid(inst_id: uuid.UUID, ref: str) -> uuid.UUID | None:
    clean = ref.strip()
    if not clean:
        return None
    try:
        return uuid.UUID(clean)
    except ValueError:
        pass
    st = (
        StudentRecord.objects.filter(institution_id=inst_id, roll_number__iexact=clean)
        .values_list("user_id", flat=True)
        .first()
    )
    if st:
        return st
    user = User.objects.filter(institution_id=inst_id, email__iexact=clean).first()
    return user.id if user else None


def _user_label_map(user_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not user_ids:
        return {}
    return {
        u.id: (u.full_name or u.email)
        for u in User.objects.filter(id__in=user_ids).only("id", "full_name", "email")
    }


def get_library_section(
    inst_id: uuid.UUID,
    section: str,
    query: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Return real DB-backed context for any of the 5 Library dashboard tabs."""
    q = (query or {}).get("q", "").strip()
    cat = (query or {}).get("category", "").strip()
    today = timezone.localdate()
    policy = library_services.get_policy(inst_id)

    books = list(library_services.list_catalog(inst_id, search=q, category=cat))
    loans = list(
        LibraryLoan.objects.select_related("book", "copy")
        .filter(institution_id=inst_id)
        .order_by("-issued_at")[:100]
    )
    fines = list(
        LibraryFine.objects.select_related("loan__book")
        .filter(institution_id=inst_id)
        .order_by("-assessed_at")[:100]
    )
    renewals = list(
        LibraryRenewal.objects.select_related("loan__book")
        .filter(institution_id=inst_id)
        .order_by("-created_at")[:50]
    )
    reservations = list(
        LibraryReservation.objects.select_related("book")
        .filter(institution_id=inst_id)
        .order_by("queue_position", "created_at")[:50]
    )
    no_dues = list(
        LibraryNoDues.objects.filter(institution_id=inst_id).order_by("-created_at")[:50]
    )
    digital = list(
        LibraryDigitalResource.objects.filter(institution_id=inst_id).order_by("title")[:50]
    )

    user_ids: set[uuid.UUID] = set()
    user_ids.update(ln.borrower_user_id for ln in loans)
    user_ids.update(f.member_user_id for f in fines)
    user_ids.update(r.requested_by_user_id for r in renewals)
    user_ids.update(r.member_user_id for r in reservations)
    user_ids.update(n.student_user_id for n in no_dues)
    names = _user_label_map(user_ids)

    sec = section or "overview"

    if sec == "catalogue":
        copies = list(
            LibraryBookCopy.objects.select_related("book")
            .filter(institution_id=inst_id)
            .order_by("accession_number")[:100]
        )
        categories = sorted({b.category or "General" for b in books})
        return {
            "page_title": "Book Catalogue",
            "subtitle": "Manage titles, physical copies, accession numbers, and digital resources.",
            "template_override": "web/dashboard/library/catalogue.html",
            "search_query": q,
            "selected_category": cat,
            "categories": categories,
            "kpis": [
                {"label": "Total Titles", "value": str(len(books))},
                {"label": "Physical Copies", "value": str(sum(b.total_copies for b in books))},
                {"label": "Available", "value": str(sum(b.available_copies for b in books))},
                {"label": "Digital Resources", "value": str(len(digital))},
            ],
            "books": books,
            "copies": copies,
            "digital_resources": digital,
        }

    if sec == "circulation":
        active_loans = [ln for ln in loans if ln.status == LibraryLoan.Status.ISSUED]
        returned_loans = [ln for ln in loans if ln.status == LibraryLoan.Status.RETURNED]
        overdue_loans = [ln for ln in active_loans if ln.due_date < today]
        return {
            "page_title": "Issue / Return & Circulation",
            "subtitle": (
                f"Policy: {policy.loan_days} days loan, max {policy.max_books_student} books, "
                f"₹{policy.fine_per_day}/day overdue fine."
            ),
            "template_override": "web/dashboard/library/circulation.html",
            "kpis": [
                {"label": "Currently Issued", "value": str(len(active_loans))},
                {"label": "Overdue", "value": str(len(overdue_loans))},
                {
                    "label": "Pending Renewals",
                    "value": str(
                        sum(1 for r in renewals if r.status == LibraryRenewal.Status.PENDING)
                    ),
                },
                {
                    "label": "Active Reservations",
                    "value": str(
                        sum(
                            1
                            for r in reservations
                            if r.status
                            in {
                                LibraryReservation.Status.PENDING,
                                LibraryReservation.Status.READY,
                            }
                        )
                    ),
                },
            ],
            "books": [b for b in books if not b.is_archived and b.available_copies > 0],
            "active_loans": [
                {
                    "id": str(ln.id),
                    "book_title": ln.book.title,
                    "accession": ln.copy.accession_number if ln.copy else "-",
                    "member_id": str(ln.borrower_user_id),
                    "member_name": names.get(ln.borrower_user_id, str(ln.borrower_user_id)[:8]),
                    "issued_at": _fmt_date(ln.issued_at),
                    "due_date": _fmt_date(ln.due_date),
                    "is_overdue": ln.due_date < today,
                    "days_overdue": max(0, (today - ln.due_date).days),
                }
                for ln in active_loans
            ],
            "returned_loans": [
                {
                    "id": str(ln.id),
                    "book_title": ln.book.title,
                    "member_name": names.get(ln.borrower_user_id, str(ln.borrower_user_id)[:8]),
                    "returned_at": _fmt_date(ln.returned_at),
                    "condition": ln.return_condition or "Good",
                    "fine": _fmt_money(ln.fine_amount),
                }
                for ln in returned_loans[:30]
            ],
            "renewals": [
                {
                    "id": str(r.id),
                    "book_title": r.loan.book.title,
                    "member_name": names.get(
                        r.requested_by_user_id, str(r.requested_by_user_id)[:8]
                    ),
                    "current_due": _fmt_date(r.loan.due_date),
                    "status": r.status,
                }
                for r in renewals
            ],
            "reservations": [
                {
                    "id": str(r.id),
                    "book_title": r.book.title,
                    "member_name": names.get(r.member_user_id, str(r.member_user_id)[:8]),
                    "queue_position": r.queue_position,
                    "status": r.status,
                }
                for r in reservations
            ],
        }

    if sec == "fines":
        total_assessed = sum((f.assessed_amount for f in fines), Decimal("0.00"))
        total_collected = sum((f.paid_amount for f in fines), Decimal("0.00"))
        total_waived = sum((f.waived_amount for f in fines), Decimal("0.00"))
        total_outstanding = sum((f.outstanding_amount for f in fines), Decimal("0.00"))
        return {
            "page_title": "Library Fines",
            "subtitle": "Assess fines, track Finance-verified payments, and process waivers.",
            "template_override": "web/dashboard/library/fines.html",
            "kpis": [
                {"label": "Assessed", "value": _fmt_money(total_assessed)},
                {"label": "Collected", "value": _fmt_money(total_collected)},
                {"label": "Waived", "value": _fmt_money(total_waived)},
                {"label": "Outstanding", "value": _fmt_money(total_outstanding)},
            ],
            "fines": [
                {
                    "id": str(f.id),
                    "member_name": names.get(f.member_user_id, str(f.member_user_id)[:8]),
                    "book_title": f.loan.book.title if f.loan else "-",
                    "fine_type": f.fine_type.replace("_", " ").title(),
                    "assessed": _fmt_money(f.assessed_amount),
                    "paid": _fmt_money(f.paid_amount),
                    "waived": _fmt_money(f.waived_amount),
                    "outstanding": _fmt_money(f.outstanding_amount),
                    "has_outstanding": f.outstanding_amount > 0,
                    "status": f.status,
                    "date": _fmt_date(f.assessed_at),
                    "reason": f.reason or "-",
                }
                for f in fines
            ],
        }

    if sec == "no-dues":
        students = list(
            StudentRecord.objects.filter(institution_id=inst_id).order_by("roll_number")[:50]
        )
        return {
            "page_title": "No-Dues Clearance",
            "subtitle": "Verify live student obligations and sync clearance with Graduation.",
            "template_override": "web/dashboard/library/no_dues.html",
            "kpis": [
                {"label": "Total Requests", "value": str(len(no_dues))},
                {
                    "label": "Pending",
                    "value": str(
                        sum(1 for n in no_dues if n.status == LibraryNoDues.Status.PENDING)
                    ),
                },
                {
                    "label": "Cleared",
                    "value": str(
                        sum(1 for n in no_dues if n.status == LibraryNoDues.Status.CLEARED)
                    ),
                },
                {
                    "label": "Rejected / Flagged",
                    "value": str(
                        sum(
                            1
                            for n in no_dues
                            if n.status
                            in {
                                LibraryNoDues.Status.REJECTED,
                                LibraryNoDues.Status.CORRECTION_REQUIRED,
                            }
                        )
                    ),
                },
            ],
            "no_dues": [
                {
                    "id": str(n.id),
                    "student_user_id": str(n.student_user_id),
                    "student_name": names.get(n.student_user_id, str(n.student_user_id)[:8]),
                    "active_loans": n.active_loans_count,
                    "overdue_loans": n.overdue_loans_count,
                    "unpaid_fines": _fmt_money(n.unpaid_fines_amount),
                    "reason": n.reason,
                    "status": n.status,
                    "date": _fmt_date(n.created_at),
                    "remarks": n.decision_remarks or "-",
                }
                for n in no_dues
            ],
            "students": [
                {"id": str(s.user_id), "label": f"{s.roll_number} — {s.full_name}"}
                for s in students
                if s.user_id
            ],
        }

    # Default: Overview
    all_books = list(LibraryBook.objects.filter(institution_id=inst_id))
    active_loans = [ln for ln in loans if ln.status == LibraryLoan.Status.ISSUED]
    overdue_loans = [ln for ln in active_loans if ln.due_date < today]
    pending_fines = (
        LibraryFine.objects.filter(institution_id=inst_id, outstanding_amount__gt=0).aggregate(
            total=Sum("outstanding_amount")
        )["total"]
        or Decimal("0.00")
    )
    active_members = StudentRecord.objects.filter(institution_id=inst_id).count()
    cat_summary: dict[str, dict[str, int]] = {}
    for b in all_books:
        key = b.category or "General"
        entry = cat_summary.setdefault(key, {"titles": 0, "total": 0, "available": 0})
        entry["titles"] += 1
        entry["total"] += b.total_copies
        entry["available"] += b.available_copies

    return {
        "page_title": "Library Dashboard",
        "subtitle": "Live institutional library operations backed by PostgreSQL.",
        "template_override": "web/dashboard/library/overview.html",
        "kpis": [
            {
                "label": "Book Titles",
                "value": str(len(all_books)),
                "href": "/library?section=catalogue",
            },
            {
                "label": "Total Copies",
                "value": str(sum(b.total_copies for b in all_books)),
                "href": "/library?section=catalogue",
            },
            {
                "label": "Available Copies",
                "value": str(sum(b.available_copies for b in all_books)),
                "href": "/library?section=catalogue",
            },
            {
                "label": "Issued Books",
                "value": str(len(active_loans)),
                "href": "/library?section=circulation",
            },
            {
                "label": "Overdue Books",
                "value": str(len(overdue_loans)),
                "href": "/library?section=circulation",
            },
            {"label": "Active Members", "value": str(active_members)},
            {
                "label": "Pending Reservations",
                "value": str(
                    sum(
                        1
                        for r in reservations
                        if r.status
                        in {
                            LibraryReservation.Status.PENDING,
                            LibraryReservation.Status.READY,
                        }
                    )
                ),
                "href": "/library?section=circulation",
            },
            {
                "label": "Pending Fines",
                "value": _fmt_money(pending_fines),
                "href": "/library?section=fines",
            },
            {
                "label": "Pending No-Dues",
                "value": str(
                    sum(1 for n in no_dues if n.status == LibraryNoDues.Status.PENDING)
                ),
                "href": "/library?section=no-dues",
            },
        ],
        "recent_circulation": [
            {
                "book_title": ln.book.title,
                "member_name": names.get(ln.borrower_user_id, str(ln.borrower_user_id)[:8]),
                "issued_at": _fmt_date(ln.issued_at),
                "due_date": _fmt_date(ln.due_date),
                "returned_at": _fmt_date(ln.returned_at),
                "status": "Overdue"
                if ln.status == LibraryLoan.Status.ISSUED and ln.due_date < today
                else ln.status,
            }
            for ln in loans[:10]
        ],
        "overdue_books": [
            {
                "book_title": ln.book.title,
                "member_name": names.get(ln.borrower_user_id, str(ln.borrower_user_id)[:8]),
                "due_date": _fmt_date(ln.due_date),
                "days_overdue": max(0, (today - ln.due_date).days),
                "est_fine": _fmt_money(
                    Decimal(max(0, (today - ln.due_date).days - policy.grace_days))
                    * policy.fine_per_day
                ),
            }
            for ln in overdue_loans[:10]
        ],
        "pending_renewals": [
            {
                "id": str(r.id),
                "book_title": r.loan.book.title,
                "member_name": names.get(r.requested_by_user_id, str(r.requested_by_user_id)[:8]),
                "due_date": _fmt_date(r.loan.due_date),
            }
            for r in renewals
            if r.status == LibraryRenewal.Status.PENDING
        ][:5],
        "pending_reservations": [
            {
                "id": str(r.id),
                "book_title": r.book.title,
                "member_name": names.get(r.member_user_id, str(r.member_user_id)[:8]),
                "queue_position": r.queue_position,
                "status": r.status,
            }
            for r in reservations
            if r.status in {LibraryReservation.Status.PENDING, LibraryReservation.Status.READY}
        ][:5],
        "category_summary": [
            {"category": k, **v} for k, v in sorted(cat_summary.items())
        ],
        "digital_count": len(digital),
        "physical_count": sum(b.total_copies for b in all_books),
    }


def perform_library_action(
    inst_id: uuid.UUID,
    uid: uuid.UUID,
    action: str,
    payload: dict[str, Any],
) -> ActionResult:
    """Execute any Library dashboard mutation via shared `library_services`."""
    try:
        if action == "lib-book":
            copies = int(payload.get("copies") or payload.get("total_copies") or 1)
            pub_year = str(payload.get("publication_year") or "").strip()
            book = library_services.create_book(
                inst_id,
                isbn=str(payload.get("isbn") or ""),
                title=str(payload.get("title") or ""),
                author=str(payload.get("author") or ""),
                publisher=str(payload.get("publisher") or ""),
                edition=str(payload.get("edition") or ""),
                publication_year=int(pub_year) if pub_year.isdigit() else None,
                category=str(payload.get("category") or "General"),
                book_type=str(payload.get("book_type") or LibraryBook.BookType.TEXTBOOK),
                shelf_location=str(payload.get("shelf_location") or ""),
                description=str(payload.get("description") or ""),
                total_copies=copies,
            )
            return ActionResult(
                True,
                f"Added '{book.title}' with {copies} physical copy/copies.",
                record_id=str(book.id),
            )

        if action == "lib-copies":
            book_id = uuid.UUID(str(payload.get("book_id") or ""))
            count = int(payload.get("count") or 1)
            created = library_services.add_copies(
                inst_id,
                book_id,
                count=count,
                shelf_location=str(payload.get("shelf_location") or ""),
            )
            return ActionResult(True, f"Added {len(created)} new copy/copies.")

        if action == "lib-digital":
            res = library_services.add_digital_resource(
                inst_id,
                title=str(payload.get("title") or ""),
                resource_url=str(payload.get("resource_url") or ""),
                author=str(payload.get("author") or ""),
                publisher=str(payload.get("publisher") or ""),
                category=str(payload.get("category") or "E-Book"),
                access_scope=str(payload.get("access_scope") or "All Members"),
            )
            return ActionResult(
                True, f"Digital resource '{res.title}' added.", record_id=str(res.id)
            )

        if action == "lib-issue":
            member_ref = str(payload.get("student_id") or payload.get("member_id") or "")
            member_uid = _resolve_member_uuid(inst_id, member_ref)
            if member_uid is None:
                return ActionResult(
                    False, "Member not found. Enter a valid Roll No, Email, or User UUID."
                )
            book_ref = str(payload.get("book_id") or payload.get("book_title") or "").strip()
            book = None
            try:
                book = LibraryBook.objects.filter(
                    institution_id=inst_id, id=uuid.UUID(book_ref)
                ).first()
            except ValueError:
                book = LibraryBook.objects.filter(
                    institution_id=inst_id, title__icontains=book_ref
                ).first()
            if book is None:
                return ActionResult(False, "Book not found in catalogue.")
            loan = library_services.issue_book_loan(
                inst_id,
                book_id=book.id,
                borrower_user_id=member_uid,
                accession_number=str(payload.get("accession_number") or ""),
                remarks=str(payload.get("remarks") or ""),
            )
            return ActionResult(
                True,
                f"Issued '{book.title}' (due {loan.due_date.isoformat()}).",
                record_id=str(loan.id),
            )

        if action == "lib-return":
            loan_id = uuid.UUID(str(payload.get("loan_id") or ""))
            expected_raw = str(payload.get("member_id") or "").strip()
            expected_uid = uuid.UUID(expected_raw) if expected_raw else None
            loan, fine = library_services.return_book_loan(
                inst_id,
                loan_id,
                expected_member_id=expected_uid,
                return_condition=str(payload.get("condition") or "Good"),
                assessed_by_user_id=uid,
            )
            msg = f"Returned '{loan.book.title}'."
            if fine is not None:
                msg += f" Overdue fine assessed: {_fmt_money(fine.assessed_amount)}."
            return ActionResult(True, msg, record_id=str(loan.id))

        if action == "lib-renewal-decide":
            req = library_services.decide_renewal(
                inst_id,
                uuid.UUID(str(payload.get("renewal_id") or "")),
                decision=str(payload.get("decision") or ""),
                decided_by_user_id=uid,
                remarks=str(payload.get("remarks") or ""),
            )
            return ActionResult(True, f"Renewal marked {req.status}.", record_id=str(req.id))

        if action == "lib-res-decide":
            res = library_services.update_reservation(
                inst_id,
                uuid.UUID(str(payload.get("reservation_id") or "")),
                action=str(payload.get("decision") or ""),
            )
            return ActionResult(True, f"Reservation marked {res.status}.", record_id=str(res.id))

        if action == "lib-fine":
            member_ref = str(payload.get("student_id") or payload.get("member_id") or "")
            member_uid = _resolve_member_uuid(inst_id, member_ref)
            if member_uid is None:
                return ActionResult(
                    False, "Member not found. Enter a valid Roll No, Email, or User UUID."
                )
            amount = Decimal(str(payload.get("amount") or "0"))
            fine = library_services.assess_fine(
                inst_id,
                member_user_id=member_uid,
                amount=amount,
                fine_type=str(payload.get("fine_type") or "OTHER"),
                reason=str(payload.get("reason") or payload.get("book_title") or ""),
                remarks=str(payload.get("remarks") or ""),
                assessed_by_user_id=uid,
            )
            return ActionResult(
                True,
                f"Fine of {_fmt_money(fine.assessed_amount)} assessed.",
                record_id=str(fine.id),
            )

        if action == "lib-fine-waive":
            fine = library_services.waive_fine(
                inst_id,
                uuid.UUID(str(payload.get("fine_id") or "")),
                waive_amount=Decimal(str(payload.get("amount") or "0")),
                waived_by_user_id=uid,
                reason=str(payload.get("reason") or ""),
            )
            return ActionResult(
                True,
                f"Fine waiver applied. Status: {fine.status} "
                f"(outstanding {_fmt_money(fine.outstanding_amount)}).",
                record_id=str(fine.id),
            )

        if action == "lib-clear":
            student_uid = _resolve_member_uuid(inst_id, str(payload.get("student_id") or ""))
            if student_uid is None:
                return ActionResult(
                    False, "Student not found. Enter a valid Roll No, Email, or User UUID."
                )
            nd_raw = str(payload.get("no_dues_id") or "").strip()
            nd = library_services.decide_no_dues(
                inst_id,
                student_user_id=student_uid,
                decision=str(payload.get("decision") or "CLEARED"),
                decided_by_user_id=uid,
                remarks=str(payload.get("remarks") or ""),
                no_dues_id=uuid.UUID(nd_raw) if nd_raw else None,
            )
            return ActionResult(
                True,
                f"Library clearance updated to {nd.status} (synced with Graduation).",
                record_id=str(nd.id),
            )

    except (ValidationDomainError, ConflictError, NotFoundError) as exc:
        return ActionResult(False, str(exc))
    except (ValueError, InvalidOperation):
        return ActionResult(False, "Invalid input format. Please check IDs and numeric fields.")

    return ActionResult(False, f"Unsupported library action: '{action}'.")
