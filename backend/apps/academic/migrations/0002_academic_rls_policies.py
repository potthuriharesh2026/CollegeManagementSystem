from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

ACADEMIC_TENANT_TABLES = (
    "academic_programme",
    "academic_regulation",
    "academic_year",
    "academic_semester",
    "academic_course",
    "academic_curriculum_course",
    "academic_course_offering",
    "academic_course_registration",
)


def apply_academic_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in ACADEMIC_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_academic_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in ACADEMIC_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("academic", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_academic_rls, reverse_code=revert_academic_rls),
    ]
