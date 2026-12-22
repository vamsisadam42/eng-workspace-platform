"""Corporate Suite domain engine & PostgreSQL 16 FORCE RLS stores.

Covers:
1. Onboarding & Training (8-step checklist, 6 engineering tracks, expiry tracking)
2. Roles & Systems Map (Purdue Level 4 -> Level 0-1 linked to Hub apps & SOPs)
3. VM Consoles & Manager Approval Queue (lab inventory + approval workflow)
4. Shared Drive (team ACL, SHA-256 checksum, safe small file upload/download)
5. My Sandbox (strictly owner-only reminders, notes, git log, vault labels)
"""

from __future__ import annotations

import hashlib
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable

# ---------------------------------------------------------------------------
# 1. Onboarding & Training
# ---------------------------------------------------------------------------
DEFAULT_ONBOARDING_STEPS: list[dict[str, Any]] = [
    {"step_key": "welcome", "order": 1, "title": "Welcome & Team Intro", "desc": "Review engineering charter, org chart, and safety briefing.", "resource": "Hub Launchpad"},
    {"step_key": "laptop", "order": 2, "title": "Laptop & Workstation", "desc": "Confirm disk encryption, MFA, and browser bookmarks.", "resource": "IT Checklist"},
    {"step_key": "accounts", "order": 3, "title": "Accounts & Role Access", "desc": "Verify Hub SSO role, email, and project team groups.", "resource": "/profile"},
    {"step_key": "vpn", "order": 4, "title": "VPN & Network Access", "desc": "Verify zero-trust tunnel and loopback SSH/dev access.", "resource": "Network Guide"},
    {"step_key": "tools", "order": 5, "title": "Install Engineering Tools", "desc": "Studio 5000, TIA Portal, CAD viewer, and licensing guide.", "resource": "/tools/vm-access-stub"},
    {"step_key": "time", "order": 6, "title": "Timesheets Setup", "desc": "Confirm USA/AUS billing region and weekly Replicon codes.", "resource": "/tools/timesheet-analytics"},
    {"step_key": "git", "order": 7, "title": "Git & Code Workflow", "desc": "Set up SSH deploy key, PR reviews, and CI checks.", "resource": "/tools/my-sandbox"},
    {"step_key": "security", "order": 8, "title": "Security & GMP Briefing", "desc": "Complete GDP single-line cross-out & data privacy signoff.", "resource": "/tools/compliance-assist"},
]

DEFAULT_TRAINING_TRACKS: list[dict[str, Any]] = [
    {"track_key": "gamp5", "title": "GAMP 5 (2nd Ed.) & CSA", "standard": "ISPE", "default_pct": 100, "linked_app": "/tools/compliance-assist"},
    {"track_key": "isa95", "title": "ISA-95 (ERP ↔ MES)", "standard": "ISA / AG5", "default_pct": 60, "linked_app": "/tools/systems-map"},
    {"track_key": "isa88", "title": "ISA-88 / PackML Batch", "standard": "IEC 61512", "default_pct": 20, "linked_app": "/tools/compliance-assist"},
    {"track_key": "opcenter", "title": "Opcenter MES Operations", "standard": "Siemens", "default_pct": 0, "linked_app": "/tools/vm-access-stub"},
    {"track_key": "pharmasuite", "title": "PharmaSuite Batch MES", "standard": "Rockwell", "default_pct": 0, "linked_app": "/tools/vm-access-stub"},
    {"track_key": "plc_controls", "title": "Studio 5000 / TIA Portal", "standard": "Controls", "default_pct": 40, "linked_app": "/tools/systems-map"},
]

# ---------------------------------------------------------------------------
# 2. Roles & Systems Map (Purdue Level 4 -> Level 0-1)
# ---------------------------------------------------------------------------
PURDUE_SYSTEMS_MAP: list[dict[str, Any]] = [
    {
        "level": "Level 4",
        "title": "Enterprise Business & Quality",
        "systems": ["ERP", "QMS", "LIMS", "Document Control"],
        "primary_role": "Project Manager / QA Lead",
        "color": "#6366f1",
        "hub_apps": [
            {"label": "Proposal Builder", "href": "/tools/cost-estimator"},
            {"label": "Timesheets & Utilization", "href": "/tools/timesheet-analytics"},
            {"label": "Compliance Studio", "href": "/tools/compliance-assist"},
        ],
        "sop_refs": ["GMP-503B", "GMP-WHO1", "ISA-95-AG5"],
        "training": ["GAMP 5 (2nd Ed.) & CSA", "ISA-95 (ERP ↔ MES)"],
    },
    {
        "level": "Level 3",
        "title": "Manufacturing Operations (MES / MOM)",
        "systems": ["Opcenter", "PharmaSuite", "AVEVA MES", "Tulip"],
        "primary_role": "MES Engineer",
        "color": "#10b981",
        "hub_apps": [
            {"label": "ISA-95 B2M Mapper", "href": "/tools/compliance-assist"},
            {"label": "Schedule Hub", "href": "/tools/schedule-hub"},
            {"label": "Shared Drive", "href": "/tools/shared-drive"},
        ],
        "sop_refs": ["ISA-95-AG5", "GAMP-5-2E"],
        "training": ["ISA-95 (ERP ↔ MES)", "Opcenter MES Operations", "PharmaSuite Batch MES"],
    },
    {
        "level": "Level 2",
        "title": "Supervisory Control (SCADA & HMI)",
        "systems": ["SCADA", "HMI Screens", "Batch Historian", "Alarming"],
        "primary_role": "Automation Engineer",
        "color": "#1d6fe8",
        "hub_apps": [
            {"label": "Plant Operations", "href": "/tools/ops-reports"},
            {"label": "VM Lab Consoles", "href": "/tools/vm-access-stub"},
            {"label": "AI Assistant", "href": "/tools/assistant-ui"},
        ],
        "sop_refs": ["ISA-88-PML", "SOP-101"],
        "training": ["ISA-88 / PackML Batch", "GAMP 5 (2nd Ed.) & CSA"],
    },
    {
        "level": "Level 0–1",
        "title": "Control & Field Process (PLC / DCS)",
        "systems": ["Studio 5000", "TIA Portal", "PCS 7", "Valves / RTDs / Pumps"],
        "primary_role": "Control Systems Engineer",
        "color": "#ea580c",
        "hub_apps": [
            {"label": "Parts & Standards", "href": "/tools/catalog-sample"},
            {"label": "VM Lab Consoles", "href": "/tools/vm-access-stub"},
            {"label": "My Sandbox", "href": "/tools/my-sandbox"},
        ],
        "sop_refs": ["SOP-101", "ISA-88-PML"],
        "training": ["Studio 5000 / TIA Portal", "ISA-88 / PackML Batch"],
    },
]

# ---------------------------------------------------------------------------
# 3. VM Lab Consoles Inventory
# ---------------------------------------------------------------------------
VM_INVENTORY: list[dict[str, Any]] = [
    {"vm_id": "VM-001", "system": "PCS 7", "host": "esxi-host-01", "region": "USA", "power": "on", "spec": "8 vCPU · 32 GB"},
    {"vm_id": "VM-002", "system": "Opcenter", "host": "esxi-host-02", "region": "USA", "power": "on", "spec": "16 vCPU · 64 GB"},
    {"vm_id": "VM-003", "system": "TIA Portal", "host": "esxi-host-03", "region": "AUS", "power": "off", "spec": "8 vCPU · 24 GB"},
    {"vm_id": "VM-004", "system": "PCS 7", "host": "esxi-host-01", "region": "AUS", "power": "on", "spec": "8 vCPU · 32 GB"},
    {"vm_id": "VM-005", "system": "Opcenter", "host": "esxi-host-02", "region": "USA", "power": "on", "spec": "16 vCPU · 64 GB"},
    {"vm_id": "VM-006", "system": "TIA Portal", "host": "esxi-host-03", "region": "USA", "power": "on", "spec": "8 vCPU · 24 GB"},
    {"vm_id": "VM-007", "system": "Studio 5000", "host": "esxi-host-01", "region": "USA", "power": "on", "spec": "8 vCPU · 32 GB"},
    {"vm_id": "VM-008", "system": "PharmaSuite", "host": "esxi-host-02", "region": "AUS", "power": "off", "spec": "16 vCPU · 64 GB"},
    {"vm_id": "VM-009", "system": "SCADA Lab", "host": "esxi-host-03", "region": "AUS", "power": "on", "spec": "4 vCPU · 16 GB"},
]

SHARED_DRIVE_FOLDERS = ["FAT_evidence", "HMI_backups", "Templates", "Site_survey"]


def sanitize_filename(name: str) -> str:
    base = re.sub(r"[^a-zA-Z0-9._-]+", "_", (name or "file.txt").strip()).strip("._")
    return (base or "file.txt")[:100]


def _set_rls(cur: Any, *, user_id: str, role: str) -> None:
    cur.execute("SELECT set_config('app.current_user_id', %s, true)", (user_id,))
    cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))


# ---------------------------------------------------------------------------
# PostgreSQL 16 FORCE RLS Stores
# ---------------------------------------------------------------------------
class PostgresOnboardingStore:
    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._cf = conn_factory

    def get_state(self, *, actor_user_id: str, actor_role: str) -> dict[str, Any]:
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute("SELECT step_key, completed, completed_at FROM work.onboarding_progress")
                step_rows = {r[0]: (bool(r[1]), r[2].isoformat() if r[2] else None) for r in cur.fetchall()}
                cur.execute("SELECT track_key, progress_pct, cert_expires_on FROM work.training_records")
                tr_rows = {r[0]: (int(r[1]), r[2].isoformat() if isinstance(r[2], date) else (str(r[2]) if r[2] else None)) for r in cur.fetchall()}
            conn.commit()
        finally:
            conn.close()

        steps = []
        done = 0
        for s in DEFAULT_ONBOARDING_STEPS:
            comp, ts = step_rows.get(s["step_key"], (False, None))
            if comp:
                done += 1
            steps.append({**s, "completed": comp, "completed_at": ts})

        tracks = []
        for t in DEFAULT_TRAINING_TRACKS:
            pct, exp = tr_rows.get(t["track_key"], (t["default_pct"], None))
            tracks.append({**t, "progress_pct": pct, "cert_expires_on": exp})

        avg_training = round(sum(t["progress_pct"] for t in tracks) / len(tracks)) if tracks else 0
        return {
            "steps": steps,
            "completed_steps": done,
            "total_steps": len(steps),
            "onboarding_pct": round((done / len(steps)) * 100) if steps else 0,
            "tracks": tracks,
            "avg_training_pct": avg_training,
        }

    def toggle_step(self, step_key: str, completed: bool, *, actor_user_id: str, actor_role: str) -> dict[str, Any]:
        valid = {s["step_key"] for s in DEFAULT_ONBOARDING_STEPS}
        if step_key not in valid:
            raise ValueError(f"Unknown onboarding step '{step_key}'.")
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO work.onboarding_progress (owner_user_id, step_key, completed, completed_at, updated_at)
                    VALUES (%s, %s, %s, CASE WHEN %s THEN now() ELSE NULL END, now())
                    ON CONFLICT (owner_user_id, step_key) DO UPDATE
                    SET completed = EXCLUDED.completed,
                        completed_at = CASE WHEN EXCLUDED.completed THEN COALESCE(work.onboarding_progress.completed_at, now()) ELSE NULL END,
                        updated_at = now()
                    """,
                    (actor_user_id, step_key, completed, completed),
                )
            conn.commit()
        finally:
            conn.close()
        return self.get_state(actor_user_id=actor_user_id, actor_role=actor_role)

    def update_training(self, track_key: str, progress_pct: int, cert_expires_on: str | None, *, actor_user_id: str, actor_role: str) -> dict[str, Any]:
        valid = {t["track_key"] for t in DEFAULT_TRAINING_TRACKS}
        if track_key not in valid:
            raise ValueError(f"Unknown training track '{track_key}'.")
        pct = max(0, min(100, int(progress_pct)))
        exp_val = (cert_expires_on or "").strip() or None
        if exp_val:
            datetime.strptime(exp_val, "%Y-%m-%d")
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO work.training_records (owner_user_id, track_key, progress_pct, cert_expires_on, updated_at)
                    VALUES (%s, %s, %s, %s, now())
                    ON CONFLICT (owner_user_id, track_key) DO UPDATE
                    SET progress_pct = EXCLUDED.progress_pct,
                        cert_expires_on = EXCLUDED.cert_expires_on,
                        updated_at = now()
                    """,
                    (actor_user_id, track_key, pct, exp_val),
                )
            conn.commit()
        finally:
            conn.close()
        return self.get_state(actor_user_id=actor_user_id, actor_role=actor_role)


class PostgresVmRequestStore:
    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._cf = conn_factory

    def list_requests(self, *, actor_user_id: str, actor_role: str) -> list[dict[str, Any]]:
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    SELECT request_id, requester_username, requester_email, target_vm, system_label,
                           justification, duration_hours, status, decided_by, decided_at, expires_at,
                           decision_note, created_at
                    FROM work.vm_access_requests
                    ORDER BY created_at DESC
                    LIMIT 100
                    """
                )
                rows = cur.fetchall()
            conn.commit()
        finally:
            conn.close()
        return [self._row(r) for r in rows]

    def create_request(self, payload: dict[str, Any], *, actor_user_id: str, actor_username: str, actor_role: str) -> dict[str, Any]:
        target_vm = str(payload.get("target_vm", "VM-001")).strip()[:40]
        vm_meta = next((v for v in VM_INVENTORY if v["vm_id"] == target_vm), None)
        sys_label = str(payload.get("system_label") or (vm_meta["system"] if vm_meta else "Lab VM"))[:60]
        email = str(payload.get("requester_email") or f"{actor_username}@example.internal").strip()[:120]
        just = str(payload.get("justification") or "Engineering testing & verification").strip()[:300]
        dur = max(1, min(168, int(payload.get("duration_hours", 8))))
        rid = str(uuid.uuid4())
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO work.vm_access_requests
                      (request_id, requester_user_id, requester_username, requester_email, target_vm,
                       system_label, justification, duration_hours, status, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'pending', true)
                    RETURNING request_id, requester_username, requester_email, target_vm, system_label,
                              justification, duration_hours, status, decided_by, decided_at, expires_at,
                              decision_note, created_at
                    """,
                    (rid, actor_user_id, actor_username, email, target_vm, sys_label, just, dur),
                )
                r = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
        return self._row(r)

    def decide_request(self, request_id: str, decision: str, note: str, *, actor_user_id: str, actor_username: str, actor_role: str) -> dict[str, Any]:
        if actor_role not in ("app_owner", "platform_admin"):
            raise PermissionError("Only app_owner or platform_admin can approve/deny VM requests.")
        dec = (decision or "").strip().lower()
        if dec not in ("approved", "denied"):
            raise ValueError("Decision must be 'approved' or 'denied'.")
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute("SELECT duration_hours FROM work.vm_access_requests WHERE request_id = %s", (request_id,))
                found = cur.fetchone()
                if not found:
                    raise ValueError("Access request not found.")
                exp = (datetime.now(timezone.utc) + timedelta(hours=int(found[0]))) if dec == "approved" else None
                cur.execute(
                    """
                    UPDATE work.vm_access_requests
                    SET status = %s, decided_by = %s, decided_at = now(), expires_at = %s, decision_note = %s
                    WHERE request_id = %s
                    RETURNING request_id, requester_username, requester_email, target_vm, system_label,
                              justification, duration_hours, status, decided_by, decided_at, expires_at,
                              decision_note, created_at
                    """,
                    (dec, actor_username, exp, str(note or "")[:240], request_id),
                )
                r = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
        return self._row(r)

    @staticmethod
    def _row(r: Any) -> dict[str, Any]:
        return {
            "request_id": str(r[0]),
            "requester_username": r[1],
            "requester_email": r[2],
            "target_vm": r[3],
            "system_label": r[4],
            "justification": r[5],
            "duration_hours": int(r[6]),
            "status": r[7],
            "decided_by": r[8],
            "decided_at": r[9].isoformat() if r[9] else None,
            "expires_at": r[10].isoformat() if r[10] else None,
            "decision_note": r[11],
            "created_at": r[12].isoformat() if r[12] else None,
        }


class PostgresSharedDriveStore:
    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._cf = conn_factory

    def list_files(self, *, actor_user_id: str, actor_role: str, folder: str = "") -> list[dict[str, Any]]:
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                if folder and folder != "ALL":
                    cur.execute(
                        """
                        SELECT file_id, folder, filename, content_type, size_bytes, sha256,
                               allowed_roles, uploaded_by, created_at
                        FROM work.shared_files
                        WHERE folder = %s
                        ORDER BY created_at DESC
                        """,
                        (folder,),
                    )
                else:
                    cur.execute(
                        """
                        SELECT file_id, folder, filename, content_type, size_bytes, sha256,
                               allowed_roles, uploaded_by, created_at
                        FROM work.shared_files
                        ORDER BY created_at DESC
                        """
                    )
                rows = cur.fetchall()
            conn.commit()
        finally:
            conn.close()
        return [
            {
                "file_id": str(r[0]),
                "folder": r[1],
                "filename": r[2],
                "content_type": r[3],
                "size_bytes": int(r[4]),
                "sha256": r[5],
                "allowed_roles": list(r[6] or []),
                "uploaded_by": r[7],
                "created_at": r[8].isoformat() if r[8] else None,
            }
            for r in rows
        ]

    def get_file(self, file_id: str, *, actor_user_id: str, actor_role: str) -> dict[str, Any]:
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    "SELECT filename, content_type, content_text, sha256 FROM work.shared_files WHERE file_id = %s",
                    (file_id,),
                )
                r = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
        if not r:
            raise PermissionError("File not found or access denied.")
        return {"filename": r[0], "content_type": r[1], "content_text": r[2], "sha256": r[3]}

    def upload_file(self, payload: dict[str, Any], *, actor_user_id: str, actor_username: str, actor_role: str) -> dict[str, Any]:
        folder = str(payload.get("folder", "Templates")).strip()
        if folder not in SHARED_DRIVE_FOLDERS:
            folder = "Templates"
        filename = sanitize_filename(str(payload.get("filename", "notes.txt")))
        content = str(payload.get("content_text", ""))
        raw_bytes = content.encode("utf-8")
        if len(raw_bytes) > 256 * 1024:
            raise ValueError("File exceeds 256 KB limit for inline workspace storage.")
        access = str(payload.get("access", "team")).strip().lower()
        roles = ["app_owner", "platform_admin"] if access == "restricted" else ["employee", "app_owner", "platform_admin"]
        digest = hashlib.sha256(raw_bytes).hexdigest()
        fid = str(uuid.uuid4())
        ctype = "text/csv" if filename.endswith(".csv") else ("application/json" if filename.endswith(".json") else ("text/markdown" if filename.endswith(".md") else "text/plain"))
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO work.shared_files
                      (file_id, folder, filename, content_type, size_bytes, content_text,
                       sha256, allowed_roles, uploaded_by_user_id, uploaded_by, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, true)
                    RETURNING file_id, folder, filename, content_type, size_bytes, sha256,
                              allowed_roles, uploaded_by, created_at
                    """,
                    (fid, folder, filename, ctype, len(raw_bytes), content, digest, roles, actor_user_id, actor_username),
                )
                r = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
        return {
            "file_id": str(r[0]),
            "folder": r[1],
            "filename": r[2],
            "content_type": r[3],
            "size_bytes": int(r[4]),
            "sha256": r[5],
            "allowed_roles": list(r[6] or []),
            "uploaded_by": r[7],
            "created_at": r[8].isoformat() if r[8] else None,
        }


class PostgresSandboxStore:
    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._cf = conn_factory

    def list_items(self, *, actor_user_id: str, actor_role: str) -> list[dict[str, Any]]:
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    "SELECT item_id, item_type, title, body, done, created_at FROM work.sandbox_items ORDER BY created_at DESC LIMIT 100"
                )
                rows = cur.fetchall()
            conn.commit()
        finally:
            conn.close()
        return [
            {
                "item_id": str(r[0]),
                "item_type": r[1],
                "title": r[2],
                "body": r[3],
                "done": bool(r[4]),
                "created_at": r[5].isoformat() if r[5] else None,
            }
            for r in rows
        ]

    def add_item(self, payload: dict[str, Any], *, actor_user_id: str, actor_role: str) -> dict[str, Any]:
        itype = str(payload.get("item_type", "reminder")).strip().lower()
        if itype not in ("reminder", "note", "git_entry", "vault_label"):
            raise ValueError("Invalid sandbox item_type.")
        title = str(payload.get("title", "")).strip()[:160]
        if not title:
            raise ValueError("Title is required.")
        body = str(payload.get("body", "")).strip()[:4000]
        iid = str(uuid.uuid4())
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO work.sandbox_items (item_id, owner_user_id, item_type, title, body, done, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, false, true)
                    RETURNING item_id, item_type, title, body, done, created_at
                    """,
                    (iid, actor_user_id, itype, title, body),
                )
                r = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
        return {"item_id": str(r[0]), "item_type": r[1], "title": r[2], "body": r[3], "done": bool(r[4]), "created_at": r[5].isoformat() if r[5] else None}

    def toggle_item(self, item_id: str, done: bool, *, actor_user_id: str, actor_role: str) -> None:
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute("UPDATE work.sandbox_items SET done = %s WHERE item_id = %s", (bool(done), item_id))
            conn.commit()
        finally:
            conn.close()

    def delete_item(self, item_id: str, *, actor_user_id: str, actor_role: str) -> None:
        conn = self._cf()
        try:
            with conn.cursor() as cur:
                _set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute("DELETE FROM work.sandbox_items WHERE item_id = %s", (item_id,))
            conn.commit()
        finally:
            conn.close()
