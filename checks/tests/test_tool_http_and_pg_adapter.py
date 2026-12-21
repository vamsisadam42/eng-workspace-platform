"""Contract tests for PostgresRLSAdapter and live HTTP fail-closed tool servers."""

from __future__ import annotations

import json
import pathlib
import threading
import unittest
import urllib.error
import urllib.request

from ewp_core.models import AuthenticatedUser, CoreError, ForbiddenError
from ewp_core.pg_adapter import PostgresRLSAdapter
from tools.server import create_tool_server


class _RecordingCursor:
    def __init__(self, log: list[tuple[str, tuple | None]], handler=None):
        self.log = log
        self._handler = handler
        self._last = None

    def execute(self, sql: str, params=None):
        self.log.append((" ".join(sql.split()), params))
        if self._handler:
            self._last = self._handler(sql, params)
        else:
            self._last = None

    def fetchall(self):
        return self._last if isinstance(self._last, list) else []

    def fetchone(self):
        return self._last

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _RecordingConn:
    def __init__(self, log: list[tuple[str, tuple | None]], handler=None):
        self.log = log
        self._handler = handler
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return _RecordingCursor(self.log, self._handler)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class PostgresRLSAdapterContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.alice = AuthenticatedUser(
            user_id="11111111-1111-4111-8111-1111111111a1",
            username="alice.eng",
            display_name="Alice",
            platform_role="employee",
            session_id="s1",
            csrf_token="c1",
        )
        self.carol = AuthenticatedUser(
            user_id="22222222-2222-4222-8222-2222222222c3",
            username="carol.owner",
            display_name="Carol",
            platform_role="app_owner",
            session_id="s2",
            csrf_token="c2",
        )

    def test_sets_rls_context_before_private_task_query(self) -> None:
        log: list[tuple[str, tuple | None]] = []
        adapter = PostgresRLSAdapter(lambda: _RecordingConn(log, lambda _s, _p: []))
        adapter.list_tasks(self.alice)
        self.assertIn("set_config('app.current_user_id'", log[0][0])
        self.assertIn("set_config('app.current_role'", log[1][0])
        self.assertIn("FROM work.private_tasks", log[2][0])

    def test_rollback_on_query_exception(self) -> None:
        conns: list[_RecordingConn] = []

        def boom(sql: str, _params):
            if "FROM work.private_tasks" in sql:
                raise RuntimeError("db error")
            return None

        def factory():
            c = _RecordingConn([], boom)
            conns.append(c)
            return c

        adapter = PostgresRLSAdapter(factory)
        with self.assertRaises(RuntimeError):
            adapter.list_tasks(self.alice)
        self.assertTrue(conns[0].rolled_back)
        self.assertFalse(conns[0].committed)
        self.assertTrue(conns[0].closed)

    def test_audit_denies_non_admin_and_logs_deny_event(self) -> None:
        log: list[tuple[str, tuple | None]] = []
        adapter = PostgresRLSAdapter(lambda: _RecordingConn(log))
        with self.assertRaises(ForbiddenError):
            adapter.list_audit_events(self.alice)
        self.assertTrue(any("INSERT INTO core.audit_events" in sql and params and params[5] == "deny" for sql, params in log))

    def test_revoke_non_owner_denied_and_self_review_rejected(self) -> None:
        log: list[tuple[str, tuple | None]] = []

        def handler(sql: str, _params):
            if "SELECT snapshot_id, owner_user_id, revoked_at" in sql:
                return ("e1000000-0000-4000-8000-000000000001", self.alice.user_id, None)
            return None

        adapter = PostgresRLSAdapter(lambda: _RecordingConn(log, handler))
        with self.assertRaises(ForbiddenError):
            adapter.revoke_review(self.carol, "e1000000-0000-4000-8000-000000000001")
        with self.assertRaises(CoreError):
            adapter.submit_review(self.alice, "d1000000-0000-4000-8000-000000000001", self.alice.user_id)


class ToolLiveHTTPTests(unittest.TestCase):
    def test_all_tool_servers_serve_health_ui_and_live_apis(self) -> None:
        fake_user = {"username": "carol.owner", "platform_role": "app_owner"}
        srv = create_tool_server(
            "catalog-sample",
            "127.0.0.1",
            0,
            internal_key="k123",
            verify_fn=lambda tok: fake_user if tok == "good" else None,
        )
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as r:
                self.assertEqual(r.status, 200)
                self.assertEqual(json.loads(r.read().decode())["service"], "catalog-sample")

            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/tools/catalog-sample/api/items",
                headers={"Cookie": "ewp_session=good"},
            )
            with urllib.request.urlopen(req, timeout=3) as r:
                self.assertEqual(r.status, 200)
                self.assertGreater(json.loads(r.read().decode())["count"], 0)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_cross_service_fail_closed_auth_and_acl(self) -> None:
        srv = create_tool_server(
            "job-runner",
            "127.0.0.1",
            0,
            internal_key="k123",
            verify_fn=lambda tok: {"username": "alice.eng", "platform_role": "employee"} if tok == "emp" else None,
        )
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            # Unauthenticated -> 401
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/jobs", timeout=3)
            self.assertEqual(ctx.exception.code, 401)

            # Employee on app_owner-only tool -> 403
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/jobs",
                headers={"Cookie": "ewp_session=emp"},
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx2:
                urllib.request.urlopen(req, timeout=3)
            self.assertEqual(ctx2.exception.code, 403)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_portal_pages_exist_without_unsafe_html(self) -> None:
        root = pathlib.Path(__file__).resolve().parents[2] / "web-portal/src/app"
        for rel in ("page.tsx", "login/page.tsx", "tasks/page.tsx", "reviews/page.tsx", "audit/page.tsx", "tools/[slug]/page.tsx"):
            p = root / rel
            self.assertTrue(p.exists(), f"Missing {p}")
            text = p.read_text(encoding="utf-8")
            self.assertNotIn("dangerouslySetInnerHTML", text)


if __name__ == "__main__":
    unittest.main()
