BEGIN;

CREATE TABLE IF NOT EXISTS estimator.proposals (
  proposal_id uuid PRIMARY KEY,
  owner_user_id uuid NOT NULL REFERENCES core.users(user_id),
  proposal_code text NOT NULL,
  revision integer NOT NULL DEFAULT 1,
  client_name text NOT NULL,
  project_title text NOT NULL,
  template_key text NOT NULL DEFAULT 'custom',
  pricing_method text NOT NULL DEFAULT 'staff_loading' CHECK (pricing_method IN ('wbs_norms', 'staff_loading')),
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'ready_for_review', 'client_issued', 'won', 'archived')),
  currency text NOT NULL DEFAULT 'USD',
  labor_total numeric(14, 2) NOT NULL DEFAULT 0,
  equipment_total numeric(14, 2) NOT NULL DEFAULT 0,
  direct_cost numeric(14, 2) NOT NULL DEFAULT 0,
  contingency_amount numeric(14, 2) NOT NULL DEFAULT 0,
  gross_profit numeric(14, 2) NOT NULL DEFAULT 0,
  sell_price numeric(14, 2) NOT NULL DEFAULT 0,
  target_margin_pct numeric(5, 2) NOT NULL DEFAULT 22.00,
  payload_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  content_sha256 text NOT NULL CHECK (length(content_sha256) = 64),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  synthetic_flag boolean NOT NULL DEFAULT true
);

REVOKE ALL ON TABLE estimator.proposals FROM PUBLIC;
REVOKE ALL ON TABLE estimator.proposals FROM ewp_reporting_ro;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE estimator.proposals TO ewp_runtime;

ALTER TABLE estimator.proposals ENABLE ROW LEVEL SECURITY;
ALTER TABLE estimator.proposals FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS proposals_owner_only ON estimator.proposals;
CREATE POLICY proposals_owner_only ON estimator.proposals FOR ALL TO ewp_runtime
  USING (owner_user_id = core.current_user_id())
  WITH CHECK (owner_user_id = core.current_user_id());

INSERT INTO core.schema_migrations(version)
VALUES ('0006_engineering_proposals_rls')
ON CONFLICT (version) DO NOTHING;

COMMIT;
