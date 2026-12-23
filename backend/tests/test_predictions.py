from datetime import datetime, timedelta, timezone

from app.models.football import Club, Fixture, FixtureStatus, League, Season


def _create_season(db):
    league = League(name="Premier League", country="England", abbreviation="PL")
    db.add(league)
    db.flush()
    season = Season(
        league_id=league.id,
        name="2026/27",
        start_date=datetime.now(timezone.utc).date(),
        end_date=(datetime.now(timezone.utc) + timedelta(days=300)).date(),
        is_current=True,
    )
    db.add(season)
    db.flush()
    return season


def _create_club(db, name):
    club = Club(name=name, short_name=name, code=name[:3].upper())
    db.add(club)
    db.flush()
    return club


def _create_fixture(
    db,
    *,
    season_id,
    home,
    away,
    kickoff,
    home_score=None,
    away_score=None,
    finished=False,
):
    fixture = Fixture(
        season_id=season_id,
        home_club_id=home.id,
        away_club_id=away.id,
        kickoff_time=kickoff,
        status=FixtureStatus.FINISHED if finished else FixtureStatus.SCHEDULED,
        home_score=home_score,
        away_score=away_score,
        finished=finished,
    )
    db.add(fixture)
    db.flush()
    return fixture


def test_predictions_use_completed_results_and_return_valid_probabilities(client, db):
    season = _create_season(db)
    home = _create_club(db, "Arsenal")
    away = _create_club(db, "Brighton")
    home_opponent = _create_club(db, "Everton")
    away_opponent = _create_club(db, "West Ham")
    now = datetime.now(timezone.utc)

    for offset, (home_score, away_score) in enumerate(((2, 0), (3, 1), (1, 1)), start=1):
        _create_fixture(
            db,
            season_id=season.id,
            home=home,
            away=home_opponent,
            kickoff=now - timedelta(days=offset * 7),
            home_score=home_score,
            away_score=away_score,
            finished=True,
        )
    for offset, (home_score, away_score) in enumerate(((1, 2), (2, 1), (1, 3)), start=1):
        _create_fixture(
            db,
            season_id=season.id,
            home=away_opponent,
            away=away,
            kickoff=now - timedelta(days=offset * 7 + 1),
            home_score=home_score,
            away_score=away_score,
            finished=True,
        )
    upcoming = _create_fixture(
        db,
        season_id=season.id,
        home=home,
        away=away,
        kickoff=now + timedelta(days=7),
    )
    db.commit()

    response = client.get("/api/v1/premier-league/predictions")

    assert response.status_code == 200
    result = response.json()
    assert result["available"] is True
    assert result["league_sample_size"] == 6
    assert len(result["items"]) == 1
    item = result["items"][0]
    assert item["fixture_id"] == upcoming.id
    assert item["home_club"]["name"] == "Arsenal"
    assert item["away_club"]["name"] == "Brighton"
    assert item["prediction"]["sample_size"]["home_team_matches"] == 3
    assert item["prediction"]["sample_size"]["away_team_matches"] == 3
    assert sum(item["prediction"]["probabilities"].values()) == 100
    assert item["prediction"]["home_expected_goals"] > 0
    assert item["prediction"]["away_expected_goals"] > 0


def test_predictions_are_unavailable_when_season_history_is_insufficient(client, db):
    season = _create_season(db)
    home = _create_club(db, "Arsenal")
    away = _create_club(db, "Brighton")
    _create_fixture(
        db,
        season_id=season.id,
        home=home,
        away=away,
        kickoff=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.commit()

    response = client.get("/api/v1/premier-league/predictions")

    assert response.status_code == 200
    result = response.json()
    assert result["available"] is False
    assert "completed league matches" in result["message"]
    assert result["items"][0]["prediction"] is None
    assert result["items"][0]["unavailable_reason"]


def test_prediction_is_withheld_until_both_teams_have_enough_history(client, db):
    season = _create_season(db)
    home = _create_club(db, "Arsenal")
    away = _create_club(db, "Brighton")
    opponent = _create_club(db, "Everton")
    now = datetime.now(timezone.utc)
    for offset, (home_score, away_score) in enumerate(((2, 0), (1, 0)), start=1):
        _create_fixture(
            db,
            season_id=season.id,
            home=home,
            away=opponent,
            kickoff=now - timedelta(days=offset * 7),
            home_score=home_score,
            away_score=away_score,
            finished=True,
        )
    _create_fixture(
        db,
        season_id=season.id,
        home=opponent,
        away=away,
        kickoff=now - timedelta(days=21),
        home_score=1,
        away_score=2,
        finished=True,
    )
    _create_fixture(
        db,
        season_id=season.id,
        home=home,
        away=away,
        kickoff=now + timedelta(days=7),
    )
    db.commit()

    response = client.get("/api/v1/premier-league/predictions")

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["prediction"] is None
    assert item["unavailable_reason"] == (
        "Each team needs at least 3 completed matches this season."
    )
