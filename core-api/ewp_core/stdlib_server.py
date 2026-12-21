"""Zero-dependency stdlib HTTP server fallback for core-api.

Provides the same security contract (scrypt, hashed sessions, CSRF, Origin/Host,
owner-only tasks & drafts, immutable review snapshots, immediate revocation,
sanitized admin-only audit, and /internal/verify) without FastAPI/uvicorn.
"""

from __future__ import annotations

import json
import os
import re
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from .memory_store import InMemoryStore
from .models import AuthenticatedUser, AuthError, CoreError, ForbiddenError
from .security import constant_time_equals, is_host_allowed, is_origin_allowed, parse_csv_env

SESSION_COOKIE_NAME = "ewp_session"


def make_handler(
    store: Any,
    *,
    internal_key: str,
    allowed_origins: set[str],
    allowed_hosts: set[str],
    cookie_secure: bool = False,
) -> type[BaseHTTPRequestHandler]:
    class CoreHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(
            self,
            status: int,
            payload: dict[str, Any],
            *,
            extra_headers: dict[str, str] | None = None,
            is_api: bool = True,
        ) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            if is_api:
                self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            if length > 1024 * 1024:
                raise CoreError("Request body too large.", status_code=413)
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise CoreError("Invalid JSON body.", status_code=400) from exc
            return data if isinstance(data, dict) else {}

        def _get_cookie(self, name: str) -> str | None:
            raw = self.headers.get("Cookie")
            if not raw:
                return None
            jar = cookies.SimpleCookie()
            jar.load(raw)
            morsel = jar.get(name)
            return morsel.value if morsel else None

        def _check_host(self, path: str) -> None:
            if path == "/api/v1/health":
                return
            host = self.headers.get("Host")
            if not is_host_allowed(host, allowed_hosts):
                raise CoreError("Disallowed Host header.", status_code=400, code="invalid_host")

        def _check_origin(self, *, required: bool = False) -> None:
            origin = self.headers.get("Origin")
            if origin is None:
                if required:
                    raise ForbiddenError("Origin header required.")
                return
            if not is_origin_allowed(origin, allowed_origins, self.headers.get("Host")):
                raise ForbiddenError("Origin not allowed.")

        def _require_user(self) -> AuthenticatedUser:
            user = store.get_session_user(self._get_cookie(SESSION_COOKIE_NAME))
            if not user:
                raise AuthError("Authentication required.")
            return user

        def _require_csrf(self) -> AuthenticatedUser:
            self._check_origin(required=True)
            user = self._require_user()
            csrf = self.headers.get("X-CSRF-Token")
            if not constant_time_equals(csrf, user.csrf_token):
                raise ForbiddenError("Invalid or missing CSRF token.")
            return user

        def _dispatch(self, method: str) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            try:
                self._check_host(path)

                if method == "GET" and path == "/api/v1/health":
                    ok = bool(store.healthcheck())
                    self._send_json(200, {"status": "ok" if ok else "degraded", "service": "core-api-stdlib"})
                    return

                if method == "POST" and path == "/internal/verify":
                    key = self.headers.get("X-EWP-Internal-Key")
                    if not internal_key or not constant_time_equals(key, internal_key):
                        self._send_json(403, {"error": "forbidden", "detail": "Invalid internal key."})
                        return
                    body = self._read_json()
                    tok = body.get("session_token") or self._get_cookie(SESSION_COOKIE_NAME)
                    user = store.get_session_user(tok)
                    if not user:
                        self._send_json(401, {"valid": False, "error": "unauthorized"})
                        return
                    self._send_json(200, {"valid": True, "user": user.to_public_dict()})
                    return

                if method == "POST" and path == "/api/v1/auth/login":
                    self._check_origin(required=False)
                    body = self._read_json()
                    raw_tok, user = store.authenticate(body.get("username", ""), body.get("password", ""))
                    sec = "; Secure" if cookie_secure else ""
                    cookie_val = (
                        f"{SESSION_COOKIE_NAME}={raw_tok}; HttpOnly; SameSite=Lax; Path=/; Max-Age=28800{sec}"
                    )
                    self._send_json(
                        200,
                        {"user": user.to_public_dict(), "csrf_token": user.csrf_token},
                        extra_headers={"Set-Cookie": cookie_val},
                    )
                    return

                if method == "GET" and path == "/api/v1/auth/me":
                    user = self._require_user()
                    self._send_json(200, {"user": user.to_public_dict(), "csrf_token": user.csrf_token})
                    return

                if method == "POST" and path == "/api/v1/auth/logout":
                    user = self._require_csrf()
                    store.revoke_session(self._get_cookie(SESSION_COOKIE_NAME), user)
                    self._send_json(
                        200,
                        {"ok": True},
                        extra_headers={"Set-Cookie": f"{SESSION_COOKIE_NAME}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"},
                    )
                    return

                if method == "GET" and path == "/api/v1/catalog":
                    user = self._require_user()
                    self._send_json(200, {"apps": store.list_catalog(user.platform_role), "role": user.platform_role})
                    return

                if method == "GET" and path == "/api/v1/users/reviewers":
                    user = self._require_user()
                    self._send_json(200, {"reviewers": store.list_reviewers(user)})
                    return

                if method == "GET" and path == "/api/v1/tasks":
                    user = self._require_user()
                    self._send_json(200, {"tasks": store.list_tasks(user)})
                    return
                if method == "POST" and path == "/api/v1/tasks":
                    user = self._require_csrf()
                    self._send_json(201, {"task": store.create_task(user, self._read_json())})
                    return
                m = re.fullmatch(r"/api/v1/tasks/([^/]+)", path)
                if m and method == "PATCH":
                    user = self._require_csrf()
                    self._send_json(200, {"task": store.update_task(user, m.group(1), self._read_json())})
                    return
                if m and method == "DELETE":
                    user = self._require_csrf()
                    store.delete_task(user, m.group(1))
                    self._send_json(200, {"deleted": True})
                    return

                if method == "GET" and path == "/api/v1/drafts":
                    user = self._require_user()
                    self._send_json(200, {"drafts": store.list_drafts(user)})
                    return
                if method == "POST" and path == "/api/v1/drafts":
                    user = self._require_csrf()
                    self._send_json(201, {"draft": store.create_draft(user, self._read_json())})
                    return
                m = re.fullmatch(r"/api/v1/drafts/([^/]+)/submit-review", path)
                if m and method == "POST":
                    user = self._require_csrf()
                    body = self._read_json()
                    snap = store.submit_review(user, m.group(1), body.get("designated_reviewer_id", ""))
                    self._send_json(201, {"snapshot": snap})
                    return
                m = re.fullmatch(r"/api/v1/drafts/([^/]+)", path)
                if m and method == "PATCH":
                    user = self._require_csrf()
                    self._send_json(200, {"draft": store.update_draft(user, m.group(1), self._read_json())})
                    return
                if m and method == "DELETE":
                    user = self._require_csrf()
                    store.delete_draft(user, m.group(1))
                    self._send_json(200, {"deleted": True})
                    return

                if method == "GET" and path == "/api/v1/reviews":
                    user = self._require_user()
                    self._send_json(200, {"reviews": store.list_reviews(user)})
                    return
                m = re.fullmatch(r"/api/v1/reviews/([^/]+)/revoke", path)
                if m and method == "POST":
                    user = self._require_csrf()
                    self._send_json(200, {"snapshot": store.revoke_review(user, m.group(1))})
                    return
                m = re.fullmatch(r"/api/v1/reviews/([^/]+)/decisions", path)
                if m and method == "POST":
                    user = self._require_csrf()
                    body = self._read_json()
                    dec = store.add_review_decision(
                        user, m.group(1), body.get("disposition", ""), body.get("comment", "")
                    )
                    self._send_json(201, {"decision": dec})
                    return

                if method == "GET" and path == "/api/v1/audit":
                    user = self._require_user()
                    limit = int(qs.get("limit", ["100"])[0])
                    self._send_json(200, {"events": store.list_audit_events(user, limit=limit)})
                    return

                self._send_json(404, {"error": "not_found", "detail": "Route not found."})
            except CoreError as exc:
                self._send_json(exc.status_code, {"error": exc.code, "detail": exc.message})
            except Exception:
                self._send_json(500, {"error": "internal_error", "detail": "Internal server error."})

        def do_GET(self) -> None:  # noqa: N802
            self._dispatch("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._dispatch("POST")

        def do_PATCH(self) -> None:  # noqa: N802
            self._dispatch("PATCH")

        def do_DELETE(self) -> None:  # noqa: N802
            self._dispatch("DELETE")

    return CoreHandler


def create_stdlib_server(
    host: str,
    port: int,
    *,
    store: Any | None = None,
    internal_key: str | None = None,
    allowed_origins: set[str] | None = None,
    allowed_hosts: set[str] | None = None,
    cookie_secure: bool = False,
) -> ThreadingHTTPServer:
    use_store = store if store is not None else InMemoryStore()
    use_key = internal_key if internal_key is not None else os.environ.get("EWP_INTERNAL_API_KEY", "")
    origins = (
        allowed_origins
        if allowed_origins is not None
        else parse_csv_env(os.environ.get("EWP_ALLOWED_ORIGINS"), ["http://127.0.0.1:19080", "http://localhost:19080"])
    )
    hosts = (
        allowed_hosts
        if allowed_hosts is not None
        else parse_csv_env(
            os.environ.get("EWP_ALLOWED_HOSTS"),
            ["127.0.0.1:19080", "localhost:19080", "127.0.0.1", "localhost", f"{host}:{port}"],
        )
    )
    handler = make_handler(
        use_store,
        internal_key=use_key,
        allowed_origins=origins,
        allowed_hosts=hosts,
        cookie_secure=cookie_secure,
    )
    return ThreadingHTTPServer((host, port), handler)


if __name__ == "__main__":
    bind_host = os.environ.get("EWP_BIND_HOST", "0.0.0.0")
    bind_port = int(os.environ.get("EWP_PORT", "8000"))
    server = create_stdlib_server(bind_host, bind_port)
    print(f"core-api stdlib fallback listening on {bind_host}:{bind_port}", flush=True)
    server.serve_forever()
