"""In-memory repository mirroring PostgresRLSAdapter privacy & audit contracts.

Used for fast isolated unit tests and as a zero-dependency stdlib fallback mode.
"""

from __future__ import annotations

import copy
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from .models import (
    AuthenticatedUser,
    AuthError,
    ConflictError,
    CoreError,
    ForbiddenError,
    NotFoundError,
    validate_disposition,
    validate_draft_kind,
    validate_non_empty_str,
    validate_progress_pct,
    validate_task_status,
    validate_uuid,
)
from .security import (
    canonical_json_sha256,
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_session_token,
    sanitize_audit_metadata,
    verify_password,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class InMemoryStore:
    """Thread-safe in-memory store enforcing identical owner-only and RLS semantics."""

    def __init__(self, *, session_ttl_hours: int = 8):
        self._lock = threading.RLock()
        self._session_ttl_hours = session_ttl_hours
        self.users: dict[str, dict[str, Any]] = {}
        self.sessions: dict[str, dict[str, Any]] = {}  # keyed by token_sha256 ONLY
        self.applications: dict[str, dict[str, Any]] = {}
        self.audit_events: list[dict[str, Any]] = []
        self.tasks: dict[str, dict[str, Any]] = {}
        self.drafts: dict[str, dict[str, Any]] = {}
        self.snapshots: dict[str, dict[str, Any]] = {}
        self.decisions: list[dict[str, Any]] = []

    def seed_user(
        self,
        *,
        user_id: str | None = None,
        username: str,
        display_name: str,
        platform_role: str,
        password: str,
        is_active: bool = True,
    ) -> dict[str, Any]:
        uid = user_id or str(uuid.uuid4())
        rec = {
            "user_id": uid,
            "username": username.lower(),
            "display_name": display_name,
            "platform_role": platform_role,
            "password_hash": hash_password(password),
            "is_active": is_active,
        }
        with self._lock:
            self.users[uid] = rec
        return {k: v for k, v in rec.items() if k != "password_hash"}

    def seed_application(self, app: dict[str, Any]) -> None:
        with self._lock:
            self.applications[app["app_slug"]] = {
                "app_slug": app["app_slug"],
                "display_name": app["display_name"],
                "route_prefix": app["route_prefix"],
                "owner_team": app["owner_team"],
                "version": app["version"],
                "allowed_roles": list(app["allowed_roles"]),
                "status": app.get("status", "active"),
            }

    def healthcheck(self) -> bool:
        return True

    def get_schema_migrations(self) -> list[str]:
        return []

    def log_audit_event(
        self,
        *,
        actor_user_id: str | None,
        action: str,
        target_type: str,
        target_id: str | None,
        outcome: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        with self._lock:
            self.audit_events.append(
                {
                    "event_id": str(uuid.uuid4()),
                    "occurred_at": _now_iso(),
                    "actor_user_id": actor_user_id,
                    "action": action,
                    "target_type": target_type,
                    "target_id": target_id,
                    "outcome": outcome,
                    "safe_metadata": sanitize_audit_metadata(metadata),
                }
            )

    def authenticate(self, username: str, password: str) -> tuple[str, AuthenticatedUser]:
        uname = validate_non_empty_str(username, "username", 80).lower()
        if not isinstance(password, str) or not password:
            raise AuthError("Invalid credentials.")
        with self._lock:
            found = next((u for u in self.users.values() if u["username"] == uname), None)
            if not found or not found["is_active"] or not verify_password(password, found["password_hash"]):
                self.log_audit_event(
                    actor_user_id=found["user_id"] if found else None,
                    action="auth.login",
                    target_type="session",
                    target_id=uname,
                    outcome="deny",
                    metadata={"reason": "invalid_credentials"},
                )
                raise AuthError("Invalid username or password.")
            raw_token = generate_session_token()
            token_hash = hash_session_token(raw_token)
            csrf_token = generate_csrf_token()
            session_id = str(uuid.uuid4())
            expires_at = datetime.now(timezone.utc) + timedelta(hours=self._session_ttl_hours)
            self.sessions[token_hash] = {
                "session_id": session_id,
                "user_id": found["user_id"],
                "token_sha256": token_hash,
                "csrf_token": csrf_token,
                "expires_at": expires_at,
                "revoked_at": None,
            }
            self.log_audit_event(
                actor_user_id=found["user_id"],
                action="auth.login",
                target_type="session",
                target_id=session_id,
                outcome="allow",
                metadata={"username": found["username"]},
            )
            return raw_token, AuthenticatedUser(
                user_id=found["user_id"],
                username=found["username"],
                display_name=found["display_name"],
                platform_role=found["platform_role"],
                session_id=session_id,
                csrf_token=csrf_token,
            )

    def get_session_user(self, raw_token: str | None) -> AuthenticatedUser | None:
        if not raw_token:
            return None
        token_hash = hash_session_token(raw_token)
        now = datetime.now(timezone.utc)
        with self._lock:
            sess = self.sessions.get(token_hash)
            if not sess or sess["revoked_at"] is not None or sess["expires_at"] <= now:
                return None
            u = self.users.get(sess["user_id"])
            if not u or not u["is_active"]:
                return None
            return AuthenticatedUser(
                session_id=sess["session_id"],
                user_id=u["user_id"],
                username=u["username"],
                display_name=u["display_name"],
                platform_role=u["platform_role"],
                csrf_token=sess["csrf_token"],
            )

    def revoke_session(self, raw_token: str | None, user: AuthenticatedUser | None = None) -> None:
        if not raw_token:
            return
        token_hash = hash_session_token(raw_token)
        with self._lock:
            sess = self.sessions.get(token_hash)
            if sess and sess["revoked_at"] is None:
                sess["revoked_at"] = _now_iso()
            self.log_audit_event(
                actor_user_id=user.user_id if user else None,
                action="auth.logout",
                target_type="session",
                target_id=user.session_id if user else None,
                outcome="allow",
                metadata={},
            )

    def list_catalog(self, role: str | None) -> list[dict[str, Any]]:
        if not role:
            return []
        with self._lock:
            return [
                copy.deepcopy(a)
                for a in sorted(self.applications.values(), key=lambda x: x["app_slug"])
                if role in a["allowed_roles"]
            ]

    def list_reviewers(self, actor: AuthenticatedUser) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "user_id": u["user_id"],
                    "username": u["username"],
                    "display_name": u["display_name"],
                    "platform_role": u["platform_role"],
                }
                for u in sorted(self.users.values(), key=lambda x: x["display_name"])
                if u["is_active"] and u["user_id"] != actor.user_id
            ]

    def list_tasks(self, actor: AuthenticatedUser) -> list[dict[str, Any]]:
        with self._lock:
            rows = [copy.deepcopy(t) for t in self.tasks.values() if t["owner_user_id"] == actor.user_id]
        rows.sort(key=lambda x: x["updated_at"], reverse=True)
        return rows

    def create_task(self, actor: AuthenticatedUser, data: dict[str, Any]) -> dict[str, Any]:
        task_id = str(uuid.uuid4())
        rec = {
            "task_id": task_id,
            "owner_user_id": actor.user_id,
            "title": validate_non_empty_str(data.get("title"), "title", 200),
            "status": validate_task_status(data.get("status", "todo")),
            "progress_pct": validate_progress_pct(data.get("progress_pct", 0)),
            "due_date": data.get("due_date") or None,
            "private_notes": str(data.get("private_notes", ""))[:2000],
            "updated_at": _now_iso(),
        }
        with self._lock:
            self.tasks[task_id] = rec
            self.log_audit_event(
                actor_user_id=actor.user_id,
                action="task.create",
                target_type="private_task",
                target_id=task_id,
                outcome="allow",
                metadata={"status": rec["status"]},
            )
            return copy.deepcopy(rec)

    def update_task(self, actor: AuthenticatedUser, task_id: str, data: dict[str, Any]) -> dict[str, Any]:
        tid = validate_uuid(task_id, "task_id")
        with self._lock:
            rec = self.tasks.get(tid)
            if not rec or rec["owner_user_id"] != actor.user_id:
                raise NotFoundError("Task not found.")
            rec["title"] = validate_non_empty_str(data.get("title", rec["title"]), "title", 200)
            rec["status"] = validate_task_status(data.get("status", rec["status"]))
            rec["progress_pct"] = validate_progress_pct(data.get("progress_pct", rec["progress_pct"]))
            if "due_date" in data:
                rec["due_date"] = data["due_date"] or None
            rec["private_notes"] = str(data.get("private_notes", rec["private_notes"]))[:2000]
            rec["updated_at"] = _now_iso()
            self.log_audit_event(
                actor_user_id=actor.user_id,
                action="task.update",
                target_type="private_task",
                target_id=tid,
                outcome="allow",
                metadata={"status": rec["status"], "progress_pct": rec["progress_pct"]},
            )
            return copy.deepcopy(rec)

    def delete_task(self, actor: AuthenticatedUser, task_id: str) -> None:
        tid = validate_uuid(task_id, "task_id")
        with self._lock:
            rec = self.tasks.get(tid)
            if not rec or rec["owner_user_id"] != actor.user_id:
                raise NotFoundError("Task not found.")
            del self.tasks[tid]
            self.log_audit_event(
                actor_user_id=actor.user_id,
                action="task.delete",
                target_type="private_task",
                target_id=tid,
                outcome="allow",
                metadata={},
            )

    def list_drafts(self, actor: AuthenticatedUser) -> list[dict[str, Any]]:
        with self._lock:
            rows = [copy.deepcopy(d) for d in self.drafts.values() if d["owner_user_id"] == actor.user_id]
        rows.sort(key=lambda x: x["updated_at"], reverse=True)
        return rows

    def create_draft(self, actor: AuthenticatedUser, data: dict[str, Any]) -> dict[str, Any]:
        draft_id = str(uuid.uuid4())
        body = data.get("body_json", {})
        if not isinstance(body, dict):
            raise CoreError("body_json must be an object.")
        rec = {
            "draft_id": draft_id,
            "owner_user_id": actor.user_id,
            "kind": validate_draft_kind(data.get("kind", "general")),
            "title": validate_non_empty_str(data.get("title"), "title", 200),
            "body_json": copy.deepcopy(body),
            "revision": 1,
            "updated_at": _now_iso(),
        }
        with self._lock:
            self.drafts[draft_id] = rec
            self.log_audit_event(
                actor_user_id=actor.user_id,
                action="draft.create",
                target_type="private_draft",
                target_id=draft_id,
                outcome="allow",
                metadata={"kind": rec["kind"]},
            )
            return copy.deepcopy(rec)

    def update_draft(self, actor: AuthenticatedUser, draft_id: str, data: dict[str, Any]) -> dict[str, Any]:
        did = validate_uuid(draft_id, "draft_id")
        with self._lock:
            rec = self.drafts.get(did)
            if not rec or rec["owner_user_id"] != actor.user_id:
                raise NotFoundError("Draft not found.")
            rec["kind"] = validate_draft_kind(data.get("kind", rec["kind"]))
            rec["title"] = validate_non_empty_str(data.get("title", rec["title"]), "title", 200)
            body = data.get("body_json", rec["body_json"])
            if not isinstance(body, dict):
                raise CoreError("body_json must be an object.")
            rec["body_json"] = copy.deepcopy(body)
            rec["revision"] += 1
            rec["updated_at"] = _now_iso()
            self.log_audit_event(
                actor_user_id=actor.user_id,
                action="draft.update",
                target_type="private_draft",
                target_id=did,
                outcome="allow",
                metadata={"kind": rec["kind"], "revision": rec["revision"]},
            )
            return copy.deepcopy(rec)

    def delete_draft(self, actor: AuthenticatedUser, draft_id: str) -> None:
        did = validate_uuid(draft_id, "draft_id")
        with self._lock:
            rec = self.drafts.get(did)
            if not rec or rec["owner_user_id"] != actor.user_id:
                raise NotFoundError("Draft not found.")
            del self.drafts[did]
            self.log_audit_event(
                actor_user_id=actor.user_id,
                action="draft.delete",
                target_type="private_draft",
                target_id=did,
                outcome="allow",
                metadata={},
            )

    def submit_review(self, actor: AuthenticatedUser, draft_id: str, reviewer_user_id: str) -> dict[str, Any]:
        did = validate_uuid(draft_id, "draft_id")
        rid = validate_uuid(reviewer_user_id, "designated_reviewer_id")
        with self._lock:
            if rid == actor.user_id:
                self.log_audit_event(
                    actor_user_id=actor.user_id,
                    action="review.submit",
                    target_type="review_snapshot",
                    target_id=did,
                    outcome="deny",
                    metadata={"reason": "self_review_rejected"},
                )
                raise CoreError("Self-review is not allowed.", status_code=400, code="self_review_rejected")
            draft = self.drafts.get(did)
            if not draft or draft["owner_user_id"] != actor.user_id:
                raise NotFoundError("Draft not found.")
            reviewer = self.users.get(rid)
            if not reviewer or not reviewer["is_active"]:
                raise NotFoundError("Designated reviewer not found.")
            frozen = copy.deepcopy(draft["body_json"])
            digest = canonical_json_sha256(frozen)
            sid = str(uuid.uuid4())
            snap = {
                "snapshot_id": sid,
                "source_draft_id": did,
                "owner_user_id": actor.user_id,
                "designated_reviewer_id": rid,
                "title": draft["title"],
                "frozen_body_json": frozen,
                "content_sha256": digest,
                "submitted_at": _now_iso(),
                "revoked_at": None,
            }
            self.snapshots[sid] = snap
            self.log_audit_event(
                actor_user_id=actor.user_id,
                action="review.submit",
                target_type="review_snapshot",
                target_id=sid,
                outcome="allow",
                metadata={"content_sha256": digest, "reviewer_id": rid},
            )
            out = copy.deepcopy(snap)
            out["decisions"] = []
            return out

    def list_reviews(self, actor: AuthenticatedUser) -> list[dict[str, Any]]:
        with self._lock:
            visible = [
                s
                for s in self.snapshots.values()
                if s["owner_user_id"] == actor.user_id
                or (s["designated_reviewer_id"] == actor.user_id and s["revoked_at"] is None)
            ]
            visible.sort(key=lambda x: x["submitted_at"], reverse=True)
            out = []
            for s in visible:
                item = copy.deepcopy(s)
                owner = self.users.get(s["owner_user_id"])
                rev = self.users.get(s["designated_reviewer_id"])
                item["owner_name"] = owner["display_name"] if owner else s["owner_user_id"]
                item["reviewer_name"] = rev["display_name"] if rev else s["designated_reviewer_id"]
                item["decisions"] = [
                    copy.deepcopy(d) for d in self.decisions if d["snapshot_id"] == s["snapshot_id"]
                ]
                out.append(item)
            return out

    def revoke_review(self, actor: AuthenticatedUser, snapshot_id: str) -> dict[str, Any]:
        sid = validate_uuid(snapshot_id, "snapshot_id")
        with self._lock:
            snap = self.snapshots.get(sid)
            if not snap or snap["owner_user_id"] != actor.user_id:
                self.log_audit_event(
                    actor_user_id=actor.user_id,
                    action="review.revoke",
                    target_type="review_snapshot",
                    target_id=sid,
                    outcome="deny",
                    metadata={"reason": "non_owner_revoke_denied"},
                )
                raise ForbiddenError("Only the snapshot owner can revoke a review snapshot.")
            if snap["revoked_at"] is None:
                snap["revoked_at"] = _now_iso()
            self.log_audit_event(
                actor_user_id=actor.user_id,
                action="review.revoke",
                target_type="review_snapshot",
                target_id=sid,
                outcome="allow",
                metadata={},
            )
            return copy.deepcopy(snap)

    def add_review_decision(
        self, actor: AuthenticatedUser, snapshot_id: str, disposition: str, comment: str = ""
    ) -> dict[str, Any]:
        sid = validate_uuid(snapshot_id, "snapshot_id")
        disp = validate_disposition(disposition)
        with self._lock:
            snap = self.snapshots.get(sid)
            if not snap:
                self.log_audit_event(
                    actor_user_id=actor.user_id,
                    action="review.decide",
                    target_type="review_snapshot",
                    target_id=sid,
                    outcome="deny",
                    metadata={"reason": "not_found"},
                )
                raise ForbiddenError("Only the designated reviewer may record a decision on an active snapshot.")
            if snap["owner_user_id"] == actor.user_id:
                self.log_audit_event(
                    actor_user_id=actor.user_id,
                    action="review.decide",
                    target_type="review_snapshot",
                    target_id=sid,
                    outcome="deny",
                    metadata={"reason": "self_review_rejected"},
                )
                raise CoreError("Self-review is not allowed.", status_code=400, code="self_review_rejected")
            if snap["designated_reviewer_id"] != actor.user_id:
                self.log_audit_event(
                    actor_user_id=actor.user_id,
                    action="review.decide",
                    target_type="review_snapshot",
                    target_id=sid,
                    outcome="deny",
                    metadata={"reason": "not_designated_reviewer"},
                )
                raise ForbiddenError("Only the designated reviewer may record a decision on an active snapshot.")
            if snap["revoked_at"] is not None:
                self.log_audit_event(
                    actor_user_id=actor.user_id,
                    action="review.decide",
                    target_type="review_snapshot",
                    target_id=sid,
                    outcome="deny",
                    metadata={"reason": "snapshot_revoked"},
                )
                raise ConflictError("Snapshot has been revoked.")
            rec = {
                "decision_id": str(uuid.uuid4()),
                "snapshot_id": sid,
                "reviewer_user_id": actor.user_id,
                "reviewer_name": actor.display_name,
                "disposition": disp,
                "comment": str(comment or "")[:1000],
                "decided_at": _now_iso(),
            }
            self.decisions.append(rec)
            self.log_audit_event(
                actor_user_id=actor.user_id,
                action="review.decide",
                target_type="review_snapshot",
                target_id=sid,
                outcome="allow",
                metadata={"disposition": disp},
            )
            return copy.deepcopy(rec)

    def list_audit_events(self, actor: AuthenticatedUser, *, limit: int = 100) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 200))
        with self._lock:
            if actor.platform_role != "platform_admin":
                self.log_audit_event(
                    actor_user_id=actor.user_id,
                    action="audit.read",
                    target_type="audit_events",
                    target_id=None,
                    outcome="deny",
                    metadata={"role": actor.platform_role},
                )
                raise ForbiddenError("Admin role required to read audit events.")
            return copy.deepcopy(list(reversed(self.audit_events))[:safe_limit])
