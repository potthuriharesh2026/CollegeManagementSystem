from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class Employee(TenantScopedModel):
    """Faculty and staff employee master record."""

    class EmploymentType(models.TextChoices):
        PERMANENT = "PERMANENT", "Permanent"
        CONTRACT = "CONTRACT", "Contract"
        VISITING = "VISITING", "Visiting"
        PROBATION = "PROBATION", "Probation"

    class Status(models.TextChoices):
        ONBOARDING = "ONBOARDING", "Onboarding"
        ACTIVE = "ACTIVE", "Active"
        ON_LEAVE = "ON_LEAVE", "On Leave"
        EXITED = "EXITED", "Exited"

    user = models.ForeignKey(
        "system.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    employee_code = models.CharField(max_length=32)
    full_name = models.CharField(max_length=255)
    email = models.EmailField()
    department = models.ForeignKey(
        "system.Department", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    campus = models.ForeignKey(
        "system.Campus", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    designation = models.CharField(max_length=128)
    employment_type = models.CharField(
        max_length=16, choices=EmploymentType.choices, default=EmploymentType.PERMANENT
    )
    date_of_joining = models.DateField()
    base_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )

    class Meta:
        db_table = "hr_employee"
        ordering = ["employee_code"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "employee_code"], name="uq_hr_emp_inst_code"
            )
        ]


class JobPosting(TenantScopedModel):
    """Recruitment requisition / job posting."""

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        CLOSED = "CLOSED", "Closed"
        FILLED = "FILLED", "Filled"

    code = models.CharField(max_length=32)
    title = models.CharField(max_length=255)
    department = models.ForeignKey(
        "system.Department", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    employment_type = models.CharField(
        max_length=16,
        choices=Employee.EmploymentType.choices,
        default=Employee.EmploymentType.PERMANENT,
    )
    vacancies = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.OPEN, db_index=True
    )

    class Meta:
        db_table = "hr_job_posting"
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_hr_job_inst_code")
        ]


class JobApplication(TenantScopedModel):
    """Candidate application against an HR job posting."""

    class Status(models.TextChoices):
        APPLIED = "APPLIED", "Applied"
        SHORTLISTED = "SHORTLISTED", "Shortlisted"
        INTERVIEW = "INTERVIEW", "Interview"
        OFFERED = "OFFERED", "Offered"
        HIRED = "HIRED", "Hired"
        REJECTED = "REJECTED", "Rejected"

    posting = models.ForeignKey(JobPosting, on_delete=models.CASCADE, related_name="applications")
    candidate_name = models.CharField(max_length=255)
    candidate_email = models.EmailField()
    phone = models.CharField(max_length=32, blank=True, default="")
    resume_document_id = models.UUIDField(null=True, blank=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.APPLIED, db_index=True
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hr_job_application"


class StaffAttendance(TenantScopedModel):
    """Daily staff attendance log."""

    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        HALF_DAY = "HALF_DAY", "Half Day"
        WFH = "WFH", "Work From Home"
        ON_DUTY = "ON_DUTY", "On Duty"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="attendance")
    attendance_date = models.DateField(db_index=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PRESENT)
    check_in_at = models.DateTimeField(null=True, blank=True)
    check_out_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "hr_staff_attendance"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "employee", "attendance_date"],
                name="uq_hr_att_inst_emp_date",
            )
        ]


class LeaveType(TenantScopedModel):
    """Institution leave type policy (CL, EL, SL, etc.)."""

    code = models.CharField(max_length=16)
    name = models.CharField(max_length=64)
    annual_quota_days = models.DecimalField(max_digits=5, decimal_places=1, default=12)
    is_paid = models.BooleanField(default=True)

    class Meta:
        db_table = "hr_leave_type"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "code"], name="uq_hr_leavetype_inst_code"
            )
        ]


class LeaveBalance(TenantScopedModel):
    """Annual leave balance per employee and leave type."""

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_balances")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE, related_name="+")
    year = models.PositiveSmallIntegerField()
    allocated_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    used_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)

    class Meta:
        db_table = "hr_leave_balance"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "employee", "leave_type", "year"],
                name="uq_hr_leavebal_inst_emp_type_yr",
            )
        ]


class LeaveRequest(TenantScopedModel):
    """Employee leave application and approval state."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_requests")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT, related_name="+")
    start_date = models.DateField()
    end_date = models.DateField()
    days_count = models.DecimalField(max_digits=5, decimal_places=1)
    reason = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    decided_by_id = models.UUIDField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "hr_leave_request"
        ordering = ["-created_at"]


class PayrollRun(TenantScopedModel):
    """Monthly payroll batch run."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PROCESSED = "PROCESSED", "Processed"
        PAID = "PAID", "Paid"

    year = models.PositiveSmallIntegerField()
    month = models.PositiveSmallIntegerField()
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PROCESSED, db_index=True
    )
    total_gross = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_deductions = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_net = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "hr_payroll_run"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "year", "month"], name="uq_hr_payroll_inst_yr_mo"
            )
        ]


class Payslip(TenantScopedModel):
    """Individual employee payslip for a payroll run."""

    payroll_run = models.ForeignKey(PayrollRun, on_delete=models.CASCADE, related_name="payslips")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="payslips")
    basic_pay = models.DecimalField(max_digits=12, decimal_places=2)
    allowances = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    deductions = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_pay = models.DecimalField(max_digits=12, decimal_places=2)
    payable_days = models.DecimalField(max_digits=5, decimal_places=1, default=30)

    class Meta:
        db_table = "hr_payslip"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "payroll_run", "employee"],
                name="uq_hr_payslip_inst_run_emp",
            )
        ]


class PerformanceReview(TenantScopedModel):
    """Annual or periodic appraisal review."""

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="reviews")
    reviewer_user_id = models.UUIDField(null=True, blank=True)
    review_period = models.CharField(max_length=32)
    rating = models.PositiveSmallIntegerField()
    goals_summary = models.TextField(blank=True, default="")
    feedback = models.TextField(blank=True, default="")
    reviewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hr_performance_review"


class ExitRequest(TenantScopedModel):
    """Employee resignation/exit and clearance workflow."""

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        CLEARED = "CLEARED", "Cleared"
        COMPLETED = "COMPLETED", "Completed"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="exit_requests")
    resignation_date = models.DateField()
    last_working_date = models.DateField()
    reason = models.TextField(blank=True, default="")
    clearance_completed = models.BooleanField(default=False)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.SUBMITTED, db_index=True
    )

    class Meta:
        db_table = "hr_exit_request"


class EmployeeDocument(TenantScopedModel):
    """Typed employee document link pointing to controlled system.Document storage."""

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="documents")
    document_id = models.UUIDField()
    document_type = models.CharField(max_length=64)
    verified = models.BooleanField(default=False)
    verified_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "hr_employee_document"
