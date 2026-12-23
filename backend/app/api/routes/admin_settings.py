from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import Permission, require_permissions
from app.database.session import get_db
from app.models.admin_center import FeatureFlag, PlatformSetting
from app.models.user import User
from app.schemas.admin import FeatureFlagUpdate, PlatformSettingUpdate
from app.services.admin_operations import (
    FEATURE_FLAGS,
    SETTING_DESCRIPTIONS,
    get_platform_setting,
    set_platform_setting,
)
from app.services.audit import add_audit_log
from app.tasks.sync_jobs import configure_sync_scheduler

router = APIRouter(prefix="/admin", tags=["administration", "platform settings"])


@router.get("/settings")
def read_settings(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.SETTINGS_READ)),
):
    stored = {row.key: row for row in db.scalars(select(PlatformSetting)).all()}
    return {
        "items": [
            {
                "key": key,
                "value": get_platform_setting(
                    db,
                    key,
                    {
                        "registration_enabled": True,
                        "maintenance_mode": False,
                        "sync_interval_minutes": settings.sync_interval_minutes,
                        "sync_scheduler_enabled": settings.sync_enabled,
                    }[key],
                ),
                "description": description,
                "updated_at": stored[key].updated_at if key in stored else None,
            }
            for key, description in SETTING_DESCRIPTIONS.items()
        ]
    }


@router.patch("/settings")
def update_settings(
    payload: PlatformSettingUpdate,
    request: Request,
    current_user: User = Depends(require_permissions(Permission.SETTINGS_MANAGE)),
    db: Session = Depends(get_db),
):
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide at least one setting to update")
    effective_scheduler_enabled = changes.get(
        "sync_scheduler_enabled",
        get_platform_setting(db, "sync_scheduler_enabled", settings.sync_enabled),
    )
    if effective_scheduler_enabled and not settings.sync_enabled:
        raise HTTPException(
            status_code=409,
            detail="Synchronization is disabled by the deployment environment",
        )

    old_values = {}
    for key, value in changes.items():
        old_values[key] = set_platform_setting(db, key, value, current_user)
    new_values = changes
    add_audit_log(
        db,
        actor=current_user,
        action="admin.settings.update",
        resource_type="platform_settings",
        resource_id=None,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        old_values=old_values,
        new_values=new_values,
    )
    db.commit()
    if "maintenance_mode" in changes:
        request.app.state.maintenance_mode = changes["maintenance_mode"]
    if "sync_interval_minutes" in changes or "sync_scheduler_enabled" in changes:
        enabled = get_platform_setting(db, "sync_scheduler_enabled", settings.sync_enabled)
        interval = get_platform_setting(db, "sync_interval_minutes", settings.sync_interval_minutes)
        configure_sync_scheduler(
            enabled=bool(enabled),
            interval_minutes=interval,
        )
    return {"updated": changes}


@router.get("/feature-flags")
def list_feature_flags(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.FEATURE_FLAGS_READ)),
):
    rows = {row.key: row for row in db.scalars(select(FeatureFlag)).all()}
    return {
        "items": [
            {
                "key": key,
                "enabled": rows[key].enabled if key in rows else default,
                "description": description,
                "updated_at": rows[key].updated_at if key in rows else None,
            }
            for key, (description, default) in FEATURE_FLAGS.items()
        ]
    }


@router.patch("/feature-flags/{key}")
def update_feature_flag(
    key: str,
    payload: FeatureFlagUpdate,
    request: Request,
    current_user: User = Depends(require_permissions(Permission.FEATURE_FLAGS_MANAGE)),
    db: Session = Depends(get_db),
):
    if key not in FEATURE_FLAGS:
        raise HTTPException(status_code=404, detail="Feature flag not found")
    row = db.get(FeatureFlag, key)
    previous_value = row.enabled if row is not None else FEATURE_FLAGS[key][1]
    if row is None:
        row = FeatureFlag(
            key=key,
            enabled=payload.enabled,
            description=FEATURE_FLAGS[key][0],
            updated_by_user_id=current_user.id,
        )
        db.add(row)
    else:
        row.enabled = payload.enabled
        row.updated_by_user_id = current_user.id
        row.updated_at = datetime.now(timezone.utc)
    add_audit_log(
        db,
        actor=current_user,
        action="admin.feature_flag.update",
        resource_type="feature_flag",
        resource_id=key,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        old_values={"enabled": previous_value},
        new_values={"enabled": payload.enabled},
    )
    db.commit()
    return {"key": key, "enabled": payload.enabled}
