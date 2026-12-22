"""FAT Document & Execution Suite engine (4 engines, 34 test types, Appendix D punch list, FORCE RLS)."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

FAT_ENGINES: dict[str, dict[str, str]] = {
    "plc_controls": {"label": "PLC & Controls Engine", "desc": "Hardware I/O, loop checks, failover, interlocks, PackML states, watchdogs"},
    "scada_hmi": {"label": "SCADA / HMI Engine", "desc": "Screens, alarms, historian, trends, 21 CFR Part 11 audit trail & e-sign"},
    "skid_mechanical": {"label": "Skid & Mechanical Engine", "desc": "Pressure/leak tests, pump curves, calibrations, P&ID redlines, utilities"},
    "mes_integration": {"label": "MES / ISA-95 Engine", "desc": "B2M orders, material lots, skills gating, recipes, electronic batch records"},
}

# 34 standardized industrial FAT tests across 4 engines
FAT_TEST_LIBRARY: list[dict[str, str]] = [
    # PLC & Controls (10)
    {"engine": "plc_controls", "code": "PLC-01", "category": "Panel & Power", "title": "Panel Wiring & Continuity Check", "criteria": "100% point-to-point matches approved electrical schematics."},
    {"engine": "plc_controls", "code": "PLC-02", "category": "Panel & Power", "title": "24VDC Power Supply & UPS Failover", "criteria": "Output holds 24V ±5% during simulated AC loss."},
    {"engine": "plc_controls", "code": "PLC-03", "category": "I/O Checkout", "title": "Digital Input (DI) Simulation", "criteria": "Every DI toggles correctly in PLC tag table & HMI."},
    {"engine": "plc_controls", "code": "PLC-04", "category": "I/O Checkout", "title": "Digital Output (DO) Force Test", "criteria": "Every DO energizes expected relay/solenoid LED."},
    {"engine": "plc_controls", "code": "PLC-05", "category": "I/O Checkout", "title": "Analog Input (AI) 4-20mA Scaling", "criteria": "0/25/50/75/100% injection within ±0.5% FS."},
    {"engine": "plc_controls", "code": "PLC-06", "category": "I/O Checkout", "title": "Analog Output (AO) Control Signal", "criteria": "Commanded % produces matching mA output ±0.5%."},
    {"engine": "plc_controls", "code": "PLC-07", "category": "Safety", "title": "E-Stop & Hardwired Safety Interlock", "criteria": "De-energizes hazardous outputs within <200ms."},
    {"engine": "plc_controls", "code": "PLC-08", "category": "Redundancy", "title": "Primary-to-Standby CPU Switchover", "criteria": "Bumpless transfer with zero lost batch state."},
    {"engine": "plc_controls", "code": "PLC-09", "category": "Batch Logic", "title": "PackML State Transitions (Idle→Execute→Held→Abort)", "criteria": "Matches ISA-TR88.00.02 transition diagram."},
    {"engine": "plc_controls", "code": "PLC-10", "category": "Recovery", "title": "Power Cycle & Watchdog Fault Recovery", "criteria": "System restarts safely in Stopped/Idle state."},

    # SCADA / HMI (9)
    {"engine": "scada_hmi", "code": "HMI-01", "category": "Navigation", "title": "Screen Hierarchy & Link Verification", "criteria": "All overview, unit, and popup screens load <2s."},
    {"engine": "scada_hmi", "code": "HMI-02", "category": "Alarms", "title": "High / High-High / Critical Alarm Trips", "criteria": "Correct priority color, banner, & horn trigger."},
    {"engine": "scada_hmi", "code": "HMI-03", "category": "Alarms", "title": "Alarm Acknowledgment & Reset Behavior", "criteria": "Unresolved alarm remains visible until cleared."},
    {"engine": "scada_hmi", "code": "HMI-04", "category": "Historian", "title": "Process Historian Sample Rate & Storage", "criteria": "Continuous 1s logging verified with no gaps."},
    {"engine": "scada_hmi", "code": "HMI-05", "category": "Trends", "title": "Historical Trend Zoom & Export", "criteria": "CSV export matches historian values accurately."},
    {"engine": "scada_hmi", "code": "HMI-06", "category": "Part 11", "title": "Role-Based Access Control (RBAC) Lockout", "criteria": "Operators cannot alter engineering setpoints."},
    {"engine": "scada_hmi", "code": "HMI-07", "category": "Part 11", "title": "Tamper-Evident Audit Trail Capture", "criteria": "Logs user, timestamp, old value, new value, reason."},
    {"engine": "scada_hmi", "code": "HMI-08", "category": "Part 11", "title": "Electronic Signature Dual-Auth Prompt", "criteria": "Re-authentication required for QA batch release."},
    {"engine": "scada_hmi", "code": "HMI-09", "category": "Time Sync", "title": "NTP Clock Sync Across Servers & HMIs", "criteria": "All nodes synchronized within ±1 second UTC."},

    # Skid & Mechanical (8)
    {"engine": "skid_mechanical", "code": "SKD-01", "category": "Integrity", "title": "Hydrostatic Pressure Hold Test", "criteria": "Holds 1.5× design pressure for 30 min, zero drop."},
    {"engine": "skid_mechanical", "code": "SKD-02", "category": "Integrity", "title": "Mechanical Seal Leak Verification", "criteria": "Zero visible weeping under rated flow/pressure."},
    {"engine": "skid_mechanical", "code": "SKD-03", "category": "Rotating", "title": "Pump Curve & Flow Verification", "criteria": "Achieves duty-point flow/head ±5% of datasheet."},
    {"engine": "skid_mechanical", "code": "SKD-04", "category": "Rotating", "title": "Motor Rotation, Amps & Vibration Check", "criteria": "FLA below nameplate; vibration within ISO 10816."},
    {"engine": "skid_mechanical", "code": "SKD-05", "category": "Calibration", "title": "RTD / PT / FT Calibration Certificates", "criteria": "100% NIST-traceable certs valid & attached."},
    {"engine": "skid_mechanical", "code": "SKD-06", "category": "Cleanability", "title": "Drainability & Dead-Leg Check (3-D Rule)", "criteria": "No trapped liquid pockets; slopes toward drain."},
    {"engine": "skid_mechanical", "code": "SKD-07", "category": "Documentation", "title": "P&ID Redline Walkdown Verification", "criteria": "Valve/instrument tags match physical skid."},
    {"engine": "skid_mechanical", "code": "SKD-08", "category": "Utilities", "title": "Air, Power & Drain Utility Tie-In Check", "criteria": "Connections match client interface schedule."},

    # MES / ISA-95 Integration (7)
    {"engine": "mes_integration", "code": "MES-01", "category": "B2M Sync", "title": "ERP Production Order Download to MES", "criteria": "Order ID, SKU, & qty match ISA-95 B2M schema."},
    {"engine": "mes_integration", "code": "MES-02", "category": "Material", "title": "Lot Status Enforcement (Green Only)", "criteria": "Yellow/Red lots blocked from batch weigh/dispense."},
    {"engine": "mes_integration", "code": "MES-03", "category": "Skills Gate", "title": "Operator Certification Check (ISA-95)", "criteria": "Expired training blocks batch step sign-off."},
    {"engine": "mes_integration", "code": "MES-04", "category": "Recipes", "title": "Master Recipe Download to Control Unit", "criteria": "Parameters transfer accurately to PLC recipe tags."},
    {"engine": "mes_integration", "code": "MES-05", "category": "EBR", "title": "Electronic Batch Record Generation", "criteria": "Captures alarms, deviations, & dual signatures."},
    {"engine": "mes_integration", "code": "MES-06", "category": "Resilience", "title": "Store-and-Forward on Network Disconnect", "criteria": "Zero batch records lost during 5-min outage."},
    {"engine": "mes_integration", "code": "MES-07", "category": "Closeout", "title": "Yield & Consumption Upload to ERP", "criteria": "Actual qty & variance reconcile accurately."},
]


def _set_rls(cur: Any, *, user_id: str, role: str) -> None:
    cur.execute("SELECT set_config('app.current_user_id', %s, true)", (user_id,))
    cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))


def _csv_safe(val: Any) -> str:
    txt = "" if val is None else str(val)
    if txt and txt[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + txt
    return txt


def compute_fat_summary(tests: list[dict[str, Any]], punchlist: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(tests)
    passed = sum(1 for t in tests if t["result"] == "pass")
    failed = sum(1 for t in tests if t["result"] == "fail")
    na = sum(1 for t in tests if t["result"] == "na")
    pending = sum(1 for t in tests if t["result"] == "pending")
    applicable = max(1, total - na)
    executed = passed + failed
    open_crit = sum(1 for p in punchlist if p["status"] != "closed" and p["severity"] == "critical")
    open_major = sum(1 for p in punchlist if p["status"] != "closed" and p["severity"] == "major")
    open_minor = sum(1 for p in punchlist if p["status"] != "closed" and p["severity"] == "minor")
    return {
        "total_tests": total,
        "passed": passed,
        "failed": failed,
        "na": na,
        "pending": pending,
        "progress_pct": round((executed / applicable) * 100) if total else 0,
        "pass_rate_pct": round((passed / max(1, executed)) * 100) if executed else 0,
        "open_punch_total": open_crit + open_major + open_minor,
        "open_critical": open_crit,
        "open_major": open_major,
        "open_minor": open_minor,
        "ready_for_sat": (pending == 0 and failed == 0 and open_crit == 0),
    }


def export_fat_csv_safe(project: dict[str, Any], tests: list[dict[str, Any]], punchlist: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["SECTION", "Code", "Engine/Severity", "Title/Description", "Criteria/Owner", "Result/Status", "Reading/ClosedBy", "ExecutedBy"])
    for t in tests:
        w.writerow([
            "TEST",
            _csv_safe(t["test_code"]),
            _csv_safe(t["engine_key"]),
            _csv_safe(t["title"]),
            _csv_safe(t["acceptance_criteria"]),
            _csv_safe(t["result"].upper()),
            _csv_safe(t["actual_reading"]),
            _csv_safe(t.get("executed_by") or ""),
        ])
    for p in punchlist:
        w.writerow([
            "PUNCH_APPX_D",
            _csv_safe(p["test_code"]),
            _csv_safe(p["severity"].upper()),
            _csv_safe(p["description"]),
            _csv_safe(p["owner_team"]),
            _csv_safe(p["status"].upper()),
            _csv_safe(p.get("closed_by") or ""),
            _csv_safe(p["created_by"]),
        ])
    return buf.getvalue()


def build_fat_report_markdown(project: dict[str, Any], tests: list[dict[str, Any]], punchlist: list[dict[str, Any]]) -> str:
    s = compute_fat_summary(tests, punchlist)
    lines = [
        f"# Factory Acceptance Test (FAT) Summary Report — {project['project_code']}",
        "",
        f"- **System:** {project['system_name']} | **Client:** {project['client_name']}",
        f"- **Engines:** {', '.join(project['engines'])} | **Status:** {project['status']}",
        f"- **Progress:** {s['progress_pct']}% ({s['passed']} Pass / {s['failed']} Fail / {s['na']} N/A / {s['pending']} Pending)",
        f"- **Appendix D Open Punch List:** {s['open_punch_total']} (Critical: {s['open_critical']}, Major: {s['open_major']}, Minor: {s['open_minor']})",
        f"- **SAT Readiness:** {'READY FOR SAT' if s['ready_for_sat'] else 'HOLD — OPEN ITEMS'}",
        "",
        "## Test Checksheet Results",
    ]
    for t in tests:
        lines.append(f"- **{t['test_code']}** [{t['result'].upper()}] {t['title']} — {t['acceptance_criteria']} (Reading: {t['actual_reading'] or '—'})")
    lines.extend(["", "## Appendix D — Punch List"])
    if not punchlist:
        lines.append("- None recorded.")
    for p in punchlist:
        lines.append(f"- [{p['severity'].upper()} / {p['status'].upper()}] ({p['test_code'] or 'GEN'}) {p['description']} — Owner: {p['owner_team']}")
    lines.extend([
        "",
        "## Approval Signatures (21 CFR Part 11 / GDP)",
        "- Prepared / Executed By: ______________________ Date: __________",
        "- QA Reviewer Approval: ________________________ Date: __________",
        "- Client Witness Sign-off: _____________________ Date: __________",
    ])
    return "\n".join(lines)


class PostgresFatStore:
    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._cf = conn_factory

    def list_projects(self, *, actor_user_id: str, actor_role: str) -> list[dict[str, Any]]:
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    "SELECT fat_id, project_code, system_name, client_name, engines, status, created_by, created_at FROM work.fat_projects ORDER BY created_at DESC LIMIT 50"
                )
                rows = cur.fetchall()
            conn.commit()
        finally:
            conn.close()
        return [
            {
                "fat_id": str(r[0]),
                "project_code": r[1],
                "system_name": r[2],
                "client_name": r[3],
                "engines": list(r[4] or []),
                "status": r[5],
                "created_by": r[6],
                "created_at": r[7].isoformat() if r[7] else None,
            }
            for r in rows
        ]

    def create_project(self, payload: dict[str, Any], *, actor_user_id: str, actor_username: str, actor_role: str) -> dict[str, Any]:
        pcode = str(payload.get("project_code", "FAT-2026-001")).strip()[:40]
        sname = str(payload.get("system_name", "Biopharma Skid Control System")).strip()[:120]
        cname = str(payload.get("client_name", "Apex Biopharma Inc.")).strip()[:120]
        raw_engines = payload.get("engines") or list(FAT_ENGINES.keys())
        engines = [e for e in raw_engines if e in FAT_ENGINES] or ["plc_controls"]
        fid = str(uuid.uuid4())
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO work.fat_projects (fat_id, project_code, system_name, client_name, engines, status, created_by_user_id, created_by, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, 'in_execution', %s, %s, true)
                    """,
                    (fid, pcode, sname, cname, engines, actor_user_id, actor_username),
                )
                for tpl in FAT_TEST_LIBRARY:
                    if tpl["engine"] in engines:
                        cur.execute(
                            """
                            INSERT INTO work.fat_tests (test_id, fat_id, engine_key, category, test_code, title, acceptance_criteria, result)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending')
                            """,
                            (str(uuid.uuid4()), fid, tpl["engine"], tpl["category"], tpl["code"], tpl["title"], tpl["criteria"]),
                        )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_detail(fid, actor_user_id=actor_user_id, actor_role=actor_role)

    def get_detail(self, fat_id: str, *, actor_user_id: str, actor_role: str) -> dict[str, Any]:
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    "SELECT fat_id, project_code, system_name, client_name, engines, status, created_by, created_at FROM work.fat_projects WHERE fat_id = %s",
                    (fat_id,),
                )
                pr = cur.fetchone()
                if not pr:
                    raise ValueError("FAT project not found.")
                cur.execute(
                    "SELECT test_id, engine_key, category, test_code, title, acceptance_criteria, result, actual_reading, notes, executed_by, executed_at FROM work.fat_tests WHERE fat_id = %s ORDER BY test_code ASC",
                    (fat_id,),
                )
                t_rows = cur.fetchall()
                cur.execute(
                    "SELECT punch_id, test_code, severity, description, owner_team, status, created_by, closed_by, created_at, closed_at FROM work.fat_punchlist WHERE fat_id = %s ORDER BY created_at DESC",
                    (fat_id,),
                )
                p_rows = cur.fetchall()
            conn.commit()
        finally:
            conn.close()

        project = {
            "fat_id": str(pr[0]), "project_code": pr[1], "system_name": pr[2],
            "client_name": pr[3], "engines": list(pr[4] or []), "status": pr[5],
            "created_by": pr[6], "created_at": pr[7].isoformat() if pr[7] else None,
        }
        tests = [
            {
                "test_id": str(r[0]), "engine_key": r[1], "category": r[2], "test_code": r[3],
                "title": r[4], "acceptance_criteria": r[5], "result": r[6],
                "actual_reading": r[7], "notes": r[8], "executed_by": r[9],
                "executed_at": r[10].isoformat() if r[10] else None,
            }
            for r in t_rows
        ]
        punchlist = [
            {
                "punch_id": str(r[0]), "test_code": r[1], "severity": r[2], "description": r[3],
                "owner_team": r[4], "status": r[5], "created_by": r[6], "closed_by": r[7],
                "created_at": r[8].isoformat() if r[8] else None,
                "closed_at": r[9].isoformat() if r[9] else None,
            }
            for r in p_rows
        ]
        return {"project": project, "tests": tests, "punchlist": punchlist, "summary": compute_fat_summary(tests, punchlist)}

    def record_test_result(self, payload: dict[str, Any], *, actor_user_id: str, actor_username: str, actor_role: str) -> dict[str, Any]:
        tid = str(payload.get("test_id", ""))
        result = str(payload.get("result", "pending")).lower()
        if result not in ("pending", "pass", "fail", "na"):
            raise ValueError("Invalid test result.")
        reading = str(payload.get("actual_reading", ""))[:200]
        notes = str(payload.get("notes", ""))[:400]
        auto_punch = bool(payload.get("auto_punch", True))

        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    UPDATE work.fat_tests
                    SET result = %s, actual_reading = %s, notes = %s, executed_by = %s, executed_at = now()
                    WHERE test_id = %s
                    RETURNING fat_id, test_code, title
                    """,
                    (result, reading, notes, actor_username, tid),
                )
                r = cur.fetchone()
                if not r:
                    raise ValueError("FAT test not found.")
                fat_id, tcode, ttitle = str(r[0]), r[1], r[2]
                if result == "fail" and auto_punch:
                    cur.execute(
                        """
                        INSERT INTO work.fat_punchlist (punch_id, fat_id, test_code, severity, description, owner_team, status, created_by)
                        VALUES (%s, %s, %s, %s, %s, %s, 'open', %s)
                        """,
                        (str(uuid.uuid4()), fat_id, tcode, "major", f"Failed {tcode}: {ttitle}. {notes}".strip(), "automation", actor_username),
                    )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_detail(fat_id, actor_user_id=actor_user_id, actor_role=actor_role)

    def add_punch(self, payload: dict[str, Any], *, actor_user_id: str, actor_username: str, actor_role: str) -> dict[str, Any]:
        fat_id = str(payload.get("fat_id", ""))
        sev = str(payload.get("severity", "major")).lower()
        if sev not in ("critical", "major", "minor"):
            sev = "major"
        desc = str(payload.get("description", "")).strip()[:400]
        if not desc:
            raise ValueError("Punch list description is required.")
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO work.fat_punchlist (punch_id, fat_id, test_code, severity, description, owner_team, status, created_by)
                    VALUES (%s, %s, %s, %s, %s, %s, 'open', %s)
                    """,
                    (str(uuid.uuid4()), fat_id, str(payload.get("test_code", ""))[:20], sev, desc, str(payload.get("owner_team", "automation"))[:40], actor_username),
                )
            conn.commit()
        finally:
            conn.close()
        return self.get_detail(fat_id, actor_user_id=actor_user_id, actor_role=actor_role)

    def update_punch_status(self, payload: dict[str, Any], *, actor_user_id: str, actor_username: str, actor_role: str) -> dict[str, Any]:
        pid = str(payload.get("punch_id", ""))
        status = str(payload.get("status", "closed")).lower()
        if status not in ("open", "in_progress", "closed"):
            raise ValueError("Invalid status.")
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    UPDATE work.fat_punchlist
                    SET status = %s,
                        closed_by = CASE WHEN %s = 'closed' THEN %s ELSE NULL END,
                        closed_at = CASE WHEN %s = 'closed' THEN now() ELSE NULL END
                    WHERE punch_id = %s
                    RETURNING fat_id
                    """,
                    (status, status, actor_username, status, pid),
                )
                r = cur.fetchone()
                if not r:
                    raise ValueError("Punch item not found.")
                fat_id = str(r[0])
            conn.commit()
        finally:
            conn.close()
        return self.get_detail(fat_id, actor_user_id=actor_user_id, actor_role=actor_role)
