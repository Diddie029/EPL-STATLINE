from collections.abc import Mapping
import re
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.user import User

_SENSITIVE_KEYS = (
    "password",
    "token",
    "jwt",
    "secret",
    "authorization",
    "cookie",
    "api_key",
    "credential",
    "private_key",
    "session",
)
_SENSITIVE_ASSIGNMENT = re.compile(
    r"(?i)\b(password|passphrase|jwt|access[_-]?token|refresh[_-]?token|token|"
    r"api[_-]?key|client[_-]?secret|secret|authorization|cookie|private[_-]?key|"
    r"credential)\b\s*[:=]\s*(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
_BEARER_TOKEN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]+=*")
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")


def redact_sensitive_text(value: str) -> str:
    value = _SENSITIVE_ASSIGNMENT.sub(lambda match: f"{match.group(1)}=[REDACTED]", value)
    value = _BEARER_TOKEN.sub("Bearer [REDACTED]", value)
    return _JWT.sub("[REDACTED]", value)


def _redact(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            str(key): "[REDACTED]"
            if any(sensitive in str(key).lower() for sensitive in _SENSITIVE_KEYS)
            else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact(item) for item in value]
    if isinstance(value, str):
        return redact_sensitive_text(value)
    return value


def add_audit_log(
    db: Session,
    *,
    actor: User,
    action: str,
    resource_type: str,
    resource_id: str | None,
    request_id: str | None,
    ip_address: str | None = None,
    outcome: str = "SUCCESS",
    old_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
    reason: str | None = None,
) -> AuditLog:
    log = AuditLog(
        actor_user_id=actor.id,
        actor_role=actor.role.value,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        request_id=(request_id or str(uuid4()))[:64],
        ip_address=ip_address,
        outcome=outcome,
        old_values=_redact(old_values) if old_values is not None else None,
        new_values=_redact(new_values) if new_values is not None else None,
        reason=redact_sensitive_text(reason) if reason is not None else None,
    )
    db.add(log)
    return log
