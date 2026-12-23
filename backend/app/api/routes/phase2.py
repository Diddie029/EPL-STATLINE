from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_active_user
from app.database.session import get_db
from app.integrations.base import (
    ProviderAuthenticationError,
    ProviderError,
    ProviderNotFoundError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)
from app.integrations.fpl.client import FPLClient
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
from app.models.user import User
from app.services.fpl_planner import (
    get_gameweek_players,
    optimize_full_squad,
    optimize_linked_lineup,
    scout_picks,
)
from app.services.admin_operations import get_feature_flag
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


def _fpl_request(request: Callable[[], Any], *, not_found_detail: str) -> Any:
    try:
        return request()
    except ProviderNotFoundError as exc:
        raise HTTPException(status_code=404, detail=not_found_detail) from exc
    except ProviderAuthenticationError as exc:
        raise HTTPException(
            status_code=403,
            detail="This FPL profile is private or unavailable to public lookup",
        ) from exc
    except ProviderRateLimitError as exc:
        raise HTTPException(
            status_code=503,
            detail="The FPL service is rate limiting requests; try again shortly",
        ) from exc
    except ProviderUnavailableError as exc:
        raise HTTPException(status_code=502, detail="The FPL service is unavailable") from exc
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail="The FPL service returned an error") from exc


def _apply_manager_profile(manager: FPLManager, profile: dict[str, Any]) -> None:
    manager.team_name = profile.get("name") or manager.team_name
    manager.overall_points = profile.get("summary_overall_points")
    manager.overall_rank = profile.get("summary_overall_rank")
    manager.current_gameweek = profile.get("current_event") or manager.current_gameweek
    manager.bank = int(profile.get("last_deadline_bank") or 0)
    manager.team_value = int(profile.get("last_deadline_value") or 0)


def _linked_manager(db: Session, user_id: int) -> FPLManager:
    manager = db.scalar(select(FPLManager).where(FPLManager.user_id == user_id))
    if manager is None:
        raise HTTPException(status_code=404, detail="FPL manager link not found")
    return manager


def _requested_gameweek(db: Session, gameweek: int | None) -> Gameweek:
    season = db.scalar(select(Season).where(Season.is_current.is_(True)))
    if season is None:
        raise HTTPException(status_code=503, detail="FPL gameweeks have not been synchronized")
    statement = select(Gameweek).where(Gameweek.season_id == season.id)
    if gameweek is not None:
        statement = statement.where(Gameweek.gameweek_number == gameweek)
    else:
        statement = statement.order_by(Gameweek.is_current.desc(), Gameweek.finished.asc(), Gameweek.gameweek_number)
    selected = db.scalar(statement)
    if selected is None:
        raise HTTPException(status_code=404, detail="The requested FPL gameweek is unavailable")
    return selected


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


@router.get("/fpl/events", response_model=dict)
def list_fpl_events(db: Session = Depends(get_db)):
    season = db.scalar(select(Season).where(Season.is_current.is_(True)))
    if season is None:
        return {"items": [], "selected_gameweek": None}
    gameweeks = db.scalars(
        select(Gameweek)
        .where(Gameweek.season_id == season.id)
        .order_by(Gameweek.gameweek_number)
    ).all()
    selected = next((week for week in gameweeks if week.is_current), None)
    if selected is None:
        selected = next((week for week in gameweeks if not week.finished), None)
    if selected is None and gameweeks:
        selected = gameweeks[-1]
    return {
        "items": [
            {
                "id": week.id,
                "gameweek": week.gameweek_number,
                "deadline_time": week.deadline_time,
                "finished": week.finished,
                "is_current": week.is_current,
            }
            for week in gameweeks
        ],
        "selected_gameweek": selected.gameweek_number if selected else None,
    }


@router.get("/fpl/manager", response_model=FPLManagerResponse)
def get_my_fpl_manager(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    manager = _linked_manager(db, current_user.id)
    profile = _fpl_request(
        lambda: FPLClient().manager(manager.fpl_manager_id),
        not_found_detail="FPL manager ID was not found",
    )
    if not isinstance(profile, dict) or profile.get("id") != manager.fpl_manager_id:
        raise HTTPException(status_code=502, detail="The FPL service returned invalid manager data")
    _apply_manager_profile(manager, profile)
    db.commit()
    db.refresh(manager)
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

    profile = _fpl_request(
        lambda: FPLClient().manager(payload.fpl_manager_id),
        not_found_detail="FPL manager ID was not found",
    )
    if not isinstance(profile, dict) or profile.get("id") != payload.fpl_manager_id:
        raise HTTPException(status_code=502, detail="The FPL service returned invalid manager data")
    manager = FPLManager(user_id=current_user.id, **payload.model_dump())
    _apply_manager_profile(manager, profile)
    db.add(manager)
    try:
        db.commit()
        db.refresh(manager)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="FPL manager ID is already linked")
    return manager


@router.delete("/fpl/manager", status_code=status.HTTP_204_NO_CONTENT)
def unlink_my_fpl_manager(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    manager = _linked_manager(db, current_user.id)
    db.execute(delete(FPLSquad).where(FPLSquad.manager_id == manager.id))
    db.execute(delete(FPLTransfer).where(FPLTransfer.manager_id == manager.id))
    db.delete(manager)
    db.commit()


@router.get("/fpl/manager/history", response_model=dict)
def get_my_fpl_manager_history(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    manager = _linked_manager(db, current_user.id)
    history = _fpl_request(
        lambda: FPLClient().manager_history(manager.fpl_manager_id),
        not_found_detail="FPL manager history is unavailable",
    )
    if not isinstance(history, dict):
        raise HTTPException(status_code=502, detail="The FPL service returned invalid manager history")
    return history


@router.get("/fpl/manager/picks", response_model=dict)
def get_my_fpl_manager_picks(
    gameweek: int = Query(gt=0),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    manager = _linked_manager(db, current_user.id)
    payload = _fpl_request(
        lambda: FPLClient().manager_picks(manager.fpl_manager_id, gameweek),
        not_found_detail=f"No FPL team picks are available for gameweek {gameweek}",
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("picks"), list):
        raise HTTPException(status_code=502, detail="The FPL service returned invalid team picks")
    element_ids = {
        str(pick.get("element"))
        for pick in payload["picks"]
        if isinstance(pick, dict) and pick.get("element") is not None
    }
    statement = (
        select(FPLPlayer, Player, Club)
        .join(Player, Player.id == FPLPlayer.player_id)
        .outerjoin(Club, Club.id == Player.current_club_id)
        .where(FPLPlayer.external_id.in_(element_ids))
    )
    players = {
        fpl_player.external_id: {
            "id": player.id,
            "name": player.web_name,
            "full_name": player.full_name,
            "position": player.position.value,
            "photo_url": player.photo_url,
            "club": club.name if club else "Unknown",
            "club_logo": club.logo_url if club else None,
        }
        for fpl_player, player, club in db.execute(statement)
    }
    picks = []
    for pick in payload["picks"]:
        if not isinstance(pick, dict) or pick.get("element") is None:
            raise HTTPException(status_code=502, detail="The FPL service returned an invalid player pick")
        serialized = dict(pick)
        serialized["player"] = players.get(str(pick["element"]))
        picks.append(serialized)
    return {**payload, "picks": picks, "gameweek": gameweek}


@router.get("/fpl/scout-picks", response_model=dict)
def get_fpl_scout_picks(
    gameweek: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    if not get_feature_flag(db, "fpl_scout"):
        raise HTTPException(status_code=404, detail="FPL scout picks are currently disabled")
    selected = _requested_gameweek(db, gameweek)
    players = get_gameweek_players(db, selected)
    if not players:
        raise HTTPException(
            status_code=503,
            detail="FPL player data is unavailable; synchronize FPL players first",
        )
    return {
        "gameweek": selected.gameweek_number,
        "finished": selected.finished,
        **scout_picks(players),
    }


@router.get("/fpl/optimizer", response_model=dict)
def get_fpl_optimizer(
    gameweek: int | None = Query(default=None, gt=0),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    if not get_feature_flag(db, "fpl_optimizer"):
        raise HTTPException(status_code=404, detail="The FPL optimizer is currently disabled")
    selected = _requested_gameweek(db, gameweek)
    players = get_gameweek_players(db, selected)
    if not players:
        raise HTTPException(
            status_code=503,
            detail="FPL player data is unavailable; synchronize FPL players first",
        )
    try:
        full_squad = optimize_full_squad(players)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    linked_lineup = None
    manager = db.scalar(select(FPLManager).where(FPLManager.user_id == current_user.id))
    if manager is not None:
        profile = _fpl_request(
            lambda: FPLClient().manager(manager.fpl_manager_id),
            not_found_detail="FPL manager ID was not found",
        )
        if not isinstance(profile, dict) or profile.get("id") != manager.fpl_manager_id:
            raise HTTPException(status_code=502, detail="The FPL service returned invalid manager data")
        try:
            picks = FPLClient().manager_picks(manager.fpl_manager_id, selected.gameweek_number)
        except ProviderNotFoundError:
            fallback_gameweek = profile.get("last_deadline_event")
            if not fallback_gameweek or fallback_gameweek == selected.gameweek_number:
                picks = None
            else:
                try:
                    picks = FPLClient().manager_picks(manager.fpl_manager_id, fallback_gameweek)
                except ProviderNotFoundError:
                    picks = None
                except ProviderError as exc:
                    raise HTTPException(status_code=502, detail="Could not load the linked FPL team") from exc
        except ProviderError as exc:
            raise HTTPException(status_code=502, detail="Could not load the linked FPL team") from exc

        if picks is not None:
            if not isinstance(picks, dict) or not isinstance(picks.get("picks"), list):
                raise HTTPException(status_code=502, detail="The FPL service returned invalid team picks")
            players_by_fpl_id = {player["fpl_id"]: player for player in players}
            lineup_players = []
            for pick in picks.get("picks", []):
                if not isinstance(pick, dict) or pick.get("element") is None:
                    raise HTTPException(status_code=502, detail="The FPL service returned an invalid player pick")
                player = players_by_fpl_id.get(str(pick.get("element")))
                if player is not None:
                    lineup_players.append(player)
            linked_lineup = optimize_linked_lineup(lineup_players)
            if linked_lineup:
                entry_history = picks.get("entry_history") or {}
                linked_lineup["source_gameweek"] = (
                    selected.gameweek_number
                    if entry_history.get("event") == selected.gameweek_number
                    else profile.get("last_deadline_event")
                )

    return {
        "gameweek": selected.gameweek_number,
        "finished": selected.finished,
        "optimal_squad": full_squad,
        "linked_team_lineup": linked_lineup,
        "explanation": (
            "Recommendations use synchronized points per game, form, and fixture context. "
            "The 15-player squad is a budget-aware heuristic, not a guaranteed global optimum. "
            "Recommendations do not change your official FPL team."
        ),
    }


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
