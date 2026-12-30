"""PostgreSQL ORM-backed PortalProvider covering all 12 role portals."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from apps.academic.models import Course, CourseOffering, Programme
from apps.admission.models import StudentRecord
from apps.campus_ops.models import HostelRoom, LibraryBook, TransportRoute
from apps.core.rls import tenant_atomic
from apps.examination.models import ExamSession
from apps.finance.models import FeeInvoice
from apps.hr.models import Employee
from apps.student_dev.models import GrievanceTicket
from apps.system.models import ApprovalRequest, AuditLog, Department, User
from apps.web.providers.base import ActionResult
from apps.web.providers.orm.academics_exam import (
    academic_admin_action,
    academic_admin_section,
    exam_controller_action,
    exam_controller_section,
)
from apps.web.providers.orm.faculty_hod import (
    faculty_action,
    faculty_section,
    hod_action,
    hod_section,
)
from apps.web.providers.orm.finance_ops import (
    accountant_action,
    accountant_section,
    naac_action,
    naac_section,
    non_teaching_action,
    non_teaching_section,
    parent_action,
    parent_section,
    principal_action,
    principal_section,
    super_admin_action,
    super_admin_section,
)
from apps.web.providers.orm.helpers import fmt_date, table_spec, user_name_map
from apps.web.providers.orm.library import get_library_section, perform_library_action
from apps.web.providers.orm.student import student_action, student_section


class OrmPortalProvider:
    """Renders and mutates real institutional data stored in Supabase PostgreSQL."""

    def get_role_section(
        self,
        *,
        tenant_id: str,
        user_id: str,
        role: str,
        section: str,
        subtab: str = "",
        query: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        inst_id = UUID(tenant_id)
        sec = section or "overview"

        if role == "library":
            with tenant_atomic(inst_id):
                return get_library_section(inst_id, sec, query=query)

        handlers = {
            "student": student_section,
            "faculty": faculty_section,
            "hod": hod_section,
            "academic_admin": academic_admin_section,
            "exam_controller": exam_controller_section,
            "accountant": accountant_section,
            "principal": principal_section,
            "naac": naac_section,
            "non_teaching_staff": non_teaching_section,
            "parent": parent_section,
            "super_admin": super_admin_section,
        }
        handler = handlers.get(role)
        if handler is None:
            return {"page_title": "Dashboard", "subtitle": f"Unknown role: {role}", "sections": []}
        return handler(inst_id, user_id, sec)

    def perform_action(
        self,
        *,
        tenant_id: str,
        user_id: str,
        role: str,
        action: str,
        payload: dict[str, Any],
    ) -> ActionResult:
        if role == "super_admin":
            return ActionResult(
                False,
                "Super Admin has read-only monitoring access and cannot modify records.",
            )
        inst_id = UUID(tenant_id)

        if action == "workflow-decide":
            wid = str(payload.get("workflow_id") or "").strip()
            apv = ApprovalRequest.objects.filter(institution_id=inst_id, id=wid).first()
            if not apv:
                return ActionResult(False, "Workflow request not found.")
            apv.status = str(payload.get("decision") or "APPROVED").upper()
            apv.decided_at = datetime.now(UTC)
            apv.save(update_fields=["status", "decided_at", "updated_at"])
            if apv.entity_type == "LeaveRequest" and apv.entity_id:
                from apps.hr.models import LeaveRequest

                LeaveRequest.objects.filter(institution_id=inst_id, id=apv.entity_id).update(
                    status=apv.status, decided_by_id=UUID(user_id), decided_at=apv.decided_at
                )
            return ActionResult(True, f"Workflow request marked {apv.status}.", str(apv.id))

        if role == "library":
            with tenant_atomic(inst_id):
                return perform_library_action(inst_id, UUID(user_id), action, payload)

        dispatch = {
            "student": student_action,
            "faculty": faculty_action,
            "hod": hod_action,
            "academic_admin": academic_admin_action,
            "exam_controller": exam_controller_action,
            "accountant": accountant_action,
            "principal": principal_action,
            "naac": naac_action,
            "non_teaching_staff": non_teaching_action,
            "parent": parent_action,
            "super_admin": super_admin_action,
        }
        handler = dispatch.get(role)
        if handler is None:
            return ActionResult(False, f"Unsupported role: {role}")
        return handler(inst_id, user_id, action, payload)

    def get_workflows(
        self,
        *,
        tenant_id: str,
        user_id: str,
        role: str,
    ) -> dict[str, Any]:
        inst_id = UUID(tenant_id)
        names = user_name_map(inst_id)
        apvs = list(
            ApprovalRequest.objects.filter(institution_id=inst_id).order_by("-created_at")[:40]
        )
        rows = [
            [
                str(a.id)[:8],
                a.entity_type,
                a.title,
                names.get(str(a.requested_by_id), "-"),
                fmt_date(a.created_at),
                a.status,
            ]
            for a in apvs
        ]
        pending_opts = [f"{a.id}|{a.title}" for a in apvs if a.status == "PENDING"]
        return {
            "page_title": "Institutional Workflows",
            "subtitle": "Cross-department approval queues and escalation tracking.",
            "sections": [
                table_spec(
                    "Active Workflows",
                    ["Ref", "Entity", "Title", "Requested By", "Date", "Status"],
                    rows,
                )
            ],
            "forms": [
                {
                    "title": "Decide Pending Workflow",
                    "action": "workflow-decide",
                    "action_url": "/workflows",
                    "submit_label": "Apply Decision",
                    "fields": [
                        {
                            "name": "workflow_id",
                            "label": "Pending Request",
                            "type": "select",
                            "required": True,
                            "options": pending_opts or ["NONE|No pending requests"],
                        },
                        {
                            "name": "decision",
                            "label": "Decision",
                            "type": "select",
                            "required": True,
                            "options": ["APPROVED", "REJECTED"],
                        },
                    ],
                }
            ],
        }

    def get_v1_module(
        self,
        *,
        tenant_id: str,
        user_id: str,
        role: str,
        module_slug: str,
    ) -> dict[str, Any]:
        inst_id = UUID(tenant_id)
        if module_slug == "system":
            depts = Department.objects.filter(institution_id=inst_id, is_active=True).count()
            users = User.objects.filter(institution_id=inst_id, is_active=True).count()
            logs = AuditLog.objects.filter(institution_id=inst_id).order_by("-created_at")[:15]
            return {
                "page_title": "System Module",
                "subtitle": f"{depts} departments, {users} active accounts.",
                "sections": [
                    table_spec(
                        "Recent Audit Trail",
                        ["Date", "Actor", "Action", "Resource"],
                        [
                            [
                                fmt_date(log.created_at),
                                log.actor_email or "-",
                                log.action,
                                log.resource_type,
                            ]
                            for log in logs
                        ],
                    )
                ],
            }
        p_cnt = Programme.objects.filter(institution_id=inst_id).count()
        c_cnt = Course.objects.filter(institution_id=inst_id).count()
        o_cnt = CourseOffering.objects.filter(institution_id=inst_id).count()
        sr_cnt = StudentRecord.objects.filter(institution_id=inst_id).count()
        emp_cnt = Employee.objects.filter(institution_id=inst_id).count()
        lib_cnt = LibraryBook.objects.filter(institution_id=inst_id).count()
        tr_cnt = TransportRoute.objects.filter(institution_id=inst_id).count()
        hr_cnt = HostelRoom.objects.filter(institution_id=inst_id).count()
        summary_rows = [
            [
                "Academic",
                "Programmes / Courses / Offerings",
                f"{p_cnt} / {c_cnt} / {o_cnt}",
            ],
            [
                "Students & HR",
                "Student Records / Employees",
                f"{sr_cnt} / {emp_cnt}",
            ],
            [
                "Examinations",
                "Exam Sessions",
                str(ExamSession.objects.filter(institution_id=inst_id).count()),
            ],
            [
                "Finance",
                "Fee Invoices",
                str(FeeInvoice.objects.filter(institution_id=inst_id).count()),
            ],
            [
                "Campus Ops",
                "Library / Transport / Hostel",
                f"{lib_cnt} / {tr_cnt} / {hr_cnt}",
            ],
            [
                "Grievances",
                "Total Tickets",
                str(GrievanceTicket.objects.filter(institution_id=inst_id).count()),
            ],
        ]
        return {
            "page_title": f"{module_slug.replace('-', ' ').title()} Module",
            "subtitle": "Institutional live record summary.",
            "sections": [
                table_spec("Module Snapshot", ["Domain", "Entities", "Count"], summary_rows)
            ],
        }
