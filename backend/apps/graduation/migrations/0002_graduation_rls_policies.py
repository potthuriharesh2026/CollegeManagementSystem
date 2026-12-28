from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

GRAD_TENANT_TABLES = (
    "grad_clearance",
    "grad_convocation_event",
    "grad_certificate",
)


def apply_grad_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in GRAD_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_grad_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in GRAD_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("graduation", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_grad_rls, reverse_code=revert_grad_rls),
    ]
