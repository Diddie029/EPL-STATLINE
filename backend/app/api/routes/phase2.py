from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_active_user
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
from app.models.fpl import FPLManager, FPLPlayer, FPLPlayerGameweek
from app.models.user import User
from app.schemas.phase2 import (
    ClubResponse,
    FixtureResponse,
    FPLManagerCreate,
    FPLManagerResponse,
    FPLManagerUpdate,
    FPLPlayerGameweekResponse,
    FPLPlayerResponse,
    GameweekResponse,
    LeagueResponse,
    MatchStatisticsResponse,
    PlayerClubHistoryResponse,
    PlayerMatchStatisticsResponse,
    PlayerResponse,
    SeasonResponse,
)

router = APIRouter(tags=["phase-2 data"])


def paginated(db: Session, model, page: int, page_size: int, *filters):
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    query = select(model)
    for item in filters:
        if item is not None:
            query = query.where(item)
    total = len(db.scalars(query).all())
    items = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    serialized_items = [
        {
            key: value
            for key, value in vars(item).items()
            if not key.startswith("_")
        }
        for item in items
    ]
    return {"items": serialized_items, "total": total, "page": page, "page_size": page_size}


@router.get("/leagues", response_model=dict)
def list_leagues(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    country: str | None = None,
    db: Session = Depends(get_db),
):
    filters = League.country.ilike(f"%{country}%") if country else None
    return paginated(db, League, page, page_size, filters)


@router.get("/seasons", response_model=dict)
def list_seasons(
    league_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return paginated(db, Season, page, page_size, Season.league_id == league_id if league_id else None)


@router.get("/gameweeks", response_model=dict)
def list_gameweeks(
    season_id: int | None = None,
    is_current: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return paginated(
        db,
        Gameweek,
        page,
        page_size,
        Gameweek.season_id == season_id if season_id else None,
        Gameweek.is_current == is_current if is_current is not None else None,
    )


@router.get("/clubs", response_model=dict)
def list_clubs(
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return paginated(
        db,
        Club,
        page,
        page_size,
        Club.name.ilike(f"%{search}%") if search else None,
    )


@router.get("/players", response_model=dict)
def list_players(
    club_id: int | None = None,
    position: str | None = None,
    is_active: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return paginated(
        db,
        Player,
        page,
        page_size,
        Player.current_club_id == club_id if club_id else None,
        Player.position == position if position else None,
        Player.is_active == is_active if is_active is not None else None,
    )


@router.get("/player-club-history", response_model=dict)
def list_player_history(
    player_id: int | None = None,
    season_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return paginated(
        db,
        PlayerClubHistory,
        page,
        page_size,
        PlayerClubHistory.player_id == player_id if player_id else None,
        PlayerClubHistory.season_id == season_id if season_id else None,
    )


@router.get("/fixtures", response_model=dict)
def list_fixtures(
    season_id: int | None = None,
    gameweek_id: int | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return paginated(
        db,
        Fixture,
        page,
        page_size,
        Fixture.season_id == season_id if season_id else None,
        Fixture.gameweek_id == gameweek_id if gameweek_id else None,
        Fixture.status == status if status else None,
    )


@router.get("/match-statistics", response_model=dict)
def list_match_statistics(
    fixture_id: int | None = None,
    club_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return paginated(
        db,
        MatchStatistics,
        page,
        page_size,
        MatchStatistics.fixture_id == fixture_id if fixture_id else None,
        MatchStatistics.club_id == club_id if club_id else None,
    )


@router.get("/player-match-statistics", response_model=dict)
def list_player_match_statistics(
    fixture_id: int | None = None,
    player_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return paginated(
        db,
        PlayerMatchStatistics,
        page,
        page_size,
        PlayerMatchStatistics.fixture_id == fixture_id if fixture_id else None,
        PlayerMatchStatistics.player_id == player_id if player_id else None,
    )


@router.get("/fpl/players", response_model=dict)
def list_fpl_players(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return paginated(db, FPLPlayer, page, page_size)


@router.get("/fpl/gameweeks", response_model=dict)
def list_fpl_gameweeks(
    gameweek_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return paginated(
        db,
        FPLPlayerGameweek,
        page,
        page_size,
        FPLPlayerGameweek.gameweek_id == gameweek_id if gameweek_id else None,
    )


@router.get("/fpl/manager", response_model=FPLManagerResponse)
def get_my_fpl_manager(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    manager = db.scalar(select(FPLManager).where(FPLManager.user_id == current_user.id))
    if manager is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FPL manager link not found")
    return manager


@router.post("/fpl/manager", response_model=FPLManagerResponse, status_code=status.HTTP_201_CREATED)
def create_my_fpl_manager(
    payload: FPLManagerCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    existing = db.scalar(select(FPLManager).where(FPLManager.user_id == current_user.id))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="FPL manager is already linked")

    manager = FPLManager(user_id=current_user.id, **payload.model_dump())
    db.add(manager)
    try:
        db.commit()
        db.refresh(manager)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="FPL manager ID is already linked")
    return manager


@router.patch("/fpl/manager", response_model=FPLManagerResponse)
def update_my_fpl_manager(
    payload: FPLManagerUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    manager = db.scalar(select(FPLManager).where(FPLManager.user_id == current_user.id))
    if manager is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FPL manager link not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(manager, field, value)
    db.commit()
    db.refresh(manager)
    return manager
