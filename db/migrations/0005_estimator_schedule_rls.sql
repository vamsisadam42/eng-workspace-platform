BEGIN;

CREATE TABLE IF NOT EXISTS estimator.saved_estimates (
  estimate_id uuid PRIMARY KEY,
  owner_user_id uuid NOT NULL REFERENCES core.users(user_id),
  title text NOT NULL,
  currency text NOT NULL DEFAULT 'USD',
  subtotal numeric(14, 2) NOT NULL CHECK (subtotal >= 0),
  contingency_pct numeric(5, 2) NOT NULL CHECK (contingency_pct BETWEEN 0 AND 100),
  computed_total numeric(14, 2) NOT NULL CHECK (computed_total >= 0),
  items_json jsonb NOT NULL DEFAULT '[]'::jsonb,
  content_sha256 text NOT NULL CHECK (length(content_sha256) = 64),
  created_at timestamptz NOT NULL DEFAULT now(),
  synthetic_flag boolean NOT NULL DEFAULT true
);

CREATE TABLE IF NOT EXISTS work.saved_schedules (
  schedule_id uuid PRIMARY KEY,
  owner_user_id uuid NOT NULL REFERENCES core.users(user_id),
  title text NOT NULL,
  weekly_capacity_hours integer NOT NULL DEFAULT 40 CHECK (weekly_capacity_hours BETWEEN 1 AND 168),
  has_cycles boolean NOT NULL DEFAULT false,
  warning_count integer NOT NULL DEFAULT 0,
  tasks_json jsonb NOT NULL DEFAULT '[]'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  synthetic_flag boolean NOT NULL DEFAULT true
);

REVOKE ALL ON TABLE estimator.saved_estimates, work.saved_schedules FROM PUBLIC;
REVOKE ALL ON TABLE estimator.saved_estimates, work.saved_schedules FROM ewp_reporting_ro;
GRANT SELECT, INSERT, DELETE ON TABLE estimator.saved_estimates TO ewp_runtime;
GRANT SELECT, INSERT, DELETE ON TABLE work.saved_schedules TO ewp_runtime;
GRANT SELECT ON TABLE core.schema_migrations TO ewp_runtime;

ALTER TABLE estimator.saved_estimates ENABLE ROW LEVEL SECURITY;
ALTER TABLE estimator.saved_estimates FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS est_owner_only ON estimator.saved_estimates;
CREATE POLICY est_owner_only ON estimator.saved_estimates FOR ALL TO ewp_runtime
  USING (owner_user_id = core.current_user_id())
  WITH CHECK (owner_user_id = core.current_user_id());

ALTER TABLE work.saved_schedules ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.saved_schedules FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS sched_owner_only ON work.saved_schedules;
CREATE POLICY sched_owner_only ON work.saved_schedules FOR ALL TO ewp_runtime
  USING (owner_user_id = core.current_user_id())
  WITH CHECK (owner_user_id = core.current_user_id());

INSERT INTO core.schema_migrations(version)
VALUES ('0005_estimator_schedule_rls')
ON CONFLICT (version) DO NOTHING;

COMMIT;
