"""App 4: CRM & Commercial Sync engine.

Links won proposals to Schedule Hub, FAT Execution Suite, and Timesheet billing codes.
"""

from __future__ import annotations

import json
import uuid
from decimal import Decimal
from typing import Any, Callable

from tools.fat_engine import FAT_ENGINES, FAT_TEST_LIBRARY

VALID_STAGES = ("lead", "proposal_sent", "negotiation", "won", "lost")


def _set_rls(cur: Any, *, user_id: str, role: str) -> None:
    cur.execute("SELECT set_config('app.current_user_id', %s, true)", (user_id,))
    cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))


def compute_crm_summary(deals: list[dict[str, Any]]) -> dict[str, Any]:
    pipeline = Decimal("0")
    won_val = Decimal("0")
    won_count = 0
    margins: list[float] = []
    by_stage: dict[str, int] = {s: 0 for s in VALID_STAGES}
    for d in deals:
        st = d["stage"]
        val = Decimal(str(d.get("contract_value", "0")))
        by_stage[st] = by_stage.get(st, 0) + 1
        if st != "lost":
            pipeline += val
            margins.append(float(d.get("target_margin_pct", 0)))
        if st == "won":
            won_val += val
            won_count += 1
    return {
        "deal_count": len(deals),
        "won_count": won_count,
        "pipeline_value": str(pipeline.quantize(Decimal("0.01"))),
        "won_backlog": str(won_val.quantize(Decimal("0.01"))),
        "avg_margin_pct": round(sum(margins) / len(margins), 1) if margins else 0.0,
        "by_stage": by_stage,
    }


class PostgresCrmStore:
    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._cf = conn_factory

    def list_deals_with_actuals(self, *, actor_user_id: str, actor_role: str) -> dict[str, Any]:
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    SELECT deal_id, deal_code, client_name, project_title, region, stage,
                           contract_value, target_margin_pct, source_proposal_code,
                           billing_project_code, promoted_fat_id, promoted_schedule_id,
                           promoted_at, owner_username, notes, updated_at
                    FROM work.crm_deals
                    ORDER BY created_at DESC
                    LIMIT 100
                    """
                )
                rows = cur.fetchall()
                # Pull owner-visible timesheet actuals matched by billing_project_code
                cur.execute(
                    """
                    SELECT project_code, COALESCE(SUM(hours), 0), COALESCE(SUM(hours * bill_rate), 0)
                    FROM work.timesheet_entries
                    GROUP BY project_code
                    """
                )
                actuals = {r[0]: {"hours": float(r[1]), "billed": float(r[2])} for r in cur.fetchall()}
                # Pull owner-visible proposals ready to import
                cur.execute(
                    """
                    SELECT proposal_code, client_name, project_title, sell_price, target_margin_pct
                    FROM estimator.proposals
                    ORDER BY updated_at DESC
                    LIMIT 25
                    """
                )
                proposals = [
                    {
                        "proposal_code": r[0],
                        "client_name": r[1],
                        "project_title": r[2],
                        "sell_price": str(r[3]),
                        "target_margin_pct": str(r[4]),
                    }
                    for r in cur.fetchall()
                ]
            conn.commit()
        finally:
            conn.close()

        deals = []
        for r in rows:
            bcode = r[9] or ""
            act = actuals.get(bcode, {"hours": 0.0, "billed": 0.0})
            cval = float(r[6])
            burn_pct = round((act["billed"] / cval) * 100, 1) if cval > 0 else 0.0
            deals.append({
                "deal_id": str(r[0]),
                "deal_code": r[1],
                "client_name": r[2],
                "project_title": r[3],
                "region": r[4],
                "stage": r[5],
                "contract_value": str(r[6]),
                "target_margin_pct": str(r[7]),
                "source_proposal_code": r[8],
                "billing_project_code": bcode,
                "promoted_fat_id": str(r[10]) if r[10] else None,
                "promoted_schedule_id": str(r[11]) if r[11] else None,
                "promoted_at": r[12].isoformat() if r[12] else None,
                "owner_username": r[13],
                "notes": r[14],
                "updated_at": r[15].isoformat() if r[15] else None,
                "actual_hours": act["hours"],
                "actual_billed": round(act["billed"], 2),
                "burn_pct": burn_pct,
            })
        return {"deals": deals, "summary": compute_crm_summary(deals), "available_proposals": proposals}

    def create_deal(self, payload: dict[str, Any], *, actor_user_id: str, actor_username: str, actor_role: str) -> dict[str, Any]:
        dcode = str(payload.get("deal_code") or f"CRM-{uuid.uuid4().hex[:6].upper()}").strip()[:40]
        client = str(payload.get("client_name", "")).strip()[:120]
        title = str(payload.get("project_title", "")).strip()[:160]
        if not client or not title:
            raise ValueError("client_name and project_title are required.")
        region = str(payload.get("region", "USA")).upper()
        if region not in ("USA", "AUS", "OTHER"):
            region = "USA"
        stage = str(payload.get("stage", "proposal_sent")).lower()
        if stage not in VALID_STAGES:
            stage = "proposal_sent"
        val = max(0.0, float(payload.get("contract_value", 0)))
        margin = max(0.0, min(95.0, float(payload.get("target_margin_pct", 22))))
        prop_code = str(payload.get("source_proposal_code", "")).strip()[:40]
        prefix = "AU" if region == "AUS" else "US"
        bcode = str(payload.get("billing_project_code") or f"{prefix}-{dcode[-3:]}").strip()[:40]

        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO work.crm_deals
                      (deal_id, deal_code, client_name, project_title, region, stage,
                       contract_value, target_margin_pct, source_proposal_code,
                       billing_project_code, owner_user_id, owner_username, notes, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, true)
                    """,
                    (str(uuid.uuid4()), dcode, client, title, region, stage, val, margin, prop_code, bcode, actor_user_id, actor_username, str(payload.get("notes", ""))[:300]),
                )
            conn.commit()
        finally:
            conn.close()
        return self.list_deals_with_actuals(actor_user_id=actor_user_id, actor_role=actor_role)

    def update_stage(self, deal_id: str, stage: str, *, actor_user_id: str, actor_role: str) -> dict[str, Any]:
        st = (stage or "").strip().lower()
        if st not in VALID_STAGES:
            raise ValueError("Invalid stage.")
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute("UPDATE work.crm_deals SET stage = %s, updated_at = now() WHERE deal_id = %s", (st, deal_id))
            conn.commit()
        finally:
            conn.close()
        return self.list_deals_with_actuals(actor_user_id=actor_user_id, actor_role=actor_role)

    def promote_to_delivery(self, deal_id: str, *, actor_user_id: str, actor_username: str, actor_role: str) -> dict[str, Any]:
        """Atomically promote a Won deal into a Schedule Hub project + FAT Execution Suite package (34 tests)."""
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    "SELECT deal_code, client_name, project_title, billing_project_code, promoted_fat_id, promoted_schedule_id FROM work.crm_deals WHERE deal_id = %s",
                    (deal_id,),
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError("Deal not found.")
                dcode, client, title, bcode, existing_fat, existing_sched = row
                if existing_fat and existing_sched:
                    conn.commit()
                    return {
                        "already_promoted": True,
                        "fat_id": str(existing_fat),
                        "schedule_id": str(existing_sched),
                        "billing_project_code": bcode,
                    }

                # 1. Spawn FAT Execution Suite package with all 4 engines (34 tests)
                fat_id = str(uuid.uuid4())
                engines = list(FAT_ENGINES.keys())
                cur.execute(
                    """
                    INSERT INTO work.fat_projects (fat_id, project_code, system_name, client_name, engines, status, created_by_user_id, created_by, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, 'in_execution', %s, %s, true)
                    """,
                    (fat_id, f"FAT-{dcode}", title, client, engines, actor_user_id, actor_username),
                )
                for tpl in FAT_TEST_LIBRARY:
                    cur.execute(
                        """
                        INSERT INTO work.fat_tests (test_id, fat_id, engine_key, category, test_code, title, acceptance_criteria, result)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending')
                        """,
                        (str(uuid.uuid4()), fat_id, tpl["engine"], tpl["category"], tpl["code"], tpl["title"], tpl["criteria"]),
                    )

                # 2. Spawn Schedule Hub project (4 standard delivery phases)
                sched_id = str(uuid.uuid4())
                tasks = [
                    {"id": "P1", "title": f"{bcode} Basis of Design & Kickoff", "owner_team": "process", "week": 1, "hours": 24, "depends_on": []},
                    {"id": "P2", "title": f"{bcode} Engineering & Design", "owner_team": "controls", "week": 2, "hours": 36, "depends_on": ["P1"]},
                    {"id": "P3", "title": f"{bcode} Build & FAT ({dcode})", "owner_team": "automation", "week": 3, "hours": 36, "depends_on": ["P2"]},
                    {"id": "P4", "title": f"{bcode} SAT & Closeout", "owner_team": "delivery", "week": 4, "hours": 20, "depends_on": ["P3"]},
                ]
                cur.execute(
                    """
                    INSERT INTO work.saved_schedules (schedule_id, owner_user_id, title, weekly_capacity_hours, has_cycles, warning_count, tasks_json, synthetic_flag)
                    VALUES (%s, %s, %s, 40, false, 0, %s::jsonb, true)
                    """,
                    (sched_id, actor_user_id, f"{dcode} — {title} ({client})", json.dumps(tasks)),
                )

                # 3. Mark deal won + linked
                cur.execute(
                    """
                    UPDATE work.crm_deals
                    SET stage = 'won', promoted_fat_id = %s, promoted_schedule_id = %s, promoted_at = now(), updated_at = now()
                    WHERE deal_id = %s
                    """,
                    (fat_id, sched_id, deal_id),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return {
            "already_promoted": False,
            "fat_id": fat_id,
            "schedule_id": sched_id,
            "fat_tests_created": len(FAT_TEST_LIBRARY),
            "billing_project_code": bcode,
        }
