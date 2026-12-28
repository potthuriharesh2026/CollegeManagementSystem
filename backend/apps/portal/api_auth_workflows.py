from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from asgiref.sync import sync_to_async
from django.utils import timezone
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query
from django_bolt.types import Request

from apps.academic.models import Course, CourseOffering, CourseRegistration, Programme
from apps.admission.models import (
    AdmissionApplication,
    AdmissionCycle,
    AdmissionEnquiry,
    StudentRecord,
)
from apps.communication.models import Circular, NotificationMessage
from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.models import OutboxEvent
from apps.core.rls import tenant_atomic
from apps.examination.models import ExamSession, StudentSemesterResult
from apps.finance.models import FeeInvoice, PaymentTransaction
from apps.graduation.models import DegreeCertificate
from apps.hr.models import Employee, LeaveRequest
from apps.portal.common import (
    get_portal_ext,
    iso_date,
    resolve_portal_ctx,
    resolve_portal_role,
    update_portal_ext,
)
from apps.system.audit import record_audit
from apps.system.auth import (
    AuthActor,
    extract_client_meta,
    load_user_roles_and_permissions,
    resolve_actor,
)
from apps.system.models import ApprovalDecision, ApprovalRequest, ApprovalWorkflow, User
from apps.system.schemas import LoginIn, PasswordChangeIn
from apps.system.services import auth_service
from apps.teaching.models import Assignment, ClassSession, CourseFeedback, CourseMaterial, Quiz

auth_workflows_router = Router(tags=["portal-auth-workflows"])


@auth_workflows_router.post("/auth/login", guards=[AllowAny()])
async def portal_login(request: Request, payload: dict[str, Any]) -> dict[str, Any]:
    email = str(payload.get("email") or "").strip()
    password = str(payload.get("password") or "")
    ip, ua = extract_client_meta(request)

    def _run() -> dict[str, Any]:
        pair = auth_service.login_user(
            LoginIn(
                email=email,
                password=password,
                totp_code=str(payload.get("totp_code") or ""),
                recovery_code=str(payload.get("recovery_code") or ""),
            ),
            ip_address=ip,
            user_agent=ua,
        )
        user = User.objects.select_related("institution").get(email=email.lower())
        role_codes, _ = load_user_roles_and_permissions(user)
        portal_role = resolve_portal_role(user, role_codes)
        dept_code = ""
        if user.institution_id:
            with tenant_atomic(user.institution_id):
                emp = (
                    Employee.objects.select_related("department")
                    .filter(institution_id=user.institution_id, user_id=user.id)
                    .first()
                )
                if emp and emp.department:
                    dept_code = emp.department.code
        return {
            "ok": True,
            "token": pair.access_token,
            "refresh_token": pair.refresh_token,
            "user": {
                "id": str(user.id),
                "email": user.email,
                "name": user.full_name or user.email,
                "role": portal_role,
                "department_id": dept_code or None,
            },
        }

    return await sync_to_async(_run)()


@auth_workflows_router.post("/auth/logout", guards=[AllowAny()])
async def portal_logout(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    await sync_to_async(auth_service.logout_session)(actor)
    return {"ok": True, "status": "logged_out"}


@auth_workflows_router.post("/auth/reset-password", guards=[AllowAny()])
async def portal_reset_password(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    old_pw = str(payload.get("current_password") or payload.get("old_password") or "")
    new_pw = str(payload.get("new_password") or "")
    await sync_to_async(auth_service.change_password)(
        actor, PasswordChangeIn(old_password=old_pw, new_password=new_pw)
    )
    return {"ok": True, "message": "Password updated successfully."}


def _approval_steps_for_type(req_type: str, days: int, day_locked: bool) -> list[str]:
    mapping: dict[str, list[str]] = {
        "attendance_correction": ["faculty", "hod"] if day_locked else ["faculty"],
        "bonafide_certificate": ["academic_admin"],
        "transfer_certificate": ["academic_admin", "accountant", "principal"],
        "profile_change": ["academic_admin"],
        "grievance": ["hod", "principal"],
        "hostel_room": ["non_teaching_staff"],
        "hostel_outpass": ["non_teaching_staff"],
        "transport_pass": ["non_teaching_staff"],
        "fee_concession": ["accountant", "principal"],
        "library_fine_waiver": ["library", "principal"],
        "revaluation": ["exam_controller"],
        "faculty_leave": ["hod", "principal"] if days > 3 else ["hod"],
        "staff_leave": ["principal"] if days > 3 else ["non_teaching_staff"],
        "timetable_change": ["hod", "academic_admin"],
        "purchase_resource": ["principal", "accountant"],
        "parent_request": ["hod"],
        "maintenance_complaint": ["non_teaching_staff"],
    }
    return mapping.get(req_type, ["principal"])


def _serialize_approval(req: ApprovalRequest) -> dict[str, Any]:
    meta = dict(req.payload or {})
    steps = list(meta.get("steps") or ["principal"])
    idx = max(0, min(req.current_step - 1, len(steps) - 1)) if steps else 0
    owner = steps[idx] if req.status == ApprovalRequest.Status.PENDING and steps else ""
    status_map = {
        ApprovalRequest.Status.PENDING: "Pending",
        ApprovalRequest.Status.APPROVED: "Approved",
        ApprovalRequest.Status.REJECTED: "Rejected",
        ApprovalRequest.Status.CANCELLED: "Returned",
    }
    display_status = str(meta.get("ui_status") or status_map.get(req.status, req.status))
    trail = [
        {
            "step": d.step_order,
            "decision": d.decision.title(),
            "reason": d.comment,
            "decided_at": d.decided_at.isoformat(),
        }
        for d in req.decisions.all()
    ]
    return {
        "id": str(req.id),
        "type": str(meta.get("type") or req.entity_type),
        "title": req.title,
        "details": str(meta.get("details") or ""),
        "requester_name": str(
            meta.get("requester_name") or req.requested_by.full_name or req.requested_by.email
        ),
        "requester_id": str(req.requested_by_id),
        "steps": steps,
        "current_owner": owner,
        "status": display_status,
        "trail": trail,
        "created_at": req.created_at.isoformat(),
    }


def _get_or_create_portal_workflow(inst_id: UUID) -> ApprovalWorkflow:
    wf, _ = ApprovalWorkflow.objects.get_or_create(
        institution_id=inst_id,
        code="PORTAL_GENERAL",
        defaults={
            "name": "Portal Multi-Step Approval",
            "entity_type": "PortalRequest",
            "steps_config": [
                {"step_order": 1, "role_code": "INSTITUTION_ADMIN", "label": "Review"}
            ],
            "is_active": True,
        },
    )
    return wf


@auth_workflows_router.get("/approvals", guards=[AllowAny()])
async def list_approvals(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        with tenant_atomic(ctx.inst_id):
            reqs = list(
                ApprovalRequest.objects.select_related("requested_by")
                .prefetch_related("decisions")
                .filter(institution_id=ctx.inst_id)
                .order_by("-created_at")[:100]
            )
            queue: list[dict[str, Any]] = []
            mine: list[dict[str, Any]] = []
            for r in reqs:
                item = _serialize_approval(r)
                if r.requested_by_id == ctx.user.id:
                    mine.append(item)
                if (
                    item["status"] == "Pending"
                    and (
                        item["current_owner"] == ctx.portal_role or ctx.portal_role == "super_admin"
                    )
                    and r.requested_by_id != ctx.user.id
                ):
                    queue.append(item)
            return {"ok": True, "approval_queue": queue, "my_requests": mine}

    return await sync_to_async(_run)()


@auth_workflows_router.post("/approvals", status_code=201, guards=[AllowAny()])
async def submit_approval(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        req_type = str(payload.get("type") or "maintenance_complaint")
        title = str(payload.get("title") or req_type.replace("_", " ")).strip()
        details = str(payload.get("details") or "").strip()
        days = int(payload.get("days") or 1)
        day_locked = bool(payload.get("day_locked", False))
        steps = _approval_steps_for_type(req_type, days, day_locked)

        with tenant_atomic(ctx.inst_id):
            wf = _get_or_create_portal_workflow(ctx.inst_id)
            req = ApprovalRequest.objects.create(
                institution_id=ctx.inst_id,
                workflow=wf,
                entity_type="PortalRequest",
                entity_id=ctx.user.id,
                title=title,
                payload={
                    "type": req_type,
                    "details": details,
                    "days": days,
                    "day_locked": day_locked,
                    "steps": steps,
                    "requester_name": ctx.user.full_name or ctx.user.email,
                },
                requested_by=ctx.user,
                status=ApprovalRequest.Status.PENDING,
                current_step=1,
            )
            record_audit(
                institution_id=ctx.inst_id,
                action="portal.approval.submitted",
                resource_type="ApprovalRequest",
                resource_id=req.id,
                actor_user_id=ctx.user.id,
                actor_email=ctx.user.email,
                metadata={"type": req_type, "steps": steps},
            )
            return {"ok": True, "request": _serialize_approval(req)}

    return await sync_to_async(_run)()


@auth_workflows_router.post("/approvals/{req_id}/decide", guards=[AllowAny()])
async def decide_approval(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    req_id: UUID,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        decision_raw = str(payload.get("decision") or "").strip().lower()
        reason = str(payload.get("reason") or "").strip()
        if decision_raw not in {"approved", "rejected", "returned"}:
            raise ValidationDomainError("decision must be Approved, Rejected, or Returned")
        if decision_raw in {"rejected", "returned"} and not reason:
            raise ValidationDomainError("Written reason is required for Rejection or Return")

        with tenant_atomic(ctx.inst_id):
            req = (
                ApprovalRequest.objects.select_for_update()
                .select_related("requested_by")
                .prefetch_related("decisions")
                .filter(institution_id=ctx.inst_id, id=req_id)
                .first()
            )
            if req is None:
                raise NotFoundError("Approval request not found")
            if req.requested_by_id == ctx.user.id:
                raise ValidationDomainError("Requesters cannot decide their own approval request")

            meta = dict(req.payload or {})
            steps = list(meta.get("steps") or ["principal"])
            ApprovalDecision.objects.create(
                institution_id=ctx.inst_id,
                approval_request=req,
                step_order=req.current_step,
                decided_by=ctx.user,
                decision=(
                    ApprovalDecision.Decision.APPROVED
                    if decision_raw == "approved"
                    else ApprovalDecision.Decision.REJECTED
                ),
                comment=f"[{decision_raw.upper()}] {reason}".strip()
                if decision_raw == "returned"
                else reason,
            )

            if decision_raw == "approved":
                if req.current_step < len(steps):
                    req.current_step += 1
                    meta["ui_status"] = "Pending"
                else:
                    req.status = ApprovalRequest.Status.APPROVED
                    req.decided_at = timezone.now()
                    meta["ui_status"] = "Approved"
            elif decision_raw == "rejected":
                req.status = ApprovalRequest.Status.REJECTED
                req.decided_at = timezone.now()
                meta["ui_status"] = "Rejected"
            else:
                req.status = ApprovalRequest.Status.CANCELLED
                meta["ui_status"] = "Returned"

            req.payload = meta
            req.save(
                update_fields=["status", "current_step", "decided_at", "payload", "updated_at"]
            )
            return {"ok": True, "request": _serialize_approval(req)}

    return await sync_to_async(_run)()


@auth_workflows_router.post("/approvals/{req_id}/resubmit", guards=[AllowAny()])
async def resubmit_approval(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    req_id: UUID,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        with tenant_atomic(ctx.inst_id):
            req = (
                ApprovalRequest.objects.select_for_update()
                .select_related("requested_by")
                .prefetch_related("decisions")
                .filter(institution_id=ctx.inst_id, id=req_id, requested_by=ctx.user)
                .first()
            )
            if req is None:
                raise NotFoundError("Approval request not found")
            meta = dict(req.payload or {})
            if payload.get("details"):
                meta["details"] = str(payload["details"])
            meta["ui_status"] = "Pending"
            req.status = ApprovalRequest.Status.PENDING
            req.current_step = 1
            req.decided_at = None
            req.payload = meta
            req.save(
                update_fields=["status", "current_step", "decided_at", "payload", "updated_at"]
            )
            return {"ok": True, "request": _serialize_approval(req)}

    return await sync_to_async(_run)()


@auth_workflows_router.get("/workflows/notifications", guards=[AllowAny()])
async def workflow_notifications(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    role: Annotated[str | None, Query()] = None,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        target_role = role or ctx.portal_role
        with tenant_atomic(ctx.inst_id):
            circs = list(
                Circular.objects.filter(
                    institution_id=ctx.inst_id, status=Circular.Status.PUBLISHED
                ).order_by("-published_at", "-created_at")[:15]
            )
            msgs = list(
                NotificationMessage.objects.filter(institution_id=ctx.inst_id).order_by(
                    "-created_at"
                )[:15]
            )
            items: list[dict[str, Any]] = [
                {
                    "id": str(c.id),
                    "source_module": c.category.lower(),
                    "title": c.title,
                    "message": c.body,
                    "role": target_role,
                    "date": iso_date(c.published_at or c.created_at),
                }
                for c in circs
            ]
            for m in msgs:
                items.append(
                    {
                        "id": str(m.id),
                        "source_module": m.category.lower(),
                        "title": m.subject or m.category,
                        "message": m.body,
                        "role": target_role,
                        "date": iso_date(m.created_at),
                    }
                )
            return {"ok": True, "notifications": items[:25]}

    return await sync_to_async(_run)()


@auth_workflows_router.get("/workflows/catalog", guards=[AllowAny()])
async def workflow_catalog(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        with tenant_atomic(ctx.inst_id):
            catalog = [
                {
                    "code": "A",
                    "name": "Admission & Students",
                    "status": "Active",
                    "records": StudentRecord.objects.filter(institution_id=ctx.inst_id).count(),
                },
                {
                    "code": "B",
                    "name": "Academic",
                    "status": "Active",
                    "records": Course.objects.filter(institution_id=ctx.inst_id).count(),
                },
                {"code": "C", "name": "Teaching & Learning", "status": "Active"},
                {
                    "code": "D",
                    "name": "Examination & Results",
                    "status": "Active",
                    "records": ExamSession.objects.filter(institution_id=ctx.inst_id).count(),
                },
                {
                    "code": "E",
                    "name": "Finance",
                    "status": "Active",
                    "records": FeeInvoice.objects.filter(institution_id=ctx.inst_id).count(),
                },
                {
                    "code": "F",
                    "name": "Human Resources",
                    "status": "Active",
                    "records": Employee.objects.filter(institution_id=ctx.inst_id).count(),
                },
                {"code": "G", "name": "Campus Operations", "status": "Active"},
                {"code": "H", "name": "Student Development", "status": "Active"},
                {"code": "I", "name": "Placement", "status": "Active"},
                {"code": "J", "name": "Research", "status": "Active"},
                {
                    "code": "K",
                    "name": "Graduation",
                    "status": "Active",
                    "records": DegreeCertificate.objects.filter(institution_id=ctx.inst_id).count(),
                },
                {"code": "L", "name": "Alumni", "status": "Active"},
                {"code": "M", "name": "Accreditation", "status": "Active"},
                {"code": "N", "name": "Communication", "status": "Active"},
                {"code": "O", "name": "Administration & System", "status": "Active"},
                {"code": "P", "name": "Sports & Athletics", "status": "Portal Extension"},
                {"code": "Q", "name": "NCC", "status": "Portal Extension"},
                {"code": "R", "name": "NSS", "status": "Portal Extension"},
                {"code": "S", "name": "Cultural & Arts", "status": "Portal Extension"},
                {"code": "T", "name": "Student Clubs", "status": "Portal Extension"},
                {"code": "U", "name": "Campus Health & Wellness", "status": "Portal Extension"},
            ]
            return {"ok": True, "catalog": catalog}

    return await sync_to_async(_run)()


@auth_workflows_router.get("/workflows/lifecycle", guards=[AllowAny()])
async def workflow_lifecycle(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        with tenant_atomic(ctx.inst_id):
            prog_map = {p.id: p for p in Programme.objects.filter(institution_id=ctx.inst_id)}
            admissions = [
                {
                    "id": str(a.id),
                    "applicant_name": a.applicant_name,
                    "email": a.email,
                    "course": (
                        prog_map[a.programme_id].name if a.programme_id in prog_map else "B.Tech"
                    ),
                    "status": a.status,
                    "applied_on": iso_date(a.created_at),
                }
                for a in AdmissionApplication.objects.filter(institution_id=ctx.inst_id).order_by(
                    "-created_at"
                )[:30]
            ]
            registrations = [
                {
                    "id": str(r.id),
                    "student_id": str(r.student_user_id),
                    "course": r.course_offering.course.code,
                    "status": r.status,
                }
                for r in CourseRegistration.objects.select_related("course_offering__course")
                .filter(institution_id=ctx.inst_id)
                .order_by("-created_at")[:30]
            ]
            payments = [
                {
                    "id": str(p.id),
                    "amount": float(p.amount),
                    "gateway": p.gateway,
                    "status": p.status,
                    "date": iso_date(p.created_at),
                }
                for p in PaymentTransaction.objects.filter(institution_id=ctx.inst_id).order_by(
                    "-created_at"
                )[:30]
            ]
            results = [
                {
                    "id": str(sr.id),
                    "student_id": str(sr.student_user_id),
                    "sgpa": float(sr.sgpa),
                    "cgpa": float(sr.cgpa),
                    "status": sr.result_status,
                }
                for sr in StudentSemesterResult.objects.filter(institution_id=ctx.inst_id).order_by(
                    "-created_at"
                )[:30]
            ]
            leaves = [
                {
                    "id": str(lv.id),
                    "employee_id": str(lv.employee_id),
                    "from_date": str(lv.start_date),
                    "to_date": str(lv.end_date),
                    "status": lv.status,
                }
                for lv in LeaveRequest.objects.filter(institution_id=ctx.inst_id).order_by(
                    "-created_at"
                )[:30]
            ]
            return {
                "ok": True,
                "admissions": admissions,
                "registrations": registrations,
                "payments": payments,
                "results": results,
                "leaves": leaves,
            }

    return await sync_to_async(_run)()


@auth_workflows_router.post("/workflows/admissions", status_code=201, guards=[AllowAny()])
async def workflow_submit_admission(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        name = str(payload.get("applicant_name") or "").strip()
        email = str(payload.get("email") or "").strip().lower()
        if not name or not email:
            raise ValidationDomainError("applicant_name and email are required")

        with tenant_atomic(ctx.inst_id):
            cycle = AdmissionCycle.objects.filter(
                institution_id=ctx.inst_id, is_active=True
            ).first()
            if cycle is None:
                cycle = AdmissionCycle.objects.create(
                    institution_id=ctx.inst_id,
                    code="ADM-2026",
                    name="2026 Admission Cycle",
                    start_date="2026-01-01",
                    end_date="2026-08-31",
                    is_active=True,
                )
            prog = Programme.objects.filter(institution_id=ctx.inst_id).first()
            if prog is None:
                prog = Programme.objects.create(
                    institution_id=ctx.inst_id,
                    code="BTECH-CSE",
                    name=str(payload.get("course") or "B.Tech CSE"),
                )
            AdmissionEnquiry.objects.create(
                institution_id=ctx.inst_id,
                cycle=cycle,
                applicant_name=name,
                email=email,
                programme_id=prog.id,
                status=AdmissionEnquiry.Status.CONVERTED,
            )
            app_count = AdmissionApplication.objects.filter(institution_id=ctx.inst_id).count()
            app_num = f"APP-{app_count + 1001}"
            app = AdmissionApplication.objects.create(
                institution_id=ctx.inst_id,
                cycle=cycle,
                application_number=app_num,
                applicant_name=name,
                email=email,
                programme_id=prog.id,
                status=AdmissionApplication.Status.SUBMITTED,
            )
            return {"ok": True, "id": str(app.id), "application_number": app.application_number}

    return await sync_to_async(_run)()


@auth_workflows_router.get("/workflows/activities", guards=[AllowAny()])
async def workflow_activities(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        ext = get_portal_ext(ctx.institution)
        regs = list(ext.get("activity_registrations") or [])
        return {
            "ok": True,
            "modules_p_to_u": [
                {"code": "P", "name": "Sports & Athletics"},
                {"code": "Q", "name": "NCC"},
                {"code": "R", "name": "NSS"},
                {"code": "S", "name": "Cultural & Arts"},
                {"code": "T", "name": "Student Clubs"},
                {"code": "U", "name": "Campus Health & Wellness"},
            ],
            "registrations": regs,
        }

    return await sync_to_async(_run)()


@auth_workflows_router.post("/workflows/activities/register", status_code=201, guards=[AllowAny()])
async def workflow_register_activity(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        domain_code = str(payload.get("domain_code") or "P").strip().upper()
        student_id = str(payload.get("student_id") or ctx.user.email).strip()
        title = str(payload.get("title") or "Campus Activity").strip()

        def _mutate(ext: dict[str, Any]) -> dict[str, Any]:
            regs = list(ext.get("activity_registrations") or [])
            if any(
                r.get("domain_code") == domain_code
                and r.get("student_id") == student_id
                and r.get("title") == title
                for r in regs
            ):
                raise ConflictError("Already registered for this activity")
            rec = {
                "id": f"ACT-{len(regs) + 1}",
                "domain_code": domain_code,
                "student_id": student_id,
                "title": title,
                "status": "Registered",
                "registered_at": timezone.now().isoformat(),
            }
            regs.insert(0, rec)
            ext["activity_registrations"] = regs
            return rec

        rec = update_portal_ext(ctx.inst_id, _mutate)
        return {"ok": True, "registration": rec}

    return await sync_to_async(_run)()


@auth_workflows_router.get("/workflows/events", guards=[AllowAny()])
async def workflow_events(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        with tenant_atomic(ctx.inst_id):
            events = [
                {
                    "id": str(ev.id),
                    "event_type": ev.event_type,
                    "aggregate_type": ev.aggregate_type,
                    "status": ev.status,
                    "created_at": ev.created_at.isoformat(),
                }
                for ev in OutboxEvent.objects.filter(institution_id=ctx.inst_id).order_by(
                    "-created_at"
                )[:50]
            ]
            return {"ok": True, "events": events}

    return await sync_to_async(_run)()


@auth_workflows_router.get("/teaching/progress", guards=[AllowAny()])
async def portal_teaching_progress(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> list[dict[str, Any]]:
    def _run() -> list[dict[str, Any]]:
        ctx = resolve_portal_ctx(actor)
        with tenant_atomic(ctx.inst_id):
            offs = list(
                CourseOffering.objects.select_related("course").filter(institution_id=ctx.inst_id)
            )
            if ctx.portal_role == "student":
                reg_ids = set(
                    CourseRegistration.objects.filter(
                        institution_id=ctx.inst_id, student_user_id=ctx.user.id
                    ).values_list("course_offering_id", flat=True)
                )
                if reg_ids:
                    offs = [o for o in offs if o.id in reg_ids]
            out: list[dict[str, Any]] = []
            for o in offs[:30]:
                sess_cnt = ClassSession.objects.filter(
                    institution_id=ctx.inst_id, course_offering_id=o.id
                ).count()
                asgn_cnt = Assignment.objects.filter(
                    institution_id=ctx.inst_id, course_offering_id=o.id
                ).count()
                mat_cnt = CourseMaterial.objects.filter(
                    institution_id=ctx.inst_id, course_offering_id=o.id
                ).count()
                quiz_cnt = Quiz.objects.filter(
                    institution_id=ctx.inst_id, course_offering_id=o.id
                ).count()
                out.append(
                    {
                        "id": str(o.id),
                        "course_code": o.course.code,
                        "course_title": o.course.title,
                        "sessions_conducted": sess_cnt,
                        "assignments_count": asgn_cnt,
                        "materials_count": mat_cnt,
                        "quizzes_count": quiz_cnt,
                    }
                )
            return out

    return await sync_to_async(_run)()


@auth_workflows_router.get("/teaching/feedback", guards=[AllowAny()])
async def portal_teaching_feedback(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> list[dict[str, Any]]:
    def _run() -> list[dict[str, Any]]:
        ctx = resolve_portal_ctx(actor)
        with tenant_atomic(ctx.inst_id):
            qs = CourseFeedback.objects.filter(institution_id=ctx.inst_id)
            if ctx.portal_role == "student":
                qs = qs.filter(student_user_id=ctx.user.id)
            rows = list(qs.order_by("-created_at")[:50])
            return [
                {
                    "id": str(r.id),
                    "course_offering_id": str(r.course_offering_id),
                    "rating": r.rating,
                    "comments": r.comments,
                }
                for r in rows
            ]

    return await sync_to_async(_run)()
