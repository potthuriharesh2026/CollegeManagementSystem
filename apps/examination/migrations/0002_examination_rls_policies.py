from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

EXAM_TENANT_TABLES = (
    "exam_session",
    "exam_schedule",
    "exam_eligibility",
    "exam_hall_ticket",
    "exam_marks_entry",
    "exam_semester_result",
    "exam_transcript",
)


def apply_exam_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in EXAM_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_exam_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in EXAM_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("examination", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_exam_rls, reverse_code=revert_exam_rls),
    ]
