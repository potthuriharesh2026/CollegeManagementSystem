from django.db import migrations

from apps.core.rls import drop_rls_policy_sql, rls_policy_sql


class Migration(migrations.Migration):
    dependencies = [
        ("academic", "0005_academic_calendar_progression_rules"),
    ]

    operations = [
        migrations.RunSQL(
            sql=rls_policy_sql("academic_calendar_event"),
            reverse_sql=drop_rls_policy_sql("academic_calendar_event"),
        ),
        migrations.RunSQL(
            sql=rls_policy_sql("academic_student_progression"),
            reverse_sql=drop_rls_policy_sql("academic_student_progression"),
        ),
    ]
