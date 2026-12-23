from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import Permission, require_permissions
from app.database.session import get_db
from app.models.admin_center import Incident
from app.models.user import User, UserRole
from app.schemas.admin import IncidentCreate, IncidentUpdate
from app.services.admin_operations import create_incident
from app.services.audit import add_audit_log

router = APIRouter(prefix="/admin/incidents", tags=["administration", "incidents"])


@router.post("", status_code=201)
def create_incident_record(
    payload: IncidentCreate,
    request: Request,
    current_user: User = Depends(require_permissions(Permission.INCIDENTS_MANAGE)),
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(Incident).where(
            Incident.title == payload.title,
            Incident.source == payload.source,
            Incident.status != "RESOLVED",
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="An open incident with this title and source already exists")
    incident = create_incident(db, **payload.model_dump())
    add_audit_log(
        db,
        actor=current_user,
        action="admin.incident.create",
        resource_type="incident",
        resource_id=str(incident.id),
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        new_values=payload.model_dump(),
    )
    db.commit()
    return {"id": incident.id, "status": incident.status}


@router.get("")
def list_incidents(
    status: str | None = None,
    severity: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.INCIDENTS_READ)),
):
    filters = []
    if status:
        filters.append(Incident.status == status.upper())
    if severity:
        filters.append(Incident.severity == severity.upper())
    query = select(Incident)
    count_query = select(func.count(Incident.id))
    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)
    rows = db.scalars(
        query.order_by(Incident.created_at.desc(), Incident.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": row.id,
                "title": row.title,
                "description": row.description,
                "severity": row.severity,
                "source": row.source,
                "status": row.status,
                "assigned_to_user_id": row.assigned_to_user_id,
                "resolution_notes": row.resolution_notes,
                "created_at": row.created_at,
                "acknowledged_at": row.acknowledged_at,
                "resolved_at": row.resolved_at,
            }
            for row in rows
        ],
        "total": db.scalar(count_query) or 0,
        "page": page,
        "page_size": page_size,
    }


@router.patch("/{incident_id}")
def update_incident(
    incident_id: int,
    payload: IncidentUpdate,
    request: Request,
    current_user: User = Depends(require_permissions(Permission.INCIDENTS_MANAGE)),
    db: Session = Depends(get_db),
):
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    if payload.assigned_to_user_id is not None:
        assignee = db.get(User, payload.assigned_to_user_id)
        if (
            assignee is None
            or not assignee.is_active
            or assignee.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN)
        ):
            raise HTTPException(status_code=422, detail="Assignee must be an active administrator")
    if payload.status == "RESOLVED" and not (payload.resolution_notes or incident.resolution_notes):
        raise HTTPException(status_code=422, detail="Resolution notes are required")

    old_values = {
        "status": incident.status,
        "assigned_to_user_id": incident.assigned_to_user_id,
        "resolution_notes": incident.resolution_notes,
    }
    incident.status = payload.status
    if "assigned_to_user_id" in payload.model_fields_set:
        incident.assigned_to_user_id = payload.assigned_to_user_id
    if "resolution_notes" in payload.model_fields_set:
        incident.resolution_notes = payload.resolution_notes
    if incident.status == "ACKNOWLEDGED" and incident.acknowledged_at is None:
        incident.acknowledged_at = datetime.now(timezone.utc)
    if incident.status == "RESOLVED":
        incident.resolved_at = datetime.now(timezone.utc)
    else:
        incident.resolved_at = None

    add_audit_log(
        db,
        actor=current_user,
        action="admin.incident.update",
        resource_type="incident",
        resource_id=str(incident.id),
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        old_values=old_values,
        new_values={
            "status": incident.status,
            "assigned_to_user_id": incident.assigned_to_user_id,
            "resolution_notes": incident.resolution_notes,
        },
    )
    db.commit()
    return {"id": incident.id, "status": incident.status}
