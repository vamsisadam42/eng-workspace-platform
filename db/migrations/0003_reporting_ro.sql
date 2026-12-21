BEGIN;
CREATE TABLE IF NOT EXISTS reporting.equipment_status (
  asset_code text PRIMARY KEY, site_name text NOT NULL, area_name text NOT NULL,
  status text NOT NULL CHECK (status IN ('running', 'standby', 'maintenance')),
  utilization_pct numeric(5, 2) NOT NULL CHECK (utilization_pct BETWEEN 0 AND 100),
  synthetic_flag boolean NOT NULL DEFAULT true, updated_at timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON SCHEMA core, work, estimator, compliance, automation FROM ewp_reporting_ro;
GRANT USAGE ON SCHEMA reporting TO ewp_reporting_ro;
GRANT SELECT ON reporting.equipment_status TO ewp_reporting_ro;
REVOKE ALL ON SCHEMA reporting FROM ewp_runtime;
INSERT INTO core.schema_migrations(version) VALUES ('0003_reporting_ro') ON CONFLICT (version) DO NOTHING;
COMMIT;
