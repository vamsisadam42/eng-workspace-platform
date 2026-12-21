"""PostgreSQL 16 FORCE RLS repository adapter for core-api.

Every private query runs inside an explicit transaction that sets transaction-local
`app.current_user_id` and `app.current_role` via `set_config(..., true)` (identical
semantics to SET LOCAL) before executing the query.
"""

from __future__ import annotations

import json
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Iterator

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
    hash_session_token,
    sanitize_audit_metadata,
    verify_password,
)


class PostgresRLSAdapter:
    """Repository backed by PostgreSQL 16 running as least-privilege `ewp_runtime`."""

    def __init__(self, conn_factory: Callable[[], Any], *, session_ttl_hours: int = 8):
        self._conn_factory = conn_factory
        self._session_ttl_hours = session_ttl_hours

    @classmethod
    def from_dsn(cls, dsn: str, *, session_ttl_hours: int = 8) -> "PostgresRLSAdapter":
        import psycopg

        def _connect() -> Any:
            return psycopg.connect(dsn, autocommit=False)

        return cls(_connect, session_ttl_hours=session_ttl_hours)

    @contextmanager
    def _tx(self) -> Iterator[Any]:
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextmanager
    def rls_tx(self, *, user_id: str, role: str) -> Iterator[Any]:
        """Run a transaction with FORCE RLS context set BEFORE any private query."""
        uid = validate_uuid(user_id, "user_id")
        if role not in ("employee", "app_owner", "platform_admin"):
            raise ForbiddenError("Invalid role context.")
        with self._tx() as cur:
            cur.execute("SELECT set_config('app.current_user_id', %s, true)", (uid,))
            cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))
            yield cur

    def _insert_audit(
        self,
        cur: Any,
        *,
        actor_user_id: str | None,
        action: str,
        target_type: str,
        target_id: str | None,
        outcome: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        safe_meta = sanitize_audit_metadata(metadata)
        cur.execute(
            """
            INSERT INTO core.audit_events
              (event_id, actor_user_id, action, target_type, target_id, outcome, safe_metadata)
            VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)
            """,
            (
                str(uuid.uuid4()),
                actor_user_id,
                action,
                target_type,
                target_id,
                outcome,
                json.dumps(safe_meta),
            ),
        )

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
        with self._tx() as cur:
            self._insert_audit(
                cur,
                actor_user_id=actor_user_id,
                action=action,
                target_type=target_type,
                target_id=target_id,
                outcome=outcome,
                metadata=metadata,
            )

    def healthcheck(self) -> bool:
        with self._tx() as cur:
            cur.execute("SELECT 1")
            row = cur.fetchone()
            return bool(row and row[0] == 1)

    def get_schema_migrations(self) -> list[str]:
        with self._tx() as cur:
            cur.execute("SELECT version FROM core.schema_migrations ORDER BY version ASC")
            return [str(r[0]) for r in cur.fetchall()]

    def authenticate(self, username: str, password: str) -> tuple[str, AuthenticatedUser]:
        uname = validate_non_empty_str(username, "username", 80).lower()
        if not isinstance(password, str) or not password:
            raise AuthError("Invalid credentials.")
        with self._tx() as cur:
            cur.execute(
                """
                SELECT user_id, username, display_name, platform_role, password_hash, is_active
                FROM core.users
                WHERE lower(username) = %s
                """,
                (uname,),
            )
            row = cur.fetchone()
            if not row or not row[5] or not verify_password(password, row[4]):
                self._insert_audit(
                    cur,
                    actor_user_id=str(row[0]) if row else None,
                    action="auth.login",
                    target_type="session",
                    target_id=uname,
                    outcome="deny",
                    metadata={"reason": "invalid_credentials"},
                )
                # Commit the deny audit row before raising AuthError!
                row = None
            if row is None:
                # Exiting context commits deny audit
                user_obj = None
                raw_token = ""
            else:
                raw_token = generate_session_token()
                token_hash = hash_session_token(raw_token)
                csrf_token = generate_csrf_token()
                session_id = str(uuid.uuid4())
                expires_at = datetime.now(timezone.utc) + timedelta(hours=self._session_ttl_hours)
                cur.execute(
                    """
                    INSERT INTO core.sessions (session_id, user_id, token_sha256, csrf_token, expires_at)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (session_id, str(row[0]), token_hash, csrf_token, expires_at),
                )
                self._insert_audit(
                    cur,
                    actor_user_id=str(row[0]),
                    action="auth.login",
                    target_type="session",
                    target_id=session_id,
                    outcome="allow",
                    metadata={"username": row[1]},
                )
                user_obj = AuthenticatedUser(
                    user_id=str(row[0]),
                    username=row[1],
                    display_name=row[2],
                    platform_role=row[3],
                    session_id=session_id,
                    csrf_token=csrf_token,
                )
        if user_obj is None:
            raise AuthError("Invalid username or password.")
        return raw_token, user_obj

    def get_session_user(self, raw_token: str | None) -> AuthenticatedUser | None:
        if not raw_token:
            return None
        token_hash = hash_session_token(raw_token)
        with self._tx() as cur:
            cur.execute(
                """
                SELECT s.session_id, u.user_id, u.username, u.display_name, u.platform_role, s.csrf_token
                FROM core.sessions s
                JOIN core.users u ON u.user_id = s.user_id
                WHERE s.token_sha256 = %s
                  AND s.revoked_at IS NULL
                  AND s.expires_at > now()
                  AND u.is_active = true
                """,
                (token_hash,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return AuthenticatedUser(
                session_id=str(row[0]),
                user_id=str(row[1]),
                username=row[2],
                display_name=row[3],
                platform_role=row[4],
                csrf_token=row[5],
            )

    def revoke_session(self, raw_token: str | None, user: AuthenticatedUser | None = None) -> None:
        if not raw_token:
            return
        token_hash = hash_session_token(raw_token)
        with self._tx() as cur:
            cur.execute(
                "UPDATE core.sessions SET revoked_at = now() WHERE token_sha256 = %s AND revoked_at IS NULL",
                (token_hash,),
            )
            self._insert_audit(
                cur,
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
        with self._tx() as cur:
            cur.execute(
                """
                SELECT app_slug, display_name, route_prefix, owner_team, version, allowed_roles, status
                FROM core.applications
                WHERE %s = ANY(allowed_roles)
                ORDER BY app_slug ASC
                """,
                (role,),
            )
            rows = cur.fetchall()
        return [
            {
                "app_slug": r[0],
                "display_name": r[1],
                "route_prefix": r[2],
                "owner_team": r[3],
                "version": r[4],
                "allowed_roles": list(r[5]),
                "status": r[6],
            }
            for r in rows
        ]

    def list_reviewers(self, actor: AuthenticatedUser) -> list[dict[str, Any]]:
        with self._tx() as cur:
            cur.execute(
                """
                SELECT user_id, username, display_name, platform_role
                FROM core.users
                WHERE is_active = true AND user_id <> %s
                ORDER BY display_name ASC
                """,
                (actor.user_id,),
            )
            rows = cur.fetchall()
        return [
            {
                "user_id": str(r[0]),
                "username": r[1],
                "display_name": r[2],
                "platform_role": r[3],
            }
            for r in rows
        ]

    # --- Private Tasks (owner-only via FORCE RLS) ---
    def list_tasks(self, actor: AuthenticatedUser) -> list[dict[str, Any]]:
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute(
                """
                SELECT task_id, owner_user_id, title, status, progress_pct, due_date, private_notes, updated_at
                FROM work.private_tasks
                ORDER BY updated_at DESC
                """
            )
            rows = cur.fetchall()
        return [self._row_to_task(r) for r in rows]

    def create_task(self, actor: AuthenticatedUser, data: dict[str, Any]) -> dict[str, Any]:
        task_id = str(uuid.uuid4())
        title = validate_non_empty_str(data.get("title"), "title", 200)
        status = validate_task_status(data.get("status", "todo"))
        progress_pct = validate_progress_pct(data.get("progress_pct", 0))
        due_date = data.get("due_date") or None
        private_notes = str(data.get("private_notes", ""))[:2000]
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute(
                """
                INSERT INTO work.private_tasks
                  (task_id, owner_user_id, title, status, progress_pct, due_date, private_notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING task_id, owner_user_id, title, status, progress_pct, due_date, private_notes, updated_at
                """,
                (task_id, actor.user_id, title, status, progress_pct, due_date, private_notes),
            )
            row = cur.fetchone()
            self._insert_audit(
                cur,
                actor_user_id=actor.user_id,
                action="task.create",
                target_type="private_task",
                target_id=task_id,
                outcome="allow",
                metadata={"status": status},
            )
        return self._row_to_task(row)

    def update_task(self, actor: AuthenticatedUser, task_id: str, data: dict[str, Any]) -> dict[str, Any]:
        tid = validate_uuid(task_id, "task_id")
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute(
                """
                SELECT task_id, owner_user_id, title, status, progress_pct, due_date, private_notes, updated_at
                FROM work.private_tasks WHERE task_id = %s
                """,
                (tid,),
            )
            existing = cur.fetchone()
            if not existing:
                raise NotFoundError("Task not found.")
            title = validate_non_empty_str(data.get("title", existing[2]), "title", 200)
            status = validate_task_status(data.get("status", existing[3]))
            progress_pct = validate_progress_pct(data.get("progress_pct", existing[4]))
            due_date = data["due_date"] if "due_date" in data else existing[5]
            if due_date == "":
                due_date = None
            private_notes = str(data.get("private_notes", existing[6]))[:2000]
            cur.execute(
                """
                UPDATE work.private_tasks
                SET title = %s, status = %s, progress_pct = %s, due_date = %s, private_notes = %s, updated_at = now()
                WHERE task_id = %s
                RETURNING task_id, owner_user_id, title, status, progress_pct, due_date, private_notes, updated_at
                """,
                (title, status, progress_pct, due_date, private_notes, tid),
            )
            row = cur.fetchone()
            self._insert_audit(
                cur,
                actor_user_id=actor.user_id,
                action="task.update",
                target_type="private_task",
                target_id=tid,
                outcome="allow",
                metadata={"status": status, "progress_pct": progress_pct},
            )
        return self._row_to_task(row)

    def delete_task(self, actor: AuthenticatedUser, task_id: str) -> None:
        tid = validate_uuid(task_id, "task_id")
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute("DELETE FROM work.private_tasks WHERE task_id = %s RETURNING task_id", (tid,))
            row = cur.fetchone()
            if not row:
                raise NotFoundError("Task not found.")
            self._insert_audit(
                cur,
                actor_user_id=actor.user_id,
                action="task.delete",
                target_type="private_task",
                target_id=tid,
                outcome="allow",
                metadata={},
            )

    # --- Private Drafts & Immutable Review Snapshots ---
    def list_drafts(self, actor: AuthenticatedUser) -> list[dict[str, Any]]:
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute(
                """
                SELECT draft_id, owner_user_id, kind, title, body_json, revision, updated_at
                FROM work.private_drafts
                ORDER BY updated_at DESC
                """
            )
            rows = cur.fetchall()
        return [self._row_to_draft(r) for r in rows]

    def create_draft(self, actor: AuthenticatedUser, data: dict[str, Any]) -> dict[str, Any]:
        draft_id = str(uuid.uuid4())
        kind = validate_draft_kind(data.get("kind", "general"))
        title = validate_non_empty_str(data.get("title"), "title", 200)
        body = data.get("body_json", {})
        if not isinstance(body, dict):
            raise CoreError("body_json must be an object.")
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute(
                """
                INSERT INTO work.private_drafts (draft_id, owner_user_id, kind, title, body_json, revision)
                VALUES (%s, %s, %s, %s, %s::jsonb, 1)
                RETURNING draft_id, owner_user_id, kind, title, body_json, revision, updated_at
                """,
                (draft_id, actor.user_id, kind, title, json.dumps(body)),
            )
            row = cur.fetchone()
            self._insert_audit(
                cur,
                actor_user_id=actor.user_id,
                action="draft.create",
                target_type="private_draft",
                target_id=draft_id,
                outcome="allow",
                metadata={"kind": kind},
            )
        return self._row_to_draft(row)

    def update_draft(self, actor: AuthenticatedUser, draft_id: str, data: dict[str, Any]) -> dict[str, Any]:
        did = validate_uuid(draft_id, "draft_id")
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute(
                """
                SELECT draft_id, owner_user_id, kind, title, body_json, revision, updated_at
                FROM work.private_drafts WHERE draft_id = %s
                """,
                (did,),
            )
            existing = cur.fetchone()
            if not existing:
                raise NotFoundError("Draft not found.")
            kind = validate_draft_kind(data.get("kind", existing[2]))
            title = validate_non_empty_str(data.get("title", existing[3]), "title", 200)
            body = data.get("body_json", existing[4])
            if not isinstance(body, dict):
                raise CoreError("body_json must be an object.")
            cur.execute(
                """
                UPDATE work.private_drafts
                SET kind = %s, title = %s, body_json = %s::jsonb, revision = revision + 1, updated_at = now()
                WHERE draft_id = %s
                RETURNING draft_id, owner_user_id, kind, title, body_json, revision, updated_at
                """,
                (kind, title, json.dumps(body), did),
            )
            row = cur.fetchone()
            self._insert_audit(
                cur,
                actor_user_id=actor.user_id,
                action="draft.update",
                target_type="private_draft",
                target_id=did,
                outcome="allow",
                metadata={"kind": kind, "revision": row[5]},
            )
        return self._row_to_draft(row)

    def delete_draft(self, actor: AuthenticatedUser, draft_id: str) -> None:
        did = validate_uuid(draft_id, "draft_id")
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute("DELETE FROM work.private_drafts WHERE draft_id = %s RETURNING draft_id", (did,))
            if not cur.fetchone():
                raise NotFoundError("Draft not found.")
            self._insert_audit(
                cur,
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
        snapshot_id = str(uuid.uuid4())
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute(
                "SELECT draft_id, title, body_json FROM work.private_drafts WHERE draft_id = %s",
                (did,),
            )
            draft = cur.fetchone()
            if not draft:
                raise NotFoundError("Draft not found.")
            cur.execute(
                "SELECT user_id FROM core.users WHERE user_id = %s AND is_active = true",
                (rid,),
            )
            if not cur.fetchone():
                raise NotFoundError("Designated reviewer not found.")
            frozen_body = draft[2] if isinstance(draft[2], dict) else json.loads(draft[2])
            digest = canonical_json_sha256(frozen_body)
            cur.execute(
                """
                INSERT INTO work.review_snapshots
                  (snapshot_id, source_draft_id, owner_user_id, designated_reviewer_id, title, frozen_body_json, content_sha256)
                VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s)
                RETURNING snapshot_id, source_draft_id, owner_user_id, designated_reviewer_id,
                          title, frozen_body_json, content_sha256, submitted_at, revoked_at
                """,
                (snapshot_id, did, actor.user_id, rid, draft[1], json.dumps(frozen_body), digest),
            )
            row = cur.fetchone()
            self._insert_audit(
                cur,
                actor_user_id=actor.user_id,
                action="review.submit",
                target_type="review_snapshot",
                target_id=snapshot_id,
                outcome="allow",
                metadata={"content_sha256": digest, "reviewer_id": rid},
            )
        snap = self._row_to_snapshot(row)
        snap["decisions"] = []
        return snap

    def list_reviews(self, actor: AuthenticatedUser) -> list[dict[str, Any]]:
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute(
                """
                SELECT s.snapshot_id, s.source_draft_id, s.owner_user_id, s.designated_reviewer_id,
                       s.title, s.frozen_body_json, s.content_sha256, s.submitted_at, s.revoked_at,
                       ou.display_name, ru.display_name
                FROM work.review_snapshots s
                LEFT JOIN core.users ou ON ou.user_id = s.owner_user_id
                LEFT JOIN core.users ru ON ru.user_id = s.designated_reviewer_id
                ORDER BY s.submitted_at DESC
                """
            )
            snap_rows = cur.fetchall()
            cur.execute(
                """
                SELECT d.decision_id, d.snapshot_id, d.reviewer_user_id, d.disposition, d.comment, d.decided_at,
                       u.display_name
                FROM work.review_decisions d
                LEFT JOIN core.users u ON u.user_id = d.reviewer_user_id
                ORDER BY d.decided_at ASC
                """
            )
            dec_rows = cur.fetchall()
        by_snap: dict[str, list[dict[str, Any]]] = {}
        for d in dec_rows:
            sid = str(d[1])
            by_snap.setdefault(sid, []).append(
                {
                    "decision_id": str(d[0]),
                    "snapshot_id": sid,
                    "reviewer_user_id": str(d[2]),
                    "reviewer_name": d[6] or str(d[2]),
                    "disposition": d[3],
                    "comment": d[4],
                    "decided_at": d[5].isoformat() if hasattr(d[5], "isoformat") else str(d[5]),
                }
            )
        result = []
        for r in snap_rows:
            item = self._row_to_snapshot(r[:9])
            item["owner_name"] = r[9] or item["owner_user_id"]
            item["reviewer_name"] = r[10] or item["designated_reviewer_id"]
            item["decisions"] = by_snap.get(item["snapshot_id"], [])
            result.append(item)
        return result

    def revoke_review(self, actor: AuthenticatedUser, snapshot_id: str) -> dict[str, Any]:
        sid = validate_uuid(snapshot_id, "snapshot_id")
        denied = False
        row = None
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute(
                """
                SELECT snapshot_id, owner_user_id, revoked_at
                FROM work.review_snapshots WHERE snapshot_id = %s
                """,
                (sid,),
            )
            existing = cur.fetchone()
            if not existing:
                denied = True
                self._insert_audit(
                    cur,
                    actor_user_id=actor.user_id,
                    action="review.revoke",
                    target_type="review_snapshot",
                    target_id=sid,
                    outcome="deny",
                    metadata={"reason": "not_found_or_not_owner"},
                )
            elif str(existing[1]) != actor.user_id:
                denied = True
                self._insert_audit(
                    cur,
                    actor_user_id=actor.user_id,
                    action="review.revoke",
                    target_type="review_snapshot",
                    target_id=sid,
                    outcome="deny",
                    metadata={"reason": "non_owner_revoke_denied"},
                )
            else:
                cur.execute(
                    """
                    UPDATE work.review_snapshots
                    SET revoked_at = COALESCE(revoked_at, now())
                    WHERE snapshot_id = %s AND owner_user_id = %s
                    RETURNING snapshot_id, source_draft_id, owner_user_id, designated_reviewer_id,
                              title, frozen_body_json, content_sha256, submitted_at, revoked_at
                    """,
                    (sid, actor.user_id),
                )
                row = cur.fetchone()
                self._insert_audit(
                    cur,
                    actor_user_id=actor.user_id,
                    action="review.revoke",
                    target_type="review_snapshot",
                    target_id=sid,
                    outcome="allow",
                    metadata={},
                )
        if denied or row is None:
            raise ForbiddenError("Only the snapshot owner can revoke a review snapshot.")
        return self._row_to_snapshot(row)

    def add_review_decision(
        self, actor: AuthenticatedUser, snapshot_id: str, disposition: str, comment: str = ""
    ) -> dict[str, Any]:
        sid = validate_uuid(snapshot_id, "snapshot_id")
        disp = validate_disposition(disposition)
        safe_comment = str(comment or "")[:1000]
        decision_id = str(uuid.uuid4())
        denied_reason: str | None = None
        row = None
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute(
                """
                SELECT snapshot_id, owner_user_id, designated_reviewer_id, revoked_at
                FROM work.review_snapshots WHERE snapshot_id = %s
                """,
                (sid,),
            )
            snap = cur.fetchone()
            if not snap:
                denied_reason = "not_found_or_revoked"
            elif str(snap[1]) == actor.user_id:
                denied_reason = "self_review_rejected"
            elif str(snap[2]) != actor.user_id:
                denied_reason = "not_designated_reviewer"
            elif snap[3] is not None:
                denied_reason = "snapshot_revoked"
            if denied_reason:
                self._insert_audit(
                    cur,
                    actor_user_id=actor.user_id,
                    action="review.decide",
                    target_type="review_snapshot",
                    target_id=sid,
                    outcome="deny",
                    metadata={"reason": denied_reason},
                )
            else:
                cur.execute(
                    """
                    INSERT INTO work.review_decisions
                      (decision_id, snapshot_id, reviewer_user_id, disposition, comment)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING decision_id, snapshot_id, reviewer_user_id, disposition, comment, decided_at
                    """,
                    (decision_id, sid, actor.user_id, disp, safe_comment),
                )
                row = cur.fetchone()
                self._insert_audit(
                    cur,
                    actor_user_id=actor.user_id,
                    action="review.decide",
                    target_type="review_snapshot",
                    target_id=sid,
                    outcome="allow",
                    metadata={"disposition": disp},
                )
        if denied_reason:
            if denied_reason == "self_review_rejected":
                raise CoreError("Self-review is not allowed.", status_code=400, code="self_review_rejected")
            if denied_reason == "snapshot_revoked":
                raise ConflictError("Snapshot has been revoked.")
            raise ForbiddenError("Only the designated reviewer may record a decision on an active snapshot.")
        return {
            "decision_id": str(row[0]),
            "snapshot_id": str(row[1]),
            "reviewer_user_id": str(row[2]),
            "disposition": row[3],
            "comment": row[4],
            "decided_at": row[5].isoformat() if hasattr(row[5], "isoformat") else str(row[5]),
        }

    # --- Audit Log (admin-only + logs deny event for non-admins) ---
    def list_audit_events(self, actor: AuthenticatedUser, *, limit: int = 100) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 200))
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
        with self.rls_tx(user_id=actor.user_id, role=actor.platform_role) as cur:
            cur.execute(
                """
                SELECT event_id, occurred_at, actor_user_id, action, target_type, target_id, outcome, safe_metadata
                FROM core.audit_events
                ORDER BY occurred_at DESC
                LIMIT %s
                """,
                (safe_limit,),
            )
            rows = cur.fetchall()
        return [
            {
                "event_id": str(r[0]),
                "occurred_at": r[1].isoformat() if hasattr(r[1], "isoformat") else str(r[1]),
                "actor_user_id": str(r[2]) if r[2] else None,
                "action": r[3],
                "target_type": r[4],
                "target_id": r[5],
                "outcome": r[6],
                "safe_metadata": sanitize_audit_metadata(
                    r[7] if isinstance(r[7], dict) else json.loads(r[7] or "{}")
                ),
            }
            for r in rows
        ]

    @staticmethod
    def _row_to_task(r: Any) -> dict[str, Any]:
        return {
            "task_id": str(r[0]),
            "owner_user_id": str(r[1]),
            "title": r[2],
            "status": r[3],
            "progress_pct": int(r[4]),
            "due_date": r[5].isoformat() if hasattr(r[5], "isoformat") and r[5] is not None else r[5],
            "private_notes": r[6],
            "updated_at": r[7].isoformat() if hasattr(r[7], "isoformat") else str(r[7]),
        }

    @staticmethod
    def _row_to_draft(r: Any) -> dict[str, Any]:
        body = r[4] if isinstance(r[4], dict) else json.loads(r[4] or "{}")
        return {
            "draft_id": str(r[0]),
            "owner_user_id": str(r[1]),
            "kind": r[2],
            "title": r[3],
            "body_json": body,
            "revision": int(r[5]),
            "updated_at": r[6].isoformat() if hasattr(r[6], "isoformat") else str(r[6]),
        }

    @staticmethod
    def _row_to_snapshot(r: Any) -> dict[str, Any]:
        body = r[5] if isinstance(r[5], dict) else json.loads(r[5] or "{}")
        return {
            "snapshot_id": str(r[0]),
            "source_draft_id": str(r[1]),
            "owner_user_id": str(r[2]),
            "designated_reviewer_id": str(r[3]),
            "title": r[4],
            "frozen_body_json": body,
            "content_sha256": r[6],
            "submitted_at": r[7].isoformat() if hasattr(r[7], "isoformat") else str(r[7]),
            "revoked_at": r[8].isoformat() if hasattr(r[8], "isoformat") and r[8] is not None else r[8],
        }
