from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

PLACE_TENANT_TABLES = (
    "place_employer",
    "place_drive",
    "place_drive_application",
    "place_offer",
    "place_internship_log",
)


def apply_place_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in PLACE_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_place_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in PLACE_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("placement", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_place_rls, reverse_code=revert_place_rls),
    ]
