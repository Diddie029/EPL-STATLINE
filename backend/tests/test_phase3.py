from datetime import date, datetime, timedelta, timezone

import pytest

from app.core.security import create_access_token, hash_password
from app.integrations.base import (
    ProviderAuthenticationError,
    ProviderError,
    ProviderNotFoundError,
    ProviderRateLimitError,
)
from app.integrations.football_data.client import FootballDataClient
from app.integrations.fpl.client import FPLClient
from app.integrations.http_client import ProviderHTTPClient
from app.models.fpl import FPLPlayer
from app.models.football import (
    Club,
    Fixture,
    League,
    MatchStatistics,
    Player,
    PlayerClubHistory,
    PlayerMatchStatistics,
    PlayerPosition,
    Season,
)
from app.models.sync import ProviderMapping, SyncLog
from app.models.user import User, UserRole
from app.services.sync_service import SyncService


def test_fpl_bootstrap_adapter(monkeypatch):
    payload = {"teams": [{"id": 1, "name": "Arsenal", "short_name": "ARS"}]}
    monkeypatch.setattr(FPLClient, "bootstrap", lambda self: payload)
    assert FPLClient().bootstrap() == payload


def test_fpl_fixture_and_live_adapters(monkeypatch):
    monkeypatch.setattr(FPLClient, "fixtures", lambda self, gameweek_id=None: [{"id": 10}])
    monkeypatch.setattr(FPLClient, "gameweek_live", lambda self, gameweek_id: {"elements": {}})
    assert FPLClient().fixtures()[0]["id"] == 10
    assert FPLClient().gameweek_live(1) == {"elements": {}}


def test_football_data_adapter(monkeypatch):
    monkeypatch.setattr(FootballDataClient, "teams", lambda self: {"teams": [{"id": 57}]})
    monkeypatch.setattr(FootballDataClient, "standings", lambda self: {"standings": []})
    assert FootballDataClient().teams()["teams"][0]["id"] == 57
    assert FootballDataClient().standings() == {"standings": []}


def test_provider_http_error_types():
    assert issubclass(ProviderAuthenticationError, ProviderError)
    assert issubclass(ProviderRateLimitError, ProviderError)
    assert issubclass(ProviderNotFoundError, ProviderError)


def test_invalid_http_json(monkeypatch):
    class InvalidResponse:
        status_code = 200

        def json(self):
            raise ValueError("invalid")

    class InvalidClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, *args, **kwargs):
            return InvalidResponse()

    monkeypatch.setattr("app.integrations.http_client.httpx.Client", InvalidClient)
    with pytest.raises(ProviderError, match="invalid JSON"):
        ProviderHTTPClient("https://example.test").get("resource")


def test_http_404_is_distinguished_from_provider_outage(monkeypatch):
    class NotFoundResponse:
        status_code = 404

    class NotFoundClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, *args, **kwargs):
            return NotFoundResponse()

    monkeypatch.setattr("app.integrations.http_client.httpx.Client", NotFoundClient)
    with pytest.raises(ProviderNotFoundError):
        ProviderHTTPClient("https://example.test").get("missing")


def test_club_sync_upsert_and_duplicate_prevention(db, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "football_data_enabled", False)
    db.add(
        Club(
            name="Arsenal",
            short_name="Arsenal",
            code="ARS",
            external_id="football-data:57",
        )
    )
    db.commit()
    payload = {"teams": [{"id": 1, "name": "Arsenal", "short_name": "ARS"}]}
    monkeypatch.setattr(FPLClient, "bootstrap", lambda self: payload)

    service = SyncService(db)
    first = service.sync_clubs()
    assert first.status.value == "SUCCESS"
    club = db.query(Club).filter_by(name="Arsenal").one()
    assert club.logo_url == "https://resources.premierleague.com/premierleague/badges/70/t1.png"
    second = service.sync_clubs()
    assert second.status.value == "SUCCESS"
    assert db.query(SyncLog).count() >= 2
    assert db.query(Club).filter(Club.name == "Arsenal").count() == 1


def test_fpl_club_sync_merges_provider_duplicates_and_relinks_data(db, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "football_data_enabled", False)
    league = League(name="Premier League", country="England", abbreviation="PL")
    db.add(league)
    db.flush()
    season = Season(
        league_id=league.id,
        name="2026/27",
        start_date=date(2026, 7, 1),
        end_date=date(2027, 6, 30),
        is_current=True,
    )
    fpl_club = Club(
        name="Arsenal",
        short_name="ARS",
        code="FPL1",
        external_id="fpl:1",
    )
    duplicate = Club(
        name="Arsenal FC",
        short_name="Arsenal",
        code="ARS",
        logo_url="https://example.test/arsenal.svg",
        external_id="football-data:57",
    )
    away_club = Club(name="Chelsea", short_name="CHE", code="CHE")
    db.add_all([season, fpl_club, duplicate, away_club])
    db.flush()
    player = Player(
        first_name="Test",
        second_name="Player",
        full_name="Test Player",
        web_name="Test",
        position=PlayerPosition.FORWARD,
        current_club_id=duplicate.id,
        external_id="test:player:1",
    )
    db.add(player)
    db.flush()
    fixture = Fixture(
        season_id=season.id,
        home_club_id=duplicate.id,
        away_club_id=away_club.id,
        kickoff_time=datetime.now(timezone.utc) + timedelta(days=1),
        external_id="test:fixture:1",
    )
    db.add(fixture)
    db.flush()
    db.add_all(
        [
            MatchStatistics(fixture_id=fixture.id, club_id=duplicate.id, shots=7),
            PlayerMatchStatistics(fixture_id=fixture.id, player_id=player.id, club_id=duplicate.id),
            PlayerClubHistory(
                player_id=player.id,
                club_id=duplicate.id,
                season_id=season.id,
                start_date=date(2026, 7, 1),
                is_current=True,
            ),
            ProviderMapping(
                provider="fpl",
                entity_type="club",
                provider_id="1",
                internal_id=fpl_club.id,
            ),
            ProviderMapping(
                provider="football-data",
                entity_type="club",
                provider_id="57",
                internal_id=duplicate.id,
            ),
        ]
    )
    db.commit()
    monkeypatch.setattr(
        FPLClient,
        "bootstrap",
        lambda self: {"teams": [{"id": 1, "name": "Arsenal", "short_name": "ARS"}]},
    )

    log = SyncService(db).sync_clubs()

    assert log.status.value == "SUCCESS"
    assert db.query(Club).filter(Club.name.ilike("%Arsenal%")).count() == 1
    assert player.current_club_id == fpl_club.id
    assert fixture.home_club_id == fpl_club.id
    assert db.query(MatchStatistics).filter_by(club_id=fpl_club.id).one().shots == 7
    assert db.query(PlayerMatchStatistics).filter_by(club_id=fpl_club.id).count() == 1
    assert db.query(PlayerClubHistory).filter_by(club_id=fpl_club.id).count() == 1
    assert {
        mapping.internal_id
        for mapping in db.query(ProviderMapping).filter_by(entity_type="club").all()
    } == {fpl_club.id}


def test_fpl_sync_collapses_twenty_provider_club_pairs(db, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "football_data_enabled", False)
    teams = [
        ("Arsenal", "ARS", "Arsenal FC", "57"),
        ("Aston Villa", "AVL", "Aston Villa FC", "58"),
        ("Bournemouth", "BOU", "AFC Bournemouth", "1044"),
        ("Brentford", "BRE", "Brentford FC", "402"),
        ("Brighton", "BHA", "Brighton & Hove Albion FC", "397"),
        ("Chelsea", "CHE", "Chelsea FC", "61"),
        ("Coventry City", "COV", "Coventry City FC", "1076"),
        ("Crystal Palace", "CRY", "Crystal Palace FC", "354"),
        ("Everton", "EVE", "Everton FC", "62"),
        ("Fulham", "FUL", "Fulham FC", "63"),
        ("Hull City", "HUL", "Hull City AFC", "322"),
        ("Ipswich Town", "IPS", "Ipswich Town FC", "349"),
        ("Leeds", "LEE", "Leeds United FC", "341"),
        ("Liverpool", "LIV", "Liverpool FC", "64"),
        ("Man City", "MCI", "Manchester City FC", "65"),
        ("Man Utd", "MUN", "Manchester United FC", "66"),
        ("Newcastle", "NEW", "Newcastle United FC", "67"),
        ("Nott'm Forest", "NFO", "Nottingham Forest FC", "351"),
        ("Spurs", "TOT", "Tottenham Hotspur FC", "73"),
        ("Sunderland", "SUN", "Sunderland AFC", "71"),
    ]
    clubs = []
    for index, (name, code, _, football_data_id) in enumerate(teams, start=1):
        clubs.extend(
            [
                Club(name=name, short_name=code, code=f"FPL{index}", external_id=f"fpl:{index}"),
                Club(
                    name=teams[index - 1][2],
                    short_name=name,
                    code=code if code != "NFO" else "NOT",
                    external_id=f"football-data:{football_data_id}",
                ),
            ]
        )
    db.add_all(clubs)
    db.flush()
    db.add_all(
        [
            ProviderMapping(
                provider="fpl",
                entity_type="club",
                provider_id=str(index),
                internal_id=clubs[(index - 1) * 2].id,
            )
            for index in range(1, len(teams) + 1)
        ]
    )
    db.commit()
    payload = {
        "teams": [
            {"id": index, "name": name, "short_name": code}
            for index, (name, code, _, _) in enumerate(teams, start=1)
        ]
    }
    monkeypatch.setattr(FPLClient, "bootstrap", lambda self: payload)

    log = SyncService(db).sync_clubs()

    assert log.status.value == "SUCCESS"
    assert db.query(Club).count() == 20
    assert db.query(ProviderMapping).filter_by(provider="football-data", entity_type="club").count() == 20


def test_gameweek_sync_and_sync_log(db, monkeypatch):
    league = League(name="Premier League", country="England", abbreviation="PL", external_id="PL")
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
    db.commit()

    payload = {
        "events": [
            {
                "id": 1,
                "deadline_time": "2026-08-14T18:00:00Z",
                "finished": False,
                "is_current": True,
            }
        ]
    }
    monkeypatch.setattr(FPLClient, "bootstrap", lambda self: payload)
    log = SyncService(db).sync_gameweeks()
    assert log.status.value == "SUCCESS"
    assert log.records_fetched == 1


def test_player_sync_stores_fpl_photo_url(db, monkeypatch):
    club = Club(name="Existing Club", short_name="EC", code="EC")
    db.add(club)
    db.flush()
    player = Player(
        first_name="Erling",
        second_name="Haaland",
        full_name="Erling Haaland",
        web_name="Haaland",
        position=PlayerPosition.FORWARD,
        current_club_id=club.id,
        external_id="fpl:1",
    )
    db.add(player)
    db.commit()
    payload = {
        "elements": [
            {
                "id": 1,
                "team": 1,
                "photo": "118748.jpg",
                "first_name": "Erling",
                "second_name": "Haaland",
                "web_name": "Haaland",
                "element_type": 4,
                "now_cost": 150,
                "points_per_game": "5.2",
                "form": "6.1",
                "selected_by_percent": "42.3",
            }
        ]
    }
    monkeypatch.setattr(FPLClient, "bootstrap", lambda self: payload)

    log = SyncService(db).sync_players()

    player = db.query(Player).filter_by(external_id="fpl:1").one()
    assert log.status.value == "SUCCESS"
    assert player.photo_url == (
        "https://resources.premierleague.com/premierleague/photos/players/110x140/p118748.png"
    )
    assert player.current_club_id == club.id
    fpl_player = db.query(FPLPlayer).filter_by(player_id=player.id).one()
    assert float(fpl_player.points_per_game) == 5.2
    assert float(fpl_player.form) == 6.1
    assert float(fpl_player.selected_by_percent) == 42.3


def test_fpl_fixture_sync_creates_season_and_club_mappings(db, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "football_data_enabled", False)
    bootstrap = {
        "teams": [
            {"id": 1, "name": "Arsenal", "short_name": "ARS"},
            {"id": 2, "name": "Chelsea", "short_name": "CHE"},
        ]
    }
    fixtures = [
        {
            "id": 10,
            "team_h": 1,
            "team_a": 2,
            "event": 1,
            "kickoff_time": "2027-01-01T15:00:00Z",
            "finished": False,
            "started": False,
        }
    ]
    monkeypatch.setattr(FPLClient, "bootstrap", lambda self: bootstrap)
    monkeypatch.setattr(FPLClient, "fixtures", lambda self, gameweek_id=None: fixtures)

    club_log = SyncService(db).sync_clubs()
    fixture_log = SyncService(db).sync_fixtures()

    assert club_log.status.value == "SUCCESS"
    assert fixture_log.status.value == "SUCCESS"
    assert db.query(Season).filter_by(is_current=True).count() == 1
    assert db.query(Club).filter_by(name="Arsenal").one().logo_url.endswith("/t1.png")
    assert db.query(Fixture).filter_by(external_id="fpl:10").one().status.value == "SCHEDULED"


def test_sync_admin_permissions(client, db):
    unauthorized = client.post("/api/v1/admin/sync/clubs")
    assert unauthorized.status_code in (401, 403)

    regular = User(
        username="regularsync",
        email="regularsync@example.com",
        hashed_password=hash_password("securepass1"),
        role=UserRole.USER,
    )
    admin = User(
        username="adminsync",
        email="adminsync@example.com",
        hashed_password=hash_password("securepass1"),
        role=UserRole.ADMIN,
    )
    db.add_all([regular, admin])
    db.commit()

    regular_token = create_access_token(str(regular.id), regular.role.value)
    admin_token = create_access_token(str(admin.id), admin.role.value)

    regular_response = client.post(
        "/api/v1/admin/sync/clubs",
        headers={"Authorization": f"Bearer {regular_token}"},
    )
    assert regular_response.status_code == 403

    admin_response = client.get(
        "/api/v1/admin/sync/status",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_response.status_code == 200
