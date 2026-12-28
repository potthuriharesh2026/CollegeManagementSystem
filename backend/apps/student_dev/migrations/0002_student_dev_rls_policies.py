from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

SDEV_TENANT_TABLES = (
    "sdev_counselling_session",
    "sdev_mentoring_log",
    "sdev_grievance_ticket",
    "sdev_anti_ragging_incident",
    "sdev_disciplinary_action",
    "sdev_survey",
    "sdev_survey_response",
    "sdev_welfare_application",
)


def apply_sdev_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in SDEV_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_sdev_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in SDEV_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("student_dev", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_sdev_rls, reverse_code=revert_sdev_rls),
    ]
