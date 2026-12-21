"""Unit and live HTTP security/privacy tests for core-api."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from http.cookies import SimpleCookie

from ewp_core.memory_store import InMemoryStore
from ewp_core.models import CoreError, ForbiddenError, NotFoundError
from ewp_core.security import hash_password, hash_session_token, sanitize_audit_metadata, verify_password
from ewp_core.stdlib_server import create_stdlib_server


def _build_seeded_store() -> InMemoryStore:
    store = InMemoryStore()
    store.seed_user(
        user_id="11111111-1111-4111-8111-1111111111a1",
        username="alice.eng",
        display_name="Alice",
        platform_role="employee",
        password="SyntheticPass!1",
    )
    store.seed_user(
        user_id="22222222-2222-4222-8222-2222222222c3",
        username="carol.owner",
        display_name="Carol",
        platform_role="app_owner",
        password="SyntheticPass!1",
    )
    store.seed_user(
        user_id="33333333-3333-4333-8333-3333333333b2",
        username="bob.admin",
        display_name="Bob Admin",
        platform_role="platform_admin",
        password="SyntheticPass!1",
    )
    store.seed_application(
        {
            "app_slug": "catalog-sample",
            "display_name": "Catalog Sample",
            "route_prefix": "/tools/catalog-sample",
            "owner_team": "platform-eng",
            "version": "1.0.0",
            "allowed_roles": ["employee", "app_owner", "platform_admin"],
            "status": "active",
        }
    )
    store.seed_application(
        {
            "app_slug": "job-runner",
            "display_name": "Job Runner",
            "route_prefix": "/tools/job-runner",
            "owner_team": "automation-team",
            "version": "1.0.0",
            "allowed_roles": ["app_owner", "platform_admin"],
            "status": "active",
        }
    )
    return store


class CoreSecurityAndPrivacyTests(unittest.TestCase):
    def test_scrypt_password_hashing(self) -> None:
        h = hash_password("StrongSynth!99")
        self.assertTrue(h.startswith("scrypt$"))
        self.assertNotIn("StrongSynth!99", h)
        self.assertTrue(verify_password("StrongSynth!99", h))
        self.assertFalse(verify_password("WrongPass!99", h))

    def test_raw_session_token_not_stored(self) -> None:
        store = _build_seeded_store()
        raw, user = store.authenticate("alice.eng", "SyntheticPass!1")
        self.assertNotIn(raw, store.sessions)
        self.assertIn(hash_session_token(raw), store.sessions)
        self.assertEqual(store.get_session_user(raw).user_id, user.user_id)

    def test_logout_revokes_session(self) -> None:
        store = _build_seeded_store()
        raw, user = store.authenticate("alice.eng", "SyntheticPass!1")
        store.revoke_session(raw, user)
        self.assertIsNone(store.get_session_user(raw))

    def test_manifest_catalog_role_filtering(self) -> None:
        store = _build_seeded_store()
        emp_slugs = [a["app_slug"] for a in store.list_catalog("employee")]
        adm_slugs = [a["app_slug"] for a in store.list_catalog("platform_admin")]
        self.assertIn("catalog-sample", emp_slugs)
        self.assertNotIn("job-runner", emp_slugs)
        self.assertIn("job-runner", adm_slugs)

    def test_owner_only_tasks_deny_admin_and_peer(self) -> None:
        store = _build_seeded_store()
        _, alice = store.authenticate("alice.eng", "SyntheticPass!1")
        _, carol = store.authenticate("carol.owner", "SyntheticPass!1")
        _, bob = store.authenticate("bob.admin", "SyntheticPass!1")

        task = store.create_task(alice, {"title": "Alice secret", "private_notes": "top-secret-note"})
        self.assertEqual(len(store.list_tasks(alice)), 1)
        self.assertEqual(len(store.list_tasks(carol)), 0)
        self.assertEqual(len(store.list_tasks(bob)), 0)
        with self.assertRaises(NotFoundError):
            store.update_task(bob, task["task_id"], {"title": "tampered"})
        with self.assertRaises(NotFoundError):
            store.delete_task(carol, task["task_id"])

    def test_immutable_submission_and_immediate_revocation(self) -> None:
        store = _build_seeded_store()
        _, alice = store.authenticate("alice.eng", "SyntheticPass!1")
        _, carol = store.authenticate("carol.owner", "SyntheticPass!1")
        _, bob = store.authenticate("bob.admin", "SyntheticPass!1")

        draft = store.create_draft(alice, {"title": "Rev 1", "body_json": {"cost": "100.00"}})
        with self.assertRaises(CoreError):
            store.submit_review(alice, draft["draft_id"], alice.user_id)

        snap = store.submit_review(alice, draft["draft_id"], carol.user_id)
        # Updating draft after submission does NOT mutate frozen snapshot
        store.update_draft(alice, draft["draft_id"], {"body_json": {"cost": "999.00"}})
        carol_views = store.list_reviews(carol)
        self.assertEqual(len(carol_views), 1)
        self.assertEqual(carol_views[0]["frozen_body_json"]["cost"], "100.00")
        self.assertEqual(len(store.list_reviews(bob)), 0)

        # Immediate revocation removes reviewer visibility and blocks decisions
        store.revoke_review(alice, snap["snapshot_id"])
        self.assertEqual(len(store.list_reviews(carol)), 0)
        with self.assertRaises(CoreError):
            store.add_review_decision(carol, snap["snapshot_id"], "accepted", "late")

    def test_audit_sanitization_and_admin_only(self) -> None:
        clean = sanitize_audit_metadata(
            {"password": "pw", "api_key": "k", "private_notes": "secret", "status": "ok"}
        )
        self.assertEqual(clean["password"], "[REDACTED]")
        self.assertEqual(clean["api_key"], "[REDACTED]")
        self.assertEqual(clean["private_notes"], "[REDACTED]")
        self.assertEqual(clean["status"], "ok")

        store = _build_seeded_store()
        _, alice = store.authenticate("alice.eng", "SyntheticPass!1")
        _, bob = store.authenticate("bob.admin", "SyntheticPass!1")
        with self.assertRaises(ForbiddenError):
            store.list_audit_events(alice)
        events = store.list_audit_events(bob)
        self.assertTrue(any(e["action"] == "audit.read" and e["outcome"] == "deny" for e in events))


class CoreLiveHTTPTests(unittest.TestCase):
    def test_end_to_end_http_csrf_privacy_and_internal_verify(self) -> None:
        store = _build_seeded_store()
        internal_key = "test-internal-key-123456"
        srv = create_stdlib_server(
            "127.0.0.1",
            0,
            store=store,
            internal_key=internal_key,
            allowed_origins={"http://127.0.0.1:19080"},
            allowed_hosts={"127.0.0.1:19080", "127.0.0.1"},
        )
        port = srv.server_address[1]
        base = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            def req(method: str, path: str, body: dict | None = None, headers: dict | None = None):
                data = json.dumps(body).encode("utf-8") if body is not None else None
                hdrs = {"Host": "127.0.0.1:19080"}
                if data is not None:
                    hdrs["Content-Type"] = "application/json"
                if headers:
                    hdrs.update(headers)
                r = urllib.request.Request(base + path, data=data, method=method, headers=hdrs)
                try:
                    with urllib.request.urlopen(r, timeout=3) as resp:
                        return resp.status, json.loads(resp.read().decode("utf-8")), dict(resp.headers)
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read().decode("utf-8")), dict(e.headers)

            st, payload, hdrs = req(
                "POST",
                "/api/v1/auth/login",
                {"username": "alice.eng", "password": "SyntheticPass!1"},
                {"Origin": "http://127.0.0.1:19080"},
            )
            self.assertEqual(st, 200)
            jar = SimpleCookie()
            jar.load(hdrs.get("Set-Cookie", ""))
            tok = jar["ewp_session"].value
            csrf = payload["csrf_token"]
            cookie_hdr = f"ewp_session={tok}"

            # Missing CSRF denied
            st, _, _ = req(
                "POST",
                "/api/v1/tasks",
                {"title": "No CSRF"},
                {"Cookie": cookie_hdr, "Origin": "http://127.0.0.1:19080"},
            )
            self.assertEqual(st, 403)

            # Bad origin denied
            st, _, _ = req(
                "POST",
                "/api/v1/tasks",
                {"title": "Bad Origin"},
                {"Cookie": cookie_hdr, "Origin": "https://evil.example", "X-CSRF-Token": csrf},
            )
            self.assertEqual(st, 403)

            # Valid CSRF + Origin allowed
            st, created, _ = req(
                "POST",
                "/api/v1/tasks",
                {"title": "HTTP Task"},
                {"Cookie": cookie_hdr, "Origin": "http://127.0.0.1:19080", "X-CSRF-Token": csrf},
            )
            self.assertEqual(st, 201)
            self.assertEqual(created["task"]["title"], "HTTP Task")

            # Internal verify rejects wrong key, accepts valid key
            st, _, _ = req("POST", "/internal/verify", {"session_token": tok}, {"X-EWP-Internal-Key": "wrong"})
            self.assertEqual(st, 403)
            st, vdata, _ = req("POST", "/internal/verify", {"session_token": tok}, {"X-EWP-Internal-Key": internal_key})
            self.assertEqual(st, 200)
            self.assertTrue(vdata["valid"])
            self.assertEqual(vdata["user"]["username"], "alice.eng")
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
