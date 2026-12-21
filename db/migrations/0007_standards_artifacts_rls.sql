BEGIN;

CREATE TABLE IF NOT EXISTS compliance.standards_artifacts (
  artifact_id uuid PRIMARY KEY,
  owner_user_id uuid NOT NULL REFERENCES core.users(user_id),
  standard_key text NOT NULL CHECK (standard_key IN ('gmp', 'gamp5', 'isa95', 'isa88')),
  artifact_type text NOT NULL,
  title text NOT NULL,
  facility text NOT NULL DEFAULT '',
  summary text NOT NULL DEFAULT '',
  payload_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  content_sha256 text NOT NULL CHECK (length(content_sha256) = 64),
  created_at timestamptz NOT NULL DEFAULT now(),
  synthetic_flag boolean NOT NULL DEFAULT true
);

REVOKE ALL ON TABLE compliance.standards_artifacts FROM PUBLIC;
REVOKE ALL ON TABLE compliance.standards_artifacts FROM ewp_reporting_ro;
GRANT SELECT, INSERT, DELETE ON TABLE compliance.standards_artifacts TO ewp_runtime;

ALTER TABLE compliance.standards_artifacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE compliance.standards_artifacts FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS standards_artifacts_owner_only ON compliance.standards_artifacts;
CREATE POLICY standards_artifacts_owner_only ON compliance.standards_artifacts FOR ALL TO ewp_runtime
  USING (owner_user_id = core.current_user_id())
  WITH CHECK (owner_user_id = core.current_user_id());

INSERT INTO core.schema_migrations(version)
VALUES ('0007_standards_artifacts_rls')
ON CONFLICT (version) DO NOTHING;

COMMIT;
