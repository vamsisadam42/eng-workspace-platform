BEGIN;
CREATE TABLE IF NOT EXISTS work.private_tasks (
  task_id uuid PRIMARY KEY,
  owner_user_id uuid NOT NULL REFERENCES core.users(user_id),
  title text NOT NULL,
  status text NOT NULL CHECK (status IN ('todo', 'in_progress', 'done', 'blocked')),
  progress_pct smallint NOT NULL DEFAULT 0 CHECK (progress_pct BETWEEN 0 AND 100),
  due_date date NULL,
  private_notes text NOT NULL DEFAULT '',
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS work.private_drafts (
  draft_id uuid PRIMARY KEY,
  owner_user_id uuid NOT NULL REFERENCES core.users(user_id),
  kind text NOT NULL CHECK (kind IN ('estimate', 'schedule', 'compliance_note', 'general')),
  title text NOT NULL,
  body_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  revision integer NOT NULL DEFAULT 1,
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS work.review_snapshots (
  snapshot_id uuid PRIMARY KEY,
  source_draft_id uuid NOT NULL,
  owner_user_id uuid NOT NULL REFERENCES core.users(user_id),
  designated_reviewer_id uuid NOT NULL REFERENCES core.users(user_id),
  title text NOT NULL,
  frozen_body_json jsonb NOT NULL,
  content_sha256 text NOT NULL,
  submitted_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz NULL
);
CREATE TABLE IF NOT EXISTS work.review_decisions (
  decision_id uuid PRIMARY KEY,
  snapshot_id uuid NOT NULL REFERENCES work.review_snapshots(snapshot_id),
  reviewer_user_id uuid NOT NULL REFERENCES core.users(user_id),
  disposition text NOT NULL CHECK (disposition IN ('accepted', 'changes_requested', 'rejected', 'comment')),
  comment text NOT NULL DEFAULT '',
  decided_at timestamptz NOT NULL DEFAULT now()
);

GRANT USAGE ON SCHEMA work, estimator, compliance, automation TO ewp_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA work TO ewp_runtime;

DO $$
DECLARE tbl text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY['work.private_tasks', 'work.private_drafts'] LOOP
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', tbl);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', tbl);
    EXECUTE format('DROP POLICY IF EXISTS owner_only_all ON %s', tbl);
    EXECUTE format(
      'CREATE POLICY owner_only_all ON %s FOR ALL TO ewp_runtime '
      'USING (owner_user_id = core.current_user_id()) '
      'WITH CHECK (owner_user_id = core.current_user_id())', tbl);
  END LOOP;
END $$;

ALTER TABLE work.review_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.review_snapshots FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS snap_select ON work.review_snapshots;
CREATE POLICY snap_select ON work.review_snapshots FOR SELECT TO ewp_runtime
  USING (owner_user_id = core.current_user_id() OR (designated_reviewer_id = core.current_user_id() AND revoked_at IS NULL));
DROP POLICY IF EXISTS snap_insert_owner ON work.review_snapshots;
CREATE POLICY snap_insert_owner ON work.review_snapshots FOR INSERT TO ewp_runtime
  WITH CHECK (owner_user_id = core.current_user_id());
DROP POLICY IF EXISTS snap_revoke_owner ON work.review_snapshots;
CREATE POLICY snap_revoke_owner ON work.review_snapshots FOR UPDATE TO ewp_runtime
  USING (owner_user_id = core.current_user_id()) WITH CHECK (owner_user_id = core.current_user_id());

ALTER TABLE work.review_decisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.review_decisions FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS decision_select ON work.review_decisions;
CREATE POLICY decision_select ON work.review_decisions FOR SELECT TO ewp_runtime
  USING (EXISTS (SELECT 1 FROM work.review_snapshots s WHERE s.snapshot_id = review_decisions.snapshot_id
    AND (s.owner_user_id = core.current_user_id() OR (s.designated_reviewer_id = core.current_user_id() AND s.revoked_at IS NULL))));
DROP POLICY IF EXISTS decision_insert_reviewer ON work.review_decisions;
CREATE POLICY decision_insert_reviewer ON work.review_decisions FOR INSERT TO ewp_runtime
  WITH CHECK (reviewer_user_id = core.current_user_id() AND EXISTS (
    SELECT 1 FROM work.review_snapshots s WHERE s.snapshot_id = review_decisions.snapshot_id
      AND s.designated_reviewer_id = core.current_user_id() AND s.revoked_at IS NULL));

INSERT INTO core.schema_migrations(version) VALUES ('0002_domain_schema_rls') ON CONFLICT (version) DO NOTHING;
COMMIT;
