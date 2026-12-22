BEGIN;

CREATE TABLE IF NOT EXISTS work.fat_projects (
  fat_id uuid PRIMARY KEY,
  project_code text NOT NULL,
  system_name text NOT NULL,
  client_name text NOT NULL,
  engines text[] NOT NULL DEFAULT ARRAY['plc_controls'],
  status text NOT NULL DEFAULT 'in_execution' CHECK (status IN ('draft', 'in_execution', 'approved')),
  created_by_user_id uuid NULL REFERENCES core.users(user_id),
  created_by text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  synthetic_flag boolean NOT NULL DEFAULT true
);

CREATE TABLE IF NOT EXISTS work.fat_tests (
  test_id uuid PRIMARY KEY,
  fat_id uuid NOT NULL REFERENCES work.fat_projects(fat_id) ON DELETE CASCADE,
  engine_key text NOT NULL,
  category text NOT NULL,
  test_code text NOT NULL,
  title text NOT NULL,
  acceptance_criteria text NOT NULL,
  result text NOT NULL DEFAULT 'pending' CHECK (result IN ('pending', 'pass', 'fail', 'na')),
  actual_reading text NOT NULL DEFAULT '',
  notes text NOT NULL DEFAULT '',
  executed_by text NULL,
  executed_at timestamptz NULL
);

CREATE TABLE IF NOT EXISTS work.fat_punchlist (
  punch_id uuid PRIMARY KEY,
  fat_id uuid NOT NULL REFERENCES work.fat_projects(fat_id) ON DELETE CASCADE,
  test_code text NOT NULL DEFAULT '',
  severity text NOT NULL DEFAULT 'major' CHECK (severity IN ('critical', 'major', 'minor')),
  description text NOT NULL,
  owner_team text NOT NULL DEFAULT 'automation',
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'closed')),
  created_by text NOT NULL,
  closed_by text NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  closed_at timestamptz NULL
);

CREATE INDEX IF NOT EXISTS idx_fat_tests_fat_id ON work.fat_tests(fat_id);
CREATE INDEX IF NOT EXISTS idx_fat_punch_fat_id ON work.fat_punchlist(fat_id);

REVOKE ALL ON TABLE work.fat_projects, work.fat_tests, work.fat_punchlist FROM PUBLIC;
REVOKE ALL ON TABLE work.fat_projects, work.fat_tests, work.fat_punchlist FROM ewp_reporting_ro;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE work.fat_projects, work.fat_tests, work.fat_punchlist TO ewp_runtime;

ALTER TABLE work.fat_projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.fat_projects FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS fat_projects_team ON work.fat_projects;
CREATE POLICY fat_projects_team ON work.fat_projects FOR ALL TO ewp_runtime
  USING (core.current_role_name() IN ('employee', 'app_owner', 'platform_admin'))
  WITH CHECK (core.current_role_name() IN ('employee', 'app_owner', 'platform_admin'));

ALTER TABLE work.fat_tests ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.fat_tests FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS fat_tests_team ON work.fat_tests;
CREATE POLICY fat_tests_team ON work.fat_tests FOR ALL TO ewp_runtime
  USING (core.current_role_name() IN ('employee', 'app_owner', 'platform_admin'))
  WITH CHECK (core.current_role_name() IN ('employee', 'app_owner', 'platform_admin'));

ALTER TABLE work.fat_punchlist ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.fat_punchlist FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS fat_punch_team ON work.fat_punchlist;
CREATE POLICY fat_punch_team ON work.fat_punchlist FOR ALL TO ewp_runtime
  USING (core.current_role_name() IN ('employee', 'app_owner', 'platform_admin'))
  WITH CHECK (core.current_role_name() IN ('employee', 'app_owner', 'platform_admin'));

INSERT INTO core.schema_migrations(version)
VALUES ('0010_fat_suite_rls')
ON CONFLICT (version) DO NOTHING;

COMMIT;
