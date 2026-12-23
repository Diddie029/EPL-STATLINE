import csv
import io
from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_active_user
from app.core.permissions import Permission, require_permissions
from app.database.session import get_db
from app.models.admin_center import UsageEvent
from app.models.user import User
from app.schemas.admin import UsageEventCreate

router = APIRouter(prefix="/analytics", tags=["platform analytics"])
admin_router = APIRouter(prefix="/admin/analytics", tags=["administration", "analytics"])


@router.post("/events", status_code=201)
def track_usage_event(
    payload: UsageEventCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    db.add(
        UsageEvent(
            user_id=current_user.id,
            section=payload.section,
            event_type=payload.event_type,
        )
    )
    db.commit()
    return {"status": "recorded"}


def _analytics_query(
    db: Session,
    start_date: date,
    end_date: date,
):
    start = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
    end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
    return select(UsageEvent).where(UsageEvent.created_at >= start, UsageEvent.created_at < end)


@admin_router.get("/summary")
def analytics_summary(
    start_date: date = Query(default_factory=lambda: date.today() - timedelta(days=30)),
    end_date: date = Query(default_factory=date.today),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.ANALYTICS_READ)),
):
    if end_date < start_date or (end_date - start_date).days > 366:
        from fastapi import HTTPException

        raise HTTPException(status_code=422, detail="Select a valid range of at most 366 days")
    events = _analytics_query(db, start_date, end_date).subquery()
    daily = db.execute(
        select(
            func.date(events.c.created_at).label("day"),
            func.count(events.c.id).label("views"),
            func.count(func.distinct(events.c.user_id)).label("unique_users"),
        )
        .group_by(func.date(events.c.created_at))
        .order_by(func.date(events.c.created_at))
    ).all()
    sections = db.execute(
        select(events.c.section, func.count(events.c.id).label("views"))
        .group_by(events.c.section)
        .order_by(func.count(events.c.id).desc())
    ).all()
    total_users = db.scalar(
        select(func.count(func.distinct(events.c.user_id))).where(events.c.user_id.is_not(None))
    ) or 0
    return {
        "start_date": start_date,
        "end_date": end_date,
        "page_views": db.scalar(select(func.count(events.c.id))) or 0,
        "active_users": total_users,
        "daily": [{"date": row.day, "page_views": row.views, "active_users": row.unique_users} for row in daily],
        "sections": [{"section": row.section, "views": row.views} for row in sections],
        "unavailable_metrics": [
            "Returning users require a defined engagement window.",
            "Search activity is not collected.",
            "No client-side activity beyond authenticated page views is collected.",
        ],
    }


@admin_router.get("/export")
def export_analytics(
    start_date: date = Query(default_factory=lambda: date.today() - timedelta(days=30)),
    end_date: date = Query(default_factory=date.today),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.ANALYTICS_READ)),
):
    if end_date < start_date or (end_date - start_date).days > 366:
        from fastapi import HTTPException

        raise HTTPException(status_code=422, detail="Select a valid range of at most 366 days")
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["section", "event_type", "created_at"])
    for event in db.scalars(
        _analytics_query(db, start_date, end_date).order_by(UsageEvent.created_at)
    ):
        writer.writerow([event.section, event.event_type, event.created_at.isoformat()])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="platform-usage.csv"'},
    )
