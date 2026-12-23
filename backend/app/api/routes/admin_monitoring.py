import csv
import io
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import Permission, require_permissions
from app.database.session import engine, get_db
from app.integrations.fpl.client import FPLClient
from app.integrations.football_data.client import FootballDataClient
from app.models.admin_center import RequestLog
from app.models.sync import SyncLog, SyncStatus
from app.models.user import User
from app.tasks import sync_jobs

router = APIRouter(prefix="/admin", tags=["administration", "monitoring"])
_PROCESS_STARTED_AT = time.monotonic()


def _request_filters(
    *,
    search: str | None,
    method: str | None,
    status_code: int | None,
):
    filters = []
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                RequestLog.path.ilike(pattern),
                RequestLog.request_id.ilike(pattern),
            )
        )
    if method:
        filters.append(RequestLog.method == method.upper())
    if status_code is not None:
        filters.append(RequestLog.status_code == status_code)
    return filters


@router.get("/system/health")
def system_health(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.SYSTEM_READ)),
):
    checked_at = datetime.now(timezone.utc)
    database_started = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        database_latency_ms = round((time.perf_counter() - database_started) * 1000, 2)
        database_status = "healthy"
        migration_revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except SQLAlchemyError:
        db.rollback()
        database_latency_ms = None
        database_status = "unavailable"
        migration_revision = None

    cutoff = checked_at - timedelta(minutes=5)
    operations_data_status = "available"
    try:
        request_count = db.scalar(
            select(func.count(RequestLog.id)).where(RequestLog.created_at >= cutoff)
        ) or 0
        error_count = db.scalar(
            select(func.count(RequestLog.id)).where(
                RequestLog.created_at >= cutoff,
                RequestLog.status_code >= 500,
            )
        ) or 0
        average_latency = db.scalar(
            select(func.avg(RequestLog.duration_ms)).where(RequestLog.created_at >= cutoff)
        )
        latest_sync = db.scalar(select(SyncLog).order_by(SyncLog.started_at.desc()))
        latest_success = db.scalar(
            select(SyncLog).where(SyncLog.status == SyncStatus.SUCCESS).order_by(SyncLog.completed_at.desc())
        )
    except SQLAlchemyError:
        db.rollback()
        operations_data_status = "unavailable"
        request_count = None
        error_count = None
        average_latency = None
        latest_sync = None
        latest_success = None
    try:
        database_size_bytes = (
            db.execute(text("SELECT pg_database_size(current_database())")).scalar()
            if db.bind and db.bind.dialect.name == "postgresql"
            else None
        )
    except SQLAlchemyError:
        db.rollback()
        database_size_bytes = None

    pool = engine.pool
    pool_stats = {}
    for metric in ("size", "checkedin", "checkedout", "overflow"):
        getter = getattr(pool, metric, None)
        if callable(getter):
            try:
                pool_stats[metric] = getter()
            except (NotImplementedError, AttributeError):
                pool_stats[metric] = None

    return {
        "checked_at": checked_at,
        "application": {"status": "available", "uptime_seconds": int(time.monotonic() - _PROCESS_STARTED_AT)},
        "database": {
            "status": database_status,
            "response_time_ms": database_latency_ms,
            "size_bytes": database_size_bytes,
            "migration_revision": migration_revision,
            "connection_pool": pool_stats,
        },
        "scheduler": {
            "status": "running" if sync_jobs.scheduler is not None and sync_jobs.scheduler.running else "stopped",
            "jobs": len(sync_jobs.scheduler.get_jobs())
            if sync_jobs.scheduler is not None and sync_jobs.scheduler.running
            else 0,
        },
        "operations_data_status": operations_data_status,
        "requests_last_5m": request_count,
        "errors_last_5m": error_count,
        "error_rate_last_5m": round(error_count / request_count, 4) if request_count else None,
        "average_latency_ms_last_5m": round(float(average_latency), 2) if average_latency is not None else None,
        "latest_sync": (
            {
                "provider": latest_sync.provider,
                "type": latest_sync.synchronization_type,
                "status": latest_sync.status.value,
                "started_at": latest_sync.started_at,
                "completed_at": latest_sync.completed_at,
            }
            if latest_sync is not None
            else None
        ),
        "last_successful_sync_at": latest_success.completed_at if latest_success else None,
        "infrastructure_metrics": {
            "status": "unavailable",
            "reason": "The current deployment does not expose host CPU, memory, or disk metrics.",
        },
    }


@router.get("/system/providers")
def provider_health(
    _: User = Depends(require_permissions(Permission.SYSTEM_READ)),
):
    results = []
    providers = [
        ("fpl", settings.fpl_enabled, True, FPLClient().bootstrap),
        (
            "football_data",
            settings.football_data_enabled,
            bool(settings.football_data_api_key),
            FootballDataClient().competition,
        ),
    ]
    for name, enabled, configured, probe in providers:
        if not enabled:
            results.append({"provider": name, "status": "disabled", "configured": configured})
            continue
        if not configured:
            results.append({"provider": name, "status": "not_configured", "configured": False})
            continue
        started = time.perf_counter()
        try:
            probe()
            results.append(
                {
                    "provider": name,
                    "status": "available",
                    "configured": True,
                    "response_time_ms": round((time.perf_counter() - started) * 1000, 2),
                    "checked_at": datetime.now(timezone.utc),
                    "rate_limit": "not reported by provider",
                }
            )
        except Exception as exc:
            results.append(
                {
                    "provider": name,
                    "status": "unavailable",
                    "configured": True,
                    "error_type": type(exc).__name__,
                    "checked_at": datetime.now(timezone.utc),
                    "rate_limit": "not reported by provider",
                }
            )
    return {"items": results}


@router.get("/requests")
def list_request_logs(
    search: str | None = None,
    method: str | None = None,
    status_code: int | None = Query(None, ge=100, le=599),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.REQUEST_LOG_READ)),
):
    filters = _request_filters(search=search, method=method, status_code=status_code)
    query = select(RequestLog)
    count_query = select(func.count(RequestLog.id))
    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)
    rows = db.scalars(
        query.order_by(RequestLog.created_at.desc(), RequestLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": row.id,
                "request_id": row.request_id,
                "method": row.method,
                "path": row.path,
                "status_code": row.status_code,
                "duration_ms": row.duration_ms,
                "user_id": row.user_id,
                "ip_address": row.ip_address,
                "created_at": row.created_at,
            }
            for row in rows
        ],
        "total": db.scalar(count_query) or 0,
        "page": page,
        "page_size": page_size,
    }


@router.get("/requests/export")
def export_request_logs(
    search: str | None = None,
    method: str | None = None,
    status_code: int | None = Query(None, ge=100, le=599),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.REQUEST_LOG_READ)),
):
    filters = _request_filters(search=search, method=method, status_code=status_code)
    query = select(RequestLog).order_by(RequestLog.created_at.desc()).limit(10000)
    if filters:
        query = query.where(*filters)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["request_id", "method", "path", "status_code", "duration_ms", "user_id", "ip_address", "created_at"]
    )
    for row in db.scalars(query):
        writer.writerow(
            [
                row.request_id,
                row.method,
                row.path,
                row.status_code,
                row.duration_ms,
                row.user_id,
                row.ip_address,
                row.created_at.isoformat(),
            ]
        )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="request-logs.csv"'},
    )
