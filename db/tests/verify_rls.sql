BEGIN;
INSERT INTO core.users(user_id, username, display_name, platform_role, password_hash) VALUES
  ('00000000-0000-0000-0000-0000000000a1', 'rls_alice', 'Alice', 'employee', 'unused'),
  ('00000000-0000-0000-0000-0000000000b2', 'rls_bob_admin', 'Bob Admin', 'platform_admin', 'unused'),
  ('00000000-0000-0000-0000-0000000000c3', 'rls_reviewer', 'Rev Carol', 'app_owner', 'unused');
INSERT INTO work.private_tasks(task_id, owner_user_id, title, status, progress_pct, private_notes) VALUES
  ('10000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-0000000000a1', 'Alice Secret', 'in_progress', 40, 'Private');
INSERT INTO work.review_snapshots(snapshot_id, source_draft_id, owner_user_id, designated_reviewer_id, title, frozen_body_json, content_sha256) VALUES
  ('20000000-0000-0000-0000-000000000001', '30000000-0000-0000-0000-000000000001',
   '00000000-0000-0000-0000-0000000000a1', '00000000-0000-0000-0000-0000000000c3', 'Frozen Rev 1', '{"note":"frozen"}'::jsonb, repeat('a', 64));

SET LOCAL ROLE ewp_runtime;
DO $$ DECLARE cnt int; BEGIN
  SELECT count(*) INTO cnt FROM work.private_tasks;
  IF cnt <> 0 THEN RAISE EXCEPTION 'FAIL: unset context saw %', cnt; END IF;
END $$;

SELECT set_config('app.current_user_id', '00000000-0000-0000-0000-0000000000b2', true);
SELECT set_config('app.current_role', 'platform_admin', true);
DO $$ DECLARE cnt int; BEGIN
  SELECT count(*) INTO cnt FROM work.private_tasks;
  IF cnt <> 0 THEN RAISE EXCEPTION 'FAIL: admin saw % private tasks', cnt; END IF;
  SELECT count(*) INTO cnt FROM work.review_snapshots;
  IF cnt <> 0 THEN RAISE EXCEPTION 'FAIL: admin saw % snapshots', cnt; END IF;
END $$;

SELECT set_config('app.current_user_id', '00000000-0000-0000-0000-0000000000c3', true);
SELECT set_config('app.current_role', 'app_owner', true);
DO $$ DECLARE cnt int; BEGIN
  SELECT count(*) INTO cnt FROM work.private_tasks;
  IF cnt <> 0 THEN RAISE EXCEPTION 'FAIL: reviewer saw % private tasks', cnt; END IF;
  SELECT count(*) INTO cnt FROM work.review_snapshots;
  IF cnt <> 1 THEN RAISE EXCEPTION 'FAIL: reviewer saw % snapshots', cnt; END IF;
END $$;

SELECT set_config('app.current_user_id', '00000000-0000-0000-0000-0000000000a1', true);
UPDATE work.review_snapshots SET revoked_at = now() WHERE snapshot_id = '20000000-0000-0000-0000-000000000001';
SELECT set_config('app.current_user_id', '00000000-0000-0000-0000-0000000000c3', true);
DO $$ DECLARE cnt int; BEGIN
  SELECT count(*) INTO cnt FROM work.review_snapshots;
  IF cnt <> 0 THEN RAISE EXCEPTION 'FAIL: revoked reviewer saw % snapshots', cnt; END IF;
END $$;

RESET ROLE;
SET LOCAL ROLE ewp_reporting_ro;
DO $$ BEGIN
  PERFORM 1 FROM work.private_tasks LIMIT 1;
  RAISE EXCEPTION 'FAIL: reporting_ro accessed private_tasks';
EXCEPTION WHEN insufficient_privilege THEN
  RAISE NOTICE 'ALL RLS AND LEAST-PRIVILEGE CHECKS PASSED';
END $$;
ROLLBACK;
