from collections import Counter
from datetime import date, datetime, timedelta, timezone

from app.core.security import create_access_token
from app.integrations.base import ProviderNotFoundError
from app.integrations.fpl.client import FPLClient
from app.models.football import Club, Fixture, League, Player, PlayerPosition, Season, Gameweek
from app.models.fpl import FPLManager, FPLPlayer
from app.models.user import User, UserRole


def create_fpl_user(db):
    user = User(
        username="fplmanager",
        email="fplmanager@example.com",
        hashed_password="test-hash",
        role=UserRole.USER,
    )
    db.add(user)
    db.commit()
    return user, {"Authorization": f"Bearer {create_access_token(str(user.id), user.role.value)}"}


def create_planning_data(db):
    league = League(name="Premier League", country="England", abbreviation="EPL")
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
    gameweek = Gameweek(
        season_id=season.id,
        gameweek_number=1,
        deadline_time=datetime.now(timezone.utc) + timedelta(days=1),
        is_current=True,
    )
    clubs = [
        Club(name=f"Club {number}", short_name=f"C{number}", code=f"C{number}")
        for number in range(5)
    ]
    db.add_all([gameweek, *clubs])
    db.flush()
    positions = [
        PlayerPosition.GOALKEEPER,
        PlayerPosition.GOALKEEPER,
        *([PlayerPosition.DEFENDER] * 5),
        *([PlayerPosition.MIDFIELDER] * 5),
        *([PlayerPosition.FORWARD] * 3),
    ]
    for index, position in enumerate(positions):
        player = Player(
            second_name=f"Player {index}",
            full_name=f"FPL Player {index}",
            web_name=f"Player {index}",
            position=position,
            current_club_id=clubs[index % len(clubs)].id,
            external_id=f"fpl:{index + 1}",
        )
        db.add(player)
        db.flush()
        db.add(
            FPLPlayer(
                player_id=player.id,
                external_id=str(index + 1),
                now_cost=60,
                total_points=40 + index,
                points_per_game=4.0 + index / 10,
                form=4.5 + index / 10,
            )
        )
    db.add(
        Fixture(
            season_id=season.id,
            gameweek_id=gameweek.id,
            home_club_id=clubs[0].id,
            away_club_id=clubs[1].id,
            kickoff_time=datetime.now(timezone.utc) + timedelta(days=2),
        )
    )
    db.commit()
    return gameweek


def test_manager_link_verifies_profile_and_returns_team_picks(client, db, monkeypatch):
    user, headers = create_fpl_user(db)
    club = Club(name="Example Club", short_name="EX", code="EX")
    db.add(club)
    db.flush()
    player = Player(
        second_name="Forward",
        full_name="Example Forward",
        web_name="Forward",
        position=PlayerPosition.FORWARD,
        current_club_id=club.id,
        photo_url="https://example.test/forward.png",
    )
    db.add(player)
    db.flush()
    db.add(FPLPlayer(player_id=player.id, external_id="42", now_cost=75))
    db.commit()

    profile = {
        "id": 12345,
        "name": "Example XI",
        "summary_overall_points": 500,
        "summary_overall_rank": 123456,
        "current_event": 1,
        "last_deadline_bank": 15,
        "last_deadline_value": 1000,
    }
    monkeypatch.setattr(FPLClient, "manager", lambda self, manager_id: profile)
    monkeypatch.setattr(
        FPLClient,
        "manager_history",
        lambda self, manager_id: {"current": [{"event": 1, "points": 50}], "past": [], "chips": []},
    )
    monkeypatch.setattr(
        FPLClient,
        "manager_picks",
        lambda self, manager_id, gameweek_id: {
            "active_chip": None,
            "entry_history": {"event": gameweek_id, "points": 50},
            "picks": [
                {
                    "element": 42,
                    "position": 1,
                    "is_captain": True,
                    "is_vice_captain": False,
                    "multiplier": 2,
                }
            ],
        },
    )

    linked = client.post(
        "/api/v1/fpl/manager",
        json={"fpl_manager_id": 12345},
        headers=headers,
    )
    assert linked.status_code == 201
    assert linked.json()["team_name"] == "Example XI"
    assert linked.json()["overall_rank"] == 123456

    manager = client.get("/api/v1/fpl/manager", headers=headers)
    assert manager.status_code == 200
    assert manager.json()["overall_points"] == 500

    history = client.get("/api/v1/fpl/manager/history", headers=headers)
    assert history.status_code == 200
    assert history.json()["current"][0]["points"] == 50

    picks = client.get("/api/v1/fpl/manager/picks?gameweek=1", headers=headers)
    assert picks.status_code == 200
    assert picks.json()["picks"][0]["player"]["name"] == "Forward"
    assert picks.json()["picks"][0]["multiplier"] == 2

    unlinked = client.delete("/api/v1/fpl/manager", headers=headers)
    assert unlinked.status_code == 204
    assert client.get("/api/v1/fpl/manager", headers=headers).status_code == 404
    assert db.query(FPLManager).filter_by(user_id=user.id).count() == 0


def test_invalid_manager_id_is_not_saved(client, db, monkeypatch):
    _, headers = create_fpl_user(db)

    def missing_manager(self, manager_id):
        raise ProviderNotFoundError("missing")

    monkeypatch.setattr(FPLClient, "manager", missing_manager)
    response = client.post(
        "/api/v1/fpl/manager",
        json={"fpl_manager_id": 999999},
        headers=headers,
    )

    assert response.status_code == 404
    assert db.query(FPLManager).count() == 0


def test_gameweek_scout_and_optimizer_return_valid_squad(client, db):
    gameweek = create_planning_data(db)
    user, headers = create_fpl_user(db)
    assert user.id

    events = client.get("/api/v1/fpl/events")
    assert events.status_code == 200
    assert events.json()["selected_gameweek"] == 1
    assert events.json()["items"][0]["gameweek"] == 1

    scout = client.get("/api/v1/fpl/scout-picks?gameweek=1")
    assert scout.status_code == 200
    assert scout.json()["gameweek"] == 1
    assert len(scout.json()["picks"]["GOALKEEPER"]) == 2
    assert len(scout.json()["picks"]["DEFENDER"]) == 3

    optimized = client.get("/api/v1/fpl/optimizer?gameweek=1", headers=headers)
    assert optimized.status_code == 200
    squad = optimized.json()["optimal_squad"]
    assert len(squad["players"]) == 15
    assert squad["total_cost"] <= squad["budget"] == 1000
    assert squad["captain_player_id"] != squad["vice_captain_player_id"]
    assert Counter(player["position"] for player in squad["players"]) == {
        "GOALKEEPER": 2,
        "DEFENDER": 5,
        "MIDFIELDER": 5,
        "FORWARD": 3,
    }
    assert max(Counter(player["club_id"] for player in squad["players"]).values()) <= 3
    assert optimized.json()["linked_team_lineup"] is None
    assert gameweek.gameweek_number == 1


def test_optimizer_uses_linked_fpl_squad_for_best_lineup(client, db, monkeypatch):
    gameweek = create_planning_data(db)
    user, headers = create_fpl_user(db)
    db.add(FPLManager(user_id=user.id, fpl_manager_id=12345, team_name="Example XI"))
    db.commit()
    monkeypatch.setattr(
        FPLClient,
        "manager",
        lambda self, manager_id: {"id": manager_id, "current_event": 1, "last_deadline_event": 1},
    )
    monkeypatch.setattr(
        FPLClient,
        "manager_picks",
        lambda self, manager_id, gameweek_id: {
            "entry_history": {"event": gameweek_id},
            "picks": [
                {"element": player_id}
                for player_id in range(1, 16)
            ],
        },
    )

    response = client.get("/api/v1/fpl/optimizer?gameweek=1", headers=headers)

    assert response.status_code == 200
    lineup = response.json()["linked_team_lineup"]
    assert len(lineup["players"]) == 11
    assert lineup["formation"] in {"3-4-3", "3-5-2", "4-3-3", "4-4-2", "4-5-1", "5-2-3", "5-3-2", "5-4-1"}
    assert lineup["source_gameweek"] == 1
    assert lineup["captain_player_id"] != lineup["vice_captain_player_id"]
    assert gameweek.gameweek_number == 1
