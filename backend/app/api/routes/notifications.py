from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_active_user
from app.core.permissions import Permission, require_permissions
from app.database.session import get_db
from app.models.admin_center import Notification
from app.models.user import User
from app.schemas.admin import AdminNotificationCreate
from app.services.audit import add_audit_log, redact_sensitive_text

router = APIRouter(prefix="/notifications", tags=["notifications"])
admin_router = APIRouter(prefix="/admin/notifications", tags=["administration", "notifications"])


@admin_router.post("", status_code=201)
def send_admin_notification(
    payload: AdminNotificationCreate,
    request: Request,
    current_user: User = Depends(require_permissions(Permission.NOTIFICATIONS_MANAGE)),
    db: Session = Depends(get_db),
):
    if payload.link is not None and (
        not payload.link.startswith("/")
        or payload.link.startswith("//")
        or "?" in payload.link
        or "#" in payload.link
    ):
        raise HTTPException(status_code=422, detail="Notification links must be local application paths")
    title = redact_sensitive_text(payload.title)
    body = redact_sensitive_text(payload.body)
    if payload.recipient_user_id is not None:
        recipient = db.get(User, payload.recipient_user_id)
        if recipient is None or not recipient.is_active:
            raise HTTPException(status_code=404, detail="Active notification recipient not found")
        recipients = [recipient]
    else:
        recipients = db.scalars(
            select(User).where(User.is_active.is_(True))
        ).all()
    db.add_all(
        [
            Notification(
                recipient_user_id=recipient.id,
                title=title,
                body=body,
                severity=payload.severity,
                link=payload.link,
            )
            for recipient in recipients
        ]
    )
    add_audit_log(
        db,
        actor=current_user,
        action="admin.notification.send",
        resource_type="notification",
        resource_id=None,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        new_values={
            "recipient_user_id": payload.recipient_user_id,
            "recipient_count": len(recipients),
            "title": title,
            "severity": payload.severity,
            "link": payload.link,
        },
        reason="Admin notification sent",
    )
    db.commit()
    return {"sent": len(recipients)}


@router.get("")
def list_notifications(
    unread_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    query = select(Notification).where(Notification.recipient_user_id == current_user.id)
    count_query = select(func.count(Notification.id)).where(
        Notification.recipient_user_id == current_user.id
    )
    if unread_only:
        query = query.where(Notification.read_at.is_(None))
        count_query = count_query.where(Notification.read_at.is_(None))
    rows = db.scalars(
        query.order_by(Notification.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": row.id,
                "title": row.title,
                "body": row.body,
                "severity": row.severity,
                "link": row.link,
                "created_at": row.created_at,
                "read_at": row.read_at,
            }
            for row in rows
        ],
        "total": db.scalar(count_query) or 0,
        "page": page,
        "page_size": page_size,
    }


@router.get("/unread-count")
def unread_notification_count(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    count = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.recipient_user_id == current_user.id,
            Notification.read_at.is_(None),
        )
    ) or 0
    return {"unread_count": count}


@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    notification = db.get(Notification, notification_id)
    if notification is None or notification.recipient_user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Notification not found")
    if notification.read_at is None:
        from app.services.admin_operations import utc_now

        notification.read_at = utc_now()
        db.commit()
    return {"id": notification.id, "read_at": notification.read_at}


@router.post("/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    from sqlalchemy import update

    from app.services.admin_operations import utc_now

    db.execute(
        update(Notification)
        .where(
            Notification.recipient_user_id == current_user.id,
            Notification.read_at.is_(None),
        )
        .values(read_at=utc_now())
    )
    db.commit()
    return {"status": "ok"}
