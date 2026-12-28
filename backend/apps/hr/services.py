from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError
from django.db.models import Q
from django.utils import timezone

from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.outbox import enqueue_outbox_event
from apps.core.pagination import build_page_meta
from apps.core.rls import tenant_atomic
from apps.hr.models import (
    Employee,
    ExitRequest,
    JobApplication,
    JobPosting,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    PayrollRun,
    Payslip,
    PerformanceReview,
    StaffAttendance,
)
from apps.hr.schemas import (
    AttendanceMarkIn,
    AttendanceOut,
    EmployeeCreateIn,
    EmployeeOut,
    EmployeePageOut,
    EmployeeUpdateIn,
    ExitRequestCreateIn,
    ExitRequestOut,
    JobApplicationCreateIn,
    JobApplicationHireIn,
    JobApplicationOut,
    JobApplicationStageIn,
    JobPostingCreateIn,
    JobPostingOut,
    JobPostingUpdateIn,
    LeaveApplyIn,
    LeaveBalanceOut,
    LeaveDecideIn,
    LeaveRequestOut,
    LeaveTypeCreateIn,
    LeaveTypeOut,
    PayrollRunCreateIn,
    PayrollRunOut,
    PayslipOut,
    PerformanceReviewCreateIn,
    PerformanceReviewOut,
)
from apps.system.audit import record_audit
from apps.system.auth import AuthActor, assert_self_or_manage, resolve_target_institution


def _to_emp_out(emp: Employee) -> EmployeeOut:
    return EmployeeOut(
        id=emp.id,
        institution_id=emp.institution_id,
        employee_code=emp.employee_code,
        full_name=emp.full_name,
        email=emp.email,
        designation=emp.designation,
        employment_type=emp.employment_type,
        date_of_joining=emp.date_of_joining,
        base_salary=float(emp.base_salary),
        status=emp.status,
        department_id=emp.department_id,
        campus_id=emp.campus_id,
    )


def _posting_out(posting: JobPosting) -> JobPostingOut:
    return JobPostingOut(
        id=posting.id,
        institution_id=posting.institution_id,
        code=posting.code,
        title=posting.title,
        employment_type=posting.employment_type,
        vacancies=posting.vacancies,
        status=posting.status,
        department_id=posting.department_id,
    )


def _app_out(app: JobApplication) -> JobApplicationOut:
    return JobApplicationOut(
        id=app.id,
        posting_id=app.posting_id,
        candidate_name=app.candidate_name,
        candidate_email=app.candidate_email,
        status=app.status,
        notes=app.notes,
    )


def _att_out(att: StaffAttendance) -> AttendanceOut:
    return AttendanceOut(
        id=att.id,
        employee_id=att.employee_id,
        attendance_date=att.attendance_date,
        status=att.status,
        check_in_at=att.check_in_at,
        check_out_at=att.check_out_at,
    )


def _leave_req_out(req: LeaveRequest) -> LeaveRequestOut:
    return LeaveRequestOut(
        id=req.id,
        employee_id=req.employee_id,
        leave_type_id=req.leave_type_id,
        start_date=req.start_date,
        end_date=req.end_date,
        days_count=float(req.days_count),
        status=req.status,
    )


def _payslip_out(slip: Payslip) -> PayslipOut:
    return PayslipOut(
        id=slip.id,
        employee_id=slip.employee_id,
        basic_pay=float(slip.basic_pay),
        allowances=float(slip.allowances),
        deductions=float(slip.deductions),
        net_pay=float(slip.net_pay),
        payable_days=float(slip.payable_days),
        payroll_run_id=slip.payroll_run_id,
    )


def _payroll_out(run: PayrollRun, payslips: list[PayslipOut]) -> PayrollRunOut:
    return PayrollRunOut(
        id=run.id,
        institution_id=run.institution_id,
        year=run.year,
        month=run.month,
        status=run.status,
        total_gross=float(run.total_gross),
        total_deductions=float(run.total_deductions),
        total_net=float(run.total_net),
        processed_at=run.processed_at,
        payslips=payslips,
    )


def _exit_out(req: ExitRequest) -> ExitRequestOut:
    return ExitRequestOut(
        id=req.id,
        employee_id=req.employee_id,
        resignation_date=req.resignation_date,
        last_working_date=req.last_working_date,
        clearance_completed=req.clearance_completed,
        status=req.status,
    )


def create_employee(
    actor: AuthActor, payload: EmployeeCreateIn, *, institution_id: UUID | None = None
) -> EmployeeOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.employment_type not in Employee.EmploymentType.values:
        raise ValidationDomainError(f"Invalid employment_type: {payload.employment_type}")
    try:
        with tenant_atomic(inst_id):
            emp = Employee.objects.create(
                institution_id=inst_id,
                user_id=payload.user_id,
                employee_code=payload.employee_code.strip().upper(),
                full_name=payload.full_name.strip(),
                email=payload.email.strip().lower(),
                designation=payload.designation.strip(),
                employment_type=payload.employment_type,
                department_id=payload.department_id,
                campus_id=payload.campus_id,
                date_of_joining=payload.date_of_joining,
                base_salary=Decimal(str(payload.base_salary)),
            )
            record_audit(
                institution_id=inst_id,
                action="hr.employee_created",
                resource_type="Employee",
                resource_id=emp.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
            )
            return _to_emp_out(emp)
    except IntegrityError as exc:
        raise ConflictError("Employee code already exists") from exc


def list_employees(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    status: str | None = None,
    department_id: UUID | None = None,
    employment_type: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> EmployeePageOut:
    inst_id = resolve_target_institution(actor, institution_id)
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    with tenant_atomic(inst_id):
        qs = Employee.objects.filter(institution_id=inst_id)
        if status is not None:
            qs = qs.filter(status=status)
        if department_id is not None:
            qs = qs.filter(department_id=department_id)
        if employment_type is not None:
            qs = qs.filter(employment_type=employment_type)
        if search:
            term = search.strip()
            qs = qs.filter(
                Q(full_name__icontains=term)
                | Q(employee_code__icontains=term)
                | Q(email__icontains=term)
            )
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        items = [_to_emp_out(e) for e in qs[offset : offset + safe_size]]
    return EmployeePageOut(
        items=items, meta=build_page_meta(page=safe_page, page_size=safe_size, total=total)
    )


def get_employee(
    actor: AuthActor, employee_id: UUID, *, institution_id: UUID | None = None
) -> EmployeeOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        emp = Employee.objects.filter(institution_id=inst_id, id=employee_id).first()
        if emp is None:
            raise NotFoundError("Employee not found")
        return _to_emp_out(emp)


def update_employee(
    actor: AuthActor,
    employee_id: UUID,
    payload: EmployeeUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> EmployeeOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if (
        payload.employment_type is not None
        and payload.employment_type not in Employee.EmploymentType.values
    ):
        raise ValidationDomainError(f"Invalid employment_type: {payload.employment_type}")
    if payload.status is not None and payload.status not in Employee.Status.values:
        raise ValidationDomainError(f"Invalid status: {payload.status}")
    with tenant_atomic(inst_id):
        emp = (
            Employee.objects.select_for_update()
            .filter(institution_id=inst_id, id=employee_id)
            .first()
        )
        if emp is None:
            raise NotFoundError("Employee not found")
        if payload.full_name is not None:
            emp.full_name = payload.full_name.strip()
        if payload.designation is not None:
            emp.designation = payload.designation.strip()
        if payload.employment_type is not None:
            emp.employment_type = payload.employment_type
        if payload.department_id is not None:
            emp.department_id = payload.department_id
        if payload.campus_id is not None:
            emp.campus_id = payload.campus_id
        if payload.base_salary is not None:
            emp.base_salary = Decimal(str(payload.base_salary))
        if payload.status is not None:
            emp.status = payload.status
        emp.save()
        return _to_emp_out(emp)


def create_job_posting(
    actor: AuthActor, payload: JobPostingCreateIn, *, institution_id: UUID | None = None
) -> JobPostingOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            posting = JobPosting.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                title=payload.title.strip(),
                department_id=payload.department_id,
                employment_type=payload.employment_type,
                vacancies=payload.vacancies,
            )
            return _posting_out(posting)
    except IntegrityError as exc:
        raise ConflictError("Job posting code already exists") from exc


def list_job_postings(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    status: str | None = None,
    department_id: UUID | None = None,
) -> list[JobPostingOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = JobPosting.objects.filter(institution_id=inst_id).order_by("-created_at")
        if status is not None:
            qs = qs.filter(status=status)
        if department_id is not None:
            qs = qs.filter(department_id=department_id)
        return [_posting_out(p) for p in qs]


def update_job_posting(
    actor: AuthActor,
    posting_id: UUID,
    payload: JobPostingUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> JobPostingOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status is not None and payload.status not in JobPosting.Status.values:
        raise ValidationDomainError(f"Invalid posting status: {payload.status}")
    with tenant_atomic(inst_id):
        posting = (
            JobPosting.objects.select_for_update()
            .filter(institution_id=inst_id, id=posting_id)
            .first()
        )
        if posting is None:
            raise NotFoundError("Job posting not found")
        if payload.title is not None:
            posting.title = payload.title.strip()
        if payload.vacancies is not None:
            posting.vacancies = payload.vacancies
        if payload.status is not None:
            posting.status = payload.status
        posting.save(update_fields=["title", "vacancies", "status", "updated_at"])
        return _posting_out(posting)


def apply_job(
    actor: AuthActor, payload: JobApplicationCreateIn, *, institution_id: UUID | None = None
) -> JobApplicationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        posting = JobPosting.objects.filter(
            institution_id=inst_id, id=payload.posting_id, status=JobPosting.Status.OPEN
        ).first()
        if posting is None:
            raise NotFoundError("Open job posting not found")
        app = JobApplication.objects.create(
            institution_id=inst_id,
            posting=posting,
            candidate_name=payload.candidate_name.strip(),
            candidate_email=payload.candidate_email.strip().lower(),
            phone=payload.phone,
            notes=payload.notes,
        )
        return _app_out(app)


def list_job_applications(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    posting_id: UUID | None = None,
    status: str | None = None,
) -> list[JobApplicationOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = JobApplication.objects.filter(institution_id=inst_id).order_by("-created_at")
        if posting_id is not None:
            qs = qs.filter(posting_id=posting_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_app_out(a) for a in qs]


def update_job_application_stage(
    actor: AuthActor,
    application_id: UUID,
    payload: JobApplicationStageIn,
    *,
    institution_id: UUID | None = None,
) -> JobApplicationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in {
        JobApplication.Status.SHORTLISTED,
        JobApplication.Status.INTERVIEW,
        JobApplication.Status.OFFERED,
        JobApplication.Status.REJECTED,
    }:
        raise ValidationDomainError(f"Invalid application stage: {payload.status}")
    with tenant_atomic(inst_id):
        app = (
            JobApplication.objects.select_for_update()
            .filter(institution_id=inst_id, id=application_id)
            .first()
        )
        if app is None:
            raise NotFoundError("Job application not found")
        if app.status == JobApplication.Status.HIRED:
            raise ConflictError("Applicant is already hired")
        app.status = payload.status
        if payload.notes:
            app.notes = payload.notes
        app.save(update_fields=["status", "notes", "updated_at"])
        return _app_out(app)


def hire_applicant(
    actor: AuthActor,
    application_id: UUID,
    payload: JobApplicationHireIn,
    *,
    institution_id: UUID | None = None,
) -> EmployeeOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        app = (
            JobApplication.objects.select_for_update(of=("self",))
            .select_related("posting")
            .filter(institution_id=inst_id, id=application_id)
            .first()
        )
        if app is None:
            raise NotFoundError("Job application not found")
        if app.status == JobApplication.Status.HIRED:
            raise ConflictError("Applicant is already hired")
        app.status = JobApplication.Status.HIRED
        app.save(update_fields=["status", "updated_at"])
        emp = Employee.objects.create(
            institution_id=inst_id,
            employee_code=payload.employee_code.strip().upper(),
            full_name=app.candidate_name,
            email=app.candidate_email,
            department_id=app.posting.department_id,
            designation=payload.designation.strip(),
            employment_type=app.posting.employment_type,
            date_of_joining=payload.date_of_joining,
            base_salary=Decimal(str(payload.base_salary)),
        )
        return _to_emp_out(emp)


def mark_attendance(
    actor: AuthActor, payload: AttendanceMarkIn, *, institution_id: UUID | None = None
) -> AttendanceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in StaffAttendance.Status.values:
        raise ValidationDomainError(f"Invalid attendance status: {payload.status}")
    with tenant_atomic(inst_id):
        if not Employee.objects.filter(institution_id=inst_id, id=payload.employee_id).exists():
            raise NotFoundError("Employee not found")
        att, _ = StaffAttendance.objects.update_or_create(
            institution_id=inst_id,
            employee_id=payload.employee_id,
            attendance_date=payload.attendance_date,
            defaults={"status": payload.status, "check_in_at": timezone.now()},
        )
        return _att_out(att)


def checkout_attendance(
    actor: AuthActor, attendance_id: UUID, *, institution_id: UUID | None = None
) -> AttendanceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        att = (
            StaffAttendance.objects.select_for_update()
            .filter(institution_id=inst_id, id=attendance_id)
            .first()
        )
        if att is None:
            raise NotFoundError("Attendance record not found")
        att.check_out_at = timezone.now()
        att.save(update_fields=["check_out_at", "updated_at"])
        return _att_out(att)


def list_attendance(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    employee_id: UUID | None = None,
    attendance_date: date | None = None,
    status: str | None = None,
) -> list[AttendanceOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = StaffAttendance.objects.filter(institution_id=inst_id).order_by("-attendance_date")
        if employee_id is not None:
            qs = qs.filter(employee_id=employee_id)
        if attendance_date is not None:
            qs = qs.filter(attendance_date=attendance_date)
        if status is not None:
            qs = qs.filter(status=status)
        return [_att_out(a) for a in qs]


def create_leave_type(
    actor: AuthActor, payload: LeaveTypeCreateIn, *, institution_id: UUID | None = None
) -> LeaveTypeOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            lt = LeaveType.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                annual_quota_days=Decimal(str(payload.annual_quota_days)),
                is_paid=payload.is_paid,
            )
            return LeaveTypeOut(
                id=lt.id,
                code=lt.code,
                name=lt.name,
                annual_quota_days=float(lt.annual_quota_days),
                is_paid=lt.is_paid,
            )
    except IntegrityError as exc:
        raise ConflictError("Leave type code already exists") from exc


def list_leave_types(actor: AuthActor, *, institution_id: UUID | None = None) -> list[LeaveTypeOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        return [
            LeaveTypeOut(
                id=lt.id,
                code=lt.code,
                name=lt.name,
                annual_quota_days=float(lt.annual_quota_days),
                is_paid=lt.is_paid,
            )
            for lt in LeaveType.objects.filter(institution_id=inst_id).order_by("code")
        ]


def list_leave_balances(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    employee_id: UUID | None = None,
    year: int | None = None,
) -> list[LeaveBalanceOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = LeaveBalance.objects.filter(institution_id=inst_id).order_by("-year")
        if employee_id is not None:
            qs = qs.filter(employee_id=employee_id)
        if year is not None:
            qs = qs.filter(year=year)
        return [
            LeaveBalanceOut(
                id=b.id,
                employee_id=b.employee_id,
                leave_type_id=b.leave_type_id,
                year=b.year,
                allocated_days=float(b.allocated_days),
                used_days=float(b.used_days),
                remaining_days=float(max(Decimal("0"), b.allocated_days - b.used_days)),
            )
            for b in qs
        ]


def apply_leave(
    actor: AuthActor, payload: LeaveApplyIn, *, institution_id: UUID | None = None
) -> LeaveRequestOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.end_date < payload.start_date:
        raise ValidationDomainError("end_date cannot be before start_date")
    days_count = Decimal((payload.end_date - payload.start_date).days + 1)
    with tenant_atomic(inst_id):
        emp = Employee.objects.filter(institution_id=inst_id, id=payload.employee_id).first()
        lt = LeaveType.objects.filter(institution_id=inst_id, id=payload.leave_type_id).first()
        if emp is None or lt is None:
            raise NotFoundError("Employee or leave type not found")
        assert_self_or_manage(actor, emp.user_id, "hr.manage", label="employee leave")
        bal, _ = LeaveBalance.objects.get_or_create(
            institution_id=inst_id,
            employee=emp,
            leave_type=lt,
            year=payload.start_date.year,
            defaults={"allocated_days": lt.annual_quota_days, "used_days": Decimal("0")},
        )
        if bal.allocated_days - bal.used_days < days_count:
            raise ConflictError("Insufficient leave balance")
        req = LeaveRequest.objects.create(
            institution_id=inst_id,
            employee=emp,
            leave_type=lt,
            start_date=payload.start_date,
            end_date=payload.end_date,
            days_count=days_count,
            reason=payload.reason,
        )
        return _leave_req_out(req)


def list_leave_requests(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    employee_id: UUID | None = None,
    status: str | None = None,
) -> list[LeaveRequestOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = LeaveRequest.objects.filter(institution_id=inst_id).order_by("-created_at")
        if employee_id is not None:
            qs = qs.filter(employee_id=employee_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_leave_req_out(r) for r in qs]


def decide_leave(
    actor: AuthActor,
    leave_id: UUID,
    payload: LeaveDecideIn,
    *,
    institution_id: UUID | None = None,
) -> LeaveRequestOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.decision not in (LeaveRequest.Status.APPROVED, LeaveRequest.Status.REJECTED):
        raise ValidationDomainError("decision must be APPROVED or REJECTED")
    with tenant_atomic(inst_id):
        req = (
            LeaveRequest.objects.select_for_update(of=("self",))
            .filter(institution_id=inst_id, id=leave_id)
            .first()
        )
        if req is None:
            raise NotFoundError("Leave request not found")
        if req.status != LeaveRequest.Status.PENDING:
            raise ConflictError(f"Leave request is already {req.status}")
        if payload.decision == LeaveRequest.Status.APPROVED:
            bal = LeaveBalance.objects.select_for_update().get(
                institution_id=inst_id,
                employee_id=req.employee_id,
                leave_type_id=req.leave_type_id,
                year=req.start_date.year,
            )
            if bal.allocated_days - bal.used_days < req.days_count:
                raise ConflictError("Insufficient leave balance")
            bal.used_days += req.days_count
            bal.save(update_fields=["used_days", "updated_at"])
        req.status = payload.decision
        req.decided_by_id = actor.user_id
        req.decided_at = timezone.now()
        req.save(update_fields=["status", "decided_by_id", "decided_at", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="hr.leave_decided",
            resource_type="LeaveRequest",
            resource_id=req.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"decision": req.status, "days_count": str(req.days_count)},
        )
        return _leave_req_out(req)


def cancel_leave(
    actor: AuthActor, leave_id: UUID, *, institution_id: UUID | None = None
) -> LeaveRequestOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        req = (
            LeaveRequest.objects.select_for_update(of=("self",))
            .select_related("employee")
            .filter(institution_id=inst_id, id=leave_id)
            .first()
        )
        if req is None:
            raise NotFoundError("Leave request not found")
        assert_self_or_manage(actor, req.employee.user_id, "hr.manage", label="employee leave")
        if req.status in (LeaveRequest.Status.REJECTED, LeaveRequest.Status.CANCELLED):
            raise ConflictError(f"Cannot cancel leave request in {req.status} state")
        if req.status == LeaveRequest.Status.APPROVED:
            bal = LeaveBalance.objects.select_for_update().get(
                institution_id=inst_id,
                employee_id=req.employee_id,
                leave_type_id=req.leave_type_id,
                year=req.start_date.year,
            )
            bal.used_days = max(Decimal("0"), bal.used_days - req.days_count)
            bal.save(update_fields=["used_days", "updated_at"])
        req.status = LeaveRequest.Status.CANCELLED
        req.save(update_fields=["status", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="hr.leave_cancelled",
            resource_type="LeaveRequest",
            resource_id=req.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
        return _leave_req_out(req)


def run_payroll(
    actor: AuthActor, payload: PayrollRunCreateIn, *, institution_id: UUID | None = None
) -> PayrollRunOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.month < 1 or payload.month > 12:
        raise ValidationDomainError("month must be between 1 and 12")
    try:
        with tenant_atomic(inst_id):
            run = PayrollRun.objects.create(
                institution_id=inst_id,
                year=payload.year,
                month=payload.month,
                status=PayrollRun.Status.PROCESSED,
                processed_at=timezone.now(),
            )
            employees = list(
                Employee.objects.filter(institution_id=inst_id, status=Employee.Status.ACTIVE)
            )
            total_gross = Decimal("0")
            total_ded = Decimal("0")
            total_net = Decimal("0")
            payslips: list[PayslipOut] = []
            for emp in employees:
                basic = emp.base_salary
                allowances = (basic * Decimal("0.20")).quantize(Decimal("0.01"))
                gross = basic + allowances
                deductions = (gross * Decimal("0.10")).quantize(Decimal("0.01"))
                net = gross - deductions
                slip = Payslip.objects.create(
                    institution_id=inst_id,
                    payroll_run=run,
                    employee=emp,
                    basic_pay=basic,
                    allowances=allowances,
                    deductions=deductions,
                    net_pay=net,
                )
                total_gross += gross
                total_ded += deductions
                total_net += net
                payslips.append(_payslip_out(slip))
            run.total_gross = total_gross
            run.total_deductions = total_ded
            run.total_net = total_net
            run.save(update_fields=["total_gross", "total_deductions", "total_net", "updated_at"])
            enqueue_outbox_event(
                institution_id=inst_id,
                event_type="hr.payroll.processed",
                aggregate_type="PayrollRun",
                aggregate_id=run.id,
                payload={"year": run.year, "month": run.month, "total_net": str(run.total_net)},
            )
            record_audit(
                institution_id=inst_id,
                action="hr.payroll_run_created",
                resource_type="PayrollRun",
                resource_id=run.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
                ip_address=actor.ip_address,
                metadata={"year": run.year, "month": run.month, "total_net": str(run.total_net)},
            )
            return _payroll_out(run, payslips)
    except IntegrityError as exc:
        raise ConflictError("Payroll run already exists for this year and month") from exc


def list_payroll_runs(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    year: int | None = None,
    month: int | None = None,
    status: str | None = None,
) -> list[PayrollRunOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = PayrollRun.objects.filter(institution_id=inst_id).order_by("-year", "-month")
        if year is not None:
            qs = qs.filter(year=year)
        if month is not None:
            qs = qs.filter(month=month)
        if status is not None:
            qs = qs.filter(status=status)
        runs = list(qs)
        slips_by_run: dict[UUID, list[PayslipOut]] = {}
        for s in Payslip.objects.filter(institution_id=inst_id, payroll_run__in=runs):
            slips_by_run.setdefault(s.payroll_run_id, []).append(_payslip_out(s))
        return [_payroll_out(r, slips_by_run.get(r.id, [])) for r in runs]


def get_payroll_run(
    actor: AuthActor, run_id: UUID, *, institution_id: UUID | None = None
) -> PayrollRunOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        run = PayrollRun.objects.filter(institution_id=inst_id, id=run_id).first()
        if run is None:
            raise NotFoundError("Payroll run not found")
        slips = [
            _payslip_out(s) for s in Payslip.objects.filter(institution_id=inst_id, payroll_run=run)
        ]
        return _payroll_out(run, slips)


def mark_payroll_paid(
    actor: AuthActor, run_id: UUID, *, institution_id: UUID | None = None
) -> PayrollRunOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        run = (
            PayrollRun.objects.select_for_update().filter(institution_id=inst_id, id=run_id).first()
        )
        if run is None:
            raise NotFoundError("Payroll run not found")
        if run.status == PayrollRun.Status.PAID:
            raise ConflictError("Payroll run is already paid")
        run.status = PayrollRun.Status.PAID
        run.save(update_fields=["status", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="hr.payroll_paid",
            resource_type="PayrollRun",
            resource_id=run.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"year": run.year, "month": run.month, "total_net": str(run.total_net)},
        )
        slips = [
            _payslip_out(s) for s in Payslip.objects.filter(institution_id=inst_id, payroll_run=run)
        ]
        return _payroll_out(run, slips)


def list_payslips(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    employee_id: UUID | None = None,
    year: int | None = None,
    month: int | None = None,
) -> list[PayslipOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = Payslip.objects.filter(institution_id=inst_id).order_by("-created_at")
        if employee_id is not None:
            qs = qs.filter(employee_id=employee_id)
        if year is not None:
            qs = qs.filter(payroll_run__year=year)
        if month is not None:
            qs = qs.filter(payroll_run__month=month)
        return [_payslip_out(s) for s in qs]


def create_performance_review(
    actor: AuthActor, payload: PerformanceReviewCreateIn, *, institution_id: UUID | None = None
) -> PerformanceReviewOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.rating < 1 or payload.rating > 5:
        raise ValidationDomainError("rating must be between 1 and 5")
    with tenant_atomic(inst_id):
        if not Employee.objects.filter(institution_id=inst_id, id=payload.employee_id).exists():
            raise NotFoundError("Employee not found")
        rev = PerformanceReview.objects.create(
            institution_id=inst_id,
            employee_id=payload.employee_id,
            reviewer_user_id=actor.user_id,
            review_period=payload.review_period,
            rating=payload.rating,
            goals_summary=payload.goals_summary,
            feedback=payload.feedback,
        )
        return PerformanceReviewOut(
            id=rev.id,
            employee_id=rev.employee_id,
            review_period=rev.review_period,
            rating=rev.rating,
            goals_summary=rev.goals_summary,
            feedback=rev.feedback,
            reviewed_at=rev.reviewed_at,
        )


def list_performance_reviews(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    employee_id: UUID | None = None,
    review_period: str | None = None,
) -> list[PerformanceReviewOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = PerformanceReview.objects.filter(institution_id=inst_id).order_by("-reviewed_at")
        if employee_id is not None:
            qs = qs.filter(employee_id=employee_id)
        if review_period is not None:
            qs = qs.filter(review_period=review_period)
        return [
            PerformanceReviewOut(
                id=rev.id,
                employee_id=rev.employee_id,
                review_period=rev.review_period,
                rating=rev.rating,
                goals_summary=rev.goals_summary,
                feedback=rev.feedback,
                reviewed_at=rev.reviewed_at,
            )
            for rev in qs
        ]


def submit_exit_request(
    actor: AuthActor, payload: ExitRequestCreateIn, *, institution_id: UUID | None = None
) -> ExitRequestOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        emp = Employee.objects.filter(institution_id=inst_id, id=payload.employee_id).first()
        if emp is None:
            raise NotFoundError("Employee not found")
        assert_self_or_manage(actor, emp.user_id, "hr.manage", label="employee exit request")
        req = ExitRequest.objects.create(
            institution_id=inst_id,
            employee_id=payload.employee_id,
            resignation_date=payload.resignation_date,
            last_working_date=payload.last_working_date,
            reason=payload.reason,
        )
        return _exit_out(req)


def list_exit_requests(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    employee_id: UUID | None = None,
    status: str | None = None,
) -> list[ExitRequestOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = ExitRequest.objects.filter(institution_id=inst_id).order_by("-created_at")
        if employee_id is not None:
            qs = qs.filter(employee_id=employee_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_exit_out(r) for r in qs]


def complete_exit_request(
    actor: AuthActor, exit_id: UUID, *, institution_id: UUID | None = None
) -> ExitRequestOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        req = (
            ExitRequest.objects.select_for_update()
            .filter(institution_id=inst_id, id=exit_id)
            .first()
        )
        if req is None:
            raise NotFoundError("Exit request not found")
        req.clearance_completed = True
        req.status = ExitRequest.Status.COMPLETED
        req.save(update_fields=["clearance_completed", "status", "updated_at"])
        Employee.objects.filter(institution_id=inst_id, id=req.employee_id).update(
            status=Employee.Status.EXITED
        )
        return _exit_out(req)
