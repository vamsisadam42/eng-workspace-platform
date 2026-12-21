BEGIN;

CREATE TABLE IF NOT EXISTS work.timesheet_entries (
  entry_id uuid PRIMARY KEY,
  owner_user_id uuid NOT NULL REFERENCES core.users(user_id),
  employee_name text NOT NULL,
  employee_region text NOT NULL CHECK (employee_region IN ('USA', 'AUS', 'OTHER')),
  week_start date NOT NULL,
  project_code text NOT NULL,
  project_name text NOT NULL,
  task_name text NOT NULL,
  category text NOT NULL CHECK (category IN (
    'billable_usa', 'billable_aus', 'overhead_admin',
    'overhead_presales', 'overhead_training', 'pto_leave'
  )),
  hours numeric(6, 2) NOT NULL CHECK (hours >= 0 AND hours <= 168),
  bill_rate numeric(10, 2) NOT NULL DEFAULT 0,
  source_file text NOT NULL DEFAULT 'manual',
  dedupe_hash text NOT NULL CHECK (length(dedupe_hash) = 64),
  created_at timestamptz NOT NULL DEFAULT now(),
  synthetic_flag boolean NOT NULL DEFAULT true,
  UNIQUE (owner_user_id, dedupe_hash)
);

CREATE INDEX IF NOT EXISTS idx_timesheet_owner_week
  ON work.timesheet_entries (owner_user_id, week_start DESC);

REVOKE ALL ON TABLE work.timesheet_entries FROM PUBLIC;
REVOKE ALL ON TABLE work.timesheet_entries FROM ewp_reporting_ro;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE work.timesheet_entries TO ewp_runtime;

ALTER TABLE work.timesheet_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.timesheet_entries FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS timesheet_owner_only ON work.timesheet_entries;
CREATE POLICY timesheet_owner_only ON work.timesheet_entries FOR ALL TO ewp_runtime
  USING (owner_user_id = core.current_user_id())
  WITH CHECK (owner_user_id = core.current_user_id());

INSERT INTO core.schema_migrations(version)
VALUES ('0008_timesheet_utilization_rls')
ON CONFLICT (version) DO NOTHING;

COMMIT;
