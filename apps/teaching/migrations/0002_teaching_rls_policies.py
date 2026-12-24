from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

TEACHING_TENANT_TABLES = (
    "tl_classroom",
    "tl_timetable_slot",
    "tl_class_session",
    "tl_student_attendance",
    "tl_course_material",
    "tl_assignment",
    "tl_assignment_submission",
    "tl_quiz",
    "tl_quiz_attempt",
    "tl_course_feedback",
)


def apply_teaching_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in TEACHING_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_teaching_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in TEACHING_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("teaching", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_teaching_rls, reverse_code=revert_teaching_rls),
    ]
