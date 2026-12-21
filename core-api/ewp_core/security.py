"""Security primitives for Engineering Workspace Platform core-api.

Covers scrypt password hashing, SHA-256 hashed server-side session tokens,
CSRF tokens, strict Origin/Host checks, audit sanitization, and canonical hashing.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from typing import Any
from urllib.parse import urlparse

SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
SCRYPT_PREFIX = "scrypt"

FORBIDDEN_AUDIT_KEYS = {
    "password",
    "password_hash",
    "token",
    "session_token",
    "token_sha256",
    "csrf_token",
    "secret",
    "api_key",
    "internal_key",
    "x-ewp-internal-key",
    "authorization",
    "cookie",
    "set-cookie",
    "private_notes",
    "frozen_body_json",
    "body_json",
    "notes",
    "raw_token",
    "dsn",
    "db_password",
}


def hash_password(password: str, *, salt: bytes | None = None) -> str:
    """Return a versioned scrypt hash string safe for storage."""
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    use_salt = salt if salt is not None else secrets.token_bytes(16)
    dk = hashlib.scrypt(
        password.encode("utf-8"),
        salt=use_salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    salt_b64 = base64.urlsafe_b64encode(use_salt).decode("ascii")
    dk_b64 = base64.urlsafe_b64encode(dk).decode("ascii")
    return f"{SCRYPT_PREFIX}${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt_b64}${dk_b64}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored scrypt hash using constant-time comparison."""
    if not password or not stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 6 or parts[0] != SCRYPT_PREFIX:
        return False
    try:
        n = int(parts[1])
        r = int(parts[2])
        p = int(parts[3])
        salt = base64.urlsafe_b64decode(parts[4].encode("ascii"))
        expected = base64.urlsafe_b64decode(parts[5].encode("ascii"))
    except (ValueError, TypeError):
        return False
    # Clamp sanity bounds against corrupted records
    if n < 1024 or n > 1048576 or r < 1 or r > 64 or p < 1 or p > 16:
        return False
    try:
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=len(expected),
        )
    except ValueError:
        return False
    return hmac.compare_digest(actual, expected)


def generate_session_token() -> str:
    """Generate a high-entropy opaque session token."""
    return secrets.token_urlsafe(32)


def hash_session_token(raw_token: str) -> str:
    """Return the hex SHA-256 digest of a raw session token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generate a CSRF token bound to a server-side session."""
    return secrets.token_urlsafe(24)


def constant_time_equals(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def canonical_json_sha256(payload: Any) -> str:
    """Compute a deterministic SHA-256 digest over canonical JSON."""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def sanitize_audit_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Strip sensitive keys and bound value sizes before writing audit metadata."""
    if not metadata or not isinstance(metadata, dict):
        return {}
    clean: dict[str, Any] = {}
    for key, value in metadata.items():
        if not isinstance(key, str):
            continue
        low = key.lower().strip()
        if low in FORBIDDEN_AUDIT_KEYS or any(
            frag in low for frag in ("password", "secret", "token", "cookie", "authorization", "api_key", "private_note")
        ):
            clean[key] = "[REDACTED]"
            continue
        if isinstance(value, dict):
            clean[key] = sanitize_audit_metadata(value)
        elif isinstance(value, list):
            clean[key] = [
                sanitize_audit_metadata(item) if isinstance(item, dict) else _safe_scalar(item)
                for item in value[:20]
            ]
        else:
            clean[key] = _safe_scalar(value)
    return clean


def _safe_scalar(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    text = str(value)
    if len(text) > 256:
        return text[:256] + "..."
    return text


def is_host_allowed(host_header: str | None, allowed_hosts: set[str]) -> bool:
    if not host_header:
        return False
    normalized = host_header.strip().lower()
    if normalized in allowed_hosts:
        return True
    # Also permit matching hostname without port if hostname itself is listed explicitly
    host_only = normalized.split(":", 1)[0]
    return host_only in allowed_hosts and normalized.replace(host_only, "").lstrip(":").isdigit() is False


def is_origin_allowed(origin_header: str | None, allowed_origins: set[str], host_header: str | None = None) -> bool:
    """Validate Origin header for mutating browser requests.

    If Origin is present, it must match an explicitly allowlisted origin
    (or match the exact scheme/host when same-origin loopback is configured).
    """
    if not origin_header:
        return False
    cleaned = origin_header.strip().rstrip("/").lower()
    if cleaned in allowed_origins:
        return True
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    return f"{parsed.scheme}://{parsed.netloc}" in allowed_origins


def parse_csv_env(raw: str | None, default: list[str]) -> set[str]:
    if not raw:
        return {item.strip().lower().rstrip("/") for item in default if item.strip()}
    return {item.strip().lower().rstrip("/") for item in raw.split(",") if item.strip()}
