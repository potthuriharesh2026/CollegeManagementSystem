from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

SYSTEM_TENANT_TABLES = (
    "system_api_key",
    "system_campus",
    "system_department",
    "system_role",
    "system_role_permission",
    "system_user_role",
    "system_approval_workflow",
    "system_approval_request",
    "system_approval_decision",
    "system_audit_log",
    "system_document",
    "system_backup_job",
    "system_dpdp_consent",
    "system_dpdp_data_request",
)


def apply_system_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in SYSTEM_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_system_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in SYSTEM_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("system", "0002_permission_user_token_version_approvalrequest_and_more"),
    ]

    operations = [
        migrations.RunPython(apply_system_rls, reverse_code=revert_system_rls),
    ]
