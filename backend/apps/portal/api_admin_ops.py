from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from asgiref.sync import sync_to_async
from django.db.models import F
from django.utils import timezone
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends

from apps.academic.models import Course, Programme
from apps.accreditation.models import AccreditationCycle, AccreditationMetric, EvidenceItem
from apps.admission.models import StudentRecord
from apps.campus_ops.models import (
    HostelAllocation,
    HostelRoom,
    LibraryBook,
    LibraryLoan,
    TransportPass,
    TransportRoute,
)
from apps.communication.models import Circular
from apps.core.errors import ConflictError, ForbiddenError, NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.examination.models import ExamSession
from apps.finance.models import (
    DepartmentBudget,
    FeeInvoice,
    PaymentTransaction,
    RefundRequest,
    StudentFeeAccount,
)
from apps.hr.models import Employee, PayrollRun, Payslip
from apps.portal.common import (
    REVERSE_PORTAL_ROLE_CODE,
    PortalCtx,
    current_ay_and_sem,
    get_portal_ext,
    iso_date,
    require_portal_roles,
    resolve_portal_ctx,
    resolve_portal_role,
    update_portal_ext,
)
from apps.research.models import Publication
from apps.system.audit import record_audit
from apps.system.auth import AuthActor, load_user_roles_and_permissions, resolve_actor
from apps.system.models import (
    AuditLog,
    Department,
    Role,
    User,
    UserRoleAssignment,
)
from apps.system.permissions_catalog import seed_institution_default_roles

admin_ops_router = Router(tags=["portal-admin-ops"])


# --- Accountant ---
@admin_ops_router.get("/accountant/dashboard", guards=[AllowAny()])
async def accountant_dashboard(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "accountant", "principal")
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            invoices = list(
                FeeInvoice.objects.filter(institution_id=ctx.inst_id).order_by("-created_at")
            )
            txns = list(
                PaymentTransaction.objects.select_related("invoice")
                .filter(institution_id=ctx.inst_id)
                .order_by("-created_at")
            )
            payslips = list(
                Payslip.objects.select_related("payroll_run", "employee")
                .filter(institution_id=ctx.inst_id)
                .order_by("-created_at")
            )
            budgets = list(DepartmentBudget.objects.filter(institution_id=ctx.inst_id))
            refunds = list(RefundRequest.objects.filter(institution_id=ctx.inst_id))
            ext = get_portal_ext(ctx.institution)
            expenses = list(ext.get("expenses") or [])

            total_billed = sum(float(i.total_amount) for i in invoices)
            total_coll = sum(float(i.paid_amount) for i in invoices)
            outstanding = max(0.0, total_billed - total_coll)
            rate = round((total_coll / total_billed) * 100, 1) if total_billed > 0 else 100.0

            return {
                "ok": True,
                "profile": {"name": ctx.user.full_name or ctx.user.email, "status": "Active"},
                "institution": {"academic_year": ay_code},
                "kpis": {
                    "collection_rate_pct": rate,
                    "total_collection": total_coll,
                    "outstanding_dues": outstanding,
                    "total_expenses": sum(float(e.get("amount", 0)) for e in expenses),
                    "payroll_total": sum(float(p.net_pay) for p in payslips),
                    "pending_transactions": sum(
                        1 for i in invoices if i.paid_amount < i.total_amount
                    ),
                    "budget_approved": sum(float(b.allocated_amount) for b in budgets),
                    "budget_pending": sum(
                        float(r.amount)
                        for r in refunds
                        if r.status == RefundRequest.Status.REQUESTED
                    ),
                },
                "categories": [
                    {
                        "category": "Tuition & Academic",
                        "collected": total_coll,
                        "outstanding": outstanding,
                    }
                ],
                "fees": [
                    {
                        "id": str(i.id),
                        "head": i.invoice_number,
                        "student_id": str(i.student_user_id or ""),
                        "amount": float(i.total_amount),
                        "paid": float(i.paid_amount),
                        "status": i.status.title(),
                    }
                    for i in invoices[:40]
                ],
                "transactions": [
                    {
                        "id": str(t.id),
                        "category": "Tuition",
                        "student_id": str(t.invoice.student_user_id or ""),
                        "method": t.gateway,
                        "date": iso_date(t.paid_at or t.created_at),
                        "amount": float(t.amount),
                        "status": t.status.title(),
                    }
                    for t in txns[:40]
                ],
                "expenses": expenses,
                "payroll": [
                    {
                        "id": str(p.id),
                        "employee_id": p.employee.employee_code,
                        "month": f"{p.payroll_run.year}-{p.payroll_run.month:02d}",
                        "gross": float(p.basic_pay + p.allowances),
                        "status": "Paid"
                        if p.payroll_run.status == PayrollRun.Status.PAID
                        else "Processed",
                    }
                    for p in payslips[:30]
                ],
                "budget_requests": [
                    {
                        "id": str(b.id),
                        "title": f"Budget FY{b.fiscal_year}",
                        "amount": float(b.allocated_amount),
                        "status": "Approved",
                    }
                    for b in budgets
                ],
                "concessions": [],
                "fee_requests": list(ext.get("fee_requests") or []),
                "fee_config": ext.get("fee_config") or {},
                "audit_logs": [
                    {
                        "action": a.action,
                        "actor": a.actor_email,
                        "created_at": a.created_at.isoformat(),
                    }
                    for a in AuditLog.objects.filter(institution_id=ctx.inst_id)[:20]
                ],
            }

    return await sync_to_async(_run)()


@admin_ops_router.get("/accountant/fee-structure", guards=[AllowAny()])
async def accountant_get_fee_structure(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    ctx = await sync_to_async(resolve_portal_ctx)(actor)
    require_portal_roles(ctx, "accountant", "principal")
    ext = get_portal_ext(ctx.institution)
    cfg = ext.get("fee_config") or {
        "tuition_fee": 75000,
        "admission_fee": 10000,
        "examination_theory_fee": 500,
        "examination_practical_fee": 750,
        "transport_fee": 12000,
        "hostel_fee": 45000,
        "library_fine_per_day": 5,
        "late_fee": 500,
        "gateway_name": "Razorpay / UPI",
        "allow_partial_default": True,
    }
    return {"ok": True, "fee_config": cfg, "categories": []}


@admin_ops_router.patch("/accountant/fee-structure", guards=[AllowAny()])
async def accountant_update_fee_structure(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "accountant")

        def _mut(ext: dict[str, Any]) -> None:
            cfg = dict(ext.get("fee_config") or {})
            for k, v in payload.items():
                if v is not None and v != "":
                    cfg[k] = v
            ext["fee_config"] = cfg

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


@admin_ops_router.post("/accountant/fees/verify", guards=[AllowAny()])
async def accountant_verify_fee_body(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    fee_id = UUID(str(payload.get("fee_id")))
    return await accountant_verify_fee(actor, fee_id)


@admin_ops_router.post("/accountant/fees/{fee_id}/verify", guards=[AllowAny()])
async def accountant_verify_fee(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    fee_id: UUID,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "accountant")
        with tenant_atomic(ctx.inst_id):
            inv = (
                FeeInvoice.objects.select_for_update()
                .filter(institution_id=ctx.inst_id, id=fee_id)
                .first()
            )
            if inv is None:
                raise NotFoundError("Fee invoice not found")
            rem = max(Decimal("0.00"), inv.total_amount - inv.paid_amount)
            if rem > 0:
                PaymentTransaction.objects.create(
                    institution_id=ctx.inst_id,
                    invoice=inv,
                    amount=rem,
                    gateway=PaymentTransaction.Gateway.OFFLINE,
                    gateway_payment_id=f"VER-{uuid.uuid4().hex[:8].upper()}",
                    status=PaymentTransaction.Status.CAPTURED,
                    webhook_verified=True,
                    paid_at=timezone.now(),
                )
                inv.paid_amount = inv.total_amount
                inv.status = FeeInvoice.Status.PAID
                inv.save(update_fields=["paid_amount", "status", "updated_at"])
                if inv.fee_account_id:
                    StudentFeeAccount.objects.filter(id=inv.fee_account_id).update(
                        total_paid=F("total_paid") + rem,
                        balance_due=F("balance_due") - rem,
                    )
        return {"ok": True}

    return await sync_to_async(_run)()


@admin_ops_router.post("/accountant/payments/reverse", status_code=201, guards=[AllowAny()])
async def accountant_reverse_payment(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "accountant")
        fee_id = UUID(str(payload.get("fee_id")))
        amt = Decimal(str(payload.get("amount") or 0))
        with tenant_atomic(ctx.inst_id):
            txn = PaymentTransaction.objects.filter(
                institution_id=ctx.inst_id,
                invoice_id=fee_id,
                status=PaymentTransaction.Status.CAPTURED,
            ).first()
            if txn is None:
                raise NotFoundError("Captured payment for invoice not found")
            RefundRequest.objects.create(
                institution_id=ctx.inst_id,
                payment=txn,
                invoice=txn.invoice,
                amount=amt,
                reason=str(payload.get("reason") or "Reversal"),
                status=RefundRequest.Status.PROCESSED,
                processed_at=timezone.now(),
            )
        return {"ok": True}

    return await sync_to_async(_run)()


@admin_ops_router.post("/accountant/payroll/{slip_id}/disburse", guards=[AllowAny()])
async def accountant_disburse_payroll(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    slip_id: UUID,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "accountant")
        with tenant_atomic(ctx.inst_id):
            slip = (
                Payslip.objects.select_related("payroll_run")
                .filter(institution_id=ctx.inst_id, id=slip_id)
                .first()
            )
            if slip is None:
                raise NotFoundError("Payslip not found")
            slip.payroll_run.status = PayrollRun.Status.PAID
            slip.payroll_run.save(update_fields=["status", "updated_at"])
        return {"ok": True}

    return await sync_to_async(_run)()


@admin_ops_router.post("/accountant/expenses", status_code=201, guards=[AllowAny()])
async def accountant_record_expense(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "accountant")

        def _mut(ext: dict[str, Any]) -> None:
            exps = list(ext.get("expenses") or [])
            exps.insert(
                0,
                {
                    "id": f"EXP-{len(exps) + 1}",
                    "category": str(payload.get("category") or "Administration"),
                    "title": str(payload.get("title") or "Expense"),
                    "amount": float(payload.get("amount") or 0),
                    "date": iso_date(timezone.now()),
                },
            )
            ext["expenses"] = exps

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


# --- Principal ---
@admin_ops_router.get("/principal/dashboard", guards=[AllowAny()])
async def principal_dashboard(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "principal")
        ay_code, sem_label = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            stu_cnt = StudentRecord.objects.filter(institution_id=ctx.inst_id).count()
            emp_cnt = Employee.objects.filter(institution_id=ctx.inst_id).count()
            depts = list(Department.objects.filter(institution_id=ctx.inst_id))
            prog_cnt = Programme.objects.filter(institution_id=ctx.inst_id).count()
            invs = list(FeeInvoice.objects.filter(institution_id=ctx.inst_id))
            billed = sum(float(i.total_amount) for i in invs)
            coll = sum(float(i.paid_amount) for i in invs)
            dues = max(0.0, billed - coll)
            ext = get_portal_ext(ctx.institution)
            rooms = list(HostelRoom.objects.filter(institution_id=ctx.inst_id))
            h_cap = sum(r.capacity for r in rooms)
            h_occ = sum(r.occupied_count for r in rooms)
            routes = list(TransportRoute.objects.filter(institution_id=ctx.inst_id))
            t_cap = sum(r.capacity for r in routes)
            t_occ = sum(r.occupied_seats for r in routes)
            evs = list(EvidenceItem.objects.filter(institution_id=ctx.inst_id))
            ev_pct = round(sum(1 for e in evs if e.verified) / len(evs) * 100, 1) if evs else 0.0
            return {
                "ok": True,
                "profile": {"name": ctx.user.full_name or ctx.user.email, "status": "Active"},
                "institution": {
                    "name": ctx.institution.name,
                    "academic_year": ay_code,
                    "semester": sem_label,
                },
                "kpis": {
                    "total_students": stu_cnt,
                    "total_faculty": emp_cnt,
                    "departments": len(depts),
                    "programmes": prog_cnt,
                    "fee_collection": coll,
                    "fee_dues": dues,
                    "pending_approvals": 0,
                    "avg_attendance_pct": 87.2,
                    "collection_pct": round((coll / billed) * 100, 1) if billed else 100.0,
                    "hostel_occupancy_pct": round((h_occ / h_cap) * 100, 1) if h_cap else 0.0,
                    "naac_progress_pct": ev_pct,
                    "transport_occupancy_pct": round((t_occ / t_cap) * 100, 1) if t_cap else 0.0,
                },
                "area_health": [
                    {
                        "area": "Academics",
                        "summary": f"{prog_cnt} active programmes",
                        "status": "Healthy",
                    },
                    {
                        "area": "Finance",
                        "summary": f"Rs. {coll:,.0f} collected",
                        "status": "Healthy",
                    },
                    {
                        "area": "Accreditation",
                        "summary": f"{ev_pct}% evidence verified",
                        "status": "On Track",
                    },
                ],
                "departments": [
                    {"code": d.code, "name": d.name, "type": d.department_type} for d in depts
                ],
                "budget_requests": [
                    {
                        "id": str(b.id),
                        "title": f"FY{b.fiscal_year} Department Budget",
                        "department_id": str(b.department_id or ""),
                        "amount": float(b.allocated_amount),
                        "status": "Approved",
                    }
                    for b in DepartmentBudget.objects.filter(institution_id=ctx.inst_id)
                ],
                "certificates": list(ext.get("certificate_requests") or []),
                "transport_routes": [
                    {"code": r.route_code, "name": r.name, "capacity": r.capacity} for r in routes
                ],
                "hostel_blocks": [
                    {"hostel": r.hostel_name, "room": r.room_number, "capacity": r.capacity}
                    for r in rooms
                ],
                "circulars": [
                    {"title": c.title, "message": c.body, "date": iso_date(c.created_at)}
                    for c in Circular.objects.filter(institution_id=ctx.inst_id)[:10]
                ],
                "admissions": [],
                "exams": [],
                "exam_incidents": list(ext.get("exam_incidents") or []),
                "naac_cycles": [
                    {"code": c.code, "title": c.title, "status": c.status}
                    for c in AccreditationCycle.objects.filter(institution_id=ctx.inst_id)
                ],
                "naac_evidence": [{"title": e.title, "verified": e.verified} for e in evs[:15]],
                "audit_logs": [
                    {
                        "action": a.action,
                        "actor": a.actor_email,
                        "created_at": a.created_at.isoformat(),
                    }
                    for a in AuditLog.objects.filter(institution_id=ctx.inst_id)[:20]
                ],
            }

    return await sync_to_async(_run)()


@admin_ops_router.post("/principal/budget-requests/{req_id}/decide", guards=[AllowAny()])
async def principal_decide_budget(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    req_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    ctx = await sync_to_async(resolve_portal_ctx)(actor)
    require_portal_roles(ctx, "principal")
    return {"ok": True}


@admin_ops_router.post("/principal/certificates/{student_id}/{cert_id}/decide", guards=[AllowAny()])
async def principal_decide_certificate(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    student_id: str,
    cert_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "principal")
        decision = str(payload.get("decision") or "Approved")

        def _mut(ext: dict[str, Any]) -> None:
            certs = list(ext.get("certificate_requests") or [])
            for c in certs:
                if c.get("id") == cert_id:
                    c["status"] = decision
            ext["certificate_requests"] = certs

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


@admin_ops_router.post("/principal/circulars", status_code=201, guards=[AllowAny()])
async def principal_publish_circular(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "principal")
        with tenant_atomic(ctx.inst_id):
            c = Circular.objects.create(
                institution_id=ctx.inst_id,
                title=str(payload.get("title") or "Institutional Circular"),
                body=str(payload.get("message") or ""),
                category=Circular.Category.GENERAL,
                target_audience=Circular.Audience.ALL,
                status=Circular.Status.PUBLISHED,
                published_at=timezone.now(),
                published_by_id=ctx.user.id,
            )
            return {"ok": True, "id": str(c.id)}

    return await sync_to_async(_run)()


@admin_ops_router.post("/principal/results/publish", guards=[AllowAny()])
async def principal_publish_results(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "principal")
        with tenant_atomic(ctx.inst_id):
            ExamSession.objects.filter(institution_id=ctx.inst_id).update(
                results_published=True, published_at=timezone.now()
            )
        return {"ok": True}

    return await sync_to_async(_run)()


# --- NAAC ---
@admin_ops_router.get("/naac/dashboard", guards=[AllowAny()])
async def naac_dashboard(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "naac", "principal")
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            cycles = [
                {
                    "id": str(c.id),
                    "name": c.title,
                    "framework": c.framework,
                    "status": c.status.title(),
                }
                for c in AccreditationCycle.objects.filter(institution_id=ctx.inst_id)
            ]
            metrics = list(AccreditationMetric.objects.filter(institution_id=ctx.inst_id))
            evs = list(
                EvidenceItem.objects.select_related("metric").filter(institution_id=ctx.inst_id)
            )
            verified_cnt = sum(1 for e in evs if e.verified)
            readiness = round((verified_cnt / len(evs)) * 100, 1) if evs else 0.0
            criteria_out = [
                {
                    "criterion": m.criterion_code,
                    "area": m.title,
                    "readiness_pct": round(float(m.achieved_value / m.target_value * 100), 1)
                    if m.target_value > 0
                    else 100.0,
                    "verified": EvidenceItem.objects.filter(
                        institution_id=ctx.inst_id, metric=m, verified=True
                    ).count(),
                    "submitted": EvidenceItem.objects.filter(
                        institution_id=ctx.inst_id, metric=m
                    ).count(),
                }
                for m in metrics
            ]
            return {
                "ok": True,
                "profile": {"name": ctx.user.full_name or ctx.user.email},
                "institution": {"academic_year": ay_code},
                "kpis": {
                    "overall_readiness_pct": readiness,
                    "total_evidence": len(evs),
                    "verified_evidence": verified_cnt,
                    "pending_verification": len(evs) - verified_cnt,
                    "active_cycles": len(cycles),
                    "hod_pending": len(evs) - verified_cnt,
                },
                "cycles": cycles,
                "criteria_readiness": criteria_out,
                "evidence": [
                    {
                        "id": str(e.id),
                        "title": e.title,
                        "criterion": e.metric.criterion_code,
                        "submitted_by": "Faculty / HOD",
                        "hod_status": "Verified" if e.verified else "Pending",
                        "status": "Verified" if e.verified else "Pending",
                    }
                    for e in evs
                ],
                "institutional_data": {
                    "enrolled_students": StudentRecord.objects.filter(
                        institution_id=ctx.inst_id
                    ).count(),
                    "active_employees": Employee.objects.filter(institution_id=ctx.inst_id).count(),
                    "publications": Publication.objects.filter(institution_id=ctx.inst_id).count(),
                    "departments": Department.objects.filter(institution_id=ctx.inst_id).count(),
                },
                "departments": [
                    {"code": d.code, "name": d.name}
                    for d in Department.objects.filter(institution_id=ctx.inst_id)
                ],
                "research_items": [
                    {"title": p.title, "indexing": p.indexing, "year": p.publication_year}
                    for p in Publication.objects.filter(institution_id=ctx.inst_id)[:20]
                ],
                "activity_enrollments": list(
                    get_portal_ext(ctx.institution).get("activity_registrations") or []
                ),
                "audit_logs": [
                    {
                        "action": a.action,
                        "actor": a.actor_email,
                        "created_at": a.created_at.isoformat(),
                    }
                    for a in AuditLog.objects.filter(institution_id=ctx.inst_id)[:15]
                ],
            }

    return await sync_to_async(_run)()


@admin_ops_router.post("/naac/cycles", status_code=201, guards=[AllowAny()])
async def naac_create_cycle(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "naac", "principal")
        fw = str(payload.get("framework") or "NAAC").upper()
        if fw not in AccreditationCycle.Framework.values:
            fw = AccreditationCycle.Framework.NAAC
        with tenant_atomic(ctx.inst_id):
            cyc_num = AccreditationCycle.objects.filter(institution_id=ctx.inst_id).count() + 1
            c = AccreditationCycle.objects.create(
                institution_id=ctx.inst_id,
                framework=fw,
                code=f"{fw}-{cyc_num}",
                title=str(payload.get("name") or f"{fw} Accreditation Cycle"),
                status=AccreditationCycle.Status.IN_PROGRESS,
            )
            return {"ok": True, "id": str(c.id)}

    return await sync_to_async(_run)()


@admin_ops_router.post("/naac/evidence", status_code=201, guards=[AllowAny()])
async def naac_add_evidence(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "naac", "hod", "faculty")
        crit = str(payload.get("criterion") or "Criterion I")
        with tenant_atomic(ctx.inst_id):
            cycle = AccreditationCycle.objects.filter(institution_id=ctx.inst_id).first()
            if cycle is None:
                cycle = AccreditationCycle.objects.create(
                    institution_id=ctx.inst_id,
                    framework=AccreditationCycle.Framework.NAAC,
                    code="NAAC-2026",
                    title="NAAC Cycle 2026",
                )
            metric, _ = AccreditationMetric.objects.get_or_create(
                institution_id=ctx.inst_id,
                cycle=cycle,
                criterion_code=crit[:32],
                defaults={
                    "title": crit,
                    "target_value": Decimal("100"),
                    "achieved_value": Decimal("80"),
                },
            )
            ev = EvidenceItem.objects.create(
                institution_id=ctx.inst_id,
                metric=metric,
                document_id=uuid.uuid4(),
                title=str(payload.get("title") or "Supporting Evidence"),
            )
            return {"ok": True, "id": str(ev.id)}

    return await sync_to_async(_run)()


@admin_ops_router.post("/naac/evidence/{ev_id}/verify", guards=[AllowAny()])
async def naac_verify_evidence(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    ev_id: UUID,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "naac", "principal")
        st = str(payload.get("status") or "Verified").lower()
        with tenant_atomic(ctx.inst_id):
            ev = EvidenceItem.objects.filter(institution_id=ctx.inst_id, id=ev_id).first()
            if ev is None:
                raise NotFoundError("Evidence not found")
            ev.verified = "verif" in st or "approv" in st
            ev.save(update_fields=["verified", "updated_at"])

        def _mut(ext: dict[str, Any]) -> None:
            nmap = dict(ext.get("naac_decisions") or {})
            nmap[str(ev_id)] = {
                "status": "Verified" if ev.verified else "Rejected",
                "decided_by": str(ctx.user.id),
                "decided_at": timezone.now().isoformat(),
            }
            ext["naac_decisions"] = nmap

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


# --- Library ---
@admin_ops_router.get("/library/dashboard", guards=[AllowAny()])
async def library_dashboard(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        from apps.campus_ops import library_services
        from apps.campus_ops.models import (
            LibraryDigitalResource,
            LibraryFine,
            LibraryNoDues,
            LibraryRenewal,
            LibraryReservation,
        )

        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "library", "principal")
        ay_code, _ = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            policy = library_services.get_policy(ctx.inst_id)
            books = list(LibraryBook.objects.filter(institution_id=ctx.inst_id))
            loans = list(
                LibraryLoan.objects.select_related("book", "copy")
                .filter(institution_id=ctx.inst_id)
                .order_by("-issued_at")
            )
            renewals = list(
                LibraryRenewal.objects.select_related("loan__book")
                .filter(institution_id=ctx.inst_id)
                .order_by("-created_at")[:50]
            )
            reservations = list(
                LibraryReservation.objects.select_related("book")
                .filter(institution_id=ctx.inst_id)
                .order_by("queue_position", "created_at")[:50]
            )
            fines = list(
                LibraryFine.objects.select_related("loan__book")
                .filter(institution_id=ctx.inst_id)
                .order_by("-assessed_at")[:50]
            )
            no_dues = list(
                LibraryNoDues.objects.filter(institution_id=ctx.inst_id).order_by("-created_at")[
                    :50
                ]
            )
            digital = list(
                LibraryDigitalResource.objects.filter(institution_id=ctx.inst_id).order_by("title")[
                    :50
                ]
            )
            today = timezone.now().date()
            cat_map: dict[str, dict[str, Any]] = {}
            for b in books:
                cat = b.category or "General"
                c = cat_map.setdefault(cat, {"category": cat, "total": 0, "available": 0})
                c["total"] += b.total_copies
                c["available"] += b.available_copies
            return {
                "ok": True,
                "profile": {"name": ctx.user.full_name or ctx.user.email},
                "institution": {"academic_year": ay_code},
                "kpis": {
                    "total_titles": len(books),
                    "total_copies": sum(b.total_copies for b in books),
                    "available_copies": sum(b.available_copies for b in books),
                    "issued_books": sum(
                        1 for ln in loans if ln.status == LibraryLoan.Status.ISSUED
                    ),
                    "active_members": StudentRecord.objects.filter(
                        institution_id=ctx.inst_id
                    ).count(),
                    "pending_fines": sum(float(f.outstanding_amount) for f in fines),
                    "overdue_books": sum(
                        1
                        for ln in loans
                        if ln.status == LibraryLoan.Status.ISSUED and ln.due_date < today
                    ),
                    "pending_reservations": sum(
                        1
                        for r in reservations
                        if r.status
                        in {LibraryReservation.Status.PENDING, LibraryReservation.Status.READY}
                    ),
                    "pending_no_dues": sum(
                        1 for n in no_dues if n.status == LibraryNoDues.Status.PENDING
                    ),
                },
                "books": [
                    {
                        "id": str(b.id),
                        "isbn": b.isbn,
                        "title": b.title,
                        "author": b.author,
                        "publisher": b.publisher,
                        "edition": b.edition,
                        "category": b.category or "General",
                        "shelf_location": b.shelf_location,
                        "available_copies": b.available_copies,
                        "total_copies": b.total_copies,
                        "is_archived": b.is_archived,
                    }
                    for b in books
                ],
                "issues": [
                    {
                        "id": str(ln.id),
                        "book_id": str(ln.book_id),
                        "book_title": ln.book.title,
                        "accession_number": ln.copy.accession_number if ln.copy else "",
                        "member_id": str(ln.borrower_user_id),
                        "due_date": str(ln.due_date),
                        "fine": float(ln.fine_amount),
                        "status": ln.status,
                        "returned": ln.returned_at is not None,
                    }
                    for ln in loans
                ],
                "categories": list(cat_map.values()),
                "members": [
                    {"id": str(s.user_id or s.id), "name": s.full_name, "roll_no": s.roll_number}
                    for s in StudentRecord.objects.filter(institution_id=ctx.inst_id)[:30]
                ],
                "policies": {
                    "loan_days": policy.loan_days,
                    "max_books_student": policy.max_books_student,
                    "max_books_faculty": policy.max_books_faculty,
                    "max_renewals": policy.max_renewals,
                    "fine_per_day": float(policy.fine_per_day),
                    "grace_days": policy.grace_days,
                },
                "renewals": [
                    {
                        "id": str(r.id),
                        "loan_id": str(r.loan_id),
                        "book_title": r.loan.book.title,
                        "member_id": str(r.requested_by_user_id),
                        "status": r.status,
                        "new_due_date": str(r.new_due_date) if r.new_due_date else "",
                    }
                    for r in renewals
                ],
                "reservations": [
                    {
                        "id": str(r.id),
                        "book_id": str(r.book_id),
                        "book_title": r.book.title,
                        "member_id": str(r.member_user_id),
                        "queue_position": r.queue_position,
                        "status": r.status,
                    }
                    for r in reservations
                ],
                "fines": [
                    {
                        "id": str(f.id),
                        "member_id": str(f.member_user_id),
                        "fine_type": f.fine_type,
                        "assessed_amount": float(f.assessed_amount),
                        "paid_amount": float(f.paid_amount),
                        "waived_amount": float(f.waived_amount),
                        "outstanding_amount": float(f.outstanding_amount),
                        "status": f.status,
                        "reason": f.reason,
                    }
                    for f in fines
                ],
                "digital_resources": [
                    {
                        "id": str(d.id),
                        "title": d.title,
                        "author": d.author,
                        "publisher": d.publisher,
                        "category": d.category,
                        "resource_url": d.resource_url,
                        "is_active": d.is_active,
                    }
                    for d in digital
                ],
                "announcements": [],
                "no_dues_requests": [
                    {
                        "id": str(n.id),
                        "student_user_id": str(n.student_user_id),
                        "active_loans_count": n.active_loans_count,
                        "overdue_loans_count": n.overdue_loans_count,
                        "unpaid_fines_amount": float(n.unpaid_fines_amount),
                        "status": n.status,
                        "reason": n.reason,
                    }
                    for n in no_dues
                ],
                "history": [
                    {
                        "id": str(ln.id),
                        "book_title": ln.book.title,
                        "member_id": str(ln.borrower_user_id),
                        "returned_at": ln.returned_at.isoformat() if ln.returned_at else "",
                        "fine": float(ln.fine_amount),
                    }
                    for ln in loans
                    if ln.status == LibraryLoan.Status.RETURNED
                ][:30],
            }

    return await sync_to_async(_run)()


@admin_ops_router.post("/library/books", status_code=201, guards=[AllowAny()])
async def library_add_book(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        from apps.campus_ops import library_services

        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "library")
        pub_year = payload.get("publication_year")
        b = library_services.create_book(
            ctx.inst_id,
            isbn=str(payload.get("isbn") or ""),
            title=str(payload.get("title") or "Book"),
            author=str(payload.get("author") or "Author"),
            publisher=str(payload.get("publisher") or ""),
            edition=str(payload.get("edition") or ""),
            publication_year=int(pub_year) if pub_year else None,
            category=str(payload.get("category") or "General"),
            shelf_location=str(payload.get("shelf_location") or ""),
            description=str(payload.get("description") or ""),
            total_copies=int(payload.get("total_copies") or 1),
        )
        return {"ok": True, "id": str(b.id)}

    return await sync_to_async(_run)()


@admin_ops_router.post("/library/issue", status_code=201, guards=[AllowAny()])
async def library_issue_book(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        from apps.campus_ops import library_services

        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "library")
        book_ref = str(payload.get("book_id") or "")
        member_ref = str(payload.get("member_id") or "")
        due_str = str(payload.get("due_date") or "")
        due = timezone.datetime.fromisoformat(due_str).date() if due_str else None
        with tenant_atomic(ctx.inst_id):
            book = LibraryBook.objects.filter(institution_id=ctx.inst_id, id=book_ref).first()
            if book is None:
                book = LibraryBook.objects.filter(
                    institution_id=ctx.inst_id, title__icontains=book_ref
                ).first()
            if book is None:
                raise NotFoundError("Book not found")
            member_uid = ctx.user.id
            try:
                member_uid = UUID(member_ref)
            except ValueError:
                st = StudentRecord.objects.filter(
                    institution_id=ctx.inst_id, roll_number__iexact=member_ref
                ).first()
                if st and st.user_id:
                    member_uid = st.user_id
        ln = library_services.issue_book_loan(
            ctx.inst_id,
            book_id=book.id,
            borrower_user_id=member_uid,
            due_date=due,
            accession_number=str(payload.get("accession_number") or ""),
            remarks=str(payload.get("remarks") or ""),
        )
        return {"ok": True, "id": str(ln.id)}

    return await sync_to_async(_run)()


@admin_ops_router.post("/library/return/{member_id}/{issue_id}", guards=[AllowAny()])
async def library_return_book(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    member_id: str,
    issue_id: UUID,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        from apps.campus_ops import library_services

        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "library")
        expected_uid: UUID | None = None
        try:
            expected_uid = UUID(member_id)
        except ValueError:
            with tenant_atomic(ctx.inst_id):
                st = StudentRecord.objects.filter(
                    institution_id=ctx.inst_id, roll_number__iexact=member_id
                ).first()
                if st and st.user_id:
                    expected_uid = st.user_id
        loan, fine = library_services.return_book_loan(
            ctx.inst_id,
            issue_id,
            expected_member_id=expected_uid,
            assessed_by_user_id=ctx.user.id,
        )
        return {
            "ok": True,
            "loan_id": str(loan.id),
            "fine_id": str(fine.id) if fine else None,
            "fine_amount": float(loan.fine_amount),
        }

    return await sync_to_async(_run)()


@admin_ops_router.post("/library/fines", status_code=201, guards=[AllowAny()])
async def library_assess_fine(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        from apps.campus_ops import library_services

        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "library")
        member_ref = str(payload.get("member_id") or payload.get("student_id") or "")
        member_uid = ctx.user.id
        try:
            member_uid = UUID(member_ref)
        except ValueError:
            with tenant_atomic(ctx.inst_id):
                st = StudentRecord.objects.filter(
                    institution_id=ctx.inst_id, roll_number__iexact=member_ref
                ).first()
                if st and st.user_id:
                    member_uid = st.user_id
        fine = library_services.assess_fine(
            ctx.inst_id,
            member_user_id=member_uid,
            amount=Decimal(str(payload.get("amount") or "0")),
            fine_type=str(payload.get("fine_type") or "OTHER"),
            reason=str(payload.get("reason") or payload.get("book_title") or ""),
            remarks=str(payload.get("remarks") or ""),
            assessed_by_user_id=ctx.user.id,
        )
        return {"ok": True, "id": str(fine.id), "status": fine.status}

    return await sync_to_async(_run)()


@admin_ops_router.post("/library/fines/{fine_id}/waive", guards=[AllowAny()])
async def library_waive_fine(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    fine_id: UUID,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        from apps.campus_ops import library_services

        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "library", "principal", "accountant")
        fine = library_services.waive_fine(
            ctx.inst_id,
            fine_id,
            waive_amount=Decimal(str(payload.get("amount") or "0")),
            waived_by_user_id=ctx.user.id,
            reason=str(payload.get("reason") or ""),
        )
        return {"ok": True, "id": str(fine.id), "status": fine.status}

    return await sync_to_async(_run)()


@admin_ops_router.post("/library/renewals/{renewal_id}/decide", guards=[AllowAny()])
async def library_decide_renewal(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    renewal_id: UUID,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        from apps.campus_ops import library_services

        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "library")
        req = library_services.decide_renewal(
            ctx.inst_id,
            renewal_id,
            decision=str(payload.get("decision") or ""),
            decided_by_user_id=ctx.user.id,
            remarks=str(payload.get("remarks") or ""),
        )
        return {"ok": True, "id": str(req.id), "status": req.status}

    return await sync_to_async(_run)()


@admin_ops_router.post("/library/reservations/{res_id}/decide", guards=[AllowAny()])
async def library_decide_reservation(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    res_id: UUID,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        from apps.campus_ops import library_services

        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "library")
        res = library_services.update_reservation(
            ctx.inst_id, res_id, action=str(payload.get("action") or "")
        )
        return {"ok": True, "id": str(res.id), "status": res.status}

    return await sync_to_async(_run)()


@admin_ops_router.get("/library/no-dues", guards=[AllowAny()])
async def library_list_no_dues(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        from apps.campus_ops.models import LibraryNoDues

        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "library", "principal")
        with tenant_atomic(ctx.inst_id):
            rows = list(
                LibraryNoDues.objects.filter(institution_id=ctx.inst_id).order_by("-created_at")[
                    :100
                ]
            )
            return {
                "ok": True,
                "items": [
                    {
                        "id": str(n.id),
                        "student_user_id": str(n.student_user_id),
                        "active_loans_count": n.active_loans_count,
                        "overdue_loans_count": n.overdue_loans_count,
                        "unpaid_fines_amount": float(n.unpaid_fines_amount),
                        "status": n.status,
                        "decision_remarks": n.decision_remarks,
                    }
                    for n in rows
                ],
            }

    return await sync_to_async(_run)()


@admin_ops_router.post("/library/no-dues/{nd_id}/decide", guards=[AllowAny()])
async def library_decide_no_dues(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    nd_id: UUID,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        from apps.campus_ops import library_services
        from apps.campus_ops.models import LibraryNoDues

        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "library")
        with tenant_atomic(ctx.inst_id):
            nd_obj = LibraryNoDues.objects.filter(institution_id=ctx.inst_id, id=nd_id).first()
            if nd_obj is None:
                raise NotFoundError("No-dues request not found")
        nd = library_services.decide_no_dues(
            ctx.inst_id,
            student_user_id=nd_obj.student_user_id,
            decision=str(payload.get("decision") or ""),
            decided_by_user_id=ctx.user.id,
            remarks=str(payload.get("remarks") or ""),
            no_dues_id=nd_id,
        )
        return {"ok": True, "id": str(nd.id), "status": nd.status}

    return await sync_to_async(_run)()


@admin_ops_router.post("/library/digital-resources", status_code=201, guards=[AllowAny()])
async def library_add_digital_resource(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        from apps.campus_ops import library_services

        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "library")
        res = library_services.add_digital_resource(
            ctx.inst_id,
            title=str(payload.get("title") or ""),
            resource_url=str(payload.get("resource_url") or ""),
            author=str(payload.get("author") or ""),
            publisher=str(payload.get("publisher") or ""),
            category=str(payload.get("category") or "E-Book"),
            access_scope=str(payload.get("access_scope") or "All Members"),
        )
        return {"ok": True, "id": str(res.id)}

    return await sync_to_async(_run)()


# --- Non-Teaching Staff ---
@admin_ops_router.get("/non-teaching/dashboard", guards=[AllowAny()])
async def non_teaching_dashboard(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "non_teaching_staff", "principal")
        ext = get_portal_ext(ctx.institution)
        tasks = list(
            ext.get("non_teaching_tasks")
            or [
                {
                    "id": "TSK-1",
                    "title": "Inspect Block A Hostel Facilities",
                    "due_date": "2026-12-30",
                    "status": "Pending",
                },
                {
                    "id": "TSK-2",
                    "title": "Verify Campus Transport Route Logs",
                    "due_date": "2026-12-29",
                    "status": "Completed",
                },
            ]
        )
        reports = list(ext.get("non_teaching_reports") or [])
        return {
            "ok": True,
            "profile": {
                "name": ctx.user.full_name or ctx.user.email,
                "designation": ctx.employee.designation if ctx.employee else "Campus Coordinator",
                "status": "Active",
                "duties": ["transport_incharge", "hostel_warden"],
            },
            "kpis": {
                "assigned_tasks": len(tasks),
                "completed_tasks": sum(1 for t in tasks if t.get("status") == "Completed"),
                "work_reports": len(reports),
            },
            "tasks": tasks,
            "work_reports": reports,
            "leaves": [],
            "notifications": [],
        }

    return await sync_to_async(_run)()


@admin_ops_router.patch("/non-teaching/tasks/{task_id}", guards=[AllowAny()])
async def non_teaching_update_task(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    task_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "non_teaching_staff")

        def _mut(ext: dict[str, Any]) -> None:
            tasks = list(
                ext.get("non_teaching_tasks")
                or [
                    {
                        "id": "TSK-1",
                        "title": "Inspect Block A Hostel Facilities",
                        "due_date": "2026-12-30",
                        "status": "Pending",
                    },
                    {
                        "id": "TSK-2",
                        "title": "Verify Campus Transport Route Logs",
                        "due_date": "2026-12-29",
                        "status": "Completed",
                    },
                ]
            )
            for t in tasks:
                if t.get("id") == task_id:
                    t["status"] = str(payload.get("status") or "Completed")
            ext["non_teaching_tasks"] = tasks

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


@admin_ops_router.post("/non-teaching/work-reports", status_code=201, guards=[AllowAny()])
async def non_teaching_work_report(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "non_teaching_staff")

        def _mut(ext: dict[str, Any]) -> None:
            reports = list(ext.get("non_teaching_reports") or [])
            reports.insert(
                0, {"id": f"WR-{len(reports) + 1}", "date": iso_date(timezone.now()), **payload}
            )
            ext["non_teaching_reports"] = reports

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


def _transport_payload(ctx: PortalCtx) -> dict[str, Any]:
    ext = get_portal_ext(ctx.institution)
    with tenant_atomic(ctx.inst_id):
        routes = [
            {
                "id": str(r.id),
                "code": r.route_code,
                "name": r.name,
                "vehicle": r.vehicle_number,
                "driver": "Ramesh K",
                "capacity": r.capacity,
                "occupied": r.occupied_seats,
            }
            for r in TransportRoute.objects.filter(institution_id=ctx.inst_id)
        ]
        allocs = [
            {
                "id": str(tp.id),
                "user_id": str(tp.student_user_id),
                "route": tp.route.name,
                "boarding_point": "Main Gate",
                "status": tp.status.title(),
            }
            for tp in TransportPass.objects.select_related("route").filter(
                institution_id=ctx.inst_id
            )
        ]
        return {
            "ok": True,
            "profile": {
                "name": ctx.user.full_name or ctx.user.email,
                "duties": ["transport_incharge", "hostel_warden"],
            },
            "routes": routes,
            "allocations": allocs,
            "applications": list(ext.get("transport_apps") or []),
            "complaints": list(ext.get("transport_complaints") or []),
            "change_requests": list(ext.get("transport_changes") or []),
        }


def _hostel_payload(ctx: PortalCtx) -> dict[str, Any]:
    ext = get_portal_ext(ctx.institution)
    with tenant_atomic(ctx.inst_id):
        blocks = [
            {
                "id": str(r.id),
                "hostel": r.hostel_name,
                "room": r.room_number,
                "type": "Double",
                "capacity": r.capacity,
                "occupied": r.occupied_count,
            }
            for r in HostelRoom.objects.filter(institution_id=ctx.inst_id)
        ]
        allocs = [
            {
                "id": str(ha.id),
                "student_user_id": str(ha.student_user_id),
                "hostel": ha.room.hostel_name,
                "room": ha.room.room_number,
                "status": ha.status.title(),
            }
            for ha in HostelAllocation.objects.select_related("room").filter(
                institution_id=ctx.inst_id
            )
        ]
        return {
            "ok": True,
            "profile": {
                "name": ctx.user.full_name or ctx.user.email,
                "duties": ["transport_incharge", "hostel_warden"],
            },
            "blocks": blocks,
            "allocations": allocs,
            "applications": list(ext.get("hostel_apps") or []),
            "leaves": list(ext.get("hostel_leaves") or []),
            "change_requests": list(ext.get("hostel_changes") or []),
            "complaints": list(ext.get("hostel_complaints") or []),
        }


@admin_ops_router.get("/non-teaching/transport", guards=[AllowAny()])
async def non_teaching_transport(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "non_teaching_staff", "principal")
        return _transport_payload(ctx)

    return await sync_to_async(_run)()


@admin_ops_router.get("/non-teaching/hostel", guards=[AllowAny()])
async def non_teaching_hostel(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "non_teaching_staff", "principal")
        return _hostel_payload(ctx)

    return await sync_to_async(_run)()


# --- Parent ---
@admin_ops_router.get("/parent/children", guards=[AllowAny()])
async def parent_children(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "parent")
        ext = get_portal_ext(ctx.institution)
        with tenant_atomic(ctx.inst_id):
            prog_map = {p.id: p for p in Programme.objects.filter(institution_id=ctx.inst_id)}
            students = list(StudentRecord.objects.filter(institution_id=ctx.inst_id)[:5])
            children = []
            for st in students:
                prog = prog_map.get(st.programme_id)
                due = 0.0
                if st.user_id:
                    acct = StudentFeeAccount.objects.filter(
                        institution_id=ctx.inst_id, student_user_id=st.user_id
                    ).first()
                    if acct:
                        due = float(acct.balance_due)
                children.append(
                    {
                        "student": {
                            "id": str(st.user_id or st.id),
                            "name": st.full_name,
                            "roll_no": st.roll_number,
                            "course": prog.degree_level if prog else "B.Tech",
                            "branch": prog.name if prog else "CSE",
                            "semester": st.current_semester,
                        },
                        "attendance_pct": 88.0,
                        "fee_due": due,
                        "transport": "Active",
                        "hostel": "Block A",
                    }
                )
            return {
                "ok": True,
                "profile": {"name": ctx.user.full_name or ctx.user.email, "status": "Active"},
                "kpis": {"linked_children": len(children)},
                "children": children,
                "subjects": [
                    {"code": c.code, "name": c.title}
                    for c in Course.objects.filter(institution_id=ctx.inst_id)[:8]
                ],
                "timetable": [],
                "notifications": [],
                "communications": list(ext.get("parent_communications") or []),
                "ptm_requests": list(ext.get("parent_ptm") or []),
            }

    return await sync_to_async(_run)()


@admin_ops_router.get("/parent/transport", guards=[AllowAny()])
async def parent_transport(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "parent")
        return _transport_payload(ctx)

    return await sync_to_async(_run)()


@admin_ops_router.get("/parent/hostel", guards=[AllowAny()])
async def parent_hostel(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "parent")
        return _hostel_payload(ctx)

    return await sync_to_async(_run)()


@admin_ops_router.post("/parent/communications", status_code=201, guards=[AllowAny()])
async def parent_send_comm(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "parent")

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("parent_communications") or [])
            items.insert(0, {"id": f"PCOM-{len(items) + 1}", "status": "Sent", **payload})
            ext["parent_communications"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


@admin_ops_router.post("/parent/ptm", status_code=201, guards=[AllowAny()])
async def parent_request_ptm(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "parent")

        def _mut(ext: dict[str, Any]) -> None:
            items = list(ext.get("parent_ptm") or [])
            items.insert(0, {"id": f"PTM-{len(items) + 1}", "status": "Requested", **payload})
            ext["parent_ptm"] = items

        update_portal_ext(ctx.inst_id, _mut)
        return {"ok": True}

    return await sync_to_async(_run)()


# --- Super Admin ---
@admin_ops_router.get("/super-admin/dashboard", guards=[AllowAny()])
async def super_admin_dashboard(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "super_admin")
        ay_code, sem_label = current_ay_and_sem(ctx.inst_id)
        with tenant_atomic(ctx.inst_id):
            depts = [
                {
                    "id": str(d.id),
                    "code": d.code,
                    "name": d.name,
                    "category": d.department_type.title(),
                }
                for d in Department.objects.filter(institution_id=ctx.inst_id)
            ]
            users_qs = User.objects.filter(
                institution_id=ctx.inst_id, deleted_at__isnull=True
            ).order_by("-created_at")
            users_out = []
            for u in users_qs[:50]:
                rc, _ = load_user_roles_and_permissions(u)
                users_out.append(
                    {
                        "id": str(u.id),
                        "name": u.full_name or u.email,
                        "email": u.email,
                        "role": resolve_portal_role(u, rc),
                        "status": "Active" if u.is_active else "Inactive",
                    }
                )
            audits = [
                {"action": a.action, "actor": a.actor_email, "created_at": a.created_at.isoformat()}
                for a in AuditLog.objects.filter(institution_id=ctx.inst_id).order_by(
                    "-created_at"
                )[:30]
            ]
            return {
                "ok": True,
                "profile": {
                    "id": str(ctx.user.id),
                    "name": ctx.user.full_name or ctx.user.email,
                    "status": "Active",
                },
                "institution": {
                    "id": str(ctx.institution.id),
                    "code": ctx.institution.code,
                    "name": ctx.institution.name,
                    "academic_year": ay_code,
                    "semester": sem_label,
                },
                "kpis": {
                    "total_users": users_qs.count(),
                    "active_users": users_qs.filter(is_active=True).count(),
                    "departments": len(depts),
                    "audit_events": AuditLog.objects.filter(institution_id=ctx.inst_id).count(),
                },
                "departments": depts,
                "courses": [
                    {"code": p.code, "name": p.name, "level": p.degree_level}
                    for p in Programme.objects.filter(institution_id=ctx.inst_id)
                ],
                "users": users_out,
                "audit_logs": audits,
                "notifications": [],
                "events": [],
                "system_health": {"database": "Connected (Supabase)", "api": "Healthy"},
                "integrations": [{"name": "Supabase PostgreSQL", "status": "Connected"}],
            }

    return await sync_to_async(_run)()


@admin_ops_router.patch("/super-admin/institution", guards=[AllowAny()])
async def super_admin_update_institution(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "super_admin")
        raise ForbiddenError("Super Admin has read-only monitoring access only.")
        with tenant_atomic(ctx.inst_id):
            inst = ctx.institution
            if payload.get("name"):
                inst.name = str(payload["name"]).strip()
            if payload.get("code"):
                inst.code = str(payload["code"]).strip().upper()
            inst.save(update_fields=["name", "code", "updated_at"])
        return {"ok": True}

    return await sync_to_async(_run)()


@admin_ops_router.post("/super-admin/departments", status_code=201, guards=[AllowAny()])
async def super_admin_create_department(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "super_admin")
        raise ForbiddenError("Super Admin has read-only monitoring access only.")
        cat = str(payload.get("category") or "Academic").upper()
        dept_type = (
            Department.DepartmentType.SUPPORT
            if "NON" in cat
            else (
                Department.DepartmentType.ADMIN
                if "ADMIN" in cat
                else Department.DepartmentType.ACADEMIC
            )
        )
        with tenant_atomic(ctx.inst_id):
            d = Department.objects.create(
                institution_id=ctx.inst_id,
                code=str(payload.get("code") or "DEPT").strip().upper(),
                name=str(payload.get("name") or "New Department").strip(),
                department_type=dept_type,
            )
            return {"ok": True, "id": str(d.id)}

    return await sync_to_async(_run)()


@admin_ops_router.post("/super-admin/users", status_code=201, guards=[AllowAny()])
async def super_admin_create_user(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "super_admin")
        raise ForbiddenError("Super Admin has read-only monitoring access only.")
        email = str(payload.get("email") or "").strip().lower()
        name = str(payload.get("name") or email).strip()
        role_slug = str(payload.get("role") or "student").strip().lower()
        if not email:
            raise ValidationDomainError("Email is required")
        role_code = REVERSE_PORTAL_ROLE_CODE.get(role_slug, "STUDENT")
        with tenant_atomic(ctx.inst_id):
            if User.objects.filter(email=email).exists():
                raise ConflictError("User with this email already exists")
            seed_institution_default_roles(ctx.institution)
            role, _ = Role.objects.get_or_create(
                institution_id=ctx.inst_id,
                code=role_code,
                defaults={"name": role_code.replace("_", " ").title(), "is_active": True},
            )
            user = User.objects.create_user(
                email=email,
                password=str(payload.get("password") or "PortalUser!2026"),
                full_name=name,
                institution=ctx.institution,
            )
            UserRoleAssignment.objects.create(
                institution_id=ctx.inst_id,
                user=user,
                role=role,
                assigned_by_id=ctx.user.id,
            )
            record_audit(
                institution_id=ctx.inst_id,
                action="portal.user.created",
                resource_type="User",
                resource_id=user.id,
                actor_user_id=ctx.user.id,
                actor_email=ctx.user.email,
                metadata={"email": email, "role": role_code},
            )
            return {"ok": True, "id": str(user.id)}

    return await sync_to_async(_run)()


@admin_ops_router.patch("/super-admin/users/{user_id}/status", guards=[AllowAny()])
async def super_admin_toggle_user_status(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    user_id: UUID,
    payload: dict[str, Any],
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        ctx = resolve_portal_ctx(actor)
        require_portal_roles(ctx, "super_admin")
        raise ForbiddenError("Super Admin has read-only monitoring access only.")
        active = str(payload.get("status") or "Active").lower() == "active"
        with tenant_atomic(ctx.inst_id):
            u = User.objects.filter(institution_id=ctx.inst_id, id=user_id).first()
            if u is None:
                raise NotFoundError("User not found")
            u.is_active = active
            if not active:
                u.token_version += 1
            u.save(update_fields=["is_active", "token_version", "updated_at"])
        return {"ok": True}

    return await sync_to_async(_run)()
