from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.hr import services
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
from apps.system.auth import AuthActor, require_permission

hr_router = Router(prefix="/api/v1/hr", tags=["hr"])


@hr_router.post("/employees", status_code=201, guards=[AllowAny()])
async def create_employee(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    payload: EmployeeCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EmployeeOut:
    return await sync_to_async(services.create_employee)(
        actor, payload, institution_id=institution_id
    )


@hr_router.get("/employees", guards=[AllowAny()])
async def list_employees(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    department_id: Annotated[UUID | None, Query()] = None,
    employment_type: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EmployeePageOut:
    return await sync_to_async(services.list_employees)(
        actor,
        institution_id=institution_id,
        status=status,
        department_id=department_id,
        employment_type=employment_type,
        search=search,
        page=page,
        page_size=page_size,
    )


@hr_router.get("/employees/{employee_id}", guards=[AllowAny()])
async def get_employee(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    employee_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EmployeeOut:
    return await sync_to_async(services.get_employee)(
        actor, employee_id, institution_id=institution_id
    )


@hr_router.patch("/employees/{employee_id}", guards=[AllowAny()])
async def update_employee(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    employee_id: UUID,
    payload: EmployeeUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EmployeeOut:
    return await sync_to_async(services.update_employee)(
        actor, employee_id, payload, institution_id=institution_id
    )


@hr_router.post("/recruitment/postings", status_code=201, guards=[AllowAny()])
async def create_posting(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    payload: JobPostingCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> JobPostingOut:
    return await sync_to_async(services.create_job_posting)(
        actor, payload, institution_id=institution_id
    )


@hr_router.get("/recruitment/postings", guards=[AllowAny()])
async def list_postings(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    department_id: Annotated[UUID | None, Query()] = None,
) -> list[JobPostingOut]:
    return await sync_to_async(services.list_job_postings)(
        actor, institution_id=institution_id, status=status, department_id=department_id
    )


@hr_router.patch("/recruitment/postings/{posting_id}", guards=[AllowAny()])
async def update_posting(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    posting_id: UUID,
    payload: JobPostingUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> JobPostingOut:
    return await sync_to_async(services.update_job_posting)(
        actor, posting_id, payload, institution_id=institution_id
    )


@hr_router.post("/recruitment/applications", status_code=201, guards=[AllowAny()])
async def apply_job(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    payload: JobApplicationCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> JobApplicationOut:
    return await sync_to_async(services.apply_job)(actor, payload, institution_id=institution_id)


@hr_router.get("/recruitment/applications", guards=[AllowAny()])
async def list_applications(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    posting_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[JobApplicationOut]:
    return await sync_to_async(services.list_job_applications)(
        actor, institution_id=institution_id, posting_id=posting_id, status=status
    )


@hr_router.patch("/recruitment/applications/{application_id}/stage", guards=[AllowAny()])
async def update_application_stage(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    application_id: UUID,
    payload: JobApplicationStageIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> JobApplicationOut:
    return await sync_to_async(services.update_job_application_stage)(
        actor, application_id, payload, institution_id=institution_id
    )


@hr_router.post("/recruitment/applications/{application_id}/hire", guards=[AllowAny()])
async def hire_applicant(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    application_id: UUID,
    payload: JobApplicationHireIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EmployeeOut:
    return await sync_to_async(services.hire_applicant)(
        actor, application_id, payload, institution_id=institution_id
    )


@hr_router.post("/attendance", status_code=201, guards=[AllowAny()])
async def mark_attendance(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    payload: AttendanceMarkIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AttendanceOut:
    return await sync_to_async(services.mark_attendance)(
        actor, payload, institution_id=institution_id
    )


@hr_router.get("/attendance", guards=[AllowAny()])
async def list_attendance(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    employee_id: Annotated[UUID | None, Query()] = None,
    attendance_date: Annotated[date | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[AttendanceOut]:
    return await sync_to_async(services.list_attendance)(
        actor,
        institution_id=institution_id,
        employee_id=employee_id,
        attendance_date=attendance_date,
        status=status,
    )


@hr_router.post("/attendance/{attendance_id}/checkout", guards=[AllowAny()])
async def checkout_attendance(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    attendance_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AttendanceOut:
    return await sync_to_async(services.checkout_attendance)(
        actor, attendance_id, institution_id=institution_id
    )


@hr_router.post("/leave-types", status_code=201, guards=[AllowAny()])
async def create_leave_type(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    payload: LeaveTypeCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> LeaveTypeOut:
    return await sync_to_async(services.create_leave_type)(
        actor, payload, institution_id=institution_id
    )


@hr_router.get("/leave-types", guards=[AllowAny()])
async def list_leave_types(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[LeaveTypeOut]:
    return await sync_to_async(services.list_leave_types)(actor, institution_id=institution_id)


@hr_router.get("/leave-balances", guards=[AllowAny()])
async def list_leave_balances(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    employee_id: Annotated[UUID | None, Query()] = None,
    year: Annotated[int | None, Query()] = None,
) -> list[LeaveBalanceOut]:
    return await sync_to_async(services.list_leave_balances)(
        actor, institution_id=institution_id, employee_id=employee_id, year=year
    )


@hr_router.post("/leave-requests", status_code=201, guards=[AllowAny()])
async def apply_leave(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    payload: LeaveApplyIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> LeaveRequestOut:
    return await sync_to_async(services.apply_leave)(actor, payload, institution_id=institution_id)


@hr_router.get("/leave-requests", guards=[AllowAny()])
async def list_leave_requests(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    employee_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[LeaveRequestOut]:
    return await sync_to_async(services.list_leave_requests)(
        actor, institution_id=institution_id, employee_id=employee_id, status=status
    )


@hr_router.post("/leave-requests/{leave_id}/decide", guards=[AllowAny()])
async def decide_leave(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    leave_id: UUID,
    payload: LeaveDecideIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> LeaveRequestOut:
    return await sync_to_async(services.decide_leave)(
        actor, leave_id, payload, institution_id=institution_id
    )


@hr_router.post("/leave-requests/{leave_id}/cancel", guards=[AllowAny()])
async def cancel_leave(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    leave_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> LeaveRequestOut:
    return await sync_to_async(services.cancel_leave)(
        actor, leave_id, institution_id=institution_id
    )


@hr_router.post("/payroll/runs", status_code=201, guards=[AllowAny()])
async def run_payroll(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    payload: PayrollRunCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PayrollRunOut:
    return await sync_to_async(services.run_payroll)(actor, payload, institution_id=institution_id)


@hr_router.get("/payroll/runs", guards=[AllowAny()])
async def list_payroll_runs(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    year: Annotated[int | None, Query()] = None,
    month: Annotated[int | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[PayrollRunOut]:
    return await sync_to_async(services.list_payroll_runs)(
        actor, institution_id=institution_id, year=year, month=month, status=status
    )


@hr_router.get("/payroll/runs/{run_id}", guards=[AllowAny()])
async def get_payroll_run(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    run_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PayrollRunOut:
    return await sync_to_async(services.get_payroll_run)(
        actor, run_id, institution_id=institution_id
    )


@hr_router.post("/payroll/runs/{run_id}/mark-paid", guards=[AllowAny()])
async def mark_payroll_paid(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    run_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PayrollRunOut:
    return await sync_to_async(services.mark_payroll_paid)(
        actor, run_id, institution_id=institution_id
    )


@hr_router.get("/payroll/payslips", guards=[AllowAny()])
async def list_payslips(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    employee_id: Annotated[UUID | None, Query()] = None,
    year: Annotated[int | None, Query()] = None,
    month: Annotated[int | None, Query()] = None,
) -> list[PayslipOut]:
    return await sync_to_async(services.list_payslips)(
        actor, institution_id=institution_id, employee_id=employee_id, year=year, month=month
    )


@hr_router.post("/reviews", status_code=201, guards=[AllowAny()])
async def create_review(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    payload: PerformanceReviewCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PerformanceReviewOut:
    return await sync_to_async(services.create_performance_review)(
        actor, payload, institution_id=institution_id
    )


@hr_router.get("/reviews", guards=[AllowAny()])
async def list_reviews(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    employee_id: Annotated[UUID | None, Query()] = None,
    review_period: Annotated[str | None, Query()] = None,
) -> list[PerformanceReviewOut]:
    return await sync_to_async(services.list_performance_reviews)(
        actor, institution_id=institution_id, employee_id=employee_id, review_period=review_period
    )


@hr_router.post("/exits", status_code=201, guards=[AllowAny()])
async def submit_exit(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    payload: ExitRequestCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ExitRequestOut:
    return await sync_to_async(services.submit_exit_request)(
        actor, payload, institution_id=institution_id
    )


@hr_router.get("/exits", guards=[AllowAny()])
async def list_exits(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    employee_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[ExitRequestOut]:
    return await sync_to_async(services.list_exit_requests)(
        actor, institution_id=institution_id, employee_id=employee_id, status=status
    )


@hr_router.post("/exits/{exit_id}/complete", guards=[AllowAny()])
async def complete_exit(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    exit_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ExitRequestOut:
    return await sync_to_async(services.complete_exit_request)(
        actor, exit_id, institution_id=institution_id
    )
