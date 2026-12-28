from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

HR_TENANT_TABLES = (
    "hr_employee",
    "hr_job_posting",
    "hr_job_application",
    "hr_staff_attendance",
    "hr_leave_type",
    "hr_leave_balance",
    "hr_leave_request",
    "hr_payroll_run",
    "hr_payslip",
    "hr_performance_review",
    "hr_exit_request",
)


def apply_hr_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in HR_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_hr_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in HR_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("hr", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_hr_rls, reverse_code=revert_hr_rls),
    ]
