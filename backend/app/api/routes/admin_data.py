import csv
import io
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.core.permissions import Permission, require_permissions
from app.database.session import get_db
from app.models.football import (
    Club,
    Fixture,
    Gameweek,
    League,
    MatchStatistics,
    Player,
    PlayerClubHistory,
    PlayerMatchStatistics,
    Season,
)
from app.models.fpl import FPLManager, FPLPlayer, FPLPlayerGameweek, FPLSquad, FPLTransfer
from app.models.sync import ProviderMapping, SyncLog, SyncStatus
from app.models.user import User
from app.schemas.admin import DataRecordUpdate
from app.services.audit import add_audit_log

router = APIRouter(prefix="/admin/data", tags=["administration", "football data"])


@dataclass(frozen=True)
class ResourceDefinition:
    model: type
    columns: tuple[str, ...]
    search_columns: tuple[str, ...] = ()
    editable: frozenset[str] = frozenset()


_RESOURCES = {
    "leagues": ResourceDefinition(League, ("id", "name", "country", "abbreviation", "external_id"), ("name", "country")),
    "seasons": ResourceDefinition(Season, ("id", "league_id", "name", "start_date", "end_date", "is_current"), ("name",), frozenset({"name", "start_date", "end_date"})),
    "gameweeks": ResourceDefinition(Gameweek, ("id", "season_id", "gameweek_number", "deadline_time", "finished", "is_current"), editable=frozenset({"deadline_time", "finished"})),
    "clubs": ResourceDefinition(
        Club,
        ("id", "name", "short_name", "code", "logo_url", "stadium", "city", "founded_year", "external_id", "updated_at"),
        ("name", "code", "city"),
        frozenset({"name", "short_name", "logo_url", "stadium", "city", "founded_year"}),
    ),
    "players": ResourceDefinition(
        Player,
        ("id", "full_name", "web_name", "nationality", "position", "current_club_id", "shirt_number", "photo_url", "is_active", "updated_at"),
        ("full_name", "web_name", "nationality"),
        frozenset({"first_name", "second_name", "full_name", "web_name", "nationality", "position", "current_club_id", "shirt_number", "photo_url", "is_active"}),
    ),
    "player-history": ResourceDefinition(PlayerClubHistory, ("id", "player_id", "club_id", "season_id", "start_date", "end_date", "is_current")),
    "fixtures": ResourceDefinition(
        Fixture,
        ("id", "season_id", "gameweek_id", "home_club_id", "away_club_id", "kickoff_time", "status", "home_score", "away_score", "finished", "external_id"),
        ("external_id",),
        frozenset({"kickoff_time", "status", "home_score", "away_score", "finished"}),
    ),
    "match-statistics": ResourceDefinition(
        MatchStatistics,
        ("id", "fixture_id", "club_id", "possession", "shots", "shots_on_target", "corners", "fouls", "yellow_cards", "red_cards"),
        editable=frozenset({"possession", "shots", "shots_on_target", "corners", "fouls", "yellow_cards", "red_cards", "offsides", "passes", "pass_accuracy"}),
    ),
    "player-match-statistics": ResourceDefinition(
        PlayerMatchStatistics,
        ("id", "fixture_id", "player_id", "minutes_played", "goals", "assists", "shots", "shots_on_target", "yellow_cards", "red_cards"),
        editable=frozenset({"minutes_played", "goals", "assists", "shots", "shots_on_target", "yellow_cards", "red_cards"}),
    ),
    "fpl-players": ResourceDefinition(FPLPlayer, ("id", "player_id", "external_id", "now_cost", "total_points", "event_points", "updated_at")),
    "fpl-gameweeks": ResourceDefinition(FPLPlayerGameweek, ("id", "fpl_player_id", "gameweek_id", "minutes", "total_points", "value", "selected", "updated_at")),
    "fpl-managers": ResourceDefinition(FPLManager, ("id", "fpl_manager_id", "team_name", "overall_rank", "overall_points", "current_gameweek", "updated_at")),
    "fpl-squads": ResourceDefinition(FPLSquad, ("id", "manager_id", "gameweek_id", "formation", "captain_player_id", "vice_captain_player_id", "total_points")),
    "fpl-transfers": ResourceDefinition(FPLTransfer, ("id", "manager_id", "gameweek_id", "player_in_id", "player_out_id", "transfer_cost", "transfer_date")),
    "provider-mappings": ResourceDefinition(ProviderMapping, ("id", "provider", "entity_type", "provider_id", "internal_id", "created_at", "updated_at"), ("provider", "entity_type", "provider_id")),
    "sync-history": ResourceDefinition(SyncLog, ("id", "provider", "synchronization_type", "status", "started_at", "completed_at", "records_fetched", "records_inserted", "records_updated", "records_skipped", "initiated_by_user_id")),
}


def _serialize(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def _resource(name: str) -> ResourceDefinition:
    definition = _RESOURCES.get(name)
    if definition is None:
        raise HTTPException(status_code=404, detail="Data resource not found")
    return definition


def _normalize_value(column, current_value, value):
    if value is None:
        if not column.nullable:
            raise ValueError("This field cannot be null")
        return None

    enum_class = getattr(column.type, "enum_class", None)
    if enum_class is not None:
        return enum_class(value)
    try:
        expected = column.type.python_type
    except (NotImplementedError, AttributeError):
        expected = type(current_value) if current_value is not None else None
    if expected is datetime:
        if not isinstance(value, str):
            raise ValueError("Expected an ISO-8601 datetime")
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    if expected is date:
        if not isinstance(value, str):
            raise ValueError("Expected an ISO date")
        return date.fromisoformat(value)
    if expected is bool:
        if not isinstance(value, bool):
            raise ValueError("Expected a boolean")
        return value
    if expected is int:
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError("Expected an integer")
        return value
    if expected in (float, Decimal):
        if not isinstance(value, (float, int)) or isinstance(value, bool):
            raise ValueError("Expected a number")
        return Decimal(str(value)) if expected is Decimal else float(value)
    if expected is str:
        if not isinstance(value, str):
            raise ValueError("Expected text")
        if getattr(column.type, "length", None) and len(value) > column.type.length:
            raise ValueError(f"Maximum length is {column.type.length}")
        return value
    return value


def _filters(definition: ResourceDefinition, search: str | None):
    if not search or not definition.search_columns:
        return []
    pattern = f"%{search.strip()}%"
    return [or_(*(getattr(definition.model, name).ilike(pattern) for name in definition.search_columns))]


@router.get("/resources")
def list_resources(_: User = Depends(require_permissions(Permission.DATA_READ))):
    return {
        "items": [
            {"key": key, "editable_fields": sorted(definition.editable), "read_only": not bool(definition.editable)}
            for key, definition in _RESOURCES.items()
        ]
    }


@router.get("/quality")
def data_quality(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.DATA_READ)),
):
    stale_cutoff = datetime.now(timezone.utc) - timedelta(days=14)
    duplicate_mapping_groups = select(
        ProviderMapping.provider,
        ProviderMapping.entity_type,
        ProviderMapping.provider_id,
    ).group_by(
        ProviderMapping.provider,
        ProviderMapping.entity_type,
        ProviderMapping.provider_id,
    ).having(func.count(ProviderMapping.id) > 1).subquery()
    missing_player_info = db.scalar(
        select(func.count(Player.id)).where(
            or_(Player.full_name == "", Player.web_name == "", Player.position.is_(None))
        )
    ) or 0
    missing_club_mappings = db.scalar(
        select(func.count(Player.id)).where(Player.current_club_id.is_(None), Player.is_active.is_(True))
    ) or 0
    home_club = aliased(Club)
    away_club = aliased(Club)
    missing_fixture_relationships = db.scalar(
        select(func.count(Fixture.id))
        .outerjoin(Season, Fixture.season_id == Season.id)
        .outerjoin(home_club, Fixture.home_club_id == home_club.id)
        .outerjoin(away_club, Fixture.away_club_id == away_club.id)
        .where(or_(Season.id.is_(None), home_club.id.is_(None), away_club.id.is_(None)))
    ) or 0
    incomplete_gameweeks = db.scalar(
        select(func.count(Gameweek.id))
        .outerjoin(Fixture, Fixture.gameweek_id == Gameweek.id)
        .where(Fixture.id.is_(None), Gameweek.finished.is_(True))
    ) or 0
    stale_players = db.scalar(
        select(func.count(Player.id)).where(Player.updated_at < stale_cutoff)
    ) or 0
    return {
        "missing_player_information": missing_player_info,
        "missing_active_player_club_mapping": missing_club_mappings,
        "duplicate_provider_mapping_groups": db.scalar(select(func.count()).select_from(duplicate_mapping_groups)) or 0,
        "missing_fixture_relationships": missing_fixture_relationships,
        "finished_gameweeks_without_fixtures": incomplete_gameweeks,
        "players_not_updated_in_14_days": stale_players,
        "failed_sync_imports": db.scalar(
            select(func.count(SyncLog.id)).where(SyncLog.status == SyncStatus.FAILED)
        ) or 0,
        "limits": {
            "duplicate_provider_keys": "The database enforces uniqueness for provider/entity/provider IDs.",
            "stale_cutoff_days": 14,
        },
    }


@router.get("/{resource}/export")
def export_resource(
    resource: str,
    search: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.DATA_READ)),
):
    definition = _resource(resource)
    query = select(definition.model)
    filters = _filters(definition, search)
    if filters:
        query = query.where(*filters)
    rows = db.scalars(query.order_by(definition.model.id).limit(5000)).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(definition.columns)
    for row in rows:
        writer.writerow([_serialize(getattr(row, column)) for column in definition.columns])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{resource}.csv"'},
    )


@router.get("/{resource}")
def list_resource_records(
    resource: str,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.DATA_READ)),
):
    definition = _resource(resource)
    query = select(definition.model)
    count_query = select(func.count(definition.model.id))
    filters = _filters(definition, search)
    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)
    rows = db.scalars(
        query.order_by(definition.model.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [
            {column: _serialize(getattr(row, column)) for column in definition.columns}
            for row in rows
        ],
        "total": db.scalar(count_query) or 0,
        "page": page,
        "page_size": page_size,
        "editable_fields": sorted(definition.editable),
    }


@router.get("/{resource}/{record_id}")
def get_resource_record(
    resource: str,
    record_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.DATA_READ)),
):
    definition = _resource(resource)
    row = db.get(definition.model, record_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Data record not found")
    return {
        column: _serialize(getattr(row, column))
        for column in definition.columns
    }


@router.patch("/{resource}/{record_id}")
def update_resource_record(
    resource: str,
    record_id: int,
    payload: DataRecordUpdate,
    request: Request,
    current_user: User = Depends(require_permissions(Permission.DATA_MANAGE)),
    db: Session = Depends(get_db),
):
    definition = _resource(resource)
    if not definition.editable:
        raise HTTPException(status_code=403, detail="This resource is read-only")
    if not payload.values:
        raise HTTPException(status_code=422, detail="Provide at least one field to update")
    unsupported = set(payload.values) - definition.editable
    if unsupported:
        raise HTTPException(
            status_code=422,
            detail=f"Fields are not editable: {', '.join(sorted(unsupported))}",
        )
    row = db.get(definition.model, record_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Data record not found")

    old_values = {}
    new_values = {}
    for key, value in payload.values.items():
        column = definition.model.__table__.columns[key]
        try:
            normalized = _normalize_value(column, getattr(row, key), value)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=f"Invalid value for {key}") from exc
        if key == "current_club_id" and normalized is not None and db.get(Club, normalized) is None:
            raise HTTPException(status_code=422, detail="The selected club does not exist")
        old_values[key] = _serialize(getattr(row, key))
        new_values[key] = _serialize(normalized)
        setattr(row, key, normalized)
    add_audit_log(
        db,
        actor=current_user,
        action="admin.data.update",
        resource_type=resource,
        resource_id=str(record_id),
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        old_values=old_values,
        new_values=new_values,
        reason=payload.reason,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The update violates a data integrity constraint") from exc
    db.refresh(row)
    return {
        column: _serialize(getattr(row, column))
        for column in definition.columns
    }
