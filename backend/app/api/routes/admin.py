from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.models.admin_center import SecurityEvent
from app.core.permissions import Permission, require_permissions
from app.database.session import get_db
from app.models.audit import AuditLog
from app.models.football import Club, Fixture, Player, Season
from app.models.sync import SyncLog
from app.models.user import User, UserRole
from app.schemas.admin import AdminAuditLogPageResponse, AdminAuditLogResponse
from app.schemas.auth import AdminUserUpdate, UserResponse
from app.services.admin_operations import record_security_event
from app.services.audit import add_audit_log

router = APIRouter(prefix="/admin", tags=["administration"])


@router.get("/overview")
def admin_overview(
    current_user: User = Depends(require_permissions(Permission.ADMIN_OVERVIEW_READ)),
    db: Session = Depends(get_db),
):
    latest_sync = db.scalar(select(SyncLog).order_by(SyncLog.started_at.desc()))
    return {
        "total_users": db.query(User).count(),
        "active_users": db.query(User).filter(User.is_active.is_(True)).count(),
        "club_count": db.query(Club).count(),
        "player_count": db.query(Player).count(),
        "fixture_count": db.query(Fixture).count(),
        "season_count": db.query(Season).count(),
        "latest_sync": (
            {
                "provider": latest_sync.provider,
                "type": latest_sync.synchronization_type,
                "status": latest_sync.status.value,
                "started_at": latest_sync.started_at,
                "completed_at": latest_sync.completed_at,
            }
            if latest_sync
            else None
        ),
        "authorized_user": current_user.username,
    }


@router.get("/users")
def list_users(
    search: str | None = None,
    role: UserRole | None = None,
    is_active: bool | None = None,
    sort_by: str = Query("created_at", pattern=r"^(created_at|username|last_login_at)$"),
    sort_order: str = Query("desc", pattern=r"^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.USERS_READ)),
):
    query = select(User)
    count_query = select(func.count(User.id))
    filters = []
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(or_(User.username.ilike(pattern), User.email.ilike(pattern)))
    if role is not None:
        filters.append(User.role == role)
    if is_active is not None:
        filters.append(User.is_active.is_(is_active))
    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)
    sort_columns = {
        "created_at": User.created_at,
        "username": User.username,
        "last_login_at": User.last_login_at,
    }
    ordering = asc if sort_order == "asc" else desc
    users = db.scalars(
        query.order_by(ordering(sort_columns[sort_by]))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [UserResponse.model_validate(user) for user in users],
        "total": db.scalar(count_query) or 0,
        "page": page,
        "page_size": page_size,
    }


@router.get("/users/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.USERS_READ)),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/users/{user_id}/security-events")
def get_user_security_events(
    user_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.SECURITY_READ)),
):
    if db.get(User, user_id) is None:
        raise HTTPException(status_code=404, detail="User not found")
    query = select(SecurityEvent).where(SecurityEvent.user_id == user_id)
    items = db.scalars(
        query.order_by(SecurityEvent.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": item.id,
                "event_type": item.event_type,
                "success": item.success,
                "request_id": item.request_id,
                "ip_address": item.ip_address,
                "details": item.details,
                "created_at": item.created_at,
            }
            for item in items
        ],
        "page": page,
        "page_size": page_size,
    }


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    request: Request,
    current_user: User = Depends(require_permissions(Permission.USERS_MANAGE)),
    db: Session = Depends(get_db),
):
    changes = payload.model_dump(exclude_unset=True, exclude={"reason"})
    if not changes:
        raise HTTPException(status_code=422, detail="At least one user field must be provided")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if current_user.role != UserRole.SUPER_ADMIN and user.role == UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Only a super administrator can modify this user")
    if user.id == current_user.id and (
        payload.is_active is False
        or payload.role not in (None, UserRole.ADMIN, UserRole.SUPER_ADMIN)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove your own administrator access",
        )
    if payload.role == UserRole.SUPER_ADMIN and current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a super administrator can assign that role",
        )
    removes_active_super_admin = (
        user.role == UserRole.SUPER_ADMIN
        and user.is_active
        and (
            payload.is_active is False
            or payload.role is not None
            and payload.role != UserRole.SUPER_ADMIN
        )
    )
    if removes_active_super_admin:
        active_super_admins = db.scalar(
            select(func.count(User.id)).where(
                User.role == UserRole.SUPER_ADMIN,
                User.is_active.is_(True),
            )
        ) or 0
        if active_super_admins <= 1:
            raise HTTPException(
                status_code=409,
                detail="The last active super administrator cannot be deactivated or demoted",
            )

    old_values = {"role": user.role.value, "is_active": user.is_active}
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if old_values["role"] != user.role.value:
        record_security_event(
            db,
            event_type="admin.role.changed",
            success=True,
            request_id=request.state.request_id,
            ip_address=request.client.host if request.client else None,
            user_id=user.id,
            details={"old_role": old_values["role"], "new_role": user.role.value},
        )
    if old_values["is_active"] != user.is_active:
        record_security_event(
            db,
            event_type="admin.account.status_changed",
            success=True,
            request_id=request.state.request_id,
            ip_address=request.client.host if request.client else None,
            user_id=user.id,
            details={"is_active": user.is_active},
        )
    add_audit_log(
        db,
        actor=current_user,
        action="admin.user.update",
        resource_type="user",
        resource_id=str(user.id),
        request_id=getattr(request.state, "request_id", None),
        ip_address=request.client.host if request.client else None,
        old_values=old_values,
        new_values={"role": user.role.value, "is_active": user.is_active},
        reason=payload.reason,
    )
    db.commit()
    db.refresh(user)
    return user


@router.get("/audit-logs", response_model=AdminAuditLogPageResponse)
def list_audit_logs(
    search: str | None = None,
    action: str | None = None,
    outcome: str | None = None,
    actor_user_id: int | None = Query(None, ge=1),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.AUDIT_READ)),
):
    query = select(AuditLog)
    count_query = select(func.count(AuditLog.id))
    filters = []
    if action:
        filters.append(AuditLog.action == action)
    if outcome:
        filters.append(AuditLog.outcome == outcome.upper())
    if actor_user_id is not None:
        filters.append(AuditLog.actor_user_id == actor_user_id)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                AuditLog.action.ilike(pattern),
                AuditLog.resource_type.ilike(pattern),
                AuditLog.resource_id.ilike(pattern),
                AuditLog.reason.ilike(pattern),
            )
        )
    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)
    items = db.scalars(
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [AdminAuditLogResponse.model_validate(item) for item in items],
        "total": db.scalar(count_query) or 0,
        "page": page,
        "page_size": page_size,
    }
