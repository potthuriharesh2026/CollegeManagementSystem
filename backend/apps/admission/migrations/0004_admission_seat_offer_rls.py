from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

NEW_ADMISSION_TABLES = (
    "admission_seat_matrix",
    "admission_offer",
)


def apply_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in NEW_ADMISSION_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in NEW_ADMISSION_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("admission", "0003_admissionoffer_seatmatrix"),
    ]

    operations = [
        migrations.RunPython(apply_rls, reverse_code=revert_rls),
    ]
