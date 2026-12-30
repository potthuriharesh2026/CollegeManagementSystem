from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.utils import timezone

from apps.academic.models import AcademicYear, Programme, Semester
from apps.admission.models import StudentRecord
from apps.core.errors import ForbiddenError, NotFoundError, UnauthorizedError
from apps.core.rls import tenant_atomic
from apps.hr.models import Employee
from apps.system.auth import AuthActor, load_user_roles_and_permissions
from apps.system.models import Department, Institution, User

PORTAL_ROLE_ALIASES: dict[str, str] = {
    "SUPER_ADMIN": "super_admin",
    "INSTITUTION_ADMIN": "super_admin",
    "PLATFORM_ADMIN": "super_admin",
    "STUDENT": "student",
    "FACULTY": "faculty",
    "HOD": "hod",
    "ACADEMIC_ADMIN": "academic_admin",
    "PRINCIPAL": "principal",
    "PARENT": "parent",
    "NAAC": "naac",
    "NAAC_COORDINATOR": "naac",
    "IQAC": "naac",
    "LIBRARY": "library",
    "LIBRARIAN": "library",
    "NON_TEACHING_STAFF": "non_teaching_staff",
    "EXAM_CONTROLLER": "exam_controller",
    "ACCOUNTANT": "accountant",
}

REVERSE_PORTAL_ROLE_CODE: dict[str, str] = {
    "super_admin": "INSTITUTION_ADMIN",
    "student": "STUDENT",
    "faculty": "FACULTY",
    "hod": "HOD",
    "academic_admin": "ACADEMIC_ADMIN",
    "principal": "PRINCIPAL",
    "parent": "PARENT",
    "naac": "NAAC",
    "library": "LIBRARY",
    "non_teaching_staff": "NON_TEACHING_STAFF",
    "exam_controller": "EXAM_CONTROLLER",
    "accountant": "ACCOUNTANT",
}


@dataclass(slots=True)
class PortalCtx:
    """Resolved authenticated user, tenant institution, portal role, and optional profile links."""

    actor: AuthActor
    user: User
    institution: Institution
    portal_role: str
    department_code: str = ""
    student: StudentRecord | None = None
    employee: Employee | None = None

    @property
    def inst_id(self) -> UUID:
        return self.institution.id


def resolve_portal_role(user: User, role_codes: list[str] | frozenset[str]) -> str:
    """Map RBAC role codes to one of the 12 frontend portal role slugs."""
    if user.is_platform_admin:
        return "super_admin"
    for code in role_codes:
        mapped = PORTAL_ROLE_ALIASES.get(str(code).upper())
        if mapped:
            return mapped
    return "student"


def resolve_portal_ctx(actor: AuthActor) -> PortalCtx:
    """Load the active user, institution, portal role, and linked Student/Employee records."""
    if actor.user_id is None:
        raise UnauthorizedError("User authentication is required")
    user = User.objects.select_related("institution").filter(id=actor.user_id).first()
    if user is None or not user.is_active:
        raise UnauthorizedError("User account is inactive or missing")

    institution = user.institution
    if institution is None:
        institution = (
            Institution.objects.filter(status=Institution.Status.ACTIVE)
            .order_by("created_at")
            .first()
        )
    if institution is None:
        raise NotFoundError("No active institution found")

    role_codes = list(actor.role_codes)
    if not role_codes:
        role_codes, _ = load_user_roles_and_permissions(user)
    portal_role = resolve_portal_role(user, role_codes)

    with tenant_atomic(institution.id):
        student = StudentRecord.objects.filter(
            institution_id=institution.id, user_id=user.id
        ).first()
        employee = (
            Employee.objects.select_related("department")
            .filter(institution_id=institution.id, user_id=user.id)
            .first()
        )
        dept_code = ""
        if employee and employee.department:
            dept_code = employee.department.code
        elif student and student.department_id:
            dept = Department.objects.filter(id=student.department_id).first()
            if dept:
                dept_code = dept.code
        elif student and student.programme_id:
            prog = Programme.objects.filter(id=student.programme_id).first()
            if prog and prog.department_id:
                dept = Department.objects.filter(id=prog.department_id).first()
                if dept:
                    dept_code = dept.code
        else:
            headed = Department.objects.filter(
                institution_id=institution.id, head_user_id=user.id
            ).first()
            if headed:
                dept_code = headed.code

    return PortalCtx(
        actor=actor,
        user=user,
        institution=institution,
        portal_role=portal_role,
        department_code=dept_code,
        student=student,
        employee=employee,
    )


def require_portal_roles(ctx: PortalCtx, *allowed: str) -> None:
    """Enforce strict portal role membership (Super Admin is monitoring-only)."""
    if ctx.portal_role == "super_admin" and "super_admin" not in allowed:
        raise ForbiddenError("Super Admin has read-only monitoring access only")
    if ctx.actor.is_platform_admin:
        return
    if ctx.portal_role not in allowed:
        raise ForbiddenError(f"Portal role '{ctx.portal_role}' cannot access this resource")


def get_portal_ext(institution: Institution) -> dict[str, Any]:
    """Return a mutable copy of institution.settings_json['portal_ext']."""
    settings_json = dict(institution.settings_json or {})
    ext = settings_json.get("portal_ext")
    return dict(ext) if isinstance(ext, dict) else {}


def update_portal_ext(inst_id: UUID, mutator: Callable[[dict[str, Any]], Any]) -> Any:
    """Atomically mutate institution.settings_json['portal_ext'] inside tenant_atomic."""
    with tenant_atomic(inst_id):
        inst = Institution.objects.select_for_update().get(id=inst_id)
        settings_json = dict(inst.settings_json or {})
        ext = dict(settings_json.get("portal_ext") or {})
        result = mutator(ext)
        settings_json["portal_ext"] = ext
        inst.settings_json = settings_json
        inst.save(update_fields=["settings_json", "updated_at"])
        return result


def current_ay_and_sem(inst_id: UUID) -> tuple[str, str]:
    """Return (academic_year_code, semester_label) for the institution."""
    with tenant_atomic(inst_id):
        ay = AcademicYear.objects.filter(institution_id=inst_id, is_current=True).first()
        if ay is None:
            ay = AcademicYear.objects.filter(institution_id=inst_id).order_by("-start_date").first()
        sem = Semester.objects.filter(institution_id=inst_id, is_current=True).first()
        if sem is None:
            sem = Semester.objects.filter(institution_id=inst_id).order_by("-start_date").first()
        ay_code = ay.code if ay else "2026-27"
        sem_label = f"Semester {sem.term_number}" if sem else "Semester 5"
        return ay_code, sem_label


def day_name(day_of_week: int) -> str:
    return {1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat", 7: "Sun"}.get(
        day_of_week, "Mon"
    )


def day_number(day_str: str) -> int:
    mapping = {"mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6, "sun": 7}
    return mapping.get(day_str.strip()[:3].lower(), 1)


def iso_date(dt: Any) -> str:
    if dt is None:
        return timezone.now().date().isoformat()
    if hasattr(dt, "date"):
        return dt.date().isoformat()
    return str(dt)[:10]
