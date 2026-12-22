BEGIN;

-- 1. Day-1 Onboarding Progress (owner-only)
CREATE TABLE IF NOT EXISTS work.onboarding_progress (
  owner_user_id uuid NOT NULL REFERENCES core.users(user_id),
  step_key text NOT NULL,
  completed boolean NOT NULL DEFAULT false,
  completed_at timestamptz NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (owner_user_id, step_key)
);

-- 2. Training Track Completion & Cert Expiry (owner-only)
CREATE TABLE IF NOT EXISTS work.training_records (
  owner_user_id uuid NOT NULL REFERENCES core.users(user_id),
  track_key text NOT NULL,
  progress_pct integer NOT NULL DEFAULT 0 CHECK (progress_pct >= 0 AND progress_pct <= 100),
  cert_expires_on date NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (owner_user_id, track_key)
);

-- 3. VM Lab Access Requests & Manager Approval Queue
CREATE TABLE IF NOT EXISTS work.vm_access_requests (
  request_id uuid PRIMARY KEY,
  requester_user_id uuid NOT NULL REFERENCES core.users(user_id),
  requester_username text NOT NULL,
  requester_email text NOT NULL,
  target_vm text NOT NULL,
  system_label text NOT NULL,
  justification text NOT NULL DEFAULT '',
  duration_hours integer NOT NULL DEFAULT 8 CHECK (duration_hours >= 1 AND duration_hours <= 168),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'denied')),
  decided_by text NULL,
  decided_at timestamptz NULL,
  expires_at timestamptz NULL,
  decision_note text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now(),
  synthetic_flag boolean NOT NULL DEFAULT true
);

-- 4. Shared Drive (team ACL, SHA-256 checksum, small safe text/data uploads)
CREATE TABLE IF NOT EXISTS work.shared_files (
  file_id uuid PRIMARY KEY,
  folder text NOT NULL,
  filename text NOT NULL,
  content_type text NOT NULL DEFAULT 'text/plain',
  size_bytes integer NOT NULL DEFAULT 0 CHECK (size_bytes >= 0 AND size_bytes <= 262144),
  content_text text NOT NULL DEFAULT '',
  sha256 text NOT NULL CHECK (length(sha256) = 64),
  allowed_roles text[] NOT NULL DEFAULT ARRAY['employee', 'app_owner', 'platform_admin'],
  uploaded_by_user_id uuid NULL REFERENCES core.users(user_id),
  uploaded_by text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  synthetic_flag boolean NOT NULL DEFAULT true
);

-- 5. My Sandbox (strictly owner-only private notes, reminders, vault labels)
CREATE TABLE IF NOT EXISTS work.sandbox_items (
  item_id uuid PRIMARY KEY,
  owner_user_id uuid NOT NULL REFERENCES core.users(user_id),
  item_type text NOT NULL CHECK (item_type IN ('reminder', 'note', 'git_entry', 'vault_label')),
  title text NOT NULL,
  body text NOT NULL DEFAULT '',
  done boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  synthetic_flag boolean NOT NULL DEFAULT true
);

-- Permissions
REVOKE ALL ON TABLE
  work.onboarding_progress, work.training_records,
  work.vm_access_requests, work.shared_files, work.sandbox_items
FROM PUBLIC;
REVOKE ALL ON TABLE
  work.onboarding_progress, work.training_records,
  work.vm_access_requests, work.shared_files, work.sandbox_items
FROM ewp_reporting_ro;

GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
  work.onboarding_progress, work.training_records,
  work.vm_access_requests, work.shared_files, work.sandbox_items
TO ewp_runtime;

-- FORCE RLS on all 5 tables
ALTER TABLE work.onboarding_progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.onboarding_progress FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS onboarding_owner_only ON work.onboarding_progress;
CREATE POLICY onboarding_owner_only ON work.onboarding_progress FOR ALL TO ewp_runtime
  USING (owner_user_id = core.current_user_id())
  WITH CHECK (owner_user_id = core.current_user_id());

ALTER TABLE work.training_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.training_records FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS training_owner_only ON work.training_records;
CREATE POLICY training_owner_only ON work.training_records FOR ALL TO ewp_runtime
  USING (owner_user_id = core.current_user_id())
  WITH CHECK (owner_user_id = core.current_user_id());

ALTER TABLE work.vm_access_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.vm_access_requests FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS vm_req_select ON work.vm_access_requests;
CREATE POLICY vm_req_select ON work.vm_access_requests FOR SELECT TO ewp_runtime
  USING (
    requester_user_id = core.current_user_id()
    OR core.current_role_name() IN ('app_owner', 'platform_admin')
  );
DROP POLICY IF EXISTS vm_req_insert ON work.vm_access_requests;
CREATE POLICY vm_req_insert ON work.vm_access_requests FOR INSERT TO ewp_runtime
  WITH CHECK (requester_user_id = core.current_user_id());
DROP POLICY IF EXISTS vm_req_update_mgr ON work.vm_access_requests;
CREATE POLICY vm_req_update_mgr ON work.vm_access_requests FOR UPDATE TO ewp_runtime
  USING (core.current_role_name() IN ('app_owner', 'platform_admin'))
  WITH CHECK (core.current_role_name() IN ('app_owner', 'platform_admin'));

ALTER TABLE work.shared_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.shared_files FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS shared_files_select ON work.shared_files;
CREATE POLICY shared_files_select ON work.shared_files FOR SELECT TO ewp_runtime
  USING (core.current_role_name() = ANY(allowed_roles));
DROP POLICY IF EXISTS shared_files_insert ON work.shared_files;
CREATE POLICY shared_files_insert ON work.shared_files FOR INSERT TO ewp_runtime
  WITH CHECK (
    core.current_role_name() IN ('employee', 'app_owner', 'platform_admin')
    AND uploaded_by_user_id = core.current_user_id()
  );
DROP POLICY IF EXISTS shared_files_delete ON work.shared_files;
CREATE POLICY shared_files_delete ON work.shared_files FOR DELETE TO ewp_runtime
  USING (
    uploaded_by_user_id = core.current_user_id()
    OR core.current_role_name() = 'platform_admin'
  );

ALTER TABLE work.sandbox_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.sandbox_items FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS sandbox_owner_only ON work.sandbox_items;
CREATE POLICY sandbox_owner_only ON work.sandbox_items FOR ALL TO ewp_runtime
  USING (owner_user_id = core.current_user_id())
  WITH CHECK (owner_user_id = core.current_user_id());

-- Seed synthetic shared drive folders/templates (idempotent)
INSERT INTO work.shared_files
  (file_id, folder, filename, content_type, size_bytes, content_text, sha256, allowed_roles, uploaded_by, synthetic_flag)
VALUES
  ('f1000000-0000-4000-8000-000000000001', 'FAT_evidence', 'FAT_Checklist_Summary_v2.md', 'text/markdown', 180,
   E'# FAT Checklist Summary (Synthetic)\n- Pump curve verified\n- Seal kit pressure test passed\n- Interlock alarm trips verified\n- QA signoff pending\n',
   encode(sha256('FAT_Checklist_Summary_v2.md'::bytea), 'hex'), ARRAY['employee','app_owner','platform_admin'], 'seed', true),
  ('f1000000-0000-4000-8000-000000000002', 'HMI_backups', 'Line2_Alarm_Map_Rev3.csv', 'text/csv', 142,
   E'Tag,Description,Severity,Setpoint\nTT-201,Cooling Loop Temp,High,8.0C\nPT-204,Seal Differential,Critical,0.0bar\n',
   encode(sha256('Line2_Alarm_Map_Rev3.csv'::bytea), 'hex'), ARRAY['employee','app_owner','platform_admin'], 'seed', true),
  ('f1000000-0000-4000-8000-000000000003', 'Templates', 'URS_Template_GAMP5.md', 'text/markdown', 165,
   E'# URS Template (GAMP 5 2nd Ed.)\n## 1. Purpose\n## 2. GxP Impact Screening\n## 3. Functional Requirements\n## 4. 21 CFR Part 11 Controls\n',
   encode(sha256('URS_Template_GAMP5.md'::bytea), 'hex'), ARRAY['employee','app_owner','platform_admin'], 'seed', true),
  ('f1000000-0000-4000-8000-000000000004', 'Site_survey', 'Plant_North_Walkdown_Admin.md', 'text/markdown', 130,
   E'# Restricted Site Survey (Synthetic)\nNetwork cabinet VLAN allocation & badge zone summary (owners/admins only).\n',
   encode(sha256('Plant_North_Walkdown_Admin.md'::bytea), 'hex'), ARRAY['app_owner','platform_admin'], 'seed', true)
ON CONFLICT (file_id) DO NOTHING;

INSERT INTO core.schema_migrations(version)
VALUES ('0009_corporate_suite_rls')
ON CONFLICT (version) DO NOTHING;

COMMIT;
