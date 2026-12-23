import logging
from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.admin_center import PlatformSetting
from app.services.sync_service import SyncService

logger = logging.getLogger("epl_statline.scheduler")
scheduler: BackgroundScheduler | None = None
_scheduler_enabled = settings.sync_enabled
_scheduler_interval_minutes = settings.sync_interval_minutes


def scheduled_incremental_sync() -> None:
    db = SessionLocal()
    try:
        service = SyncService(db)
        if settings.football_data_enabled and settings.football_data_api_key:
            service.sync_football_league()
        if settings.fpl_enabled:
            service.sync_clubs()
            service.sync_gameweeks()
            service.sync_players()
            service.sync_fixtures()
        elif settings.football_data_enabled and settings.football_data_api_key:
            service.sync_clubs()
    finally:
        db.close()


def start_sync_scheduler() -> None:
    global scheduler, _scheduler_enabled, _scheduler_interval_minutes
    if not settings.sync_enabled:
        _scheduler_enabled = False
        return
    try:
        with SessionLocal() as db:
            enabled_setting = db.get(PlatformSetting, "sync_scheduler_enabled")
            interval_setting = db.get(PlatformSetting, "sync_interval_minutes")
        _scheduler_enabled = (
            bool(enabled_setting.value) if enabled_setting is not None else settings.sync_enabled
        )
        _scheduler_interval_minutes = (
            int(interval_setting.value)
            if interval_setting is not None
            else settings.sync_interval_minutes
        )
    except SQLAlchemyError:
        logger.exception("Could not load persisted scheduler configuration; using environment settings")
        _scheduler_enabled = settings.sync_enabled
        _scheduler_interval_minutes = settings.sync_interval_minutes
    if not _scheduler_enabled:
        return
    if scheduler is not None and scheduler.running:
        return
    scheduler = BackgroundScheduler()
    if settings.fpl_enabled or (settings.football_data_enabled and settings.football_data_api_key):
        scheduler.add_job(
            scheduled_incremental_sync,
            "date",
            run_date=datetime.now(timezone.utc),
            id="epl-statline-initial-sync",
            replace_existing=True,
        )
    scheduler.add_job(
        scheduled_incremental_sync,
        "interval",
        minutes=max(_scheduler_interval_minutes, 15),
        id="epl-statline-incremental-sync",
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    scheduler.start()
    logger.info("Synchronization scheduler started")


def configure_sync_scheduler(*, enabled: bool, interval_minutes: int) -> None:
    global _scheduler_enabled, _scheduler_interval_minutes
    _scheduler_enabled = enabled
    _scheduler_interval_minutes = max(interval_minutes, 15)
    if not enabled:
        stop_sync_scheduler()
        return
    if scheduler is None or not scheduler.running:
        start_sync_scheduler()
        return
    scheduler.reschedule_job(
        "epl-statline-incremental-sync",
        trigger="interval",
        minutes=_scheduler_interval_minutes,
    )


def stop_sync_scheduler() -> None:
    global scheduler
    if scheduler is not None and scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Synchronization scheduler stopped")
