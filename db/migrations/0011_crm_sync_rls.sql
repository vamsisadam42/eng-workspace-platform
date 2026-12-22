BEGIN;

CREATE TABLE IF NOT EXISTS work.crm_deals (
  deal_id uuid PRIMARY KEY,
  deal_code text NOT NULL UNIQUE,
  client_name text NOT NULL,
  project_title text NOT NULL,
  region text NOT NULL DEFAULT 'USA' CHECK (region IN ('USA', 'AUS', 'OTHER')),
  stage text NOT NULL DEFAULT 'proposal_sent' CHECK (stage IN ('lead', 'proposal_sent', 'negotiation', 'won', 'lost')),
  contract_value numeric(14, 2) NOT NULL DEFAULT 0,
  target_margin_pct numeric(5, 2) NOT NULL DEFAULT 22.00,
  source_proposal_code text NOT NULL DEFAULT '',
  billing_project_code text NOT NULL DEFAULT '',
  promoted_fat_id uuid NULL,
  promoted_schedule_id uuid NULL,
  promoted_at timestamptz NULL,
  owner_user_id uuid NULL REFERENCES core.users(user_id),
  owner_username text NOT NULL,
  notes text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  synthetic_flag boolean NOT NULL DEFAULT true
);

REVOKE ALL ON TABLE work.crm_deals FROM PUBLIC;
REVOKE ALL ON TABLE work.crm_deals FROM ewp_reporting_ro;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE work.crm_deals TO ewp_runtime;

ALTER TABLE work.crm_deals ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.crm_deals FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS crm_deals_team ON work.crm_deals;
CREATE POLICY crm_deals_team ON work.crm_deals FOR ALL TO ewp_runtime
  USING (core.current_role_name() IN ('employee', 'app_owner', 'platform_admin'))
  WITH CHECK (core.current_role_name() IN ('employee', 'app_owner', 'platform_admin'));

INSERT INTO work.crm_deals
  (deal_id, deal_code, client_name, project_title, region, stage, contract_value, target_margin_pct, source_proposal_code, billing_project_code, owner_username, notes, synthetic_flag)
VALUES
  ('c1000000-0000-4000-8000-000000000001', 'CRM-2026-101', 'Apex Biopharma Inc.', 'Biopharma Cooling Retrofit', 'USA', 'won', 101867.33, 22.00, 'PROP-2026-014', 'US-BIO-104', 'seed', 'Signed PO received; ready for delivery handoff.', true),
  ('c1000000-0000-4000-8000-000000000002', 'CRM-2026-102', 'Melbourne BioLabs', 'Skid PLC & PackML Upgrade', 'AUS', 'negotiation', 148500.00, 24.00, 'PROP-2026-018', 'AU-PLC-201', 'seed', 'Commercial review in final round.', true),
  ('c1000000-0000-4000-8000-000000000003', 'CRM-2026-103', 'Sydney LifeSci', 'ISA-95 ERP-MES Integration', 'AUS', 'proposal_sent', 215000.00, 25.00, 'PROP-2026-021', 'AU-MES-410', 'seed', 'Submitted Rev 1 deck + B2M scope.', true)
ON CONFLICT (deal_code) DO NOTHING;

INSERT INTO core.schema_migrations(version)
VALUES ('0011_crm_sync_rls')
ON CONFLICT (version) DO NOTHING;

COMMIT;
