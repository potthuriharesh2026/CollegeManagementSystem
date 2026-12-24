from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

RES_TENANT_TABLES = (
    "res_grant",
    "res_publication",
    "res_patent",
    "res_phd_scholar",
)


def apply_res_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in RES_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_res_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in RES_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("research", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_res_rls, reverse_code=revert_res_rls),
    ]
