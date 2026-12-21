"""FastAPI entrypoint for Engineering Workspace Platform core-api."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse

from .models import AuthenticatedUser, AuthError, CoreError, ForbiddenError
from .pg_adapter import PostgresRLSAdapter
from .security import (
    constant_time_equals,
    is_host_allowed,
    is_origin_allowed,
    parse_csv_env,
)

SESSION_COOKIE_NAME = "ewp_session"
MANIFEST_DEFAULT_PATH = Path("/app/platform/manifests/apps.json")


def load_manifest_metadata(manifest_path: Path | None = None) -> dict[str, dict[str, Any]]:
    path = manifest_path or Path(os.environ.get("EWP_MANIFEST_PATH", str(MANIFEST_DEFAULT_PATH)))
    if not path.exists():
        # Check repo-relative fallback for local runs
        repo_path = Path(__file__).resolve().parents[2] / "platform" / "manifests" / "apps.json"
        path = repo_path
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {app["app_slug"]: app for app in data.get("apps", []) if "app_slug" in app}


def build_dsn_from_env() -> str | None:
    if os.environ.get("EWP_DB_DSN"):
        return os.environ["EWP_DB_DSN"]
    host = os.environ.get("EWP_DB_HOST")
    db = os.environ.get("EWP_DB_NAME", "ewp_db")
    user = os.environ.get("EWP_DB_USER", "ewp_runtime")
    pw = os.environ.get("EWP_DB_RUNTIME_PASSWORD")
    port = os.environ.get("EWP_DB_PORT", "5432")
    if host and pw:
        return f"postgresql://{quote(user, safe='')}:{quote(pw, safe='')}@{host}:{port}/{quote(db, safe='')}"
    return None


def create_fastapi_app(store: Any | None = None) -> FastAPI:
    if store is None:
        dsn = build_dsn_from_env()
        if not dsn:
            raise RuntimeError("Missing database configuration (EWP_DB_HOST / EWP_DB_RUNTIME_PASSWORD).")
        store = PostgresRLSAdapter.from_dsn(dsn)

    internal_key = os.environ.get("EWP_INTERNAL_API_KEY", "")
    cookie_secure = os.environ.get("EWP_COOKIE_SECURE", "false").lower() == "true"
    allowed_origins = parse_csv_env(
        os.environ.get("EWP_ALLOWED_ORIGINS"),
        ["http://127.0.0.1:19080", "http://localhost:19080"],
    )
    allowed_hosts = parse_csv_env(
        os.environ.get("EWP_ALLOWED_HOSTS"),
        ["127.0.0.1:19080", "localhost:19080", "127.0.0.1", "localhost", "core-api:8000", "core-api"],
    )
    manifest_meta = load_manifest_metadata()

    app = FastAPI(title="EWP Core API", version="1.1.0", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store
    app.state.internal_key = internal_key
    started_at = time.monotonic()
    req_counter = {"total": 0}

    @app.exception_handler(CoreError)
    async def core_error_handler(_request: Request, exc: CoreError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": exc.code, "detail": exc.message})

    @app.middleware("http")
    async def security_middleware(request: Request, call_next: Any) -> Response:
        req_counter["total"] += 1
        # Host header check (skip only if health/metrics internal probe)
        host_hdr = request.headers.get("host")
        if request.url.path not in ("/api/v1/health", "/internal/metrics") and not is_host_allowed(host_hdr, allowed_hosts):
            return JSONResponse(status_code=400, content={"error": "invalid_host", "detail": "Disallowed Host header."})

        # Origin header check on mutating browser endpoints (except internal service-to-service endpoint)
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path != "/internal/verify":
            origin = request.headers.get("origin")
            if origin is not None and not is_origin_allowed(origin, allowed_origins, host_hdr):
                return JSONResponse(
                    status_code=403,
                    content={"error": "invalid_origin", "detail": "Origin not allowed."},
                )

        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def require_user(request: Request) -> AuthenticatedUser:
        raw_token = request.cookies.get(SESSION_COOKIE_NAME)
        user = store.get_session_user(raw_token)
        if not user:
            raise AuthError("Authentication required.")
        return user

    def require_csrf(request: Request, user: AuthenticatedUser = Depends(require_user)) -> AuthenticatedUser:
        # Enforce CSRF token on cookie-authenticated mutations
        origin = request.headers.get("origin")
        if origin is None or not is_origin_allowed(origin, allowed_origins, request.headers.get("host")):
            raise ForbiddenError("Valid Origin header required for state-changing requests.")
        csrf = request.headers.get("x-csrf-token")
        if not constant_time_equals(csrf, user.csrf_token):
            raise ForbiddenError("Invalid or missing CSRF token.")
        return user

    @app.get("/api/v1/health")
    def health() -> dict[str, Any]:
        db_ok = False
        try:
            db_ok = bool(store.healthcheck())
        except Exception:
            db_ok = False
        status = "ok" if db_ok else "degraded"
        return {"status": status, "service": "core-api", "database": "ok" if db_ok else "error"}

    @app.post("/api/v1/auth/login")
    async def login(request: Request, response: Response) -> dict[str, Any]:
        origin = request.headers.get("origin")
        if origin is not None and not is_origin_allowed(origin, allowed_origins, request.headers.get("host")):
            raise ForbiddenError("Origin not allowed.")
        body = await request.json()
        raw_token, user = store.authenticate(body.get("username", ""), body.get("password", ""))
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=raw_token,
            httponly=True,
            samesite="lax",
            secure=cookie_secure,
            path="/",
            max_age=8 * 3600,
        )
        return {"user": user.to_public_dict(), "csrf_token": user.csrf_token}

    @app.get("/api/v1/auth/me")
    def auth_me(user: AuthenticatedUser = Depends(require_user)) -> dict[str, Any]:
        return {"user": user.to_public_dict(), "csrf_token": user.csrf_token}

    @app.post("/api/v1/auth/logout")
    def logout(request: Request, response: Response, user: AuthenticatedUser = Depends(require_csrf)) -> dict[str, Any]:
        raw_token = request.cookies.get(SESSION_COOKIE_NAME)
        store.revoke_session(raw_token, user)
        response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
        return {"ok": True}

    @app.get("/api/v1/catalog")
    def catalog(user: AuthenticatedUser = Depends(require_user)) -> dict[str, Any]:
        items = store.list_catalog(user.platform_role)
        enriched = []
        for item in items:
            meta = manifest_meta.get(item["app_slug"], {})
            if meta.get("gateway_exposed") is False:
                continue
            enriched.append(
                {
                    **item,
                    "category": meta.get("category", "Engineering Tools"),
                    "description": meta.get("description", ""),
                    "gateway_exposed": meta.get("gateway_exposed", True),
                }
            )
        return {"apps": enriched, "role": user.platform_role}

    @app.get("/api/v1/users/reviewers")
    def list_reviewers(user: AuthenticatedUser = Depends(require_user)) -> dict[str, Any]:
        return {"reviewers": store.list_reviewers(user)}

    # --- Private Tasks ---
    @app.get("/api/v1/tasks")
    def list_tasks(user: AuthenticatedUser = Depends(require_user)) -> dict[str, Any]:
        return {"tasks": store.list_tasks(user)}

    @app.post("/api/v1/tasks", status_code=201)
    async def create_task(request: Request, user: AuthenticatedUser = Depends(require_csrf)) -> dict[str, Any]:
        body = await request.json()
        return {"task": store.create_task(user, body)}

    @app.patch("/api/v1/tasks/{task_id}")
    async def update_task(
        task_id: str, request: Request, user: AuthenticatedUser = Depends(require_csrf)
    ) -> dict[str, Any]:
        body = await request.json()
        return {"task": store.update_task(user, task_id, body)}

    @app.delete("/api/v1/tasks/{task_id}")
    def delete_task(task_id: str, user: AuthenticatedUser = Depends(require_csrf)) -> dict[str, Any]:
        store.delete_task(user, task_id)
        return {"deleted": True}

    # --- Private Drafts & Immutable Reviews ---
    @app.get("/api/v1/drafts")
    def list_drafts(user: AuthenticatedUser = Depends(require_user)) -> dict[str, Any]:
        return {"drafts": store.list_drafts(user)}

    @app.post("/api/v1/drafts", status_code=201)
    async def create_draft(request: Request, user: AuthenticatedUser = Depends(require_csrf)) -> dict[str, Any]:
        body = await request.json()
        return {"draft": store.create_draft(user, body)}

    @app.patch("/api/v1/drafts/{draft_id}")
    async def update_draft(
        draft_id: str, request: Request, user: AuthenticatedUser = Depends(require_csrf)
    ) -> dict[str, Any]:
        body = await request.json()
        return {"draft": store.update_draft(user, draft_id, body)}

    @app.delete("/api/v1/drafts/{draft_id}")
    def delete_draft(draft_id: str, user: AuthenticatedUser = Depends(require_csrf)) -> dict[str, Any]:
        store.delete_draft(user, draft_id)
        return {"deleted": True}

    @app.post("/api/v1/drafts/{draft_id}/submit-review", status_code=201)
    async def submit_review(
        draft_id: str, request: Request, user: AuthenticatedUser = Depends(require_csrf)
    ) -> dict[str, Any]:
        body = await request.json()
        reviewer_id = body.get("designated_reviewer_id", "")
        snap = store.submit_review(user, draft_id, reviewer_id)
        return {"snapshot": snap}

    @app.get("/api/v1/reviews")
    def list_reviews(user: AuthenticatedUser = Depends(require_user)) -> dict[str, Any]:
        return {"reviews": store.list_reviews(user)}

    @app.post("/api/v1/reviews/{snapshot_id}/revoke")
    def revoke_review(snapshot_id: str, user: AuthenticatedUser = Depends(require_csrf)) -> dict[str, Any]:
        snap = store.revoke_review(user, snapshot_id)
        return {"snapshot": snap}

    @app.post("/api/v1/reviews/{snapshot_id}/decisions", status_code=201)
    async def decide_review(
        snapshot_id: str, request: Request, user: AuthenticatedUser = Depends(require_csrf)
    ) -> dict[str, Any]:
        body = await request.json()
        dec = store.add_review_decision(
            user, snapshot_id, body.get("disposition", ""), body.get("comment", "")
        )
        return {"decision": dec}

    # --- Audit Log (Admin-only) ---
    @app.get("/api/v1/audit")
    def list_audit(
        limit: int = Query(default=100, ge=1, le=200),
        user: AuthenticatedUser = Depends(require_user),
    ) -> dict[str, Any]:
        return {"events": store.list_audit_events(user, limit=limit)}

    # --- Platform Health Dashboard (app_owner / platform_admin) ---
    @app.get("/api/v1/platform/status")
    def platform_status(user: AuthenticatedUser = Depends(require_user)) -> dict[str, Any]:
        if user.platform_role not in ("app_owner", "platform_admin"):
            store.log_audit_event(
                actor_user_id=user.user_id,
                action="platform.status",
                target_type="platform",
                target_id=None,
                outcome="deny",
                metadata={"role": user.platform_role},
            )
            raise ForbiddenError("app_owner or platform_admin role required.")
        t0 = time.monotonic()
        db_ok = False
        migrations: list[str] = []
        try:
            db_ok = bool(store.healthcheck())
        except Exception:
            db_ok = False
        if db_ok and hasattr(store, "get_schema_migrations"):
            try:
                migrations = list(store.get_schema_migrations())
            except Exception:
                migrations = []
        db_latency_ms = round((time.monotonic() - t0) * 1000, 2)

        services: list[dict[str, Any]] = []
        for slug, meta in sorted(manifest_meta.items()):
            host = meta.get("internal_host", slug)
            port = meta.get("internal_port")
            if not port:
                continue
            url = f"http://{host}:{port}/health"
            st_ok = False
            lat = 0.0
            st0 = time.monotonic()
            try:
                with urllib.request.urlopen(url, timeout=1.5) as r:
                    st_ok = r.status == 200
            except (urllib.error.URLError, TimeoutError, OSError):
                st_ok = False
            lat = round((time.monotonic() - st0) * 1000, 2)
            services.append(
                {
                    "app_slug": slug,
                    "display_name": meta.get("display_name", slug),
                    "gateway_exposed": bool(meta.get("gateway_exposed", True)),
                    "status": "healthy" if st_ok else "unreachable",
                    "latency_ms": lat,
                }
            )
        all_ok = db_ok and all(s["status"] == "healthy" for s in services)
        return {
            "overall": "healthy" if all_ok else "degraded",
            "version": "1.1.0",
            "uptime_seconds": round(time.monotonic() - started_at, 1),
            "database": {"status": "ok" if db_ok else "error", "latency_ms": db_latency_ms},
            "migrations": migrations,
            "services": services,
            "synthetic": True,
        }

    # --- Internal Prometheus metrics (NOT exposed via nginx) ---
    @app.get("/internal/metrics")
    def internal_metrics() -> PlainTextResponse:
        db_ok = 0
        try:
            db_ok = 1 if store.healthcheck() else 0
        except Exception:
            db_ok = 0
        uptime = round(time.monotonic() - started_at, 2)
        lines = [
            "# HELP ewp_core_up Core API process health.",
            "# TYPE ewp_core_up gauge",
            "ewp_core_up 1",
            "# HELP ewp_core_db_up PostgreSQL connectivity.",
            "# TYPE ewp_core_db_up gauge",
            f"ewp_core_db_up {db_ok}",
            "# HELP ewp_core_uptime_seconds Core API uptime in seconds.",
            "# TYPE ewp_core_uptime_seconds counter",
            f"ewp_core_uptime_seconds {uptime}",
            "# HELP ewp_core_requests_total Total HTTP requests handled.",
            "# TYPE ewp_core_requests_total counter",
            f"ewp_core_requests_total {req_counter['total']}",
        ]
        return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")

    # --- Internal Service-to-Service Verification (NOT exposed via nginx) ---
    @app.post("/internal/verify")
    async def internal_verify(request: Request) -> JSONResponse:
        presented_key = request.headers.get("x-ewp-internal-key")
        if not app.state.internal_key or not constant_time_equals(presented_key, app.state.internal_key):
            return JSONResponse(status_code=403, content={"error": "forbidden", "detail": "Invalid internal key."})
        body = await request.json()
        raw_token = body.get("session_token") or request.cookies.get(SESSION_COOKIE_NAME)
        user = store.get_session_user(raw_token)
        if not user:
            return JSONResponse(status_code=401, content={"valid": False, "error": "unauthorized"})
        return JSONResponse(
            status_code=200,
            content={"valid": True, "user": user.to_public_dict()},
        )

    return app


def get_app() -> FastAPI:
    return create_fastapi_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        create_fastapi_app(),
        host=os.environ.get("EWP_BIND_HOST", "0.0.0.0"),
        port=int(os.environ.get("EWP_PORT", "8000")),
        proxy_headers=False,
        server_header=False,
    )
