"""Real database-backed PortalProvider using existing models, services, and RLS.

All queries and mutations run inside `tenant_atomic(UUID(tenant_id))` so PostgreSQL
Row-Level Security stays enforced. Zero demo or hardcoded rows are ever returned.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from django.utils import timezone

from apps.academic.models import Course, CourseOffering, CourseRegistration, Programme
from apps.accreditation.models import AccreditationCycle, EvidenceItem
from apps.communication.models import Circular, NotificationMessage
from apps.core.rls import tenant_atomic
from apps.examination.models import ExamSession, StudentSemesterResult
from apps.finance.models import FeeInvoice, PaymentTransaction
from apps.hr.models import Employee, LeaveRequest
from apps.student_dev.models import GrievanceTicket
from apps.system.models import ApprovalRequest, Department, User
from apps.teaching.models import Assignment, ClassSession, CourseMaterial, StudentAttendance
from apps.web.nav import V1_MODULES_BY_SLUG, role_label
from apps.web.providers.base import ActionResult


def _fmt_date(val: Any) -> str:
    if val is None:
        return "-"
    return val.isoformat()[:10] if hasattr(val, "isoformat") else str(val)


def _fmt_money(val: Any) -> str:
    if val is None:
        return "₹0"
    try:
        return f"₹{Decimal(str(val)):,.2f}"
    except Exception:
        return str(val)


class OrmPortalProvider:
    """Phase 6 database provider reading/writing real PostgreSQL rows under RLS."""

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
        _ = subtab, query
        inst_uuid = uuid.UUID(str(tenant_id))
        uid = uuid.UUID(str(user_id))
        sec = section or "overview"

        with tenant_atomic(inst_uuid):
            if role == "student":
                return self._student_section(inst_uuid, uid, sec)
            if role == "faculty":
                return self._faculty_section(inst_uuid, uid, sec)
            if role == "hod":
                return self._hod_section(inst_uuid, uid, sec)
            return self._other_role_section(inst_uuid, uid, role, sec)

    def _student_section(self, inst_id: uuid.UUID, uid: uuid.UUID, sec: str) -> dict[str, Any]:
        regs = list(
            CourseRegistration.objects.select_related("course_offering__course")
            .filter(institution_id=inst_id, student_user_id=uid)
            .order_by("-registered_at")[:50]
        )
        offering_ids = [r.course_offering_id for r in regs]

        if sec == "profile":
            user = User.objects.filter(id=uid).first()
            return {
                "page_title": "My Profile",
                "subtitle": "Live institutional account record.",
                "custom_cards": [
                    {
                        "title": "Account Identity",
                        "items": [
                            {"label": "User ID", "value": str(uid)},
                            {"label": "Full Name", "value": user.full_name if user else "-"},
                            {"label": "Email", "value": user.email if user else "-"},
                            {"label": "Phone", "value": (user.phone or "-") if user else "-"},
                        ],
                    }
                ],
            }

        if sec == "academics":
            rows = [
                [
                    r.course_offering.course.code,
                    r.course_offering.course.title,
                    r.course_offering.course.course_type,
                    str(r.credits_snapshot or r.course_offering.course.credits),
                    r.status,
                ]
                for r in regs
            ]
            return {
                "page_title": "Academic Management",
                "subtitle": "Live course registrations from database.",
                "kpis": [
                    {"label": "Registered Courses", "value": str(len(regs)), "sub": "Current"}
                ],
                "sections": [
                    {
                        "title": "Enrolled Courses",
                        "columns": ["Code", "Title", "Type", "Credits", "Status"],
                        "rows": rows,
                    }
                ],
            }

        if sec == "materials":
            mats = list(
                CourseMaterial.objects.filter(
                    institution_id=inst_id, course_offering_id__in=offering_ids
                ).order_by("-created_at")[:50]
            )
            return {
                "page_title": "Study Materials & Quizzes",
                "subtitle": "Published materials for your registered courses.",
                "sections": [
                    {
                        "title": "Course Materials",
                        "columns": ["Title", "Description", "Link", "Uploaded"],
                        "rows": [
                            [
                                m.title,
                                m.description or "-",
                                m.external_url or "-",
                                _fmt_date(m.created_at),
                            ]
                            for m in mats
                        ],
                    }
                ],
            }

        if sec == "attendance":
            att = list(
                StudentAttendance.objects.select_related("class_session")
                .filter(institution_id=inst_id, student_user_id=uid)
                .order_by("-class_session__session_date")[:100]
            )
            total = len(att)
            present = sum(1 for a in att if str(a.status).lower() in {"present", "p", "late"})
            pct = f"{(present / total * 100):.1f}%" if total else "0.0%"
            return {
                "page_title": "Attendance Management",
                "subtitle": "Live attendance records and target calculator.",
                "kpis": [
                    {"label": "Overall", "value": pct, "sub": f"{present} / {total} sessions"},
                ],
                "attendance_calc": {"attended": present, "total": max(total, 1)},
                "sections": [
                    {
                        "title": "Recent Attendance Sessions",
                        "columns": ["Date", "Topic", "Status"],
                        "rows": [
                            [
                                _fmt_date(a.class_session.session_date),
                                a.class_session.topic or "-",
                                a.status,
                            ]
                            for a in att[:30]
                        ],
                    }
                ],
            }

        if sec == "assignments":
            asns = list(
                Assignment.objects.filter(
                    institution_id=inst_id, course_offering_id__in=offering_ids
                ).order_by("-due_at")[:50]
            )
            return {
                "page_title": "Assignments and Submissions",
                "subtitle": "Assignments for your registered courses.",
                "sections": [
                    {
                        "title": "Assignments",
                        "columns": ["Title", "Instructions", "Due Date", "Max Marks"],
                        "rows": [
                            [
                                a.title,
                                (a.instructions or "-")[:80],
                                _fmt_date(a.due_at),
                                str(a.max_marks),
                            ]
                            for a in asns
                        ],
                    }
                ],
            }

        if sec == "results":
            res = list(
                StudentSemesterResult.objects.select_related("exam_session")
                .filter(institution_id=inst_id, student_user_id=uid)
                .order_by("-published_at")[:20]
            )
            return {
                "page_title": "Results and Marks",
                "subtitle": "Published semester results from database.",
                "sections": [
                    {
                        "title": "Semester Summary",
                        "columns": ["Session", "Credits", "SGPA", "CGPA", "Result"],
                        "rows": [
                            [
                                r.exam_session.name,
                                str(r.earned_credits),
                                str(r.sgpa),
                                str(r.cgpa),
                                r.result_status,
                            ]
                            for r in res
                        ],
                    }
                ],
            }

        if sec == "fees":
            invs = list(
                FeeInvoice.objects.filter(institution_id=inst_id, student_user_id=uid).order_by(
                    "-due_date"
                )[:30]
            )
            return {
                "page_title": "Fees and Payments",
                "subtitle": "Live invoices and payment status.",
                "sections": [
                    {
                        "title": "Fee Invoices",
                        "columns": ["Invoice", "Total", "Paid", "Due Date", "Status"],
                        "rows": [
                            [
                                i.invoice_number,
                                _fmt_money(i.total_amount),
                                _fmt_money(i.paid_amount),
                                _fmt_date(i.due_date),
                                i.status,
                            ]
                            for i in invs
                        ],
                    }
                ],
            }

        if sec == "requests":
            tickets = list(
                GrievanceTicket.objects.filter(
                    institution_id=inst_id, submitted_by_user_id=uid
                ).order_by("-created_at")[:30]
            )
            return {
                "page_title": "Requests and Complaints",
                "subtitle": "Submit and track live service requests.",
                "sections": [
                    {
                        "title": "My Requests",
                        "columns": ["Ticket", "Category", "Subject", "Created", "Status"],
                        "rows": [
                            [
                                t.ticket_number,
                                t.category,
                                t.subject,
                                _fmt_date(t.created_at),
                                t.status,
                            ]
                            for t in tickets
                        ],
                    }
                ],
                "forms": [
                    {
                        "title": "Submit Request / Complaint",
                        "action": "stu-req",
                        "action_url": "/student?section=requests",
                        "submit_label": "Submit Request",
                        "fields": [
                            {
                                "name": "category",
                                "label": "Category",
                                "type": "select",
                                "required": True,
                                "options": [
                                    "Academic",
                                    "Examination",
                                    "Fees",
                                    "Hostel",
                                    "Transport",
                                    "Library",
                                    "General",
                                ],
                            },
                            {
                                "name": "description",
                                "label": "Description",
                                "type": "textarea",
                                "required": True,
                            },
                        ],
                    }
                ],
            }

        if sec == "notifications":
            notes = list(
                NotificationMessage.objects.filter(
                    institution_id=inst_id, recipient_user_id=uid
                ).order_by("-created_at")[:30]
            )
            return {
                "page_title": "Notifications",
                "subtitle": "Live notifications addressed to your account.",
                "sections": [
                    {
                        "title": "Inbox",
                        "columns": ["Date", "Channel", "Subject", "Status"],
                        "rows": [
                            [_fmt_date(n.created_at), n.channel, n.subject, n.status] for n in notes
                        ],
                    }
                ],
            }

        # Default Student overview from live DB counts
        att_total = StudentAttendance.objects.filter(
            institution_id=inst_id, student_user_id=uid
        ).count()
        inv_count = FeeInvoice.objects.filter(institution_id=inst_id, student_user_id=uid).count()
        circulars = list(
            Circular.objects.filter(institution_id=inst_id).order_by("-published_at")[:10]
        )
        return {
            "page_title": "Student Dashboard",
            "subtitle": "Live data from connected PostgreSQL database.",
            "kpis": [
                {"label": "Registered Courses", "value": str(len(regs))},
                {"label": "Attendance Records", "value": str(att_total)},
                {"label": "Fee Invoices", "value": str(inv_count)},
                {"label": "Circulars", "value": str(len(circulars))},
            ],
            "sections": [
                {
                    "title": "Recent Institutional Circulars",
                    "columns": ["Date", "Title", "Category", "Status"],
                    "rows": [
                        [_fmt_date(c.published_at), c.title, c.category, c.status]
                        for c in circulars
                    ],
                }
            ],
        }

    def _faculty_section(self, inst_id: uuid.UUID, uid: uuid.UUID, sec: str) -> dict[str, Any]:
        offerings = list(
            CourseOffering.objects.select_related("course").filter(
                institution_id=inst_id, faculty_user_id=uid
            )[:50]
        )
        if sec == "subjects":
            return {
                "page_title": "Assigned Subjects",
                "subtitle": "Live course offerings assigned to you.",
                "sections": [
                    {
                        "title": "Teaching Load",
                        "columns": ["Code", "Course", "Section", "Enrolled", "Capacity"],
                        "rows": [
                            [
                                o.course.code,
                                o.course.title,
                                o.section,
                                str(o.enrolled_count),
                                str(o.max_capacity),
                            ]
                            for o in offerings
                        ],
                    }
                ],
            }

        sessions = ClassSession.objects.filter(institution_id=inst_id, conducted_by_id=uid).count()
        return {
            "page_title": "Faculty Dashboard",
            "subtitle": "Live data from connected PostgreSQL database.",
            "kpis": [
                {"label": "Assigned Offerings", "value": str(len(offerings))},
                {"label": "Sessions Conducted", "value": str(sessions)},
            ],
            "sections": [
                {
                    "title": "Assigned Courses",
                    "columns": ["Code", "Title", "Section", "Enrolled"],
                    "rows": [
                        [o.course.code, o.course.title, o.section, str(o.enrolled_count)]
                        for o in offerings
                    ],
                }
            ],
        }

    def _hod_section(self, inst_id: uuid.UUID, uid: uuid.UUID, sec: str) -> dict[str, Any]:
        _ = uid
        if sec == "faculty":
            emps = list(
                Employee.objects.select_related("department").filter(institution_id=inst_id)[:50]
            )
            return {
                "page_title": "Department Faculty",
                "subtitle": "Live employee roster.",
                "sections": [
                    {
                        "title": "Employees",
                        "columns": ["Code", "Name", "Department", "Designation", "Status"],
                        "rows": [
                            [
                                e.employee_code,
                                e.full_name,
                                e.department.name if e.department else "-",
                                e.designation,
                                e.status,
                            ]
                            for e in emps
                        ],
                    }
                ],
            }
        if sec == "approvals":
            leaves = list(
                LeaveRequest.objects.select_related("employee")
                .filter(institution_id=inst_id)
                .order_by("-created_at")[:30]
            )
            return {
                "page_title": "Approvals & Leaves",
                "subtitle": "Live leave approval requests.",
                "sections": [
                    {
                        "title": "Leave Requests",
                        "columns": ["Employee", "From", "To", "Days", "Status"],
                        "rows": [
                            [
                                lv.employee.full_name,
                                _fmt_date(lv.start_date),
                                _fmt_date(lv.end_date),
                                str(lv.days_count),
                                lv.status,
                            ]
                            for lv in leaves
                        ],
                    }
                ],
            }
        depts = Department.objects.filter(institution_id=inst_id).count()
        courses = Course.objects.filter(institution_id=inst_id).count()
        return {
            "page_title": "HOD Dashboard",
            "subtitle": "Live data from connected PostgreSQL database.",
            "kpis": [
                {"label": "Departments", "value": str(depts)},
                {"label": "Courses", "value": str(courses)},
            ],
            "sections": [],
        }

    def _other_role_section(
        self, inst_id: uuid.UUID, uid: uuid.UUID, role: str, sec: str
    ) -> dict[str, Any]:
        _ = uid
        if role == "super_admin" and sec == "departments":
            depts = list(Department.objects.filter(institution_id=inst_id).order_by("code")[:100])
            return {
                "page_title": "Departments",
                "subtitle": "Live departments in database.",
                "sections": [
                    {
                        "title": "Departments",
                        "columns": ["Code", "Name", "Type", "Status"],
                        "rows": [
                            [
                                d.code,
                                d.name,
                                d.department_type,
                                "Active" if d.is_active else "Inactive",
                            ]
                            for d in depts
                        ],
                    }
                ],
            }
        if role == "accountant":
            txns = list(
                PaymentTransaction.objects.select_related("invoice")
                .filter(institution_id=inst_id)
                .order_by("-paid_at")[:30]
            )
            return {
                "page_title": f"{role_label(role)} Dashboard",
                "subtitle": "Live payment transactions from database.",
                "kpis": [{"label": "Transactions", "value": str(len(txns))}],
                "sections": [
                    {
                        "title": "Recent Payments",
                        "columns": ["Invoice", "Gateway", "Amount", "Status"],
                        "rows": [
                            [t.invoice.invoice_number, t.gateway, _fmt_money(t.amount), t.status]
                            for t in txns
                        ],
                    }
                ],
            }
        if role == "exam_controller":
            sessions = list(
                ExamSession.objects.filter(institution_id=inst_id).order_by("-start_date")[:30]
            )
            return {
                "page_title": f"{role_label(role)} Dashboard",
                "subtitle": "Live examination sessions from database.",
                "kpis": [{"label": "Exam Sessions", "value": str(len(sessions))}],
                "sections": [
                    {
                        "title": "Examination Sessions",
                        "columns": ["Code", "Name", "Start", "End", "Published"],
                        "rows": [
                            [
                                s.code,
                                s.name,
                                _fmt_date(s.start_date),
                                _fmt_date(s.end_date),
                                "Published" if s.results_published else "Pending",
                            ]
                            for s in sessions
                        ],
                    }
                ],
            }
        if role == "naac":
            cycles = list(AccreditationCycle.objects.filter(institution_id=inst_id)[:20])
            ev_count = EvidenceItem.objects.filter(institution_id=inst_id).count()
            return {
                "page_title": f"{role_label(role)} Dashboard",
                "subtitle": "Live accreditation cycles from database.",
                "kpis": [
                    {"label": "Cycles", "value": str(len(cycles))},
                    {"label": "Evidence Items", "value": str(ev_count)},
                ],
                "sections": [
                    {
                        "title": "Accreditation Cycles",
                        "columns": ["Code", "Title", "Framework", "Status"],
                        "rows": [[c.code, c.title, c.framework, c.status] for c in cycles],
                    }
                ],
            }
        progs = Programme.objects.filter(institution_id=inst_id).count()
        depts = Department.objects.filter(institution_id=inst_id).count()
        return {
            "page_title": f"{role_label(role)} Dashboard",
            "subtitle": "Live data from connected PostgreSQL database.",
            "kpis": [
                {"label": "Departments", "value": str(depts)},
                {"label": "Programmes", "value": str(progs)},
            ],
            "sections": [],
        }

    def perform_action(
        self,
        *,
        tenant_id: str,
        user_id: str,
        role: str,
        action: str,
        payload: dict[str, Any],
    ) -> ActionResult:
        inst_uuid = uuid.UUID(str(tenant_id))
        uid = uuid.UUID(str(user_id))

        with tenant_atomic(inst_uuid):
            if role == "student" and action == "stu-req":
                category = str(payload.get("category") or "General").strip()
                desc = str(payload.get("description") or "").strip()
                if len(desc) < 5:
                    return ActionResult(False, "Description must be at least 5 characters.")
                ticket = GrievanceTicket.objects.create(
                    institution_id=inst_uuid,
                    ticket_number=f"REQ-{uuid.uuid4().hex[:8].upper()}",
                    submitted_by_user_id=uid,
                    category=category,
                    subject=category,
                    description=desc,
                )
                return ActionResult(
                    True, f"Request {ticket.ticket_number} submitted.", record_id=str(ticket.id)
                )

            if role == "principal" and action == "pri-circular":
                title = str(payload.get("title") or "").strip()
                body = str(payload.get("message") or "").strip()
                if len(title) < 3 or len(body) < 3:
                    return ActionResult(False, "Title and message are required.")
                circ = Circular.objects.create(
                    institution_id=inst_uuid,
                    title=title,
                    body=body,
                    status="published",
                    published_at=timezone.now(),
                    published_by_id=uid,
                )
                return ActionResult(
                    True, f"Circular '{circ.title}' published.", record_id=str(circ.id)
                )

        return ActionResult(False, f"Action '{action}' is not yet wired to ORM for role '{role}'.")

    def get_workflows(self, *, tenant_id: str, user_id: str, role: str) -> dict[str, Any]:
        _ = user_id, role
        inst_uuid = uuid.UUID(str(tenant_id))
        with tenant_atomic(inst_uuid):
            reqs = list(
                ApprovalRequest.objects.filter(institution_id=inst_uuid).order_by("-created_at")[
                    :50
                ]
            )
            return {
                "page_title": "Institutional Workflows",
                "subtitle": "Live approval requests from database.",
                "kpis": [{"label": "Total Requests", "value": str(len(reqs))}],
                "sections": [
                    {
                        "title": "Approval Queue",
                        "columns": ["Title", "Entity", "Step", "Status", "Updated"],
                        "rows": [
                            [
                                r.title,
                                r.entity_type,
                                str(r.current_step),
                                r.status,
                                _fmt_date(r.decided_at or r.created_at),
                            ]
                            for r in reqs
                        ],
                    }
                ],
            }

    def get_v1_module(
        self, *, tenant_id: str, user_id: str, role: str, module_slug: str
    ) -> dict[str, Any]:
        _ = user_id, role
        spec = V1_MODULES_BY_SLUG[module_slug]
        inst_uuid = uuid.UUID(str(tenant_id))
        with tenant_atomic(inst_uuid):
            count = 0
            if module_slug == "academic":
                count = Course.objects.filter(institution_id=inst_uuid).count()
            elif module_slug == "examination":
                count = ExamSession.objects.filter(institution_id=inst_uuid).count()
            elif module_slug == "finance":
                count = FeeInvoice.objects.filter(institution_id=inst_uuid).count()
            elif module_slug == "hr":
                count = Employee.objects.filter(institution_id=inst_uuid).count()
            elif module_slug == "accreditation":
                count = AccreditationCycle.objects.filter(institution_id=inst_uuid).count()
            elif module_slug == "communication":
                count = Circular.objects.filter(institution_id=inst_uuid).count()
            return {
                "page_title": f"{spec.title} ({spec.code})",
                "subtitle": spec.description,
                "kpis": [{"label": "Live Records", "value": str(count)}],
                "sections": [],
            }
