from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import Permission, require_permissions
from app.database.session import get_db
from app.models.sync import SyncLog
from app.models.user import User
from app.services.audit import add_audit_log
from app.services.admin_operations import create_incident
from app.services.admin_operations import get_platform_setting, set_platform_setting
from app.services.sync_service import SyncService
from app.schemas.admin import SchedulerUpdate
from app.tasks import sync_jobs

router = APIRouter(prefix="/admin/sync", tags=["administration", "synchronization"])
admin_only = require_permissions(Permission.SYNC_RUN)
admin_read = require_permissions(Permission.SYNC_READ)


def run_sync(
    db: Session,
    operation: Callable[[SyncService], SyncLog],
    *,
    actor: User,
    request: Request,
    action: str,
) -> dict[str, int | str | None]:
    log = operation(SyncService(db, initiated_by_user_id=actor.id))
    add_audit_log(
        db,
        actor=actor,
        action=f"admin.sync.{action}",
        resource_type="synchronization",
        resource_id=str(log.id),
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        outcome=log.status.value,
        new_values={"status": log.status.value, "provider": log.provider},
    )
    if log.status.value != "SUCCESS":
        severity = "ERROR" if log.status.value == "FAILED" else "WARNING"
        create_incident(
            db,
            title=f"Synchronization {log.status.value.lower()}: {log.provider}/{log.synchronization_type}",
            description=(
                f"Manual synchronization run {log.id} returned {log.status.value}. "
                "Review synchronization history for sanitized error details."
            ),
            severity=severity,
            source="synchronization",
        )
    db.commit()
    return {
        "id": log.id,
        "provider": log.provider,
        "synchronization_type": log.synchronization_type,
        "status": log.status.value,
        "records_fetched": log.records_fetched,
        "records_inserted": log.records_inserted,
        "records_updated": log.records_updated,
        "records_skipped": log.records_skipped,
        "error_details": log.error_details,
    }


def sync_outcome(logs: list[SyncLog]) -> str:
    statuses = {log.status.value for log in logs}
    if "FAILED" in statuses:
        return "FAILED"
    if "PARTIAL_SUCCESS" in statuses:
        return "PARTIAL_SUCCESS"
    return "SUCCESS"


@router.post("/full")
def sync_full(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_only),
):
    logs = SyncService(db, initiated_by_user_id=current_user.id).sync_full()
    add_audit_log(
        db,
        actor=current_user,
        action="admin.sync.full",
        resource_type="synchronization",
        resource_id=None,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        outcome=sync_outcome(logs),
        new_values={
            "runs": [
                {"id": log.id, "provider": log.provider, "status": log.status.value}
                for log in logs
            ]
        },
    )
    for log in logs:
        if log.status.value != "SUCCESS":
            severity = "ERROR" if log.status.value == "FAILED" else "WARNING"
            create_incident(
                db,
                title=f"Synchronization {log.status.value.lower()}: {log.provider}/{log.synchronization_type}",
                description=(
                    f"Manual synchronization run {log.id} returned {log.status.value}. "
                    "Review synchronization history for sanitized error details."
                ),
                severity=severity,
                source="synchronization",
            )
    db.commit()
    return {"logs": [{"id": log.id, "provider": log.provider, "status": log.status.value} for log in logs]}


@router.post("/clubs")
def sync_clubs(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_only),
):
    return run_sync(
        db,
        lambda service: service.sync_clubs(),
        actor=current_user,
        request=request,
        action="clubs",
    )


@router.post("/players")
def sync_players(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_only),
):
    return run_sync(
        db,
        lambda service: service.sync_players(),
        actor=current_user,
        request=request,
        action="players",
    )


@router.post("/fixtures")
def sync_fixtures(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_only),
):
    return run_sync(
        db,
        lambda service: service.sync_fixtures(),
        actor=current_user,
        request=request,
        action="fixtures",
    )


@router.post("/gameweeks")
def sync_gameweeks(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_only),
):
    return run_sync(
        db,
        lambda service: service.sync_gameweeks(),
        actor=current_user,
        request=request,
        action="gameweeks",
    )


@router.post("/fpl")
def sync_fpl(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_only),
):
    return run_sync(
        db,
        lambda service: service.sync_fpl(),
        actor=current_user,
        request=request,
        action="fpl",
    )


@router.post("/managers")
def sync_managers(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_only),
):
    return run_sync(
        db,
        lambda service: service.sync_managers(),
        actor=current_user,
        request=request,
        action="managers",
    )


@router.post("/gameweek-points/{gameweek_id}")
def sync_gameweek_points(
    gameweek_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_only),
):
    return run_sync(
        db,
        lambda service: service.sync_gameweek_points(gameweek_id),
        actor=current_user,
        request=request,
        action=f"gameweek-points.{gameweek_id}",
    )


@router.get("/history")
def sync_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(admin_read),
):
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    total = db.query(SyncLog).count()
    rows = db.scalars(
        select(SyncLog).order_by(SyncLog.started_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": row.id,
                "provider": row.provider,
                "synchronization_type": row.synchronization_type,
                "status": row.status.value,
                "started_at": row.started_at,
                "completed_at": row.completed_at,
                "records_fetched": row.records_fetched,
                "records_inserted": row.records_inserted,
                "records_updated": row.records_updated,
                "records_skipped": row.records_skipped,
                "error_details": row.error_details,
                "initiated_by_user_id": row.initiated_by_user_id,
                "duration_ms": (
                    int((row.completed_at - row.started_at).total_seconds() * 1000)
                    if row.completed_at is not None
                    else None
                ),
            }
            for row in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/status")
def sync_status(db: Session = Depends(get_db), _: User = Depends(admin_read)):
    rows = db.scalars(select(SyncLog).order_by(SyncLog.started_at.desc()).limit(20)).all()
    return {
        "providers": {
            "fpl": {"enabled": settings.fpl_enabled, "base_url": settings.fpl_base_url},
            "football_data": {
                "enabled": settings.football_data_enabled,
                "base_url": settings.football_data_base_url,
            },
        },
        "latest": [
            {
                "id": row.id,
                "provider": row.provider,
                "status": row.status.value,
                "started_at": row.started_at,
            }
            for row in rows
        ],
    }


@router.get("/scheduler")
def scheduler_status(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.SCHEDULER_READ)),
):
    enabled = get_platform_setting(db, "sync_scheduler_enabled", settings.sync_enabled)
    interval = get_platform_setting(db, "sync_interval_minutes", settings.sync_interval_minutes)
    jobs = []
    if sync_jobs.scheduler is not None and sync_jobs.scheduler.running:
        jobs = [
            {
                "id": job.id,
                "next_run_time": job.next_run_time,
                "trigger": str(job.trigger),
                "max_instances": getattr(job, "max_instances", 1),
            }
            for job in sync_jobs.scheduler.get_jobs()
        ]
    return {
        "enabled": bool(enabled and settings.sync_enabled),
        "environment_allows_scheduler": settings.sync_enabled,
        "interval_minutes": interval,
        "process_local": True,
        "status": "running" if sync_jobs.scheduler is not None and sync_jobs.scheduler.running else "stopped",
        "jobs": jobs,
    }


@router.patch("/scheduler")
def update_scheduler(
    payload: SchedulerUpdate,
    request: Request,
    current_user: User = Depends(require_permissions(Permission.SCHEDULER_MANAGE)),
    db: Session = Depends(get_db),
):
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide scheduler settings to update")
    old_values = {
        "enabled": get_platform_setting(db, "sync_scheduler_enabled", settings.sync_enabled),
        "interval_minutes": get_platform_setting(db, "sync_interval_minutes", settings.sync_interval_minutes),
    }
    new_enabled = changes.get("enabled", old_values["enabled"])
    new_interval = changes.get("interval_minutes", old_values["interval_minutes"])
    if new_enabled and not settings.sync_enabled:
        raise HTTPException(
            status_code=409,
            detail="Synchronization is disabled by the deployment environment",
        )
    set_platform_setting(db, "sync_scheduler_enabled", new_enabled, current_user)
    set_platform_setting(db, "sync_interval_minutes", new_interval, current_user)
    add_audit_log(
        db,
        actor=current_user,
        action="admin.scheduler.update",
        resource_type="scheduler",
        resource_id="sync",
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        old_values=old_values,
        new_values={"enabled": new_enabled, "interval_minutes": new_interval},
    )
    db.commit()
    sync_jobs.configure_sync_scheduler(enabled=new_enabled, interval_minutes=new_interval)
    return {
        "enabled": bool(new_enabled and settings.sync_enabled),
        "interval_minutes": new_interval,
        "status": "running" if sync_jobs.scheduler is not None and sync_jobs.scheduler.running else "stopped",
    }


@router.post("/history/{sync_log_id}/retry")
def retry_failed_sync(
    sync_log_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_only),
):
    original = db.get(SyncLog, sync_log_id)
    if original is None:
        raise HTTPException(status_code=404, detail="Synchronization run not found")
    if original.status.value not in {"FAILED", "PARTIAL_SUCCESS"}:
        raise HTTPException(status_code=409, detail="Only failed or partial runs can be retried")
    operations = {
        "clubs": lambda service: service.sync_clubs(),
        "players": lambda service: service.sync_players(),
        "fixtures": lambda service: service.sync_fixtures(),
        "gameweeks": lambda service: service.sync_gameweeks(),
        "fpl": lambda service: service.sync_fpl(),
        "managers": lambda service: service.sync_managers(),
    }
    operation = operations.get(original.synchronization_type)
    action = original.synchronization_type
    if operation is None and original.synchronization_type.startswith("gameweek-points:"):
        try:
            gameweek_id = int(original.synchronization_type.split(":", 1)[1])
        except ValueError as exc:
            raise HTTPException(status_code=409, detail="This synchronization type cannot be retried") from exc
        operation = lambda service: service.sync_gameweek_points(gameweek_id)
        action = f"gameweek-points.{gameweek_id}"
    if operation is None:
        raise HTTPException(status_code=409, detail="This synchronization type cannot be retried")
    return run_sync(
        db,
        operation,
        actor=current_user,
        request=request,
        action=f"retry.{sync_log_id}.{action}",
    )
