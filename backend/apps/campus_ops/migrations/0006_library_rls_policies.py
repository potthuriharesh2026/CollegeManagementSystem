from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

LIBRARY_TENANT_TABLES = (
    "ops_library_policy",
    "ops_library_book_copy",
    "ops_library_renewal",
    "ops_library_reservation",
    "ops_library_fine",
    "ops_library_no_dues",
    "ops_library_digital_resource",
)


def apply_library_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in LIBRARY_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_library_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in LIBRARY_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("campus_ops", "0005_library_relational_models"),
    ]

    operations = [
        migrations.RunPython(apply_library_rls, reverse_code=revert_library_rls),
    ]
