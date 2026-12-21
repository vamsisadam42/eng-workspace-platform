# Engineering Workspace Platform (`ewp`)

Isolated, corporate-ready internal engineering workspace platform built with:

- **`core-api/`** — FastAPI (+ stdlib fallback) with `scrypt` password hashing, SHA-256 hashed server-side sessions, CSRF/Origin/Host enforcement, owner-only private tasks & drafts, immutable SHA-256 review snapshots, immediate revocation, sanitized admin-only audit logs, and PostgreSQL 16 `FORCE RLS` via transaction-local `set_config('app.current_user_id', ..., true)` / `set_config('app.current_role', ..., true)`.
- **`web-portal/`** — Next.js `15.5.31` / React 19 / TypeScript portal (`output: "standalone"`) with grouped sidebar and role-filtered catalog.
- **`tools/`** — 9 isolated non-root (`10001:10001`), read-only microservices (`catalog-sample`, `schedule-hub`, `cost-estimator`, `compliance-assist` on PostgreSQL RLS, private `knowledge-search` with no gateway route, `assistant-ui`, `job-runner` on PostgreSQL RLS, `ops-reports` on `ewp_reporting_ro`, `vm-access-stub`).
- **`platform/`** — Nginx loopback gateway (`127.0.0.1:19080`), TLS 1.3 multi-VM edge template, PostgreSQL 16 + PgBouncer configs, backup/restore verification scripts, remote DB initializer, and Prometheus/Grafana/Loki ops starter.
- **`.github/`** — GitHub Actions CI/CD workflow (checks, 22 tests, PostgreSQL 16 `verify_rls.sql`, GHCR publish) and `CODEOWNERS`.

## Quick Start (Local Isolated Dev — Synthetic Data Only)

```bash
cp env/app.env.example .env   # or generate local random keys (never commit .env)
./checks/run_checks.sh
docker compose -f compose.yaml up -d --build
curl -s http://127.0.0.1:19080/health
curl -s http://127.0.0.1:19080/api/v1/health
```

See [docs/MULTI_VM_CORPORATE_RUNBOOK.md](docs/MULTI_VM_CORPORATE_RUNBOOK.md) for the 5-VM corporate deployment architecture (Edge, App, Tools, dedicated DB VM, Ops/CI-CD).

> **Security:** Never commit `.env`, database backups (`platform/backup/archives/`), or real credentials. All seeded data is synthetic.
