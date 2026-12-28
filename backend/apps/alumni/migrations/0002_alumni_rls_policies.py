from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

ALUMNI_TENANT_TABLES = (
    "alum_profile",
    "alum_mentorship",
    "alum_event",
    "alum_donation",
)


def apply_alumni_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in ALUMNI_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_alumni_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in ALUMNI_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("alumni", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_alumni_rls, reverse_code=revert_alumni_rls),
    ]
