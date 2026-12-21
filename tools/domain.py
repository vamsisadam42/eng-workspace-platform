"""Pure, testable domain logic for all 9 isolated synthetic engineering tools."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Callable

# ---------------------------------------------------------------------------
# 1. Catalog Sample
# ---------------------------------------------------------------------------
SYNTHETIC_CATALOG_ITEMS: list[dict[str, Any]] = [
    {"code": "PMP-100-SYN", "name": "Centrifugal Pump Assembly", "category": "Rotating", "spec": "ISO-5199", "lead_days": 42, "synthetic": True},
    {"code": "VLV-204-SYN", "name": "Control Globe Valve 2in", "category": "Piping", "spec": "ASME-B16.34", "lead_days": 28, "synthetic": True},
    {"code": "HX-310-SYN", "name": "Shell-and-Tube Exchanger", "category": "Thermal", "spec": "TEMA-R", "lead_days": 75, "synthetic": True},
    {"code": "SNS-401-SYN", "name": "RTD Temperature Probe", "category": "Instrumentation", "spec": "IEC-60751", "lead_days": 14, "synthetic": True},
    {"code": "SEAL-512-SYN", "name": "Dual Mechanical Seal Kit", "category": "Rotating", "spec": "API-682", "lead_days": 21, "synthetic": True},
    {"code": "PLC-609-SYN", "name": "Redundant I/O Rack Module", "category": "Controls", "spec": "IEC-61131", "lead_days": 35, "synthetic": True},
]


def query_catalog_sample(query: str = "", category: str = "") -> list[dict[str, Any]]:
    q = (query or "").strip().lower()
    cat = (category or "").strip().lower()
    out = []
    for item in SYNTHETIC_CATALOG_ITEMS:
        if cat and item["category"].lower() != cat:
            continue
        if q and q not in item["code"].lower() and q not in item["name"].lower() and q not in item["spec"].lower():
            continue
        out.append(dict(item))
    return out


# ---------------------------------------------------------------------------
# 2. Schedule Hub (import, cycle detection, capacity warnings, safe CSV)
# ---------------------------------------------------------------------------
DEFAULT_SCHEDULE_TASKS: list[dict[str, Any]] = [
    {"id": "S1", "title": "Cooling-Loop-A Scope Freeze", "owner_team": "process", "week": 1, "hours": 24, "depends_on": []},
    {"id": "S2", "title": "Pump Curve Verification", "owner_team": "mechanical", "week": 2, "hours": 32, "depends_on": ["S1"]},
    {"id": "S3", "title": "Piping Isometric Draft", "owner_team": "mechanical", "week": 2, "hours": 20, "depends_on": ["S1"]},
    {"id": "S4", "title": "Seal Kit Procurement Review", "owner_team": "controls", "week": 3, "hours": 16, "depends_on": ["S2"]},
    {"id": "S5", "title": "Site Readiness Walkthrough", "owner_team": "delivery", "week": 4, "hours": 18, "depends_on": ["S3", "S4"]},
]


def detect_schedule_cycles(tasks: list[dict[str, Any]]) -> list[list[str]]:
    graph: dict[str, list[str]] = {}
    for t in tasks:
        tid = str(t.get("id", "")).strip()
        if tid:
            deps = [str(d).strip() for d in (t.get("depends_on") or []) if str(d).strip()]
            graph[tid] = deps

    color: dict[str, int] = {k: 0 for k in graph}  # 0=unvisited, 1=visiting, 2=done
    stack: list[str] = []
    cycles: list[list[str]] = []

    def dfs(node: str) -> None:
        color[node] = 1
        stack.append(node)
        for nxt in graph.get(node, []):
            if nxt not in graph:
                continue
            if color[nxt] == 1:
                idx = stack.index(nxt)
                cycles.append(stack[idx:] + [nxt])
            elif color[nxt] == 0:
                dfs(nxt)
        stack.pop()
        color[node] = 2

    for node in graph:
        if color[node] == 0:
            dfs(node)
    return cycles


def check_capacity_warnings(tasks: list[dict[str, Any]], *, weekly_capacity_hours: int = 40) -> list[dict[str, Any]]:
    buckets: dict[tuple[str, int], float] = {}
    for t in tasks:
        team = str(t.get("owner_team", "unassigned")).strip()
        try:
            week = int(t.get("week", 1))
            hours = float(t.get("hours", 0))
        except (TypeError, ValueError):
            continue
        key = (team, week)
        buckets[key] = buckets.get(key, 0.0) + max(0.0, hours)
    warnings = []
    for (team, week), total in sorted(buckets.items()):
        if total > weekly_capacity_hours:
            warnings.append(
                {
                    "owner_team": team,
                    "week": week,
                    "scheduled_hours": round(total, 1),
                    "capacity_hours": weekly_capacity_hours,
                    "over_by_hours": round(total - weekly_capacity_hours, 1),
                }
            )
    return warnings


def _csv_safe_cell(val: Any) -> str:
    text = "" if val is None else str(val)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def export_schedule_csv_safe(tasks: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "title", "owner_team", "week", "hours", "depends_on"])
    for t in tasks:
        deps = ";".join(str(d) for d in (t.get("depends_on") or []))
        writer.writerow(
            [
                _csv_safe_cell(t.get("id", "")),
                _csv_safe_cell(t.get("title", "")),
                _csv_safe_cell(t.get("owner_team", "")),
                _csv_safe_cell(t.get("week", "")),
                _csv_safe_cell(t.get("hours", "")),
                _csv_safe_cell(deps),
            ]
        )
    return buf.getvalue()


def analyze_schedule(tasks: list[dict[str, Any]] | None, weekly_capacity_hours: int = 40) -> dict[str, Any]:
    use_tasks = tasks if isinstance(tasks, list) and tasks else DEFAULT_SCHEDULE_TASKS
    cycles = detect_schedule_cycles(use_tasks)
    warnings = check_capacity_warnings(use_tasks, weekly_capacity_hours=weekly_capacity_hours)
    return {
        "tasks": use_tasks,
        "has_cycles": bool(cycles),
        "cycles": cycles,
        "capacity_warnings": warnings,
        "weekly_capacity_hours": weekly_capacity_hours,
        "synthetic": True,
    }


# ---------------------------------------------------------------------------
# 3. Cost Estimator (Decimal integrity & reconciliation)
# ---------------------------------------------------------------------------
def _to_decimal(raw: Any, label: str) -> Decimal:
    try:
        val = Decimal(str(raw))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"Invalid decimal for {label}.") from exc
    if not val.is_finite() or val < Decimal("0"):
        raise ValueError(f"{label} must be a non-negative finite number.")
    return val


def calculate_estimate(
    items: list[dict[str, Any]],
    *,
    contingency_pct: Any = "10",
    claimed_total: Any = None,
) -> dict[str, Any]:
    if not isinstance(items, list) or not items:
        raise ValueError("At least one line item is required.")
    pct = _to_decimal(contingency_pct, "contingency_pct")
    if pct > Decimal("100"):
        raise ValueError("contingency_pct cannot exceed 100.")
    subtotal = Decimal("0.00")
    normalized_items = []
    for idx, item in enumerate(items):
        code = str(item.get("code") or f"ITEM-{idx+1}").strip()[:40]
        desc = str(item.get("description") or "").strip()[:160]
        qty = _to_decimal(item.get("qty", 0), f"items[{idx}].qty")
        unit_cost = _to_decimal(item.get("unit_cost", 0), f"items[{idx}].unit_cost")
        line_total = (qty * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        subtotal += line_total
        normalized_items.append(
            {
                "code": code,
                "description": desc,
                "qty": str(qty),
                "unit_cost": str(unit_cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "line_total": str(line_total),
            }
        )
    contingency = (subtotal * pct / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    grand_total = (subtotal + contingency).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    reconciled = True
    delta = Decimal("0.00")
    if claimed_total is not None and str(claimed_total).strip() != "":
        claimed = _to_decimal(claimed_total, "claimed_total").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        delta = (claimed - grand_total).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        reconciled = delta == Decimal("0.00")

    return {
        "currency": "USD",
        "items": normalized_items,
        "subtotal": str(subtotal),
        "contingency_pct": str(pct),
        "contingency_amount": str(contingency),
        "computed_total": str(grand_total),
        "reconciled": reconciled,
        "reconciliation_delta": str(delta),
        "synthetic": True,
    }


# ---------------------------------------------------------------------------
# 4. Compliance Assist (durable intake & requirement traceability)
# ---------------------------------------------------------------------------
REQUIRED_COMPLIANCE_FIELDS = ("project_code", "requirement_id", "control_family", "summary", "owner_team")


class ComplianceIntakeStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[dict[str, Any]] = [
            {
                "intake_id": "CMP-SYN-0001",
                "project_code": "SYN-PUMP-RETROFIT",
                "requirement_id": "REQ-SEC-01",
                "control_family": "Access Control",
                "summary": "Verify owner-only access on private work drafts.",
                "owner_team": "platform-eng",
                "status": "accepted",
                "receipt_sha256": hashlib.sha256(b"CMP-SYN-0001|REQ-SEC-01").hexdigest(),
                "submitted_by": "seed",
                "submitted_at": "2026-12-21T00:00:00+00:00",
                "synthetic": True,
            }
        ]

    def submit_intake(self, payload: dict[str, Any], *, actor_username: str) -> dict[str, Any]:
        missing = [f for f in REQUIRED_COMPLIANCE_FIELDS if not str(payload.get(f, "")).strip()]
        if missing:
            raise ValueError(f"Missing required compliance fields: {', '.join(missing)}.")
        intake_id = "CMP-" + uuid.uuid4().hex[:8].upper()
        canonical = json.dumps(
            {f: str(payload[f]).strip() for f in REQUIRED_COMPLIANCE_FIELDS},
            sort_keys=True,
            separators=(",", ":"),
        )
        receipt = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        rec = {
            "intake_id": intake_id,
            "project_code": str(payload["project_code"]).strip()[:60],
            "requirement_id": str(payload["requirement_id"]).strip()[:40],
            "control_family": str(payload["control_family"]).strip()[:60],
            "summary": str(payload["summary"]).strip()[:500],
            "owner_team": str(payload["owner_team"]).strip()[:60],
            "evidence_ref": str(payload.get("evidence_ref", "")).strip()[:160],
            "status": "recorded",
            "receipt_sha256": receipt,
            "submitted_by": actor_username,
            "submitted_at": datetime.now(timezone.utc).isoformat(),
            "synthetic": True,
        }
        with self._lock:
            self._records.insert(0, rec)
        return dict(rec)

    def list_intakes(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._records]

    def traceability_matrix(self) -> dict[str, Any]:
        with self._lock:
            records = list(self._records)
        families: dict[str, int] = {}
        for r in records:
            fam = r["control_family"]
            families[fam] = families.get(fam, 0) + 1
        return {
            "total_records": len(records),
            "by_control_family": families,
            "requirements": sorted({r["requirement_id"] for r in records}),
            "records": [dict(r) for r in records],
            "synthetic": True,
        }


class PostgresComplianceStore:
    """Durable FORCE-RLS-backed compliance intake store (runs as ewp_runtime)."""

    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._conn_factory = conn_factory

    def _set_rls(self, cur: Any, *, user_id: str, role: str) -> None:
        cur.execute("SELECT set_config('app.current_user_id', %s, true)", (user_id,))
        cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))

    def submit_intake(self, payload: dict[str, Any], *, actor_username: str, actor_user_id: str, actor_role: str) -> dict[str, Any]:
        missing = [f for f in REQUIRED_COMPLIANCE_FIELDS if not str(payload.get(f, "")).strip()]
        if missing:
            raise ValueError(f"Missing required compliance fields: {', '.join(missing)}.")
        intake_id = "CMP-" + uuid.uuid4().hex[:8].upper()
        canonical = json.dumps(
            {f: str(payload[f]).strip() for f in REQUIRED_COMPLIANCE_FIELDS},
            sort_keys=True,
            separators=(",", ":"),
        )
        receipt = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO compliance.intakes
                      (intake_id, project_code, requirement_id, control_family, summary, owner_team,
                       evidence_ref, status, receipt_sha256, submitted_by_user_id, submitted_by, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'recorded', %s, %s, %s, true)
                    RETURNING intake_id, project_code, requirement_id, control_family, summary, owner_team,
                              evidence_ref, status, receipt_sha256, submitted_by, submitted_at, synthetic_flag
                    """,
                    (
                        intake_id,
                        str(payload["project_code"]).strip()[:60],
                        str(payload["requirement_id"]).strip()[:40],
                        str(payload["control_family"]).strip()[:60],
                        str(payload["summary"]).strip()[:500],
                        str(payload["owner_team"]).strip()[:60],
                        str(payload.get("evidence_ref", "")).strip()[:160],
                        receipt,
                        actor_user_id,
                        actor_username,
                    ),
                )
                r = cur.fetchone()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self._row_to_record(r)

    def traceability_matrix(self, *, actor_user_id: str, actor_role: str) -> dict[str, Any]:
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    SELECT intake_id, project_code, requirement_id, control_family, summary, owner_team,
                           evidence_ref, status, receipt_sha256, submitted_by, submitted_at, synthetic_flag
                    FROM compliance.intakes
                    ORDER BY submitted_at DESC
                    LIMIT 200
                    """
                )
                rows = cur.fetchall()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        records = [self._row_to_record(r) for r in rows]
        families: dict[str, int] = {}
        for rec in records:
            families[rec["control_family"]] = families.get(rec["control_family"], 0) + 1
        return {
            "storage": "postgresql_rls",
            "total_records": len(records),
            "by_control_family": families,
            "requirements": sorted({rec["requirement_id"] for rec in records}),
            "records": records,
            "synthetic": True,
        }

    @staticmethod
    def _row_to_record(r: Any) -> dict[str, Any]:
        return {
            "intake_id": r[0],
            "project_code": r[1],
            "requirement_id": r[2],
            "control_family": r[3],
            "summary": r[4],
            "owner_team": r[5],
            "evidence_ref": r[6],
            "status": r[7],
            "receipt_sha256": r[8],
            "submitted_by": r[9],
            "submitted_at": r[10].isoformat() if hasattr(r[10], "isoformat") else str(r[10]),
            "synthetic": bool(r[11]),
        }


class PostgresJobStore:
    """Durable FORCE-RLS-backed allowlisted job run store (runs as ewp_runtime)."""

    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._conn_factory = conn_factory

    def _set_rls(self, cur: Any, *, user_id: str, role: str) -> None:
        cur.execute("SELECT set_config('app.current_user_id', %s, true)", (user_id,))
        cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))

    def record_run(self, run: dict[str, Any], *, actor_user_id: str, actor_role: str) -> None:
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO automation.job_runs
                      (run_id, job_name, status, executed_by_user_id, executed_by, result_json, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, %s::jsonb, true)
                    """,
                    (
                        run["run_id"],
                        run["job_name"],
                        run["status"],
                        actor_user_id,
                        run["executed_by"],
                        json.dumps(run["result"]),
                    ),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def list_runs(self, *, actor_user_id: str, actor_role: str, limit: int = 25) -> list[dict[str, Any]]:
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    SELECT run_id, job_name, status, executed_by, executed_at, result_json, synthetic_flag
                    FROM automation.job_runs
                    ORDER BY executed_at DESC
                    LIMIT %s
                    """,
                    (max(1, min(int(limit), 100)),),
                )
                rows = cur.fetchall()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        out = []
        for r in rows:
            res = r[5] if isinstance(r[5], dict) else json.loads(r[5] or "{}")
            out.append(
                {
                    "run_id": r[0],
                    "job_name": r[1],
                    "status": r[2],
                    "executed_by": r[3],
                    "executed_at": r[4].isoformat() if hasattr(r[4], "isoformat") else str(r[4]),
                    "result": res,
                    "synthetic": bool(r[6]),
                }
            )
        return out


class PostgresEstimateStore:
    """Owner-only FORCE-RLS-backed saved cost estimates store (ewp_runtime)."""

    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._conn_factory = conn_factory

    def _set_rls(self, cur: Any, *, user_id: str, role: str) -> None:
        cur.execute("SELECT set_config('app.current_user_id', %s, true)", (user_id,))
        cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))

    def save_estimate(
        self, title: str, result: dict[str, Any], *, actor_user_id: str, actor_role: str
    ) -> dict[str, Any]:
        safe_title = str(title or "").strip()[:160]
        if not safe_title:
            raise ValueError("Estimate title is required.")
        est_id = str(uuid.uuid4())
        canonical = json.dumps(result["items"], sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO estimator.saved_estimates
                      (estimate_id, owner_user_id, title, currency, subtotal, contingency_pct,
                       computed_total, items_json, content_sha256, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, true)
                    RETURNING estimate_id, title, currency, subtotal, contingency_pct,
                              computed_total, items_json, content_sha256, created_at
                    """,
                    (
                        est_id,
                        actor_user_id,
                        safe_title,
                        result.get("currency", "USD"),
                        result["subtotal"],
                        result["contingency_pct"],
                        result["computed_total"],
                        json.dumps(result["items"]),
                        digest,
                    ),
                )
                r = cur.fetchone()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self._row(r)

    def list_estimates(self, *, actor_user_id: str, actor_role: str, limit: int = 25) -> list[dict[str, Any]]:
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    SELECT estimate_id, title, currency, subtotal, contingency_pct,
                           computed_total, items_json, content_sha256, created_at
                    FROM estimator.saved_estimates
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (max(1, min(int(limit), 100)),),
                )
                rows = cur.fetchall()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return [self._row(r) for r in rows]

    @staticmethod
    def _row(r: Any) -> dict[str, Any]:
        items = r[6] if isinstance(r[6], list) else json.loads(r[6] or "[]")
        return {
            "estimate_id": str(r[0]),
            "title": r[1],
            "currency": r[2],
            "subtotal": str(r[3]),
            "contingency_pct": str(r[4]),
            "computed_total": str(r[5]),
            "items": items,
            "content_sha256": r[7],
            "created_at": r[8].isoformat() if hasattr(r[8], "isoformat") else str(r[8]),
            "synthetic": True,
        }


class PostgresScheduleStore:
    """Owner-only FORCE-RLS-backed saved schedules store (ewp_runtime)."""

    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._conn_factory = conn_factory

    def _set_rls(self, cur: Any, *, user_id: str, role: str) -> None:
        cur.execute("SELECT set_config('app.current_user_id', %s, true)", (user_id,))
        cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))

    def save_schedule(
        self, title: str, analysis: dict[str, Any], *, actor_user_id: str, actor_role: str
    ) -> dict[str, Any]:
        safe_title = str(title or "").strip()[:160]
        if not safe_title:
            raise ValueError("Schedule title is required.")
        sid = str(uuid.uuid4())
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO work.saved_schedules
                      (schedule_id, owner_user_id, title, weekly_capacity_hours, has_cycles,
                       warning_count, tasks_json, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, true)
                    RETURNING schedule_id, title, weekly_capacity_hours, has_cycles,
                              warning_count, tasks_json, created_at
                    """,
                    (
                        sid,
                        actor_user_id,
                        safe_title,
                        int(analysis.get("weekly_capacity_hours", 40)),
                        bool(analysis.get("has_cycles", False)),
                        len(analysis.get("capacity_warnings", [])),
                        json.dumps(analysis.get("tasks", [])),
                    ),
                )
                r = cur.fetchone()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self._row(r)

    def list_schedules(self, *, actor_user_id: str, actor_role: str, limit: int = 25) -> list[dict[str, Any]]:
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    SELECT schedule_id, title, weekly_capacity_hours, has_cycles,
                           warning_count, tasks_json, created_at
                    FROM work.saved_schedules
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (max(1, min(int(limit), 100)),),
                )
                rows = cur.fetchall()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return [self._row(r) for r in rows]

    @staticmethod
    def _row(r: Any) -> dict[str, Any]:
        tasks = r[5] if isinstance(r[5], list) else json.loads(r[5] or "[]")
        return {
            "schedule_id": str(r[0]),
            "title": r[1],
            "weekly_capacity_hours": int(r[2]),
            "has_cycles": bool(r[3]),
            "warning_count": int(r[4]),
            "tasks": tasks,
            "created_at": r[6].isoformat() if hasattr(r[6], "isoformat") else str(r[6]),
            "synthetic": True,
        }


# ---------------------------------------------------------------------------
# 5. Private Knowledge Search (ACL-filtered synthetic SOPs)
# ---------------------------------------------------------------------------
SYNTHETIC_KNOWLEDGE_DOCS: list[dict[str, Any]] = [
    {
        "doc_id": "SOP-101",
        "title": "Pump Seal Retrofit Safety Checklist",
        "classification": "internal",
        "allowed_roles": ["employee", "app_owner", "platform_admin"],
        "text": (
            "Lock out and tag out Cooling-Loop-A prior to seal inspection. "
            "Verify differential pressure gauge reads zero before flange separation. "
            "Synthetic benchmark torque value for bolts is 85 Nm."
        ),
    },
    {
        "doc_id": "SOP-204",
        "title": "Review Snapshot Governance Policy",
        "classification": "internal",
        "allowed_roles": ["employee", "app_owner", "platform_admin"],
        "text": (
            "Private tasks and drafts remain visible strictly to their owner. "
            "Submitted review snapshots are frozen with a SHA-256 digest and reject self-review. "
            "Owners may revoke a snapshot immediately, removing reviewer access."
        ),
    },
    {
        "doc_id": "OPS-309",
        "title": "Job Runner Allowlist Operations",
        "classification": "restricted",
        "allowed_roles": ["app_owner", "platform_admin"],
        "text": (
            "Only allowlisted batch jobs validate_bom, check_schedule_cycles, and compliance_summary may run. "
            "Arbitrary shell execution is prohibited on all engineering nodes."
        ),
    },
    {
        "doc_id": "ADM-901",
        "title": "Platform Admin Audit Retention Runbook",
        "classification": "admin_only",
        "allowed_roles": ["platform_admin"],
        "text": (
            "Audit events are append-only under PostgreSQL FORCE RLS and readable only by platform_admin. "
            "Secret tokens, passwords, and private notes are redacted prior to persistence."
        ),
    },
    {
        "doc_id": "GMP-503B",
        "title": "FDA 503B CGMP Guidance Summary (Uploaded PDF — Draft Rev 2)",
        "classification": "internal",
        "allowed_roles": ["employee", "app_owner", "platform_admin"],
        "text": (
            "ISO 14644-1:2015 Table 1 cleanroom limits at 0.5 um are ISO 5: 3520, ISO 6: 35200, ISO 7: 352000, and ISO 8: 3520000 particles per m3. "
            "HEPA integrity certification and media fills occur semi-annually. "
            "Default BUD Table D (sterile <=1000 units) aseptic without completed sterility test is 6 days RT / 9 days refrigerated / 45 days frozen unpreserved, or 28 / 42 / 45 days preserved. "
            "Reserve samples are required above 10000 units per 6 months at one sample per 1000 units held 30 days beyond expiry. "
            "Bracketing tests 2 levels (high/low) for 3-4 concentrations, 3 levels for 5-10, and 4 levels above 10. "
            "Penicillin and beta-lactam products require dedicated segregated facilities per 21 CFR 211.42(d)."
        ),
    },
    {
        "doc_id": "GMP-WHO1",
        "title": "WHO Guide to GMP Part 1: SOPs & Master Formulae (Uploaded PDF — WHO/VSQ/97.01)",
        "classification": "internal",
        "allowed_roles": ["employee", "app_owner", "platform_admin"],
        "text": (
            "WHO status labels use Yellow for Quarantine, Green for Released, and Red for Rejected. "
            "Good Documentation Practice (GDP) prohibits erasures or white-out; use a single-line cross-out with initials and date. "
            "Every SOP includes 7 sections: Purpose (WHY), Scope (WHEN/WHERE), Responsibility (WHO), Materials & Equipment (WHAT), Procedure (HOW), Reporting (WHAT NEXT), and Reference Documents. "
            "WHO Annex 1 raw material sampling for active ingredients pulls 2 samples for 2-15 containers, 3 for 16-25, 4 for 26-90, 8 for 91-150, and 13 for >=151 containers. "
            "Extra label allowance is +5 (1-300), +10 (301-750), +15 (751-1000), +20 (1001-3000), +25 (3001-5000), and +0.5% above 5000."
        ),
    },
    {
        "doc_id": "GAMP-5-2E",
        "title": "ISPE GAMP 5 (2nd Edition) & CSA Summary (Public Web Standard)",
        "classification": "internal",
        "allowed_roles": ["employee", "app_owner", "platform_admin"],
        "text": (
            "GAMP 5 2nd Edition classifies software into Category 1 (Infrastructure), Category 3 (Non-configured COTS), Category 4 (Configured product like MES/SCADA/LIMS), and Category 5 (Custom application code); legacy Category 2 is retired. "
            "Validation follows the V-Model linking URS to FS/CS, DS (for Cat 5), IQ, OQ, and PQ across Concept, Project, Operation, and Retirement lifecycle phases. "
            "Critical Thinking and FDA CSA favor scripted testing for high-risk GxP functions and unscripted or leveraged supplier testing for low-risk functions."
        ),
    },
    {
        "doc_id": "ISA-95-AG5",
        "title": "ISA-95 Hierarchy & B2M Integration Guide (Uploaded PDF — AG5 Guide)",
        "classification": "internal",
        "allowed_roles": ["employee", "app_owner", "platform_admin"],
        "text": (
            "ISA-95 defines the Enterprise, Site, Area, Work Center, and Work Unit hierarchy integrating Level 4 ERP, Level 3 MES/MOM, and Levels 2/1/0 Control systems. "
            "Standardized Business-to-Manufacturing (B2M) exchanges carry production orders, material definitions, equipment capabilities, and workforce skills matrices. "
            "ISA-95 is a voluntary standard with ISA conformity assessments and integrates cleanly with ISO 9001 and ISO 14001."
        ),
    },
    {
        "doc_id": "ISA-88-PML",
        "title": "ISA-88 / IEC 61512 & PackML Summary (Public Web Standard)",
        "classification": "internal",
        "allowed_roles": ["employee", "app_owner", "platform_admin"],
        "text": (
            "ISA-88 uses a 7-level Physical Model (Enterprise, Site, Area, Process Cell, Unit, Equipment Module, Control Module) where Unit is the mandatory boundary. "
            "The 4-level Procedural Model contains Procedure, Unit Procedure, Operation, and Phase. "
            "The 4 recipe types are General, Site, Master, and Control, each with 5 elements: Header, Formula, Equipment Requirements, Procedure, and Other Information. "
            "PackML (ISA-TR88.00.02) defines 17 standardized machine states including Stopped, Resetting, Idle, Starting, Execute, Holding, Held, Suspending, Suspended, Completing, Complete, Stopping, Aborting, Aborted, and Clearing."
        ),
    },
]


def acl_search_documents(query: str, *, role: str, limit: int = 5) -> list[dict[str, Any]]:
    terms = [t for t in re.findall(r"[a-z0-9_]+", (query or "").lower()) if len(t) >= 2]
    hits: list[tuple[int, dict[str, Any]]] = []
    for doc in SYNTHETIC_KNOWLEDGE_DOCS:
        if role not in doc["allowed_roles"]:
            continue
        hay = (doc["title"] + " " + doc["text"]).lower()
        score = sum(hay.count(t) for t in terms) if terms else 1
        if score > 0:
            hits.append(
                (
                    score,
                    {
                        "doc_id": doc["doc_id"],
                        "title": doc["title"],
                        "classification": doc["classification"],
                        "score": score,
                        "snippet": doc["text"],
                    },
                )
            )
    hits.sort(key=lambda x: (-x[0], x[1]["doc_id"]))
    return [item for _, item in hits[: max(1, min(limit, 10))]]


# ---------------------------------------------------------------------------
# 6. Assistant UI (extractive grounded answers only)
# ---------------------------------------------------------------------------
def build_extractive_answer(question: str, docs: list[dict[str, Any]]) -> dict[str, Any]:
    if not docs:
        return {
            "question": question,
            "mode": "extractive_only",
            "answer": "No authorized synthetic documents matched your query.",
            "citations": [],
            "synthetic": True,
        }
    terms = {t for t in re.findall(r"[a-z0-9_]+", (question or "").lower()) if len(t) >= 3}
    selected: list[tuple[int, str, str, str]] = []
    for doc in docs:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", doc["snippet"]) if s.strip()]
        for sent in sentences:
            low = sent.lower()
            score = sum(1 for t in terms if t in low)
            selected.append((score, doc["doc_id"], doc["title"], sent))
    selected.sort(key=lambda x: (-x[0], x[1]))
    top = [item for item in selected[:2] if item[0] > 0] or selected[:1]
    answer_text = " ".join(item[3] for item in top)
    citations = []
    seen = set()
    for _, doc_id, title, quote_text in top:
        if doc_id not in seen:
            seen.add(doc_id)
            citations.append({"doc_id": doc_id, "title": title, "quote": quote_text})
    return {
        "question": question,
        "mode": "extractive_only",
        "answer": answer_text,
        "citations": citations,
        "synthetic": True,
    }


# ---------------------------------------------------------------------------
# 7. Allowlisted Job Runner
# ---------------------------------------------------------------------------
ALLOWED_JOBS: dict[str, dict[str, Any]] = {
    "validate_bom": {
        "description": "Recalculate a synthetic BoM sample using Decimal integrity.",
        "allowed_roles": ["app_owner", "platform_admin"],
    },
    "check_schedule_cycles": {
        "description": "Run dependency cycle detection on the default synthetic schedule.",
        "allowed_roles": ["app_owner", "platform_admin"],
    },
    "compliance_summary": {
        "description": "Summarize synthetic compliance requirement coverage.",
        "allowed_roles": ["app_owner", "platform_admin"],
    },
}


def run_allowlisted_job(job_name: str, *, actor_username: str, actor_role: str) -> dict[str, Any]:
    name = (job_name or "").strip()
    if name not in ALLOWED_JOBS:
        raise ValueError(f"Job '{name}' is not in the allowlist.")
    if actor_role not in ALLOWED_JOBS[name]["allowed_roles"]:
        raise PermissionError(f"Role '{actor_role}' is not permitted to run '{name}'.")
    run_id = "JOB-" + uuid.uuid4().hex[:8].upper()
    if name == "validate_bom":
        result = calculate_estimate(
            [{"code": "SEAL-KIT-A", "qty": 2, "unit_cost": "4200.00"}],
            contingency_pct="10",
        )
    elif name == "check_schedule_cycles":
        result = analyze_schedule(DEFAULT_SCHEDULE_TASKS)
    else:
        result = {"checked_fields": list(REQUIRED_COMPLIANCE_FIELDS), "status": "ok"}
    return {
        "run_id": run_id,
        "job_name": name,
        "status": "completed",
        "executed_by": actor_username,
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "result": result,
        "synthetic": True,
    }


# ---------------------------------------------------------------------------
# 8. Ops Reports (reporting_ro PostgreSQL reader)
# ---------------------------------------------------------------------------
def fetch_equipment_reports(conn_factory: Callable[[], Any]) -> dict[str, Any]:
    conn = conn_factory()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT asset_code, site_name, area_name, status, utilization_pct, synthetic_flag, updated_at
                FROM reporting.equipment_status
                ORDER BY asset_code ASC
                """
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    items = [
        {
            "asset_code": r[0],
            "site_name": r[1],
            "area_name": r[2],
            "status": r[3],
            "utilization_pct": float(r[4]),
            "synthetic_flag": bool(r[5]),
            "updated_at": r[6].isoformat() if hasattr(r[6], "isoformat") else str(r[6]),
        }
        for r in rows
    ]
    return {"db_role": "ewp_reporting_ro", "count": len(items), "equipment": items, "synthetic": True}


# ---------------------------------------------------------------------------
# 9. VM Access Stub (entitlement check)
# ---------------------------------------------------------------------------
def evaluate_vm_entitlement(*, role: str, target_vm: str = "ewp-lab-01") -> dict[str, Any]:
    safe_vm = (target_vm or "ewp-lab-01").strip()[:40]
    allowed = role in ("app_owner", "platform_admin")
    return {
        "stub": True,
        "target_vm": safe_vm,
        "role": role,
        "entitled": allowed,
        "policy": "app_owner_or_platform_admin_only",
        "reason": "Synthetic entitlement granted." if allowed else "Employees do not hold lab VM entitlement.",
        "synthetic": True,
    }
