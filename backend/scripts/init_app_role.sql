-- Optional setup for a least-privilege application role (Option B).
-- Run as a PostgreSQL superuser or database owner during initial setup:
--   psql -U ecoledger -d ecoledger -f backend/scripts/init_app_role.sql

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ecoledger_app') THEN
    CREATE ROLE ecoledger_app LOGIN PASSWORD 'dev_only_app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
  END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO ecoledger_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO ecoledger_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO ecoledger_app;
