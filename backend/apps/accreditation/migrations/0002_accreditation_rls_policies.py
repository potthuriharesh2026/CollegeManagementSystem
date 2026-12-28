from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

ACCRED_TENANT_TABLES = (
    "accred_cycle",
    "accred_metric",
    "accred_evidence_item",
    "accred_iqac_audit_report",
)


def apply_accred_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in ACCRED_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_accred_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in ACCRED_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("accreditation", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_accred_rls, reverse_code=revert_accred_rls),
    ]
