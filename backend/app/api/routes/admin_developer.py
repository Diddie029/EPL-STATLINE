from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import Permission, require_permissions
from app.database.session import get_db
from app.models.football import Club, Fixture, Gameweek, Player, Season
from app.models.fpl import FPLPlayer, FPLPlayerGameweek
from app.models.sync import ProviderMapping, SyncLog
from app.models.user import User

router = APIRouter(prefix="/admin/developer", tags=["administration", "developer"])

_APPROVED_TABLES = {
    "clubs": (Club, ("id", "name", "short_name", "code", "logo_url", "stadium", "city", "founded_year")),
    "players": (
        Player,
        ("id", "full_name", "web_name", "position", "current_club_id", "shirt_number", "is_active", "updated_at"),
    ),
    "fixtures": (
        Fixture,
        ("id", "season_id", "gameweek_id", "home_club_id", "away_club_id", "kickoff_time", "status", "home_score", "away_score", "finished"),
    ),
    "seasons": (Season, ("id", "league_id", "name", "start_date", "end_date", "is_current")),
    "gameweeks": (Gameweek, ("id", "season_id", "gameweek_number", "deadline_time", "finished", "is_current")),
    "fpl_players": (FPLPlayer, ("id", "player_id", "external_id", "now_cost", "total_points", "event_points", "updated_at")),
    "fpl_player_gameweeks": (
        FPLPlayerGameweek,
        ("id", "fpl_player_id", "gameweek_id", "minutes", "total_points", "value", "selected"),
    ),
    "sync_logs": (
        SyncLog,
        ("id", "provider", "synchronization_type", "status", "started_at", "completed_at", "records_fetched", "records_inserted", "records_updated", "records_skipped"),
    ),
    "provider_mappings": (
        ProviderMapping,
        ("id", "provider", "entity_type", "provider_id", "internal_id", "created_at", "updated_at"),
    ),
    "users": (User, ("id", "username", "role", "is_active", "created_at", "last_login_at")),
}


def _serialize(value):
    if isinstance(value, Enum):
        return value.value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


@router.get("/openapi")
def api_explorer_spec(
    request: Request,
    _: User = Depends(require_permissions(Permission.DEVELOPER_READ)),
):
    return request.app.openapi()


@router.get("/database/tables")
def list_inspectable_tables(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.DATABASE_INSPECT)),
):
    return {
        "items": [
            {
                "name": name,
                "columns": list(columns),
                "record_count": db.scalar(select(func.count(model.id))) or 0,
            }
            for name, (model, columns) in _APPROVED_TABLES.items()
        ]
    }


@router.get("/database/tables/{table_name}/records")
def browse_inspectable_table(
    table_name: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.DATABASE_INSPECT)),
):
    descriptor = _APPROVED_TABLES.get(table_name)
    if descriptor is None:
        raise HTTPException(status_code=404, detail="Table is not approved for inspection")
    model, column_names = descriptor
    query = select(model).order_by(model.id).offset((page - 1) * page_size).limit(page_size)
    rows = db.scalars(query).all()
    return {
        "items": [
            {
                column_name: _serialize(getattr(row, column_name))
                for column_name in column_names
            }
            for row in rows
        ],
        "page": page,
        "page_size": page_size,
        "total": db.scalar(select(func.count(model.id))) or 0,
    }
