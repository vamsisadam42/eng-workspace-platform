BEGIN;
CREATE SCHEMA IF NOT EXISTS core AUTHORIZATION ewp_migrator;
CREATE SCHEMA IF NOT EXISTS work AUTHORIZATION ewp_migrator;
CREATE SCHEMA IF NOT EXISTS estimator AUTHORIZATION ewp_migrator;
CREATE SCHEMA IF NOT EXISTS compliance AUTHORIZATION ewp_migrator;
CREATE SCHEMA IF NOT EXISTS automation AUTHORIZATION ewp_migrator;
CREATE SCHEMA IF NOT EXISTS reporting AUTHORIZATION ewp_migrator;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA core, work, estimator, compliance, automation, reporting FROM PUBLIC;

CREATE TABLE IF NOT EXISTS core.schema_migrations (
  version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS core.users (
  user_id uuid PRIMARY KEY,
  username text NOT NULL UNIQUE,
  display_name text NOT NULL,
  platform_role text NOT NULL CHECK (platform_role IN ('employee', 'app_owner', 'platform_admin')),
  password_hash text NOT NULL,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS core.sessions (
  session_id uuid PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES core.users(user_id) ON DELETE CASCADE,
  token_sha256 text NOT NULL UNIQUE,
  csrf_token text NOT NULL,
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS core.applications (
  app_slug text PRIMARY KEY,
  display_name text NOT NULL,
  route_prefix text NOT NULL UNIQUE,
  owner_team text NOT NULL,
  version text NOT NULL,
  allowed_roles text[] NOT NULL,
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'stub', 'maintenance')),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS core.audit_events (
  event_id uuid PRIMARY KEY,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  actor_user_id uuid NULL,
  action text NOT NULL,
  target_type text NOT NULL,
  target_id text NULL,
  outcome text NOT NULL CHECK (outcome IN ('allow', 'deny', 'error')),
  safe_metadata jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE OR REPLACE FUNCTION core.current_user_id() RETURNS uuid
LANGUAGE sql STABLE AS $$
  SELECT NULLIF(current_setting('app.current_user_id', true), '')::uuid;
$$;
CREATE OR REPLACE FUNCTION core.current_role_name() RETURNS text
LANGUAGE sql STABLE AS $$
  SELECT NULLIF(current_setting('app.current_role', true), '');
$$;

GRANT USAGE ON SCHEMA core TO ewp_runtime;
GRANT SELECT ON core.users, core.applications TO ewp_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON core.sessions TO ewp_runtime;
GRANT INSERT, SELECT ON core.audit_events TO ewp_runtime;

ALTER TABLE core.audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE core.audit_events FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS audit_insert_any ON core.audit_events;
CREATE POLICY audit_insert_any ON core.audit_events FOR INSERT TO ewp_runtime WITH CHECK (true);
DROP POLICY IF EXISTS audit_select_admin_only ON core.audit_events;
CREATE POLICY audit_select_admin_only ON core.audit_events FOR SELECT TO ewp_runtime
  USING (core.current_role_name() = 'platform_admin');

INSERT INTO core.schema_migrations(version) VALUES ('0001_identity_rls') ON CONFLICT (version) DO NOTHING;
COMMIT;
