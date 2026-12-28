from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql


def apply_core_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in ("core_outbox_event", "core_idempotency_record"):
        schema_editor.execute(rls_policy_sql(table))


def revert_core_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in ("core_outbox_event", "core_idempotency_record"):
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_core_rls, reverse_code=revert_core_rls),
    ]
