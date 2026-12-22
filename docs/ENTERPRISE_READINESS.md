# Enterprise Production Cutover Checklist

This document summarizes how to promote **EWP Hub (`v4.0.0`)** from the isolated local loopback VM to a multi-VM corporate deployment.

## 1. Separate PostgreSQL 16 DB VM
1. Provision a dedicated Ubuntu 24.04 DB VM on a private VLAN (`10.20.20.40`).
2. Run `platform/scripts/init_remote_db.sh` to create roles (`ewp_migrator`, `ewp_runtime`, `ewp_reporting_ro`) and apply migrations `0001` through `0009`.
3. Configure `platform/db/postgresql.conf.snippet`, `pg_hba.conf.template`, and `pgbouncer.ini.template` (transaction pooling mode is safe because all FORCE RLS stores use `set_config(..., true)`).
4. Run `platform/scripts/verify_external_db.sh` to confirm TLS, `FORCE RLS`, and role isolation.
5. Schedule automated encrypted dumps via `platform/backup/install_cron.sh`.

## 2. Corporate SSO / OIDC (Authentik or Microsoft Entra ID)
- Configure an OIDC Confidential Client with redirect URI `https://ewp.corp.internal/api/v1/auth/oidc/callback`.
- Map directory groups to `employee`, `app_owner`, and `platform_admin`.
- Keep local `scrypt` admin break-glass account strictly disabled unless needed.
- Set `EWP_COOKIE_SECURE=true`, `EWP_ALLOWED_ORIGINS=https://ewp.corp.internal`, and `EWP_ALLOWED_HOSTS=ewp.corp.internal`.

## 3. Edge TLS Termination & Rate Limiting
- Switch gateway config to `platform/nginx/tls.conf` with internal CA or ACME certificates.
- Keep `X-EWP-Internal-Key` stripping, `/internal/` 403 block, `/tools/knowledge-search` 404 block, and login rate-limiting enabled.

## 4. Enterprise AI Synthesis Plug-in
- Today `assistant-ui` runs **Hybrid Search** (ACL-filtered company docs + Hub app data + DuckDuckGo/Wikipedia live web search) with zero API keys and automatic secret-query blocking.
- To add full LLM summarization, deploy a private **Ollama / vLLM** endpoint on an internal GPU node or configure an approved enterprise API key behind `assistant-ui`, passing ONLY the already-ACL-filtered citations as grounded context.

## 5. Secrets & Vault
- Replace `.env` files on production hosts with Vault / SOPS injection.
- Never store real credentials inside `My Sandbox` — use the `vault_label` metadata pointers linked to your corporate password manager (Bitwarden / Vaultwarden / CyberArk).
