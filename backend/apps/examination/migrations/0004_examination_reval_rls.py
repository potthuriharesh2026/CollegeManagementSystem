from __future__ import annotations

from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql


class Migration(migrations.Migration):
    dependencies = [
        ("examination", "0003_revaluationrequest"),
    ]

    operations = [
        migrations.RunSQL(
            sql=rls_policy_sql("exam_revaluation_request"),
            reverse_sql=drop_rls_policy_sql("exam_revaluation_request"),
        ),
    ]
