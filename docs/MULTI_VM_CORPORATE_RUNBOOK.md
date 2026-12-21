# Corporate Multi-VM Deployment Runbook (EWP)

This runbook deploys the isolated **Engineering Workspace Platform** across dedicated corporate VMs with **GitHub Actions CI/CD** (`github.com/vamsisadam42`), **GHCR versioned images**, **TLS 1.3**, **PgBouncer transaction pooling**, and **PostgreSQL 16 FORCE RLS**.

## 1. Topology & VLAN Segmentation

| VM | Suggested Host | Stack File | Env Template | Inbound Firewall Rules |
| :--- | :--- | :--- | :--- | :--- |
| **VM-1** | `ewp-edge-01` | `compose.edge.yaml` | `env/edge.env.example` | `443/tcp` (or `8443/tcp`) from corp LAN/VPN |
| **VM-2** | `ewp-app-01..N` | `compose.app.yaml` | `env/app.env.example` | `3000,8000/tcp` from VM-1; `8000/tcp` from VM-3 |
| **VM-3** | `ewp-tools-01` | `compose.tools.yaml` | `env/tools.env.example` | `8001-8004,8006-8009/tcp` from VM-1 only (`8005` never exposed) |
| **VM-4** | `ewp-db-01` *(separate DB VM)* | Native PG16 + PgBouncer | `env/db.env.example` | `5432,6432/tcp` from VM-2, VM-3, VM-5 only |
| **VM-5** | `ewp-ops-01` | `compose.ops.yaml` | `env/ops.env.example` | `3001,9090/tcp` from admin/dev VLAN only |

## 2. Internal Corporate CA & TLS Certificates

If you do not already have a corporate PKI certificate, create an internal CA once on VM-5 (keep `ca.key` offline/encrypted in Vault):

```bash
openssl genrsa -out ca.key 4096
openssl req -x509 -new -nodes -key ca.key -sha256 -days 1825 \
  -subj "/CN=EWP-Internal-CA" -out ca.crt

# Issue DB cert (SAN must include VM-4 IP/DNS)
openssl genrsa -out db.key 2048
openssl req -new -key db.key -subj "/CN=ewp-db-01" -out db.csr
printf "subjectAltName=DNS:ewp-db-01,IP:10.20.20.40\n" > db.ext
openssl x509 -req -in db.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out db.crt -days 365 -sha256 -extfile db.ext

# Issue Edge cert (SAN must include corporate hostname)
openssl genrsa -out ewp.key 2048
openssl req -new -key ewp.key -subj "/CN=ewp.corp.internal" -out ewp.csr
printf "subjectAltName=DNS:ewp.corp.internal\n" > ewp.ext
openssl x509 -req -in ewp.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out ewp.crt -days 365 -sha256 -extfile ewp.ext
```

## 3. Separate DB VM Setup (VM-4)

1. Install PostgreSQL 16 and PgBouncer on VM-4.
2. Copy `ca.crt`, `db.crt`, `db.key` to `/etc/postgresql/certs/` (`chmod 600 db.key`, owner `postgres:postgres`).
3. Merge [postgresql.conf.snippet](../platform/db/postgresql.conf.snippet) and replace `pg_hba.conf` using [pg_hba.conf.template](../platform/db/pg_hba.conf.template).
4. Configure PgBouncer with [pgbouncer.ini.template](../platform/db/pgbouncer.ini.template) (transaction mode is safe because every EWP RLS adapter uses `set_config(..., true)`).
5. Create `ewp_db` and initialize roles + migrations + RLS verification from VM-5:

```bash
export PGADMIN_URI="postgresql://postgres@10.20.20.40:5432/ewp_db?sslmode=verify-full&sslrootcert=/etc/ewp/certs/ca.crt"
./platform/scripts/init_remote_db.sh
```

6. Set strong unique passwords (from Vault/secret manager) for `ewp_migrator`, `ewp_runtime`, and `ewp_reporting_ro`. Never reuse passwords across roles.

## 4. Deploy App, Tools, Edge & Ops VMs

On each VM, copy the matching `env/*.env.example` to `.env` (`chmod 600`), populate secrets from your secret manager, authenticate to GHCR (`docker login ghcr.io`), and run:

- **VM-2 (`ewp-app-01`):** `docker compose -f compose.app.yaml up -d`
- **VM-3 (`ewp-tools-01`):** `docker compose -f compose.tools.yaml up -d`
- **VM-1 (`ewp-edge-01`):** `docker compose -f compose.edge.yaml up -d`
- **VM-5 (`ewp-ops-01`):** `docker compose -f compose.ops.yaml up -d`

## 5. Multi-Developer Workflow (`github.com/vamsisadam42`)

- **Branch protection on `main`:** require PR review (enforced via `.github/CODEOWNERS`) + passing GitHub Actions CI (`checks`, 22 unit tests, PostgreSQL 16 `verify_rls.sql`, Docker builds, Trivy scan).
- **Local dev:** developers run `compose.yaml` locally with synthetic data only — no dev machine connects to prod DB.
- **Releases:** push a tag `v1.x.y` -> CI builds & publishes immutable images to `ghcr.io/vamsisadam42/ewp-*` -> promote `staging` -> `prod`.
- **Backups & DR:** schedule [backup_ewp.sh](../platform/backup/backup_ewp.sh) daily and verify restorability with [restore_test.sh](../platform/backup/restore_test.sh).
