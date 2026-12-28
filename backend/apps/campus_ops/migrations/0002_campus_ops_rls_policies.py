from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

OPS_TENANT_TABLES = (
    "ops_facility",
    "ops_facility_booking",
    "ops_maintenance_ticket",
    "ops_visitor_log",
    "ops_library_book",
    "ops_library_loan",
    "ops_hostel_room",
    "ops_hostel_allocation",
    "ops_transport_route",
    "ops_transport_pass",
    "ops_inventory_item",
)


def apply_ops_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in OPS_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_ops_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in OPS_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("campus_ops", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_ops_rls, reverse_code=revert_ops_rls),
    ]
