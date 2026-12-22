"""Fail-closed HTTP server runner for all isolated EWP tool microservices."""

from __future__ import annotations

import base64
import hmac
import json
import os
import urllib.error
import urllib.request
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

from tools.assistant_engine import build_hybrid_answer
from tools.crm_engine import PostgresCrmStore
from tools.xlsx_reader import build_sample_xlsx_bytes, xlsx_bytes_to_csv
from tools.corporate_suite import (
    DEFAULT_ONBOARDING_STEPS,
    DEFAULT_TRAINING_TRACKS,
    PURDUE_SYSTEMS_MAP,
    SHARED_DRIVE_FOLDERS,
    VM_INVENTORY,
    PostgresOnboardingStore,
    PostgresSandboxStore,
    PostgresSharedDriveStore,
    PostgresVmRequestStore,
)
from tools.fat_engine import (
    FAT_ENGINES,
    FAT_TEST_LIBRARY,
    PostgresFatStore,
    build_fat_report_markdown,
    export_fat_csv_safe,
)
from tools.domain import (
    ALLOWED_JOBS,
    ComplianceIntakeStore,
    PostgresComplianceStore,
    PostgresEstimateStore,
    PostgresJobStore,
    PostgresScheduleStore,
    acl_search_documents,
    analyze_schedule,
    build_extractive_answer,
    calculate_estimate,
    evaluate_vm_entitlement,
    export_schedule_csv_safe,
    fetch_equipment_reports,
    query_catalog_sample,
    run_allowlisted_job,
)
from tools.pptx_builder import build_proposal_pptx
from tools.proposal_engine import (
    DEFAULT_RATE_CARD,
    PROPOSAL_TEMPLATES,
    PostgresProposalStore,
    calculate_proposal,
    export_proposal_csv_safe,
)
from tools.standards_engine import (
    DEVIATION_MATRIX,
    GAMP5_CATEGORIES,
    ISO_CLEANROOM_LIMITS,
    PACKML_STATES,
    STANDARDS_SOURCES,
    WHO_STATUS_LABELS,
    PostgresStandardsArtifactStore,
    assess_gamp5_category,
    build_isa88_recipe,
    build_isa95_model,
    build_standards_pack_zip,
    calculate_bud_and_release_tests,
    calculate_sampling_and_labels,
    classify_gmp_deviation,
    classify_iso_cleanroom,
    export_gamp5_rtm_csv_safe,
    generate_who_sop_pack,
    step_packml_state,
)
from tools.timesheet_engine import (
    CATEGORY_LABELS,
    PostgresTimesheetStore,
    SAMPLE_TIMESHEET_ROWS,
    compute_utilization_analytics,
    export_utilization_csv_safe,
    generate_sample_csv,
    normalize_entry,
    parse_replicon_csv,
)

SESSION_COOKIE_NAME = "ewp_session"

TOOL_ACL: dict[str, set[str]] = {
    "catalog-sample": {"employee", "app_owner", "platform_admin"},
    "schedule-hub": {"employee", "app_owner", "platform_admin"},
    "cost-estimator": {"employee", "app_owner", "platform_admin"},
    "compliance-assist": {"employee", "app_owner", "platform_admin"},
    "knowledge-search": {"employee", "app_owner", "platform_admin"},
    "assistant-ui": {"employee", "app_owner", "platform_admin"},
    "job-runner": {"app_owner", "platform_admin"},
    "ops-reports": {"employee", "app_owner", "platform_admin"},
    "vm-access-stub": {"app_owner", "platform_admin"},
    "timesheet-analytics": {"employee", "app_owner", "platform_admin"},
    "workspace-suite": {"employee", "app_owner", "platform_admin"},
}


def _const_eq(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def verify_session_remote(core_verify_url: str, internal_key: str, session_token: str) -> dict[str, Any] | None:
    if not core_verify_url or not internal_key or not session_token:
        return None
    body = json.dumps({"session_token": session_token}).encode("utf-8")
    req = urllib.request.Request(
        core_verify_url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-EWP-Internal-Key": internal_key,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("valid") is True and isinstance(data.get("user"), dict):
                return data["user"]
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None
    return None


def call_knowledge_search_internal(
    ks_url: str, internal_key: str, query: str, user: dict[str, Any]
) -> list[dict[str, Any]]:
    body = json.dumps({"query": query, "limit": 5}).encode("utf-8")
    req = urllib.request.Request(
        ks_url.rstrip("/") + "/api/search",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-EWP-Internal-Key": internal_key,
            "X-EWP-Verified-User": str(user.get("username", "")),
            "X-EWP-Verified-Role": str(user.get("platform_role", "")),
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            if resp.status != 200:
                return []
            data = json.loads(resp.read().decode("utf-8"))
            return list(data.get("results", []))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return []


def build_reporting_conn_factory() -> Any:
    import psycopg

    dsn = os.environ.get("EWP_REPORTING_DSN")
    if not dsn:
        host = os.environ.get("EWP_DB_HOST", "postgres")
        port = os.environ.get("EWP_DB_PORT", "5432")
        db = os.environ.get("EWP_DB_NAME", "ewp_db")
        pw = os.environ.get("EWP_DB_REPORTING_RO_PASSWORD", "")
        dsn = f"postgresql://ewp_reporting_ro:{quote(pw, safe='')}@{host}:{port}/{quote(db, safe='')}"

    def _connect() -> Any:
        return psycopg.connect(dsn, autocommit=True)

    return _connect


def build_runtime_conn_factory() -> Any | None:
    dsn = os.environ.get("EWP_RUNTIME_DSN")
    host = os.environ.get("EWP_DB_HOST")
    pw = os.environ.get("EWP_DB_RUNTIME_PASSWORD")
    if not dsn and not (host and pw):
        return None
    import psycopg

    if not dsn:
        port = os.environ.get("EWP_DB_PORT", "5432")
        db = os.environ.get("EWP_DB_NAME", "ewp_db")
        dsn = f"postgresql://ewp_runtime:{quote(pw or '', safe='')}@{host}:{port}/{quote(db, safe='')}"

    def _connect() -> Any:
        return psycopg.connect(dsn, autocommit=False)

    return _connect


def make_tool_handler(
    tool_name: str,
    *,
    internal_key: str,
    core_verify_url: str,
    knowledge_search_url: str = "http://knowledge-search:8005",
    verify_fn: Any | None = None,
    reporting_conn_factory: Any | None = None,
    runtime_conn_factory: Any | None = None,
) -> type[BaseHTTPRequestHandler]:
    rt_cf = runtime_conn_factory if runtime_conn_factory is not None else build_runtime_conn_factory()
    compliance_store = ComplianceIntakeStore()
    pg_compliance = PostgresComplianceStore(rt_cf) if rt_cf else None
    pg_jobs = PostgresJobStore(rt_cf) if rt_cf else None
    pg_estimates = PostgresEstimateStore(rt_cf) if rt_cf else None
    pg_proposals = PostgresProposalStore(rt_cf) if rt_cf else None
    pg_schedules = PostgresScheduleStore(rt_cf) if rt_cf else None
    pg_artifacts = PostgresStandardsArtifactStore(rt_cf) if rt_cf else None
    pg_timesheets = PostgresTimesheetStore(rt_cf) if rt_cf else None
    pg_onboarding = PostgresOnboardingStore(rt_cf) if rt_cf else None
    pg_vm_reqs = PostgresVmRequestStore(rt_cf) if rt_cf else None
    pg_drive = PostgresSharedDriveStore(rt_cf) if rt_cf else None
    pg_sandbox = PostgresSandboxStore(rt_cf) if rt_cf else None
    pg_fat = PostgresFatStore(rt_cf) if rt_cf else None
    pg_crm = PostgresCrmStore(rt_cf) if rt_cf else None
    job_history: list[dict[str, Any]] = []
    allowed_roles = TOOL_ACL[tool_name]
    do_verify = verify_fn or (lambda tok: verify_session_remote(core_verify_url, internal_key, tok))

    class ToolHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _normalize_path(self, raw_path: str) -> str:
            prefix = f"/tools/{tool_name}"
            if raw_path.startswith(prefix + "/"):
                return raw_path[len(prefix) :]
            if raw_path == prefix:
                return "/"
            return raw_path

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_text(self, status: int, text: str, content_type: str, filename: str | None = None) -> None:
            self._send_bytes(status, text.encode("utf-8"), content_type, filename)

        def _send_bytes(self, status: int, raw: bytes, content_type: str, filename: str | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            if length > 2 * 1024 * 1024:
                raise ValueError("Payload too large.")
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            return data if isinstance(data, dict) else {}

        def _get_cookie(self, name: str) -> str | None:
            raw = self.headers.get("Cookie")
            if not raw:
                return None
            jar = cookies.SimpleCookie()
            jar.load(raw)
            m = jar.get(name)
            return m.value if m else None

        def _authenticate(self) -> tuple[dict[str, Any] | None, int, str]:
            # Private knowledge-search requires internal key + verified identity headers OR verified session
            if tool_name == "knowledge-search":
                hdr_key = self.headers.get("X-EWP-Internal-Key")
                if not internal_key or not _const_eq(hdr_key, internal_key):
                    return None, 403, "Internal service key required."
                v_role = (self.headers.get("X-EWP-Verified-Role") or "").strip()
                v_user = (self.headers.get("X-EWP-Verified-User") or "").strip()
                if v_role and v_user:
                    if v_role not in allowed_roles:
                        return None, 403, "Role not authorized."
                    return {"username": v_user, "platform_role": v_role}, 200, ""
                tok = self._get_cookie(SESSION_COOKIE_NAME)
                user = do_verify(tok) if tok else None
                if not user:
                    return None, 401, "Authentication required."
                if user.get("platform_role") not in allowed_roles:
                    return None, 403, "Role not authorized."
                return user, 200, ""

            # All gateway-exposed tools fail closed via live core-api session verification
            tok = self._get_cookie(SESSION_COOKIE_NAME)
            if not tok:
                return None, 401, "Authentication required."
            user = do_verify(tok)
            if not user:
                return None, 401, "Invalid or expired session."
            if user.get("platform_role") not in allowed_roles:
                return None, 403, "Role not permitted for this tool."
            return user, 200, ""

        def _dispatch(self, method: str) -> None:
            parsed = urlparse(self.path)
            path = self._normalize_path(parsed.path)
            qs = parse_qs(parsed.query)

            if method == "GET" and path == "/health":
                self._send_json(200, {"status": "ok", "service": tool_name})
                return

            if method == "GET" and path == "/":
                self._send_json(200, {"service": tool_name, "status": "ok", "synthetic": True})
                return

            # Every API endpoint fails closed
            user, err_status, err_msg = self._authenticate()
            if user is None:
                self._send_json(err_status, {"error": "access_denied", "detail": err_msg})
                return

            try:
                if tool_name == "catalog-sample":
                    if method == "GET" and path == "/api/items":
                        q = qs.get("q", [""])[0]
                        cat = qs.get("category", [""])[0]
                        items = query_catalog_sample(q, cat)
                        self._send_json(200, {"items": items, "count": len(items), "synthetic": True})
                        return

                elif tool_name == "schedule-hub":
                    if method == "GET" and path == "/api/schedule":
                        self._send_json(200, analyze_schedule(None))
                        return
                    if method == "GET" and path == "/api/saved":
                        if pg_schedules and user.get("user_id"):
                            rows = pg_schedules.list_schedules(
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            self._send_json(200, {"storage": "postgresql_rls", "schedules": rows})
                        else:
                            self._send_json(200, {"storage": "memory", "schedules": []})
                        return
                    if method == "POST" and path == "/api/save":
                        body = self._read_json()
                        cap = int(body.get("weekly_capacity_hours", 40))
                        analysis = analyze_schedule(body.get("tasks"), weekly_capacity_hours=cap)
                        if pg_schedules and user.get("user_id"):
                            saved = pg_schedules.save_schedule(
                                str(body.get("title", "Saved Synthetic Schedule")),
                                analysis,
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            self._send_json(201, {"schedule": saved, "storage": "postgresql_rls"})
                        else:
                            self._send_json(503, {"error": "db_unavailable", "detail": "Durable store not configured."})
                        return
                    if method == "POST" and path == "/api/analyze":
                        body = self._read_json()
                        cap = int(body.get("weekly_capacity_hours", 40))
                        self._send_json(200, analyze_schedule(body.get("tasks"), weekly_capacity_hours=cap))
                        return
                    if method == "POST" and path == "/api/export-csv":
                        body = self._read_json()
                        tasks = body.get("tasks")
                        data = analyze_schedule(tasks)["tasks"]
                        self._send_text(200, export_schedule_csv_safe(data), "text/csv; charset=utf-8", "schedule-safe.csv")
                        return

                elif tool_name == "cost-estimator":
                    if method == "GET" and path == "/api/templates":
                        self._send_json(
                            200,
                            {
                                "rate_card": DEFAULT_RATE_CARD,
                                "templates": list(PROPOSAL_TEMPLATES.values()),
                                "catalog_items": query_catalog_sample("", ""),
                            },
                        )
                        return
                    if method == "POST" and path == "/api/calculate-proposal":
                        body = self._read_json()
                        self._send_json(200, calculate_proposal(body))
                        return
                    if method == "GET" and path == "/api/proposals":
                        if pg_proposals and user.get("user_id"):
                            rows = pg_proposals.list_proposals(
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            self._send_json(200, {"storage": "postgresql_rls", "proposals": rows})
                        else:
                            self._send_json(200, {"storage": "memory", "proposals": []})
                        return
                    if method == "POST" and path == "/api/proposals":
                        body = self._read_json()
                        calc = calculate_proposal(body)
                        if pg_proposals and user.get("user_id"):
                            saved = pg_proposals.save_proposal(
                                body,
                                calc,
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            self._send_json(201, {"proposal": saved, "calc": calc, "storage": "postgresql_rls"})
                        else:
                            self._send_json(503, {"error": "db_unavailable", "detail": "Durable store not configured."})
                        return
                    if method == "POST" and path == "/api/export-pptx":
                        body = self._read_json()
                        calc = calculate_proposal(body)
                        pptx_bytes = build_proposal_pptx(body, calc)
                        code = "".join(c for c in str(body.get("proposal_code", "EWP-PROP")) if c.isalnum() or c in "-_") or "EWP-PROP"
                        rev = int(body.get("revision") or 1)
                        self._send_bytes(
                            200,
                            pptx_bytes,
                            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                            f"{code}-Rev{rev}.pptx",
                        )
                        return
                    if method == "POST" and path == "/api/export-proposal-csv":
                        body = self._read_json()
                        calc = calculate_proposal(body)
                        code = "".join(c for c in str(body.get("proposal_code", "EWP-PROP")) if c.isalnum() or c in "-_") or "EWP-PROP"
                        self._send_text(200, export_proposal_csv_safe(body, calc), "text/csv; charset=utf-8", f"{code}-BoM.csv")
                        return
                    if method == "GET" and path == "/api/saved":
                        if pg_estimates and user.get("user_id"):
                            rows = pg_estimates.list_estimates(
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            self._send_json(200, {"storage": "postgresql_rls", "estimates": rows})
                        else:
                            self._send_json(200, {"storage": "memory", "estimates": []})
                        return
                    if method == "POST" and path == "/api/save":
                        body = self._read_json()
                        res = calculate_estimate(
                            body.get("items", []),
                            contingency_pct=body.get("contingency_pct", "10"),
                            claimed_total=body.get("claimed_total"),
                        )
                        if pg_estimates and user.get("user_id"):
                            saved = pg_estimates.save_estimate(
                                str(body.get("title", "Saved Synthetic Estimate")),
                                res,
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            self._send_json(201, {"estimate": saved, "storage": "postgresql_rls"})
                        else:
                            self._send_json(503, {"error": "db_unavailable", "detail": "Durable store not configured."})
                        return
                    if method == "POST" and path == "/api/estimate":
                        body = self._read_json()
                        res = calculate_estimate(
                            body.get("items", []),
                            contingency_pct=body.get("contingency_pct", "10"),
                            claimed_total=body.get("claimed_total"),
                        )
                        self._send_json(200, res)
                        return

                elif tool_name == "compliance-assist":
                    if method == "GET" and path == "/api/matrix":
                        if pg_compliance and user.get("user_id"):
                            self._send_json(
                                200,
                                pg_compliance.traceability_matrix(
                                    actor_user_id=str(user["user_id"]),
                                    actor_role=str(user["platform_role"]),
                                ),
                            )
                        else:
                            self._send_json(200, compliance_store.traceability_matrix())
                        return
                    if method == "POST" and path == "/api/intake":
                        body = self._read_json()
                        if pg_compliance and user.get("user_id"):
                            rec = pg_compliance.submit_intake(
                                body,
                                actor_username=str(user["username"]),
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                        else:
                            rec = compliance_store.submit_intake(body, actor_username=user["username"])
                        self._send_json(201, {"record": rec})
                        return
                    if method == "GET" and path == "/api/standards/catalog":
                        self._send_json(
                            200,
                            {
                                "sources": STANDARDS_SOURCES,
                                "iso_cleanrooms": ISO_CLEANROOM_LIMITS,
                                "status_labels": WHO_STATUS_LABELS,
                                "deviation_matrix": DEVIATION_MATRIX,
                                "gamp5_categories": GAMP5_CATEGORIES,
                                "packml_states": [
                                    {"state": k, "kind": v["kind"], "transitions": v["transitions"]}
                                    for k, v in PACKML_STATES.items()
                                ],
                                "synthetic": True,
                            },
                        )
                        return
                    if method == "POST" and path == "/api/standards/gmp/iso":
                        body = self._read_json()
                        self._send_json(200, classify_iso_cleanroom(str(body.get("iso_class", "ISO 5"))))
                        return
                    if method == "POST" and path == "/api/standards/gmp/bud":
                        self._send_json(200, calculate_bud_and_release_tests(self._read_json()))
                        return
                    if method == "POST" and path == "/api/standards/gmp/sampling":
                        self._send_json(200, calculate_sampling_and_labels(self._read_json()))
                        return
                    if method == "POST" and path == "/api/standards/gmp/deviation":
                        self._send_json(200, classify_gmp_deviation(self._read_json()))
                        return
                    if method == "POST" and path == "/api/standards/gmp/generate-sop":
                        self._send_json(200, generate_who_sop_pack(self._read_json()))
                        return
                    if method == "POST" and path == "/api/standards/gamp5/assess":
                        self._send_json(200, assess_gamp5_category(self._read_json()))
                        return
                    if method == "POST" and path == "/api/standards/gamp5/export-csv":
                        assessment = assess_gamp5_category(self._read_json())
                        self._send_text(200, export_gamp5_rtm_csv_safe(assessment), "text/csv; charset=utf-8", "GAMP5-VModel-RTM.csv")
                        return
                    if method == "POST" and path == "/api/standards/isa95/generate":
                        self._send_json(200, build_isa95_model(self._read_json()))
                        return
                    if method == "POST" and path == "/api/standards/isa88/generate":
                        self._send_json(200, build_isa88_recipe(self._read_json()))
                        return
                    if method == "POST" and path == "/api/standards/isa88/packml-step":
                        body = self._read_json()
                        self._send_json(
                            200,
                            step_packml_state(str(body.get("current_state", "Stopped")), str(body.get("command", "reset"))),
                        )
                        return
                    if method == "POST" and path == "/api/standards/export-pack":
                        bundle = build_standards_pack_zip(self._read_json())
                        self._send_bytes(200, bundle, "application/zip", "EWP-Standards-Automation-Pack.zip")
                        return
                    if method == "GET" and path == "/api/standards/artifacts":
                        if pg_artifacts and user.get("user_id"):
                            rows = pg_artifacts.list_artifacts(
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            self._send_json(200, {"storage": "postgresql_rls", "artifacts": rows})
                        else:
                            self._send_json(200, {"storage": "memory", "artifacts": []})
                        return
                    if method == "POST" and path == "/api/standards/artifacts":
                        body = self._read_json()
                        if pg_artifacts and user.get("user_id"):
                            saved = pg_artifacts.save_artifact(
                                body,
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            self._send_json(201, {"artifact": saved, "storage": "postgresql_rls"})
                        else:
                            self._send_json(503, {"error": "db_unavailable", "detail": "Durable store not configured."})
                        return

                elif tool_name == "knowledge-search":
                    if method == "POST" and path == "/api/search":
                        body = self._read_json()
                        results = acl_search_documents(
                            str(body.get("query", "")),
                            role=user["platform_role"],
                            limit=int(body.get("limit", 5)),
                        )
                        self._send_json(200, {"results": results, "role": user["platform_role"], "synthetic": True})
                        return

                elif tool_name == "assistant-ui":
                    if method == "POST" and path == "/api/ask":
                        body = self._read_json()
                        question = str(body.get("question", "")).strip()
                        if not question:
                            raise ValueError("Question is required.")
                        mode = str(body.get("mode", "hybrid")).strip().lower()
                        docs = (
                            call_knowledge_search_internal(knowledge_search_url, internal_key, question, user)
                            if mode in ("hybrid", "company")
                            else []
                        )
                        self._send_json(200, build_hybrid_answer(question, company_docs=docs, mode=mode))
                        return

                elif tool_name == "job-runner":
                    if method == "GET" and path == "/api/jobs":
                        if pg_jobs and user.get("user_id"):
                            hist = pg_jobs.list_runs(
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            storage = "postgresql_rls"
                        else:
                            hist = job_history[:25]
                            storage = "memory"
                        self._send_json(
                            200,
                            {
                                "storage": storage,
                                "allowlist": [
                                    {"job_name": k, "description": v["description"]}
                                    for k, v in ALLOWED_JOBS.items()
                                ],
                                "history": hist,
                            },
                        )
                        return
                    if method == "POST" and path == "/api/run":
                        body = self._read_json()
                        res = run_allowlisted_job(
                            str(body.get("job_name", "")),
                            actor_username=user["username"],
                            actor_role=user["platform_role"],
                        )
                        if pg_jobs and user.get("user_id"):
                            pg_jobs.record_run(
                                res,
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                        else:
                            job_history.insert(0, res)
                        self._send_json(200, res)
                        return

                elif tool_name == "ops-reports":
                    if method == "GET" and path == "/api/equipment":
                        cf = reporting_conn_factory or build_reporting_conn_factory()
                        self._send_json(200, fetch_equipment_reports(cf))
                        return

                elif tool_name == "vm-access-stub":
                    if method == "GET" and path == "/api/entitlement":
                        vm = qs.get("vm", ["ewp-lab-01"])[0]
                        self._send_json(200, evaluate_vm_entitlement(role=user["platform_role"], target_vm=vm))
                        return
                    if method == "POST" and path == "/api/request":
                        body = self._read_json()
                        vm = str(body.get("target_vm", "ewp-lab-01"))
                        res = evaluate_vm_entitlement(role=user["platform_role"], target_vm=vm)
                        self._send_json(200 if res["entitled"] else 403, res)
                        return

                elif tool_name == "timesheet-analytics":
                    if method == "GET" and path == "/api/sample-csv":
                        self._send_text(200, generate_sample_csv(), "text/csv; charset=utf-8", "replicon-sample-synthetic.csv")
                        return
                    if method == "GET" and path == "/api/sample-xlsx":
                        raw_xlsx = build_sample_xlsx_bytes(generate_sample_csv())
                        self._send_bytes(
                            200,
                            raw_xlsx,
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            "replicon-sample-synthetic.xlsx",
                        )
                        return
                    if method == "POST" and path == "/api/import-xlsx":
                        body = self._read_json()
                        b64 = str(body.get("file_base64", ""))
                        if not b64:
                            raise ValueError("Missing file_base64 payload.")
                        raw_xlsx = base64.b64decode(b64)
                        csv_text = xlsx_bytes_to_csv(raw_xlsx)
                        default_region = str(body.get("default_region", "USA"))
                        source_file = str(body.get("source_file", "replicon-import.xlsx"))
                        parsed = parse_replicon_csv(csv_text, default_region=default_region, source_file=source_file)
                        if pg_timesheets and user.get("user_id"):
                            counts = pg_timesheets.import_entries(
                                parsed["entries"],
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            rows = pg_timesheets.list_entries(
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            storage = "postgresql_rls"
                        else:
                            counts = {"inserted": 0, "skipped_duplicates": 0}
                            rows = parsed["entries"]
                            storage = "memory"
                        analytics = compute_utilization_analytics(rows)
                        self._send_json(
                            201,
                            {
                                "storage": storage,
                                "inserted": counts["inserted"],
                                "skipped_duplicates": counts["skipped_duplicates"] + parsed["in_file_duplicates"],
                                "invalid_rows": parsed["invalid_rows"],
                                "analytics": analytics,
                                "entries": rows,
                            },
                        )
                        return
                    if method == "GET" and path == "/api/sample":
                        norm_rows = [normalize_entry(r, source_file="replicon-sample-synthetic.csv") for r in SAMPLE_TIMESHEET_ROWS]
                        analytics = compute_utilization_analytics(norm_rows)
                        self._send_json(200, {"entries": norm_rows, "analytics": analytics, "csv_text": generate_sample_csv(), "category_labels": CATEGORY_LABELS})
                        return
                    if method == "GET" and path == "/api/analytics":
                        region = qs.get("region", [""])[0]
                        week = qs.get("week_start", [""])[0]
                        target = float(qs.get("target_pct", ["78"])[0] or "78")
                        if pg_timesheets and user.get("user_id"):
                            rows = pg_timesheets.list_entries(
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            storage = "postgresql_rls"
                        else:
                            rows = []
                            storage = "memory"
                        analytics = compute_utilization_analytics(rows, region_filter=region, week_filter=week, target_pct=target)
                        self._send_json(200, {"storage": storage, "entries": rows, "analytics": analytics, "category_labels": CATEGORY_LABELS})
                        return
                    if method == "POST" and path == "/api/import-csv":
                        body = self._read_json()
                        csv_text = str(body.get("csv_text", ""))
                        default_region = str(body.get("default_region", "USA"))
                        source_file = str(body.get("source_file", "replicon-import.csv"))
                        parsed = parse_replicon_csv(csv_text, default_region=default_region, source_file=source_file)
                        if pg_timesheets and user.get("user_id"):
                            counts = pg_timesheets.import_entries(
                                parsed["entries"],
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            rows = pg_timesheets.list_entries(
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            storage = "postgresql_rls"
                        else:
                            counts = {"inserted": 0, "skipped_duplicates": 0}
                            rows = parsed["entries"]
                            storage = "memory"
                        analytics = compute_utilization_analytics(rows)
                        self._send_json(
                            201,
                            {
                                "storage": storage,
                                "inserted": counts["inserted"],
                                "skipped_duplicates": counts["skipped_duplicates"] + parsed["in_file_duplicates"],
                                "invalid_rows": parsed["invalid_rows"],
                                "analytics": analytics,
                                "entries": rows,
                            },
                        )
                        return
                    if method == "POST" and path == "/api/import-sample":
                        norm_rows = [normalize_entry(r, source_file="replicon-sample-synthetic.csv") for r in SAMPLE_TIMESHEET_ROWS]
                        if pg_timesheets and user.get("user_id"):
                            counts = pg_timesheets.import_entries(
                                norm_rows,
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            rows = pg_timesheets.list_entries(
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            self._send_json(201, {"storage": "postgresql_rls", **counts, "entries": rows, "analytics": compute_utilization_analytics(rows)})
                        else:
                            self._send_json(503, {"error": "db_unavailable", "detail": "Durable store not configured."})
                        return
                    if method == "POST" and path == "/api/export-csv":
                        body = self._read_json()
                        region = str(body.get("region", ""))
                        week = str(body.get("week_start", ""))
                        if pg_timesheets and user.get("user_id"):
                            rows = pg_timesheets.list_entries(
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                        else:
                            rows = [normalize_entry(r, source_file="replicon-sample-synthetic.csv") for r in SAMPLE_TIMESHEET_ROWS]
                        analytics = compute_utilization_analytics(rows, region_filter=region, week_filter=week)
                        self._send_text(200, export_utilization_csv_safe(rows, analytics), "text/csv; charset=utf-8", "EWP-Utilization-Report.csv")
                        return
                    if method == "POST" and path == "/api/clear":
                        if pg_timesheets and user.get("user_id"):
                            deleted = pg_timesheets.clear_entries(
                                actor_user_id=str(user["user_id"]),
                                actor_role=str(user["platform_role"]),
                            )
                            self._send_json(200, {"deleted": deleted, "analytics": compute_utilization_analytics([])})
                        else:
                            self._send_json(503, {"error": "db_unavailable", "detail": "Durable store not configured."})
                        return

                elif tool_name == "workspace-suite":
                    uid = str(user.get("user_id", ""))
                    role = str(user.get("platform_role", "employee"))
                    uname = str(user.get("username", ""))
                    # 1. Roles & Systems Map
                    if method == "GET" and path == "/api/systems-map":
                        self._send_json(200, {"levels": PURDUE_SYSTEMS_MAP, "synthetic": True})
                        return
                    # 2. Onboarding & Training
                    if method == "GET" and path == "/api/onboarding":
                        if pg_onboarding and uid:
                            self._send_json(200, pg_onboarding.get_state(actor_user_id=uid, actor_role=role))
                        else:
                            self._send_json(200, {"steps": DEFAULT_ONBOARDING_STEPS, "tracks": DEFAULT_TRAINING_TRACKS, "onboarding_pct": 0, "avg_training_pct": 0})
                        return
                    if method == "POST" and path == "/api/onboarding/step":
                        body = self._read_json()
                        if not (pg_onboarding and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        state = pg_onboarding.toggle_step(str(body.get("step_key", "")), bool(body.get("completed", True)), actor_user_id=uid, actor_role=role)
                        self._send_json(200, state)
                        return
                    if method == "POST" and path == "/api/onboarding/training":
                        body = self._read_json()
                        if not (pg_onboarding and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        state = pg_onboarding.update_training(
                            str(body.get("track_key", "")),
                            int(body.get("progress_pct", 0)),
                            body.get("cert_expires_on"),
                            actor_user_id=uid,
                            actor_role=role,
                        )
                        self._send_json(200, state)
                        return
                    # 3. VM Consoles & Manager Approval Queue
                    if method == "GET" and path == "/api/vms":
                        reqs = pg_vm_reqs.list_requests(actor_user_id=uid, actor_role=role) if (pg_vm_reqs and uid) else []
                        self._send_json(200, {"inventory": VM_INVENTORY, "requests": reqs, "can_approve": role in ("app_owner", "platform_admin")})
                        return
                    if method == "POST" and path == "/api/vms/request":
                        body = self._read_json()
                        if not (pg_vm_reqs and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        rec = pg_vm_reqs.create_request(body, actor_user_id=uid, actor_username=uname, actor_role=role)
                        self._send_json(201, {"request": rec})
                        return
                    if method == "POST" and path == "/api/vms/decide":
                        body = self._read_json()
                        if not (pg_vm_reqs and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        rec = pg_vm_reqs.decide_request(
                            str(body.get("request_id", "")),
                            str(body.get("decision", "")),
                            str(body.get("decision_note", "")),
                            actor_user_id=uid,
                            actor_username=uname,
                            actor_role=role,
                        )
                        self._send_json(200, {"request": rec})
                        return
                    # 4. Shared Drive
                    if method == "GET" and path == "/api/drive/files":
                        folder = qs.get("folder", [""])[0]
                        files = pg_drive.list_files(actor_user_id=uid, actor_role=role, folder=folder) if (pg_drive and uid) else []
                        self._send_json(200, {"folders": SHARED_DRIVE_FOLDERS, "files": files})
                        return
                    if method == "GET" and path == "/api/drive/download":
                        fid = qs.get("file_id", [""])[0]
                        if not (pg_drive and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        fobj = pg_drive.get_file(fid, actor_user_id=uid, actor_role=role)
                        self._send_text(200, fobj["content_text"], fobj["content_type"] + "; charset=utf-8", fobj["filename"])
                        return
                    if method == "POST" and path == "/api/drive/upload":
                        body = self._read_json()
                        if not (pg_drive and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        rec = pg_drive.upload_file(body, actor_user_id=uid, actor_username=uname, actor_role=role)
                        self._send_json(201, {"file": rec})
                        return
                    # 5. My Sandbox (strictly owner-only)
                    if method == "GET" and path == "/api/sandbox":
                        items = pg_sandbox.list_items(actor_user_id=uid, actor_role=role) if (pg_sandbox and uid) else []
                        self._send_json(200, {"items": items})
                        return
                    if method == "POST" and path == "/api/sandbox/add":
                        body = self._read_json()
                        if not (pg_sandbox and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        item = pg_sandbox.add_item(body, actor_user_id=uid, actor_role=role)
                        self._send_json(201, {"item": item})
                        return
                    if method == "POST" and path == "/api/sandbox/toggle":
                        body = self._read_json()
                        if not (pg_sandbox and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        pg_sandbox.toggle_item(str(body.get("item_id", "")), bool(body.get("done", True)), actor_user_id=uid, actor_role=role)
                        self._send_json(200, {"ok": True})
                        return
                    if method == "POST" and path == "/api/sandbox/delete":
                        body = self._read_json()
                        if not (pg_sandbox and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        pg_sandbox.delete_item(str(body.get("item_id", "")), actor_user_id=uid, actor_role=role)
                        self._send_json(200, {"ok": True})
                        return
                    # 6. FAT Document & Execution Suite (4 engines, 34 tests, Appendix D)
                    if method == "GET" and path == "/api/fat/catalog":
                        self._send_json(200, {"engines": FAT_ENGINES, "test_count": len(FAT_TEST_LIBRARY)})
                        return
                    if method == "GET" and path == "/api/fat/projects":
                        rows = pg_fat.list_projects(actor_user_id=uid, actor_role=role) if (pg_fat and uid) else []
                        self._send_json(200, {"projects": rows, "engines": FAT_ENGINES})
                        return
                    if method == "POST" and path == "/api/fat/projects":
                        body = self._read_json()
                        if not (pg_fat and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        detail = pg_fat.create_project(body, actor_user_id=uid, actor_username=uname, actor_role=role)
                        self._send_json(201, detail)
                        return
                    if method == "GET" and path == "/api/fat/detail":
                        fid = qs.get("fat_id", [""])[0]
                        if not (pg_fat and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        self._send_json(200, pg_fat.get_detail(fid, actor_user_id=uid, actor_role=role))
                        return
                    if method == "POST" and path == "/api/fat/test":
                        body = self._read_json()
                        if not (pg_fat and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        self._send_json(200, pg_fat.record_test_result(body, actor_user_id=uid, actor_username=uname, actor_role=role))
                        return
                    if method == "POST" and path == "/api/fat/punch":
                        body = self._read_json()
                        if not (pg_fat and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        self._send_json(201, pg_fat.add_punch(body, actor_user_id=uid, actor_username=uname, actor_role=role))
                        return
                    if method == "POST" and path == "/api/fat/punch/status":
                        body = self._read_json()
                        if not (pg_fat and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        self._send_json(200, pg_fat.update_punch_status(body, actor_user_id=uid, actor_username=uname, actor_role=role))
                        return
                    if method == "GET" and path == "/api/fat/export-csv":
                        fid = qs.get("fat_id", [""])[0]
                        if not (pg_fat and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        d = pg_fat.get_detail(fid, actor_user_id=uid, actor_role=role)
                        code = "".join(c for c in d["project"]["project_code"] if c.isalnum() or c in "-_") or "FAT"
                        self._send_text(200, export_fat_csv_safe(d["project"], d["tests"], d["punchlist"]), "text/csv; charset=utf-8", f"{code}-Checksheet.csv")
                        return
                    if method == "GET" and path == "/api/fat/export-md":
                        fid = qs.get("fat_id", [""])[0]
                        if not (pg_fat and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        d = pg_fat.get_detail(fid, actor_user_id=uid, actor_role=role)
                        code = "".join(c for c in d["project"]["project_code"] if c.isalnum() or c in "-_") or "FAT"
                        self._send_text(200, build_fat_report_markdown(d["project"], d["tests"], d["punchlist"]), "text/markdown; charset=utf-8", f"{code}-Report.md")
                        return
                    # 7. App 4: CRM & Commercial Sync
                    if method == "GET" and path == "/api/crm/deals":
                        if not (pg_crm and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        self._send_json(200, pg_crm.list_deals_with_actuals(actor_user_id=uid, actor_role=role))
                        return
                    if method == "POST" and path == "/api/crm/deals":
                        body = self._read_json()
                        if not (pg_crm and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        self._send_json(201, pg_crm.create_deal(body, actor_user_id=uid, actor_username=uname, actor_role=role))
                        return
                    if method == "POST" and path == "/api/crm/stage":
                        body = self._read_json()
                        if not (pg_crm and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        self._send_json(200, pg_crm.update_stage(str(body.get("deal_id", "")), str(body.get("stage", "")), actor_user_id=uid, actor_role=role))
                        return
                    if method == "POST" and path == "/api/crm/promote":
                        body = self._read_json()
                        if not (pg_crm and uid):
                            self._send_json(503, {"error": "db_unavailable"})
                            return
                        res = pg_crm.promote_to_delivery(str(body.get("deal_id", "")), actor_user_id=uid, actor_username=uname, actor_role=role)
                        self._send_json(200, res)
                        return

                self._send_json(404, {"error": "not_found", "detail": "Tool endpoint not found."})
            except PermissionError as exc:
                self._send_json(403, {"error": "forbidden", "detail": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": "bad_request", "detail": str(exc)})
            except Exception:
                self._send_json(500, {"error": "internal_error", "detail": "Tool internal error."})

        def do_GET(self) -> None:  # noqa: N802
            self._dispatch("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._dispatch("POST")

    return ToolHandler


def create_tool_server(
    tool_name: str,
    host: str,
    port: int,
    *,
    internal_key: str | None = None,
    core_verify_url: str | None = None,
    knowledge_search_url: str | None = None,
    verify_fn: Any | None = None,
    reporting_conn_factory: Any | None = None,
) -> ThreadingHTTPServer:
    handler = make_tool_handler(
        tool_name,
        internal_key=internal_key if internal_key is not None else os.environ.get("EWP_INTERNAL_API_KEY", ""),
        core_verify_url=(
            core_verify_url
            if core_verify_url is not None
            else os.environ.get("EWP_CORE_VERIFY_URL", "http://core-api:8000/internal/verify")
        ),
        knowledge_search_url=(
            knowledge_search_url
            if knowledge_search_url is not None
            else os.environ.get("EWP_KNOWLEDGE_SEARCH_URL", "http://knowledge-search:8005")
        ),
        verify_fn=verify_fn,
        reporting_conn_factory=reporting_conn_factory,
    )
    return ThreadingHTTPServer((host, port), handler)


if __name__ == "__main__":
    name = os.environ["TOOL_NAME"]
    bind_host = os.environ.get("TOOL_BIND_HOST", "0.0.0.0")
    bind_port = int(os.environ.get("TOOL_PORT", "8001"))
    srv = create_tool_server(name, bind_host, bind_port)
    print(f"tool {name} listening on {bind_host}:{bind_port}", flush=True)
    srv.serve_forever()
