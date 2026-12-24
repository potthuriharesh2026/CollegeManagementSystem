from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

COMM_TENANT_TABLES = (
    "comm_template",
    "comm_circular",
    "comm_preference",
    "comm_message",
    "comm_delivery_attempt",
)


def apply_comm_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in COMM_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_comm_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in COMM_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("communication", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_comm_rls, reverse_code=revert_comm_rls),
    ]
