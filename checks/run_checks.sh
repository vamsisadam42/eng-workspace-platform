#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

python3 - <<'PY'
import json, pathlib, py_compile, re, sys

root = pathlib.Path(".")

# 1. Isolation check: no references to excluded host ports or unrelated projects
scan_files = [
    p for p in root.rglob("*")
    if p.is_file()
    and ".git" not in p.parts
    and "node_modules" not in p.parts
    and ".next" not in p.parts
    and ".env" != p.name
    and ".agents" not in p.parts
    and p.name != "run_checks.sh"
]
forbidden_port_re = re.compile(r"(127\.0\.0\.1|0\.0\.0\.0):1?8080:")
for p in scan_files:
    try:
        txt = p.read_text(encoding="utf-8")
    except Exception:
        continue
    if "mescada" in txt.lower():
        raise SystemExit(f"FAIL: isolation violation in {p}")
    if p.name == "compose.yaml" and forbidden_port_re.search(txt):
        raise SystemExit(f"FAIL: forbidden host port binding in {p}")

# 2. Secret scan: no hardcoded .env secret values inside tracked source files
env_path = root / ".env"
secret_vals = []
if env_path.exists():
    for line in env_path.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip()
            if any(w in k for w in ("PASSWORD", "SECRET", "API_KEY")) and len(v) >= 8:
                secret_vals.append((k, v))
for p in scan_files:
    try:
        txt = p.read_text(encoding="utf-8")
    except Exception:
        continue
    for k, v in secret_vals:
        if v in txt:
            raise SystemExit(f"FAIL: secret value from {k} leaked in {p}")

# 3. Manifest integrity check
manifest = json.loads((root / "platform/manifests/apps.json").read_text(encoding="utf-8"))
apps = manifest["apps"]
slugs = [a["app_slug"] for a in apps]
assert len(slugs) == len(set(slugs)), "Duplicate app_slug"
ks = [a for a in apps if a["app_slug"] == "knowledge-search"][0]
assert ks["gateway_exposed"] is False, "knowledge-search must not be gateway exposed"

nginx_conf = (root / "platform/nginx/default.conf").read_text(encoding="utf-8")
assert "proxy_set_header X-EWP-Internal-Key \"\";" in nginx_conf, "nginx must strip X-EWP-Internal-Key"
assert "location ^~ /tools/knowledge-search" in nginx_conf and "return 404" in nginx_conf, "knowledge-search must return 404 at gateway"
assert "resolver 127.0.0.11" in nginx_conf, "nginx must use dynamic Docker DNS resolver"
assert "limit_req_zone" in nginx_conf and "limit_req zone=ewp_login_limit" in nginx_conf, "nginx must rate-limit login"
assert "proxy_hide_header X-Content-Type-Options;" in nginx_conf, "nginx must deduplicate security headers"

# 4. Unsafe HTML check on web-portal
for p in (root / "web-portal/src").rglob("*.tsx"):
    txt = p.read_text(encoding="utf-8")
    for bad in ("dangerouslySetInnerHTML", "innerHTML", "eval("):
        if bad in txt:
            raise SystemExit(f"FAIL: unsafe pattern {bad} in {p}")

# 5. Python compilation check
py_files = [
    p for p in root.rglob("*.py")
    if "node_modules" not in p.parts and ".next" not in p.parts
]
for p in py_files:
    py_compile.compile(str(p), doraise=True)

print("[PASS] Isolation, secret scan, manifest integrity, unsafe HTML, and Python compilation checks")
PY

PYTHONPATH="$ROOT/core-api:$ROOT" python3 -m unittest discover -s "$ROOT/checks/tests" -v
