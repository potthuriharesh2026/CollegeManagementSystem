from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql


def apply_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(rls_policy_sql("academic_course_prerequisite"))


def revert_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(drop_rls_policy_sql("academic_course_prerequisite"))


class Migration(migrations.Migration):
    dependencies = [
        ("academic", "0003_courseprerequisite"),
    ]

    operations = [
        migrations.RunPython(apply_rls, reverse_code=revert_rls),
    ]
