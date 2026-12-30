"""Shared formatting, view-model, and tenant helpers for OrmPortalProvider."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from apps.academic.models import AcademicYear, Course, CourseOffering, Programme, Semester
from apps.admission.models import StudentRecord
from apps.system.models import Institution, User


def fmt_date(val: Any) -> str:
    if val is None:
        return "-"
    if isinstance(val, datetime | date):
        return val.isoformat()[:10]
    return str(val)[:10]


def fmt_time(val: Any) -> str:
    if val is None:
        return "-"
    return val.strftime("%H:%M") if hasattr(val, "strftime") else str(val)[:5]


def fmt_money(val: Any) -> str:
    if val is None:
        return "₹0"
    try:
        return f"₹{Decimal(str(val)):,.2f}"
    except Exception:
        return str(val)


def table_spec(
    title: str,
    columns: list[str],
    rows: list[list[Any]],
    *,
    badge: str = "",
) -> dict[str, Any]:
    out: dict[str, Any] = {"title": title, "columns": columns, "rows": rows}
    if badge:
        out["badge"] = badge
    return out


def form_spec(
    title: str,
    action: str,
    action_url: str,
    fields: list[dict[str, Any]],
    submit_label: str = "Submit",
) -> dict[str, Any]:
    return {
        "title": title,
        "action": action,
        "action_url": action_url,
        "submit_label": submit_label,
        "fields": fields,
    }


def user_name_map(inst_id: UUID) -> dict[str, str]:
    return {
        str(u.id): (u.full_name or u.email)
        for u in User.objects.filter(institution_id=inst_id).only("id", "full_name", "email")
    }


def student_lookup(inst_id: UUID) -> dict[str, StudentRecord]:
    out: dict[str, StudentRecord] = {}
    for s in StudentRecord.objects.filter(institution_id=inst_id):
        out[str(s.id)] = s
        if s.user_id:
            out[str(s.user_id)] = s
    return out


def default_programme_and_year(
    inst_id: UUID,
) -> tuple[Programme | None, AcademicYear | None, Semester | None]:
    ay = (
        AcademicYear.objects.filter(institution_id=inst_id, is_current=True).first()
        or AcademicYear.objects.filter(institution_id=inst_id).first()
    )
    sem = (
        Semester.objects.filter(institution_id=inst_id, is_current=True).first()
        or Semester.objects.filter(institution_id=inst_id).first()
    )
    prog = Programme.objects.filter(institution_id=inst_id).first()
    return prog, ay, sem


def offering_map(inst_id: UUID) -> dict[str, CourseOffering]:
    return {
        str(o.id): o
        for o in CourseOffering.objects.select_related("course").filter(institution_id=inst_id)
    }


def course_map(inst_id: UUID) -> dict[str, Course]:
    return {str(c.id): c for c in Course.objects.filter(institution_id=inst_id)}


def institution_obj(inst_id: UUID) -> Institution | None:
    return Institution.objects.filter(id=inst_id).first()


def sync_graduation_clearance(inst_id: UUID, clr: Any) -> None:
    """Recompute GraduationClearance.all_cleared and mirror onto GraduationApplication."""
    from apps.graduation.models import GraduationApplication

    done = bool(
        clr.library_cleared and clr.hostel_cleared and clr.finance_cleared and clr.lab_cleared
    )
    clr.all_cleared = done
    if done and clr.cleared_at is None:
        clr.cleared_at = datetime.now(UTC)
    clr.save(
        update_fields=[
            "library_cleared",
            "hostel_cleared",
            "finance_cleared",
            "lab_cleared",
            "all_cleared",
            "cleared_at",
            "updated_at",
        ]
    )
    GraduationApplication.objects.filter(
        institution_id=inst_id, student_user_id=clr.student_user_id
    ).update(clearance_passed=done)


def create_workflow_request(
    inst_id: UUID,
    requested_by_id: UUID,
    code: str,
    name: str,
    entity_type: str,
    entity_id: UUID,
    title: str,
    payload: dict[str, Any] | None = None,
) -> Any:
    """Ensure a default ApprovalWorkflow exists and create a pending ApprovalRequest."""
    from apps.system.models import ApprovalRequest, ApprovalWorkflow

    wf, _ = ApprovalWorkflow.objects.get_or_create(
        institution_id=inst_id,
        code=code,
        defaults={
            "name": name,
            "entity_type": entity_type,
            "steps_config": [{"order": 1, "role": "HOD"}, {"order": 2, "role": "PRINCIPAL"}],
            "is_active": True,
        },
    )
    return ApprovalRequest.objects.create(
        institution_id=inst_id,
        workflow=wf,
        entity_type=entity_type,
        entity_id=entity_id,
        title=title,
        payload=payload or {},
        requested_by_id=requested_by_id,
        status="PENDING",
    )
