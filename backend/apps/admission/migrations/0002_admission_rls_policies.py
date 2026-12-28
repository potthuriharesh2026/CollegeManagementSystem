from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

ADMISSION_TENANT_TABLES = (
    "admission_cycle",
    "admission_enquiry",
    "admission_application",
    "admission_entrance_score",
    "admission_document_verification",
    "admission_student_record",
    "admission_student_guardian",
)


def apply_admission_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in ADMISSION_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_admission_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in ADMISSION_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("admission", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_admission_rls, reverse_code=revert_admission_rls),
    ]
