from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

FINANCE_TENANT_TABLES = (
    "finance_fee_head",
    "finance_fee_structure",
    "finance_student_fee_account",
    "finance_fee_invoice",
    "finance_payment_transaction",
    "finance_fee_receipt",
    "finance_refund_request",
    "finance_ledger_account",
    "finance_journal_entry",
    "finance_department_budget",
    "finance_bank_reconciliation",
)


def apply_finance_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in FINANCE_TENANT_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_finance_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in FINANCE_TENANT_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [
        ("finance", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_finance_rls, reverse_code=revert_finance_rls),
    ]
