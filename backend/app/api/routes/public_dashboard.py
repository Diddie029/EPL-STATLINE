from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload
from fastapi import Depends

from app.database.session import get_db
from app.models.football import Club, Fixture, FixtureStatus, Player, PlayerPosition, Season
from app.models.fpl import FPLPlayer
from app.models.sync import SyncLog
from app.services.match_predictions import get_match_predictions

router = APIRouter(prefix="/premier-league", tags=["public premier league"])


@router.get("/predictions")
def predictions(
    season_id: int | None = Query(None, ge=1),
    gameweek_id: int | None = Query(None, ge=1),
    club_id: int | None = Query(None, ge=1),
    db: Session = Depends(get_db),
):
    return get_match_predictions(
        db,
        season_id=season_id,
        gameweek_id=gameweek_id,
        club_id=club_id,
    )


def serialize_item(row, extra=None):
    values = {key: value for key, value in vars(row).items() if not key.startswith("_")}
    if extra:
        values.update(extra)
    return values


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    current_season = db.scalar(select(Season).where(Season.is_current.is_(True)))
    now = datetime.now(timezone.utc)
    upcoming = db.scalars(
        select(Fixture)
        .where(
            Fixture.finished.is_(False),
            or_(Fixture.kickoff_time >= now, Fixture.kickoff_time.is_(None)),
        )
        .order_by(Fixture.kickoff_time.asc())
        .limit(5)
    ).all()
    recent = db.scalars(
        select(Fixture)
        .where(Fixture.finished.is_(True))
        .order_by(Fixture.kickoff_time.desc())
        .limit(5)
    ).all()
    latest_sync = db.scalar(select(SyncLog).order_by(SyncLog.started_at.desc()))
    club_count = db.scalar(select(func.count()).select_from(Club)) or 0
    player_count = db.scalar(select(func.count()).select_from(Player)) or 0

    return {
        "season": (
            {
                "id": current_season.id,
                "name": current_season.name,
                "start_date": current_season.start_date,
                "end_date": current_season.end_date,
            }
            if current_season
            else None
        ),
        "club_count": club_count,
        "player_count": player_count,
        "upcoming_fixtures": [
            {
                "id": fixture.id,
                "kickoff_time": fixture.kickoff_time,
                "status": fixture.status.value,
                "home_score": fixture.home_score,
                "away_score": fixture.away_score,
                "home_club": {"id": fixture.home_club.id, "name": fixture.home_club.name, "code": fixture.home_club.code, "logo_url": fixture.home_club.logo_url},
                "away_club": {"id": fixture.away_club.id, "name": fixture.away_club.name, "code": fixture.away_club.code, "logo_url": fixture.away_club.logo_url},
            }
            for fixture in upcoming
        ],
        "recent_results": [
            {
                "id": fixture.id,
                "kickoff_time": fixture.kickoff_time,
                "status": fixture.status.value,
                "home_score": fixture.home_score,
                "away_score": fixture.away_score,
                "home_club": {"id": fixture.home_club.id, "name": fixture.home_club.name, "code": fixture.home_club.code, "logo_url": fixture.home_club.logo_url},
                "away_club": {"id": fixture.away_club.id, "name": fixture.away_club.name, "code": fixture.away_club.code, "logo_url": fixture.away_club.logo_url},
            }
            for fixture in recent
        ],
        "latest_sync": (
            {
                "provider": latest_sync.provider,
                "status": latest_sync.status.value,
                "started_at": latest_sync.started_at,
                "completed_at": latest_sync.completed_at,
            }
            if latest_sync
            else None
        ),
        "standings_available": bool(club_count),
    }


@router.get("/standings")
def standings(season_id: int | None = None, db: Session = Depends(get_db)):
    season = (
        db.get(Season, season_id)
        if season_id is not None
        else db.scalar(select(Season).where(Season.is_current.is_(True)))
    )
    if season_id is not None and season is None:
        raise HTTPException(status_code=404, detail="Season not found")
    if season is None:
        return {
            "season_id": None,
            "season_name": None,
            "items": [],
            "available": False,
            "message": "Season data has not been synchronized.",
        }

    clubs = db.scalars(select(Club).order_by(Club.name.asc())).all()
    table = {
        club.id: {
            "club": {
                "id": club.id,
                "name": club.name,
                "code": club.code,
                "logo_url": club.logo_url,
            },
            "played": 0,
            "won": 0,
            "drawn": 0,
            "lost": 0,
            "goals_for": 0,
            "goals_against": 0,
            "points": 0,
        }
        for club in clubs
    }
    completed = db.scalars(
        select(Fixture).where(
            Fixture.season_id == season.id,
            Fixture.finished.is_(True),
            Fixture.home_score.is_not(None),
            Fixture.away_score.is_not(None),
        )
    ).all()
    for fixture in completed:
        home = table.get(fixture.home_club_id)
        away = table.get(fixture.away_club_id)
        if home is None or away is None:
            continue
        home_score = fixture.home_score
        away_score = fixture.away_score
        home["played"] += 1
        away["played"] += 1
        home["goals_for"] += home_score
        home["goals_against"] += away_score
        away["goals_for"] += away_score
        away["goals_against"] += home_score
        if home_score > away_score:
            home["won"] += 1
            home["points"] += 3
            away["lost"] += 1
        elif home_score < away_score:
            away["won"] += 1
            away["points"] += 3
            home["lost"] += 1
        else:
            home["drawn"] += 1
            away["drawn"] += 1
            home["points"] += 1
            away["points"] += 1

    standings_rows = []
    for row in table.values():
        row["goal_difference"] = row["goals_for"] - row["goals_against"]
        standings_rows.append(row)
    standings_rows.sort(
        key=lambda row: (
            -row["points"],
            -row["goal_difference"],
            -row["goals_for"],
            row["club"]["name"].casefold(),
        )
    )
    items = [{"position": index, **row} for index, row in enumerate(standings_rows, start=1)]
    return {
        "season_id": season.id,
        "season_name": season.name,
        "items": items,
        "available": bool(clubs),
        "message": (
            None
            if completed
            else "No completed results are available yet; all clubs are shown with zero points."
        ),
    }


@router.get("/fixtures")
def fixtures(
    season_id: int | None = None,
    gameweek_id: int | None = None,
    club_id: int | None = None,
    status: FixtureStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Fixture).where(
        Fixture.finished.is_(False),
        Fixture.kickoff_time >= datetime.now(timezone.utc),
        Fixture.status != FixtureStatus.CANCELLED,
    )
    if season_id:
        query = query.where(Fixture.season_id == season_id)
    if gameweek_id:
        query = query.where(Fixture.gameweek_id == gameweek_id)
    if club_id:
        query = query.where(or_(Fixture.home_club_id == club_id, Fixture.away_club_id == club_id))
    if status:
        query = query.where(Fixture.status == status)
    total = len(db.scalars(query).all())
    rows = db.scalars(
        query.options(selectinload(Fixture.home_club), selectinload(Fixture.away_club))
        .order_by(Fixture.kickoff_time.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {"items": serialize_fixture_list(rows), "total": total, "page": page, "page_size": page_size}


@router.get("/results")
def results(
    season_id: int | None = None,
    gameweek_id: int | None = None,
    club_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Fixture).where(Fixture.finished.is_(True))
    if season_id:
        query = query.where(Fixture.season_id == season_id)
    if gameweek_id:
        query = query.where(Fixture.gameweek_id == gameweek_id)
    if club_id:
        query = query.where(or_(Fixture.home_club_id == club_id, Fixture.away_club_id == club_id))
    total = len(db.scalars(query).all())
    rows = db.scalars(
        query.options(selectinload(Fixture.home_club), selectinload(Fixture.away_club))
        .order_by(Fixture.kickoff_time.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {"items": serialize_fixture_list(rows), "total": total, "page": page, "page_size": page_size}


def serialize_fixture_list(rows):
    return [
        {
            "id": row.id,
            "season_id": row.season_id,
            "gameweek_id": row.gameweek_id,
            "kickoff_time": row.kickoff_time,
            "status": row.status.value,
            "home_score": row.home_score,
            "away_score": row.away_score,
            "finished": row.finished,
            "home_club": {"id": row.home_club.id, "name": row.home_club.name, "code": row.home_club.code, "logo_url": row.home_club.logo_url},
            "away_club": {"id": row.away_club.id, "name": row.away_club.name, "code": row.away_club.code, "logo_url": row.away_club.logo_url},
        }
        for row in rows
    ]


@router.get("/clubs")
def clubs(
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Club)
    if search:
        pattern = f"%{search}%"
        query = query.where(or_(Club.name.ilike(pattern), Club.short_name.ilike(pattern), Club.code.ilike(pattern)))
    total = len(db.scalars(query).all())
    rows = db.scalars(query.order_by(Club.name.asc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {
        "items": [
            {
                "id": row.id,
                "name": row.name,
                "short_name": row.short_name,
                "code": row.code,
                "logo_url": row.logo_url,
                "stadium": row.stadium,
                "city": row.city,
            }
            for row in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/clubs/{club_id}")
def club_detail(club_id: int, db: Session = Depends(get_db)):
    club = db.get(Club, club_id)
    if club is None:
        raise HTTPException(status_code=404, detail="Club not found")
    squad = db.scalars(
        select(Player).where(Player.current_club_id == club_id).order_by(Player.full_name.asc())
    ).all()
    fpl_ids = {row.player_id: row for row in db.scalars(select(FPLPlayer).where(FPLPlayer.player_id.in_([player.id for player in squad]))).all()} if squad else {}
    fixtures = db.scalars(
        select(Fixture)
        .where(or_(Fixture.home_club_id == club_id, Fixture.away_club_id == club_id))
        .options(selectinload(Fixture.home_club), selectinload(Fixture.away_club))
        .order_by(Fixture.kickoff_time.desc())
        .limit(10)
    ).all()
    return {
        "club": {
            "id": club.id,
            "name": club.name,
            "short_name": club.short_name,
            "code": club.code,
            "logo_url": club.logo_url,
            "stadium": club.stadium,
            "city": club.city,
            "founded_year": club.founded_year,
        },
        "squad": [
            {
                "id": player.id,
                "full_name": player.full_name,
                "position": player.position.value,
                "photo_url": player.photo_url,
                "is_active": player.is_active,
                "fpl_points": fpl_ids[player.id].total_points if player.id in fpl_ids else None,
                "now_cost": fpl_ids[player.id].now_cost if player.id in fpl_ids else None,
            }
            for player in squad
        ],
        "fixtures": serialize_fixture_list(fixtures),
    }


@router.get("/players")
def players(
    search: str | None = None,
    club_id: int | None = None,
    position: PlayerPosition | None = None,
    sort: str = Query("name", pattern="^(name|points|price)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Player).options(selectinload(Player.current_club))
    if search:
        pattern = f"%{search}%"
        query = query.where(or_(Player.full_name.ilike(pattern), Player.web_name.ilike(pattern)))
    if club_id:
        query = query.where(Player.current_club_id == club_id)
    if position:
        query = query.where(Player.position == position)
    all_rows = db.scalars(query.options(selectinload(Player.current_club))).all()
    total = len(all_rows)
    fpl_rows = db.scalars(select(FPLPlayer).where(FPLPlayer.player_id.in_([row.id for row in all_rows]))).all() if all_rows else []
    fpl_ids = {row.player_id: row for row in fpl_rows}
    if sort == "points":
        all_rows.sort(key=lambda row: fpl_ids[row.id].total_points if row.id in fpl_ids else -1, reverse=True)
    elif sort == "price":
        all_rows.sort(key=lambda row: fpl_ids[row.id].now_cost if row.id in fpl_ids else -1, reverse=True)
    else:
        all_rows.sort(key=lambda row: row.full_name.lower())
    rows = all_rows[(page - 1) * page_size : page * page_size]
    return {
        "items": [
            {
                "id": row.id,
                "full_name": row.full_name,
                "web_name": row.web_name,
                "photo_url": row.photo_url,
                "position": row.position.value,
                "nationality": row.nationality,
                "is_active": row.is_active,
                "club": (
                    {
                        "id": row.current_club.id,
                        "name": row.current_club.name,
                        "code": row.current_club.code,
                        "logo_url": row.current_club.logo_url,
                    }
                    if row.current_club
                    else None
                ),
                "fpl_points": fpl_ids[row.id].total_points if row.id in fpl_ids else None,
                "now_cost": fpl_ids[row.id].now_cost if row.id in fpl_ids else None,
            }
            for row in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/players/{player_id}")
def player_detail(player_id: int, db: Session = Depends(get_db)):
    player = db.scalar(
        select(Player).options(selectinload(Player.current_club)).where(Player.id == player_id)
    )
    if player is None:
        raise HTTPException(status_code=404, detail="Player not found")
    fpl = db.scalar(select(FPLPlayer).where(FPLPlayer.player_id == player.id))
    return {
        "player": {
            "id": player.id,
            "first_name": player.first_name,
            "second_name": player.second_name,
            "full_name": player.full_name,
            "web_name": player.web_name,
            "date_of_birth": player.date_of_birth,
            "nationality": player.nationality,
            "position": player.position.value,
            "shirt_number": player.shirt_number,
            "photo_url": player.photo_url,
            "is_active": player.is_active,
            "club": (
                {
                    "id": player.current_club.id,
                    "name": player.current_club.name,
                    "code": player.current_club.code,
                    "logo_url": player.current_club.logo_url,
                }
                if player.current_club
                else None
            ),
        },
        "fpl": (
            {
                "now_cost": fpl.now_cost,
                "total_points": fpl.total_points,
                "event_points": fpl.event_points,
                "points_per_game": fpl.points_per_game,
                "selected_by_percent": fpl.selected_by_percent,
                "form": fpl.form,
                "goals_scored": fpl.goals_scored,
                "assists": fpl.assists,
            }
            if fpl
            else None
        ),
    }


@router.get("/seasons")
def seasons(db: Session = Depends(get_db)):
    rows = db.scalars(select(Season).order_by(Season.start_date.desc())).all()
    return {
        "items": [
            {
                "id": row.id,
                "name": row.name,
                "start_date": row.start_date,
                "end_date": row.end_date,
                "is_current": row.is_current,
            }
            for row in rows
        ]
    }


@router.get("/statistics")
def statistics(
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(FPLPlayer)
        .join(Player, Player.id == FPLPlayer.player_id)
        .options()
        .order_by(FPLPlayer.total_points.desc())
        .limit(limit)
    ).all()
    items = []
    for row in rows:
        player = db.get(Player, row.player_id)
        if player:
            items.append(
                {
                    "player_id": player.id,
                    "name": player.full_name,
                    "position": player.position.value,
                    "total_points": row.total_points,
                    "now_cost": row.now_cost,
                }
            )
    return {"items": items, "available": bool(items), "metric": "FPL total points"}
