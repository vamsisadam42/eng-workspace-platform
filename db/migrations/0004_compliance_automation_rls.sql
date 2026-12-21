BEGIN;

CREATE TABLE IF NOT EXISTS compliance.intakes (
  intake_id text PRIMARY KEY,
  project_code text NOT NULL,
  requirement_id text NOT NULL,
  control_family text NOT NULL,
  summary text NOT NULL,
  owner_team text NOT NULL,
  evidence_ref text NOT NULL DEFAULT '',
  status text NOT NULL DEFAULT 'recorded' CHECK (status IN ('recorded', 'accepted', 'flagged')),
  receipt_sha256 text NOT NULL CHECK (length(receipt_sha256) = 64),
  submitted_by_user_id uuid NULL REFERENCES core.users(user_id),
  submitted_by text NOT NULL,
  submitted_at timestamptz NOT NULL DEFAULT now(),
  synthetic_flag boolean NOT NULL DEFAULT true
);

CREATE TABLE IF NOT EXISTS automation.job_runs (
  run_id text PRIMARY KEY,
  job_name text NOT NULL CHECK (job_name IN ('validate_bom', 'check_schedule_cycles', 'compliance_summary')),
  status text NOT NULL CHECK (status IN ('completed', 'failed')),
  executed_by_user_id uuid NULL REFERENCES core.users(user_id),
  executed_by text NOT NULL,
  executed_at timestamptz NOT NULL DEFAULT now(),
  result_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  synthetic_flag boolean NOT NULL DEFAULT true
);

REVOKE ALL ON TABLE compliance.intakes, automation.job_runs FROM PUBLIC;
REVOKE ALL ON TABLE compliance.intakes, automation.job_runs FROM ewp_reporting_ro;
GRANT SELECT, INSERT ON TABLE compliance.intakes TO ewp_runtime;
GRANT SELECT, INSERT ON TABLE automation.job_runs TO ewp_runtime;

ALTER TABLE compliance.intakes ENABLE ROW LEVEL SECURITY;
ALTER TABLE compliance.intakes FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS intakes_select_auth ON compliance.intakes;
CREATE POLICY intakes_select_auth ON compliance.intakes FOR SELECT TO ewp_runtime
  USING (core.current_role_name() IN ('employee', 'app_owner', 'platform_admin'));
DROP POLICY IF EXISTS intakes_insert_owner ON compliance.intakes;
CREATE POLICY intakes_insert_owner ON compliance.intakes FOR INSERT TO ewp_runtime
  WITH CHECK (
    core.current_role_name() IN ('employee', 'app_owner', 'platform_admin')
    AND submitted_by_user_id = core.current_user_id()
  );

ALTER TABLE automation.job_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE automation.job_runs FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS jobs_select_priv ON automation.job_runs;
CREATE POLICY jobs_select_priv ON automation.job_runs FOR SELECT TO ewp_runtime
  USING (core.current_role_name() IN ('app_owner', 'platform_admin'));
DROP POLICY IF EXISTS jobs_insert_priv ON automation.job_runs;
CREATE POLICY jobs_insert_priv ON automation.job_runs FOR INSERT TO ewp_runtime
  WITH CHECK (
    core.current_role_name() IN ('app_owner', 'platform_admin')
    AND executed_by_user_id = core.current_user_id()
  );

INSERT INTO compliance.intakes
  (intake_id, project_code, requirement_id, control_family, summary, owner_team, status, receipt_sha256, submitted_by, submitted_at, synthetic_flag)
VALUES
  ('CMP-SYN-0001', 'SYN-PUMP-RETROFIT', 'REQ-SEC-01', 'Access Control',
   'Verify owner-only access on private work drafts.', 'platform-eng', 'accepted',
   encode(sha256('CMP-SYN-0001|REQ-SEC-01'::bytea), 'hex'), 'seed', '2026-12-21T00:00:00+00:00', true)
ON CONFLICT (intake_id) DO NOTHING;

INSERT INTO core.schema_migrations(version)
VALUES ('0004_compliance_automation_rls')
ON CONFLICT (version) DO NOTHING;

COMMIT;
