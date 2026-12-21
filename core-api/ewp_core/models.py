"""Domain constants, exceptions, and validation helpers."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

VALID_ROLES = {"employee", "app_owner", "platform_admin"}
VALID_TASK_STATUSES = {"todo", "in_progress", "done", "blocked"}
VALID_DRAFT_KINDS = {"estimate", "schedule", "compliance_note", "general"}
VALID_DISPOSITIONS = {"accepted", "changes_requested", "rejected", "comment"}


class CoreError(Exception):
    status_code: int = 400
    code: str = "bad_request"

    def __init__(self, message: str, *, status_code: int | None = None, code: str | None = None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code


class AuthError(CoreError):
    status_code = 401
    code = "unauthorized"


class ForbiddenError(CoreError):
    status_code = 403
    code = "forbidden"


class NotFoundError(CoreError):
    status_code = 404
    code = "not_found"


class ConflictError(CoreError):
    status_code = 409
    code = "conflict"


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    username: str
    display_name: str
    platform_role: str
    session_id: str
    csrf_token: str

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "user_id": self.user_id,
            "username": self.username,
            "display_name": self.display_name,
            "platform_role": self.platform_role,
        }


def validate_uuid(raw: str, label: str = "id") -> str:
    try:
        return str(uuid.UUID(str(raw)))
    except (ValueError, TypeError) as exc:
        raise CoreError(f"Invalid {label}.", status_code=400, code="invalid_id") from exc


def validate_non_empty_str(raw: Any, label: str, max_len: int = 200) -> str:
    if not isinstance(raw, str):
        raise CoreError(f"{label} must be a string.")
    text = raw.strip()
    if not text:
        raise CoreError(f"{label} is required.")
    if len(text) > max_len:
        raise CoreError(f"{label} exceeds maximum length of {max_len}.")
    return text


def validate_task_status(status: Any) -> str:
    if not isinstance(status, str) or status not in VALID_TASK_STATUSES:
        raise CoreError(f"Invalid status. Must be one of: {sorted(VALID_TASK_STATUSES)}.")
    return status


def validate_progress_pct(val: Any) -> int:
    if isinstance(val, bool):
        raise CoreError("progress_pct must be an integer between 0 and 100.")
    try:
        pct = int(val)
    except (ValueError, TypeError) as exc:
        raise CoreError("progress_pct must be an integer between 0 and 100.") from exc
    if pct < 0 or pct > 100:
        raise CoreError("progress_pct must be between 0 and 100.")
    return pct


def validate_draft_kind(kind: Any) -> str:
    if not isinstance(kind, str) or kind not in VALID_DRAFT_KINDS:
        raise CoreError(f"Invalid draft kind. Must be one of: {sorted(VALID_DRAFT_KINDS)}.")
    return kind


def validate_disposition(disposition: Any) -> str:
    if not isinstance(disposition, str) or disposition not in VALID_DISPOSITIONS:
        raise CoreError(f"Invalid disposition. Must be one of: {sorted(VALID_DISPOSITIONS)}.")
    return disposition
