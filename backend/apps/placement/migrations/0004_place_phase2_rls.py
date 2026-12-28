from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

NEW_TABLES = ("place_training_session", "place_student_resume", "place_interview_round")


def apply_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in NEW_TABLES:
        schema_editor.execute(rls_policy_sql(table))


def revert_rls(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in NEW_TABLES:
        schema_editor.execute(drop_rls_policy_sql(table))


class Migration(migrations.Migration):
    dependencies = [("placement", "0003_interviewround_studentresume_trainingsession")]
    operations = [migrations.RunPython(apply_rls, reverse_code=revert_rls)]
