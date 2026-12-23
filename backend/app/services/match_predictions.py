from collections import defaultdict
from datetime import datetime, timezone
from math import exp

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.football import Fixture, FixtureStatus, Season

MIN_TEAM_MATCHES = 3
PRIOR_MATCHES = 3
MAX_GOALS = 12
MAX_EXPECTED_GOALS = 8.0


def _smooth_rate(goals: int, matches: int, prior_rate: float) -> float:
    return (goals + prior_rate * PRIOR_MATCHES) / (matches + PRIOR_MATCHES)


def _poisson_distribution(expected_goals: float) -> list[float]:
    probabilities = [exp(-expected_goals)]
    for goals in range(1, MAX_GOALS + 1):
        probabilities.append(probabilities[-1] * expected_goals / goals)
    return probabilities


def _prediction(home_expected: float, away_expected: float) -> dict[str, object]:
    home_expected = min(max(home_expected, 0.05), MAX_EXPECTED_GOALS)
    away_expected = min(max(away_expected, 0.05), MAX_EXPECTED_GOALS)
    home_scores = _poisson_distribution(home_expected)
    away_scores = _poisson_distribution(away_expected)
    score_probabilities = [
        (home_goals, away_goals, home_probability * away_probability)
        for home_goals, home_probability in enumerate(home_scores)
        for away_goals, away_probability in enumerate(away_scores)
    ]
    total_probability = sum(probability for _, _, probability in score_probabilities)
    home_probability = sum(
        probability for home_goals, away_goals, probability in score_probabilities
        if home_goals > away_goals
    ) / total_probability
    draw_probability = sum(
        probability for home_goals, away_goals, probability in score_probabilities
        if home_goals == away_goals
    ) / total_probability
    home_percent = round(home_probability * 100, 1)
    draw_percent = round(draw_probability * 100, 1)
    away_percent = round(100 - home_percent - draw_percent, 1)
    most_likely_home, most_likely_away, _ = max(score_probabilities, key=lambda score: score[2])
    return {
        "home_expected_goals": round(home_expected, 2),
        "away_expected_goals": round(away_expected, 2),
        "probabilities": {
            "home_win": home_percent,
            "draw": draw_percent,
            "away_win": away_percent,
        },
        "most_likely_score": {
            "home": most_likely_home,
            "away": most_likely_away,
        },
    }


def get_match_predictions(
    db: Session,
    *,
    season_id: int | None = None,
    gameweek_id: int | None = None,
    club_id: int | None = None,
) -> dict[str, object]:
    season = (
        db.get(Season, season_id)
        if season_id is not None
        else db.scalar(select(Season).where(Season.is_current.is_(True)))
    )
    if season_id is not None and season is None:
        return {
            "season_id": season_id,
            "season_name": None,
            "available": False,
            "message": "Season not found.",
            "model": "poisson-goals-v1",
            "items": [],
        }
    if season is None:
        return {
            "season_id": None,
            "season_name": None,
            "available": False,
            "message": "Season data has not been synchronized.",
            "model": "poisson-goals-v1",
            "items": [],
        }

    completed = db.scalars(
        select(Fixture).where(
            Fixture.season_id == season.id,
            Fixture.finished.is_(True),
            Fixture.home_score.is_not(None),
            Fixture.away_score.is_not(None),
        )
    ).all()
    league_home_goals = sum(fixture.home_score for fixture in completed)
    league_away_goals = sum(fixture.away_score for fixture in completed)
    league_match_count = len(completed)
    league_home_average = league_home_goals / league_match_count if league_match_count else 0
    league_away_average = league_away_goals / league_match_count if league_match_count else 0

    team_stats: dict[int, dict[str, int]] = defaultdict(
        lambda: {
            "matches": 0,
            "home_matches": 0,
            "home_goals_for": 0,
            "home_goals_against": 0,
            "away_matches": 0,
            "away_goals_for": 0,
            "away_goals_against": 0,
        }
    )
    for fixture in completed:
        home = team_stats[fixture.home_club_id]
        away = team_stats[fixture.away_club_id]
        home["matches"] += 1
        home["home_matches"] += 1
        home["home_goals_for"] += fixture.home_score
        home["home_goals_against"] += fixture.away_score
        away["matches"] += 1
        away["away_matches"] += 1
        away["away_goals_for"] += fixture.away_score
        away["away_goals_against"] += fixture.home_score

    now = datetime.now(timezone.utc)
    fixture_query = (
        select(Fixture)
        .options(
            selectinload(Fixture.home_club),
            selectinload(Fixture.away_club),
            selectinload(Fixture.gameweek),
        )
        .where(
            Fixture.season_id == season.id,
            Fixture.finished.is_(False),
            Fixture.kickoff_time >= now,
            Fixture.status.in_((FixtureStatus.SCHEDULED, FixtureStatus.POSTPONED)),
        )
    )
    if gameweek_id is not None:
        fixture_query = fixture_query.where(Fixture.gameweek_id == gameweek_id)
    if club_id is not None:
        fixture_query = fixture_query.where(
            or_(Fixture.home_club_id == club_id, Fixture.away_club_id == club_id)
        )
    upcoming = db.scalars(
        fixture_query.order_by(Fixture.kickoff_time.asc(), Fixture.id.asc())
    ).all()

    predictions_available = (
        league_match_count >= MIN_TEAM_MATCHES
        and league_home_average > 0
        and league_away_average > 0
    )
    items = []
    for fixture in upcoming:
        home_stats = team_stats[fixture.home_club_id]
        away_stats = team_stats[fixture.away_club_id]
        prediction = None
        unavailable_reason = None
        if not predictions_available:
            unavailable_reason = "More completed league results are needed to calculate estimates."
        elif (
            home_stats["matches"] < MIN_TEAM_MATCHES
            or away_stats["matches"] < MIN_TEAM_MATCHES
        ):
            unavailable_reason = (
                f"Each team needs at least {MIN_TEAM_MATCHES} completed matches this season."
            )
        else:
            home_attack_rate = _smooth_rate(
                home_stats["home_goals_for"],
                home_stats["home_matches"],
                league_home_average,
            )
            away_defence_rate = _smooth_rate(
                away_stats["away_goals_against"],
                away_stats["away_matches"],
                league_home_average,
            )
            away_attack_rate = _smooth_rate(
                away_stats["away_goals_for"],
                away_stats["away_matches"],
                league_away_average,
            )
            home_defence_rate = _smooth_rate(
                home_stats["home_goals_against"],
                home_stats["home_matches"],
                league_away_average,
            )
            home_expected = (
                league_home_average
                * home_attack_rate / league_home_average
                * away_defence_rate / league_home_average
            )
            away_expected = (
                league_away_average
                * away_attack_rate / league_away_average
                * home_defence_rate / league_away_average
            )
            prediction = {
                **_prediction(home_expected, away_expected),
                "sample_size": {
                    "home_team_matches": home_stats["matches"],
                    "away_team_matches": away_stats["matches"],
                    "league_matches": league_match_count,
                },
            }

        items.append(
            {
                "fixture_id": fixture.id,
                "gameweek_id": fixture.gameweek_id,
                "gameweek_number": (
                    fixture.gameweek.gameweek_number if fixture.gameweek else None
                ),
                "kickoff_time": fixture.kickoff_time,
                "status": fixture.status.value,
                "home_club": {
                    "id": fixture.home_club.id,
                    "name": fixture.home_club.name,
                    "code": fixture.home_club.code,
                    "logo_url": fixture.home_club.logo_url,
                },
                "away_club": {
                    "id": fixture.away_club.id,
                    "name": fixture.away_club.name,
                    "code": fixture.away_club.code,
                    "logo_url": fixture.away_club.logo_url,
                },
                "prediction": prediction,
                "unavailable_reason": unavailable_reason,
            }
        )
    return {
        "season_id": season.id,
        "season_name": season.name,
        "available": any(item["prediction"] is not None for item in items),
        "message": (
            None
            if predictions_available
            else f"Predictions need at least {MIN_TEAM_MATCHES} completed league matches with scored goals."
        ),
        "model": "poisson-goals-v1",
        "method": (
            "Home and away goal rates are smoothed toward current-season league averages, "
            "then converted to score and result probabilities with independent Poisson distributions."
        ),
        "generated_at": now,
        "league_sample_size": league_match_count,
        "items": items,
    }
