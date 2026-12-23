from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import Permission, require_permissions
from app.database.session import get_db
from app.models.admin_center import SecurityEvent
from app.models.user import User

router = APIRouter(prefix="/admin/security", tags=["administration", "security"])


@router.get("/events")
def list_security_events(
    event_type: str | None = None,
    success: bool | None = None,
    user_id: int | None = Query(None, ge=1),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.SECURITY_READ)),
):
    filters = []
    if event_type:
        filters.append(SecurityEvent.event_type == event_type)
    if success is not None:
        filters.append(SecurityEvent.success.is_(success))
    if user_id is not None:
        filters.append(SecurityEvent.user_id == user_id)
    query = select(SecurityEvent)
    count_query = select(func.count(SecurityEvent.id))
    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)
    rows = db.scalars(
        query.order_by(SecurityEvent.created_at.desc(), SecurityEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": row.id,
                "user_id": row.user_id,
                "event_type": row.event_type,
                "success": row.success,
                "request_id": row.request_id,
                "ip_address": row.ip_address,
                "details": row.details,
                "created_at": row.created_at,
            }
            for row in rows
        ],
        "total": db.scalar(count_query) or 0,
        "page": page,
        "page_size": page_size,
    }
