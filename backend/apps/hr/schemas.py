from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

import msgspec

from apps.core.pagination import PageMeta


class EmployeeCreateIn(msgspec.Struct):
    employee_code: str
    full_name: str
    email: str
    designation: str
    date_of_joining: date
    base_salary: float
    employment_type: str = "PERMANENT"
    department_id: UUID | None = None
    campus_id: UUID | None = None
    user_id: UUID | None = None


class EmployeeUpdateIn(msgspec.Struct):
    full_name: str | None = None
    designation: str | None = None
    employment_type: str | None = None
    department_id: UUID | None = None
    campus_id: UUID | None = None
    base_salary: float | None = None
    status: str | None = None


class EmployeeOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    employee_code: str
    full_name: str
    email: str
    designation: str
    employment_type: str
    date_of_joining: date
    base_salary: float
    status: str
    department_id: UUID | None = None
    campus_id: UUID | None = None


class EmployeePageOut(msgspec.Struct):
    items: list[EmployeeOut]
    meta: PageMeta


class JobPostingCreateIn(msgspec.Struct):
    code: str
    title: str
    department_id: UUID | None = None
    employment_type: str = "PERMANENT"
    vacancies: int = 1


class JobPostingUpdateIn(msgspec.Struct):
    title: str | None = None
    vacancies: int | None = None
    status: str | None = None


class JobPostingOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    code: str
    title: str
    employment_type: str
    vacancies: int
    status: str
    department_id: UUID | None = None


class JobApplicationCreateIn(msgspec.Struct):
    posting_id: UUID
    candidate_name: str
    candidate_email: str
    phone: str = ""
    notes: str = ""


class JobApplicationStageIn(msgspec.Struct):
    status: str
    notes: str = ""


class JobApplicationHireIn(msgspec.Struct):
    employee_code: str
    designation: str
    date_of_joining: date
    base_salary: float


class JobApplicationOut(msgspec.Struct):
    id: UUID
    posting_id: UUID
    candidate_name: str
    candidate_email: str
    status: str
    notes: str = ""


class AttendanceMarkIn(msgspec.Struct):
    employee_id: UUID
    attendance_date: date
    status: str = "PRESENT"


class AttendanceOut(msgspec.Struct):
    id: UUID
    employee_id: UUID
    attendance_date: date
    status: str
    check_in_at: datetime | None = None
    check_out_at: datetime | None = None


class LeaveTypeCreateIn(msgspec.Struct):
    code: str
    name: str
    annual_quota_days: float = 12.0
    is_paid: bool = True


class LeaveTypeOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    annual_quota_days: float
    is_paid: bool


class LeaveBalanceOut(msgspec.Struct):
    id: UUID
    employee_id: UUID
    leave_type_id: UUID
    year: int
    allocated_days: float
    used_days: float
    remaining_days: float


class LeaveApplyIn(msgspec.Struct):
    employee_id: UUID
    leave_type_id: UUID
    start_date: date
    end_date: date
    reason: str = ""


class LeaveDecideIn(msgspec.Struct):
    decision: str


class LeaveRequestOut(msgspec.Struct):
    id: UUID
    employee_id: UUID
    leave_type_id: UUID
    start_date: date
    end_date: date
    days_count: float
    status: str


class PayrollRunCreateIn(msgspec.Struct):
    year: int
    month: int


class PayslipOut(msgspec.Struct):
    id: UUID
    employee_id: UUID
    basic_pay: float
    allowances: float
    deductions: float
    net_pay: float
    payable_days: float
    payroll_run_id: UUID | None = None


class PayrollRunOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    year: int
    month: int
    status: str
    total_gross: float
    total_deductions: float
    total_net: float
    processed_at: datetime | None
    payslips: list[PayslipOut] = []


class PerformanceReviewCreateIn(msgspec.Struct):
    employee_id: UUID
    review_period: str
    rating: int
    goals_summary: str = ""
    feedback: str = ""


class PerformanceReviewOut(msgspec.Struct):
    id: UUID
    employee_id: UUID
    review_period: str
    rating: int
    goals_summary: str
    feedback: str
    reviewed_at: datetime | None = None


class ExitRequestCreateIn(msgspec.Struct):
    employee_id: UUID
    resignation_date: date
    last_working_date: date
    reason: str = ""


class ExitRequestOut(msgspec.Struct):
    id: UUID
    employee_id: UUID
    resignation_date: date
    last_working_date: date
    clearance_completed: bool
    status: str
