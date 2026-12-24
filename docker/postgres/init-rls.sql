-- Create a non-superuser application role so PostgreSQL Row-Level Security (RLS)
-- is strictly enforced at runtime even for the Django/Bolt connection pool.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'cm_app') THEN
        CREATE ROLE cm_app LOGIN PASSWORD 'cm_app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE;
    END IF;
END
$$;

GRANT ALL PRIVILEGES ON DATABASE cmbackend TO cm_app;
GRANT USAGE, CREATE ON SCHEMA public TO cm_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO cm_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO cm_app;
-- Prevent tampering with immutable audit log if table already exists during re-init
DO $$
BEGIN
    IF to_regclass('public.system_audit_log') IS NOT NULL THEN
        REVOKE UPDATE, DELETE, TRUNCATE ON TABLE system_audit_log FROM cm_app;
        GRANT SELECT, INSERT ON TABLE system_audit_log TO cm_app;
    END IF;
END
$$;
