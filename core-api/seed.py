"""Idempotent synthetic data seeder for ewp_db (run manually with admin DSN).

Populates ONLY synthetic demo data. Reads EWP_DEMO_USER_PASSWORD from environment
and never prints any password or hash.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

from ewp_core.security import canonical_json_sha256, hash_password

ALICE_ID = "11111111-1111-4111-8111-1111111111a1"
CAROL_ID = "22222222-2222-4222-8222-2222222222c3"
BOB_ID = "33333333-3333-4333-8333-3333333333b2"

TASK_A1 = "a1000000-0000-4000-8000-000000000001"
TASK_A2 = "a1000000-0000-4000-8000-000000000002"
TASK_C1 = "c3000000-0000-4000-8000-000000000001"
DRAFT_A1 = "d1000000-0000-4000-8000-000000000001"
SNAP_A1 = "e1000000-0000-4000-8000-000000000001"


def main() -> int:
    import psycopg

    demo_pw = os.environ.get("EWP_DEMO_USER_PASSWORD", "")
    if len(demo_pw) < 8:
        print("EWP_DEMO_USER_PASSWORD missing or too short", file=sys.stderr)
        return 1

    dsn = os.environ.get("EWP_ADMIN_DSN")
    if not dsn:
        admin_pw = os.environ.get("EWP_DB_ADMIN_PASSWORD", "")
        db_name = os.environ.get("EWP_DB_NAME", "ewp_db")
        db_host = os.environ.get("EWP_DB_HOST", "postgres")
        db_port = os.environ.get("EWP_DB_PORT", "5432")
        dsn = f"postgresql://postgres:{quote(admin_pw, safe='')}@{db_host}:{db_port}/{quote(db_name, safe='')}"

    manifest_path = Path(os.environ.get("EWP_MANIFEST_PATH", "/app/platform/manifests/apps.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    users = [
        (ALICE_ID, "alice.eng", "Alice Engineer (Synthetic)", "employee", hash_password(demo_pw)),
        (CAROL_ID, "carol.owner", "Carol App Owner (Synthetic)", "app_owner", hash_password(demo_pw)),
        (BOB_ID, "bob.admin", "Bob Platform Admin (Synthetic)", "platform_admin", hash_password(demo_pw)),
    ]

    equipment_rows = [
        ("PUMP-SYN-01", "Plant-North", "Cooling-Loop-A", "running", 82.50, True),
        ("PUMP-SYN-02", "Plant-North", "Cooling-Loop-B", "standby", 14.25, True),
        ("VALVE-SYN-07", "Plant-South", "Header-3", "running", 67.80, True),
        ("COMP-SYN-03", "Plant-South", "Air-Dryer", "maintenance", 0.00, True),
        ("HX-SYN-11", "Plant-North", "Heat-Recovery", "running", 91.10, True),
        ("FAN-SYN-04", "Plant-West", "Exhaust-Bay", "running", 58.40, True),
    ]

    draft_body = {
        "project": "SYN-PUMP-RETROFIT",
        "currency": "USD",
        "estimated_total": "14850.00",
        "notes": "Synthetic pump seal retrofit estimate for review.",
        "items": [
            {"code": "SEAL-KIT-A", "qty": 2, "unit_cost": "4200.00"},
            {"code": "LABOR-HRS", "qty": 45, "unit_cost": "143.33"},
        ],
    }
    snap_digest = canonical_json_sha256(draft_body)

    with psycopg.connect(dsn, autocommit=False) as conn:
        with conn.cursor() as cur:
            for uid, uname, dname, role, pw_hash in users:
                cur.execute(
                    """
                    INSERT INTO core.users (user_id, username, display_name, platform_role, password_hash, is_active)
                    VALUES (%s, %s, %s, %s, %s, true)
                    ON CONFLICT (user_id) DO UPDATE
                    SET display_name = EXCLUDED.display_name,
                        platform_role = EXCLUDED.platform_role,
                        password_hash = EXCLUDED.password_hash,
                        is_active = true
                    """,
                    (uid, uname, dname, role, pw_hash),
                )

            for app in manifest.get("apps", []):
                cur.execute(
                    """
                    INSERT INTO core.applications
                      (app_slug, display_name, route_prefix, owner_team, version, allowed_roles, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (app_slug) DO UPDATE
                    SET display_name = EXCLUDED.display_name,
                        route_prefix = EXCLUDED.route_prefix,
                        owner_team = EXCLUDED.owner_team,
                        version = EXCLUDED.version,
                        allowed_roles = EXCLUDED.allowed_roles,
                        status = EXCLUDED.status,
                        updated_at = now()
                    """,
                    (
                        app["app_slug"],
                        app["display_name"],
                        app["route_prefix"],
                        app["owner_team"],
                        app["version"],
                        app["allowed_roles"],
                        app.get("status", "active"),
                    ),
                )

            for asset, site, area, status, util, syn in equipment_rows:
                cur.execute(
                    """
                    INSERT INTO reporting.equipment_status
                      (asset_code, site_name, area_name, status, utilization_pct, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (asset_code) DO UPDATE
                    SET site_name = EXCLUDED.site_name,
                        area_name = EXCLUDED.area_name,
                        status = EXCLUDED.status,
                        utilization_pct = EXCLUDED.utilization_pct,
                        synthetic_flag = EXCLUDED.synthetic_flag,
                        updated_at = now()
                    """,
                    (asset, site, area, status, util, syn),
                )

            # Synthetic private tasks (owner-only)
            cur.execute(
                """
                INSERT INTO work.private_tasks
                  (task_id, owner_user_id, title, status, progress_pct, due_date, private_notes)
                VALUES
                  (%s, %s, 'Review Cooling-Loop-A pump curve (Synthetic)', 'in_progress', 60, CURRENT_DATE + 7, 'Alice private engineering note — hidden from admins and peers.'),
                  (%s, %s, 'Draft Q1 calibration checklist (Synthetic)', 'todo', 15, CURRENT_DATE + 14, 'Include synthetic manifold tolerances.'),
                  (%s, %s, 'Approve VM lab quota policy (Synthetic)', 'in_progress', 45, CURRENT_DATE + 5, 'Carol owner-only private note.')
                ON CONFLICT (task_id) DO NOTHING
                """,
                (TASK_A1, ALICE_ID, TASK_A2, ALICE_ID, TASK_C1, CAROL_ID),
            )

            # Synthetic private draft for Alice + immutable review snapshot assigned to Carol
            cur.execute(
                """
                INSERT INTO work.private_drafts
                  (draft_id, owner_user_id, kind, title, body_json, revision)
                VALUES (%s, %s, 'estimate', 'SYN-PUMP-RETROFIT Rev 1', %s::jsonb, 1)
                ON CONFLICT (draft_id) DO NOTHING
                """,
                (DRAFT_A1, ALICE_ID, json.dumps(draft_body)),
            )
            cur.execute(
                """
                INSERT INTO work.review_snapshots
                  (snapshot_id, source_draft_id, owner_user_id, designated_reviewer_id, title, frozen_body_json, content_sha256)
                VALUES (%s, %s, %s, %s, 'SYN-PUMP-RETROFIT Rev 1', %s::jsonb, %s)
                ON CONFLICT (snapshot_id) DO NOTHING
                """,
                (SNAP_A1, DRAFT_A1, ALICE_ID, CAROL_ID, json.dumps(draft_body), snap_digest),
            )
        conn.commit()
    print("Seed completed (users=3, apps=%d, equipment=%d, synthetic tasks/draft/snapshot ready)." % (
        len(manifest.get("apps", [])),
        len(equipment_rows),
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
