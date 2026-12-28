from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql

NEW_TABLES = (
    "exam_registration",
    "exam_invigilator_assignment",
    "exam_question_paper",
    "exam_evaluator_assignment",
    "exam_answer_sheet_bundle",
)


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
    dependencies = [("examination", "0005_answersheetbundle_evaluatorassignment_and_more")]
    operations = [migrations.RunPython(apply_rls, reverse_code=revert_rls)]
