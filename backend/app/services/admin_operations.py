from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.admin_center import (
    FeatureFlag,
    Incident,
    Notification,
    PlatformSetting,
    SecurityEvent,
)
from app.models.user import User, UserRole

FEATURE_FLAGS = {
    "fpl_optimizer": ("Enable the FPL squad optimizer", True),
    "fpl_scout": ("Enable FPL scout picks", True),
}

SETTING_DESCRIPTIONS = {
    "registration_enabled": "Allow new account registration",
    "maintenance_mode": "Place non-administrative platform routes in maintenance mode",
    "sync_interval_minutes": "Scheduler interval in minutes (15-1440)",
    "sync_scheduler_enabled": "Enable the local APScheduler synchronization worker",
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def get_platform_setting(db: Session, key: str, default: Any) -> Any:
    row = db.get(PlatformSetting, key)
    return row.value if row is not None else default


def set_platform_setting(db: Session, key: str, value: Any, actor: User) -> Any:
    row = db.get(PlatformSetting, key)
    old_value = row.value if row is not None else None
    if row is None:
        row = PlatformSetting(
            key=key,
            value=value,
            description=SETTING_DESCRIPTIONS[key],
            updated_by_user_id=actor.id,
        )
        db.add(row)
    else:
        row.value = value
        row.updated_by_user_id = actor.id
        row.updated_at = utc_now()
    return old_value


def get_feature_flag(db: Session, key: str) -> bool:
    row = db.get(FeatureFlag, key)
    return row.enabled if row is not None else FEATURE_FLAGS[key][1]


def record_security_event(
    db: Session,
    *,
    event_type: str,
    success: bool,
    request_id: str,
    ip_address: str | None,
    user_id: int | None = None,
    details: dict[str, Any] | None = None,
) -> SecurityEvent:
    event = SecurityEvent(
        user_id=user_id,
        event_type=event_type,
        success=success,
        request_id=request_id,
        ip_address=ip_address,
        details=details,
    )
    db.add(event)
    return event


def create_incident(
    db: Session,
    *,
    title: str,
    description: str,
    severity: str,
    source: str,
) -> Incident:
    existing = db.scalar(
        select(Incident)
        .where(
            Incident.title == title,
            Incident.source == source,
            Incident.status != "RESOLVED",
        )
        .order_by(Incident.created_at.desc())
    )
    if existing is not None:
        return existing
    incident = Incident(
        title=title,
        description=description,
        severity=severity,
        source=source,
    )
    db.add(incident)
    db.flush()
    for admin in db.scalars(
        select(User).where(
            User.is_active.is_(True),
            User.role.in_((UserRole.ADMIN, UserRole.SUPER_ADMIN)),
        )
    ):
        db.add(
            Notification(
                recipient_user_id=admin.id,
                title=title,
                body=description,
                severity=severity,
                link="/admin/incidents",
            )
        )
    return incident
