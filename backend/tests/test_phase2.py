from datetime import date, datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.security import create_access_token, hash_password
from app.integrations.fpl.client import FPLClient
from app.models.football import (
    Club,
    Fixture,
    FixtureStatus,
    Gameweek,
    League,
    Player,
    PlayerClubHistory,
    PlayerPosition,
    Season,
)
from app.models.fpl import FPLManager, FPLPlayer, FPLPlayerGameweek, FPLSquad, FPLSquadPlayer, FPLTransfer
from app.models.user import User, UserRole
from app.services.squad_validation import SquadValidationError, validate_squad_composition


def create_season(db):
    league = League(name="Premier League", country="England", abbreviation="EPL", external_id="league-1")
    db.add(league)
    db.flush()
    season = Season(
        league_id=league.id,
        name="2026/27",
        start_date=date(2026, 8, 1),
        end_date=date(2027, 5, 31),
        is_current=True,
    )
    db.add(season)
    db.flush()
    gameweek = Gameweek(season_id=season.id, gameweek_number=1, is_current=True)
    db.add(gameweek)
    db.flush()
    return league, season, gameweek


def test_phase2_relationships_and_history(db):
    league, season, gameweek = create_season(db)
    club = Club(name="Example City", short_name="EXC", code="EXC", external_id="club-1")
    db.add(club)
    db.flush()
    player = Player(
        second_name="Forward",
        full_name="Example Forward",
        web_name="Forward",
        position=PlayerPosition.FORWARD,
        current_club_id=club.id,
    )
    db.add(player)
    db.flush()
    history = PlayerClubHistory(
        player_id=player.id,
        club_id=club.id,
        season_id=season.id,
        start_date=date(2026, 8, 1),
        is_current=True,
    )
    db.add(history)
    db.commit()

    assert season.league_id == league.id
    assert gameweek.season_id == season.id
    assert player.current_club_id == club.id
    assert history.player_id == player.id


def test_season_and_gameweek_unique_constraints(db):
    league, season, gameweek = create_season(db)
    db.commit()
    duplicate_season = Season(
        league_id=league.id,
        name="2026/27",
        start_date=date(2026, 8, 1),
        end_date=date(2027, 5, 31),
    )
    db.add(duplicate_season)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    db.add(Gameweek(season_id=season.id, gameweek_number=1))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_fixture_rejects_same_club(db):
    _, season, gameweek = create_season(db)
    club = Club(name="Same Club", short_name="SAME", code="SAM")
    db.add(club)
    db.flush()
    fixture = Fixture(
        season_id=season.id,
        gameweek_id=gameweek.id,
        home_club_id=club.id,
        away_club_id=club.id,
        kickoff_time=datetime(2026, 8, 15, 15, 0, tzinfo=timezone.utc),
        status=FixtureStatus.SCHEDULED,
    )
    db.add(fixture)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_fpl_records_and_unique_gameweek(db):
    _, _, gameweek = create_season(db)
    club = Club(name="FPL Club", short_name="FPC", code="FPC")
    db.add(club)
    db.flush()
    player = Player(
        second_name="FPL",
        full_name="FPL Player",
        web_name="FPL",
        position=PlayerPosition.MIDFIELDER,
        current_club_id=club.id,
    )
    db.add(player)
    db.flush()
    fpl_player = FPLPlayer(player_id=player.id, external_id="101", now_cost=75)
    db.add(fpl_player)
    db.flush()
    row = FPLPlayerGameweek(
        fpl_player_id=fpl_player.id,
        gameweek_id=gameweek.id,
        total_points=6,
        value=75,
    )
    db.add(row)
    db.commit()
    assert row.value == 75

    db.add(FPLPlayerGameweek(fpl_player_id=fpl_player.id, gameweek_id=gameweek.id, value=76))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_manager_user_relationship(db):
    user = User(
        username="fpluser",
        email="fpl@example.com",
        hashed_password=hash_password("securepass1"),
        role=UserRole.USER,
    )
    db.add(user)
    db.flush()
    manager = FPLManager(user_id=user.id, fpl_manager_id=12345, team_name="Test XI")
    db.add(manager)
    db.commit()
    db.refresh(manager)

    assert manager.user_id == user.id
    assert user.fpl_manager.id == manager.id

    duplicate = FPLManager(user_id=user.id, fpl_manager_id=12346)
    db.add(duplicate)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_duplicate_squad_player_constraint(db):
    _, _, gameweek = create_season(db)
    user = User(username="squaduser", email="squad@example.com", hashed_password="hash")
    db.add(user)
    db.flush()
    manager = FPLManager(user_id=user.id, fpl_manager_id=56789)
    db.add(manager)
    db.flush()
    club = Club(name="Squad Club", short_name="SQC", code="SQC")
    db.add(club)
    db.flush()
    player = Player(
        second_name="Squad",
        full_name="Squad Player",
        web_name="Squad",
        position=PlayerPosition.GOALKEEPER,
        current_club_id=club.id,
    )
    vice_player = Player(
        second_name="Vice",
        full_name="Vice Player",
        web_name="Vice",
        position=PlayerPosition.GOALKEEPER,
        current_club_id=club.id,
    )
    db.add_all([player, vice_player])
    db.flush()
    squad = FPLSquad(
        manager_id=manager.id,
        gameweek_id=gameweek.id,
        formation="3-4-3",
        captain_player_id=player.id,
        vice_captain_player_id=vice_player.id,
    )
    db.add(squad)
    db.flush()
    db.add(FPLSquadPlayer(squad_id=squad.id, player_id=player.id))
    db.commit()
    db.add(FPLSquadPlayer(squad_id=squad.id, player_id=player.id))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_squad_validator_composition(db):
    club = Club(name="Valid Squad Club", short_name="VSC", code="VSC")
    db.add(club)
    db.flush()
    compositions = [
        (PlayerPosition.GOALKEEPER, 2),
        (PlayerPosition.DEFENDER, 5),
        (PlayerPosition.MIDFIELDER, 5),
        (PlayerPosition.FORWARD, 3),
    ]
    players = []
    for position, count in compositions:
        for number in range(count):
            players.append(
                Player(
                    second_name=f"{position.value}{number}",
                    full_name=f"{position.value} {number}",
                    web_name=f"{position.value}{number}",
                    position=position,
                    current_club_id=club.id,
                )
            )
    db.add_all(players)
    db.flush()

    entries = []
    for index, player in enumerate(players):
        entries.append(
            FPLSquadPlayer(
                player_id=player.id,
                is_starting=index < 11,
                is_captain=index == 0,
                is_vice_captain=index == 1,
                bench_position=None if index < 11 else index + 1,
            )
        )
    validate_squad_composition(db, 0, entries)

    entries[1].is_captain = True
    with pytest.raises(SquadValidationError):
        validate_squad_composition(db, 0, entries)


def test_transfer_relationship(db):
    _, _, gameweek = create_season(db)
    user = User(username="transfer", email="transfer@example.com", hashed_password="hash")
    club = Club(name="Transfer Club", short_name="TRN", code="TRN")
    db.add_all([user, club])
    db.flush()
    manager = FPLManager(user_id=user.id, fpl_manager_id=77777)
    player_in = Player(second_name="In", full_name="Player In", web_name="In", position=PlayerPosition.FORWARD)
    player_out = Player(second_name="Out", full_name="Player Out", web_name="Out", position=PlayerPosition.FORWARD)
    db.add_all([manager, player_in, player_out])
    db.flush()
    transfer = FPLTransfer(
        manager_id=manager.id,
        gameweek_id=gameweek.id,
        player_in_id=player_in.id,
        player_out_id=player_out.id,
        transfer_cost=4,
        transfer_date=datetime(2026, 8, 10, tzinfo=timezone.utc),
    )
    db.add(transfer)
    db.commit()
    assert transfer.manager_id == manager.id


def test_phase2_pagination_and_manager_authorization(client, db, monkeypatch):
    league, _, _ = create_season(db)
    db.commit()
    response = client.get("/api/v1/leagues?page=1&page_size=20")
    assert response.status_code == 200
    assert response.json()["total"] == 1

    unauthorized = client.get("/api/v1/fpl/manager")
    assert unauthorized.status_code in (401, 403)

    user = User(
        username="linked",
        email="linked@example.com",
        hashed_password="unused",
        role=UserRole.USER,
    )
    db.add(user)
    db.commit()
    token = create_access_token(str(user.id), user.role.value)
    monkeypatch.setattr(
        FPLClient,
        "manager",
        lambda self, manager_id: {"id": manager_id, "name": "Linked XI"},
    )
    linked = client.post(
        "/api/v1/fpl/manager",
        json={"fpl_manager_id": 99999, "team_name": "Linked XI"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert linked.status_code == 201
    assert linked.json()["fpl_manager_id"] == 99999
