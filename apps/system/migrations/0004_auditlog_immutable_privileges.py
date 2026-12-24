from django.db import migrations


def restrict_audit_log_privileges(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'cm_app') THEN
                REVOKE UPDATE, DELETE, TRUNCATE ON TABLE system_audit_log FROM cm_app;
                GRANT SELECT, INSERT ON TABLE system_audit_log TO cm_app;
            END IF;
        END
        $$;
        """
    )


def restore_audit_log_privileges(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'cm_app') THEN
                GRANT ALL PRIVILEGES ON TABLE system_audit_log TO cm_app;
            END IF;
        END
        $$;
        """
    )


class Migration(migrations.Migration):
    dependencies = [
        ("system", "0003_system_rls_policies"),
    ]

    operations = [
        migrations.RunPython(restrict_audit_log_privileges, restore_audit_log_privileges),
    ]
