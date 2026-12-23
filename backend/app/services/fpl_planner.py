from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.football import Club, Fixture, Gameweek, Player, PlayerPosition
from app.models.fpl import FPLPlayer, FPLPlayerGameweek

SQUAD_COUNTS = {
    PlayerPosition.GOALKEEPER.value: 2,
    PlayerPosition.DEFENDER.value: 5,
    PlayerPosition.MIDFIELDER.value: 5,
    PlayerPosition.FORWARD.value: 3,
}

FORMATIONS = (
    (3, 4, 3),
    (3, 5, 2),
    (4, 3, 3),
    (4, 4, 2),
    (4, 5, 1),
    (5, 2, 3),
    (5, 3, 2),
    (5, 4, 1),
)


def _number(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def get_gameweek_players(db: Session, gameweek: Gameweek) -> list[dict[str, Any]]:
    statement = (
        select(FPLPlayer, Player, Club)
        .join(Player, Player.id == FPLPlayer.player_id)
        .outerjoin(Club, Club.id == Player.current_club_id)
        .where(Player.is_active.is_(True))
    )
    player_rows = db.execute(statement).all()
    fixtures = db.scalars(
        select(Fixture).where(Fixture.gameweek_id == gameweek.id)
    ).all()
    season_gameweeks = db.scalars(
        select(Gameweek).where(Gameweek.season_id == gameweek.season_id)
    ).all()
    completed_week_count = max(sum(week.finished for week in season_gameweeks), 1)

    club_performance: dict[int, dict[str, float]] = defaultdict(
        lambda: {"played": 0.0, "scored": 0.0, "conceded": 0.0}
    )
    for fixture in db.scalars(
        select(Fixture).where(
            Fixture.season_id == gameweek.season_id,
            Fixture.finished.is_(True),
            Fixture.home_score.is_not(None),
            Fixture.away_score.is_not(None),
        )
    ):
        home = club_performance[fixture.home_club_id]
        away = club_performance[fixture.away_club_id]
        home["played"] += 1
        home["scored"] += fixture.home_score
        home["conceded"] += fixture.away_score
        away["played"] += 1
        away["scored"] += fixture.away_score
        away["conceded"] += fixture.home_score

    gameweek_rows = db.scalars(
        select(FPLPlayerGameweek).where(FPLPlayerGameweek.gameweek_id == gameweek.id)
    ).all()
    points_by_fpl_player = {row.fpl_player_id: row.total_points for row in gameweek_rows}
    fixtures_by_club: dict[int, list[Fixture]] = defaultdict(list)
    for fixture in fixtures:
        fixtures_by_club[fixture.home_club_id].append(fixture)
        fixtures_by_club[fixture.away_club_id].append(fixture)

    result = []
    for fpl_player, player, club in player_rows:
        points_per_game = _number(fpl_player.points_per_game)
        form = _number(fpl_player.form)
        baseline = points_per_game if points_per_game is not None else (
            fpl_player.total_points / completed_week_count
        )
        if form is not None:
            baseline = baseline * 0.65 + form * 0.35

        player_fixtures = fixtures_by_club.get(player.current_club_id, [])
        expected_points = 0.0
        fixture_details = []
        for fixture in player_fixtures:
            is_home = fixture.home_club_id == player.current_club_id
            opponent_id = fixture.away_club_id if is_home else fixture.home_club_id
            opponent = db.get(Club, opponent_id)
            opponent_stats = club_performance[opponent_id]
            played = opponent_stats["played"]
            opponent_scored = opponent_stats["scored"] / played if played else 1.35
            opponent_conceded = opponent_stats["conceded"] / played if played else 1.35
            if player.position in (PlayerPosition.GOALKEEPER, PlayerPosition.DEFENDER):
                fixture_factor = min(max(1.15 - (opponent_scored - 1.35) * 0.14, 0.8), 1.2)
            else:
                fixture_factor = min(max(0.95 + (opponent_conceded - 1.35) * 0.14, 0.8), 1.2)
            venue_factor = 1.05 if is_home else 0.95
            expected_points += baseline * fixture_factor * venue_factor
            fixture_details.append({
                "opponent": opponent.name if opponent else "Unknown",
                "is_home": is_home,
            })

        actual_points = points_by_fpl_player.get(fpl_player.id)
        uses_actual_points = gameweek.finished and actual_points is not None
        score = float(actual_points) if uses_actual_points else expected_points
        result.append({
            "fpl_id": fpl_player.external_id,
            "player_id": player.id,
            "name": player.web_name,
            "full_name": player.full_name,
            "position": player.position.value,
            "club_id": player.current_club_id,
            "club": club.name if club else "Unknown",
            "club_logo": club.logo_url if club else None,
            "photo_url": player.photo_url,
            "now_cost": fpl_player.now_cost,
            "total_points": fpl_player.total_points,
            "event_points": fpl_player.event_points,
            "selected_by_percent": _number(fpl_player.selected_by_percent),
            "projected_points": round(score, 2),
            "score_type": "actual" if uses_actual_points else "estimate",
            "fixtures": fixture_details,
        })
    return result


def scout_picks(players: list[dict[str, Any]], limit_per_position: int = 3) -> dict[str, Any]:
    picks = {}
    for position in SQUAD_COUNTS:
        candidates = [player for player in players if player["position"] == position]
        candidates.sort(
            key=lambda player: (
                player["projected_points"],
                player["total_points"],
                player["selected_by_percent"] or 0,
            ),
            reverse=True,
        )
        picks[position] = candidates[:limit_per_position]
    score_types = {player["score_type"] for player in players}
    score_type = score_types.pop() if len(score_types) == 1 else "mixed"
    return {
        "picks": picks,
        "score_type": score_type,
        "explanation": (
            "Completed gameweeks use stored FPL points when available. Other gameweeks "
            "use points per game, form, and synchronized fixture context; these are estimates."
        ),
    }


def _select_squad_for_weight(
    players: list[dict[str, Any]],
    price_weight: float,
) -> list[dict[str, Any]] | None:
    by_position = {
        position: [
            player for player in players
            if player["position"] == position and player["now_cost"] > 0
        ]
        for position in SQUAD_COUNTS
    }
    positions = sorted(SQUAD_COUNTS, key=lambda position: len(by_position[position]))
    selected = []
    club_counts: dict[Any, int] = defaultdict(int)
    for position in positions:
        candidates = sorted(
            by_position[position],
            key=lambda player: (
                player["projected_points"] - price_weight * player["now_cost"],
                player["projected_points"],
                -player["now_cost"],
            ),
            reverse=True,
        )
        for _ in range(SQUAD_COUNTS[position]):
            candidate = next(
                (
                    player for player in candidates
                    if player not in selected
                    and club_counts[player["club_id"] if player["club_id"] is not None else player["player_id"]] < 3
                ),
                None,
            )
            if candidate is None:
                return None
            selected.append(candidate)
            club_key = candidate["club_id"] if candidate["club_id"] is not None else candidate["player_id"]
            club_counts[club_key] += 1
    return selected


def optimize_full_squad(
    players: list[dict[str, Any]],
    budget: int = 1000,
) -> dict[str, Any]:
    best: list[dict[str, Any]] | None = None
    upper_weight = 0.01
    for _ in range(20):
        candidate = _select_squad_for_weight(players, upper_weight)
        if candidate and sum(player["now_cost"] for player in candidate) <= budget:
            best = candidate
            break
        upper_weight *= 2
    if best is None:
        raise ValueError("There is not enough eligible player data to build a valid squad within budget")

    low_weight = 0.0
    for _ in range(50):
        weight = (low_weight + upper_weight) / 2
        candidate = _select_squad_for_weight(players, weight)
        if candidate is None:
            low_weight = weight
            continue
        cost = sum(player["now_cost"] for player in candidate)
        if cost <= budget:
            upper_weight = weight
            if sum(player["projected_points"] for player in candidate) > sum(
                player["projected_points"] for player in best
            ):
                best = candidate
        else:
            low_weight = weight

    ordered = sorted(best, key=lambda player: (list(SQUAD_COUNTS).index(player["position"]), -player["projected_points"]))
    captain = max(best, key=lambda player: player["projected_points"])
    vice_captain = max(
        (player for player in best if player["player_id"] != captain["player_id"]),
        key=lambda player: player["projected_points"],
    )
    return {
        "players": ordered,
        "total_cost": sum(player["now_cost"] for player in best),
        "budget": budget,
        "projected_points": round(sum(player["projected_points"] for player in best), 2),
        "captain_player_id": captain["player_id"],
        "vice_captain_player_id": vice_captain["player_id"],
    }


def optimize_linked_lineup(players: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not players:
        return None
    best_lineup = None
    for defenders, midfielders, forwards in FORMATIONS:
        required = {
            PlayerPosition.GOALKEEPER.value: 1,
            PlayerPosition.DEFENDER.value: defenders,
            PlayerPosition.MIDFIELDER.value: midfielders,
            PlayerPosition.FORWARD.value: forwards,
        }
        lineup = []
        for position, count in required.items():
            candidates = sorted(
                (player for player in players if player["position"] == position),
                key=lambda player: player["projected_points"],
                reverse=True,
            )
            if len(candidates) < count:
                break
            lineup.extend(candidates[:count])
        if len(lineup) != 11:
            continue
        points = sum(player["projected_points"] for player in lineup)
        if best_lineup is None or points > best_lineup["projected_points"]:
            lineup.sort(key=lambda player: (list(SQUAD_COUNTS).index(player["position"]), -player["projected_points"]))
            captain = max(lineup, key=lambda player: player["projected_points"])
            vice_captain = max(
                (player for player in lineup if player["player_id"] != captain["player_id"]),
                key=lambda player: player["projected_points"],
            )
            best_lineup = {
                "formation": f"{defenders}-{midfielders}-{forwards}",
                "players": lineup,
                "projected_points": round(points, 2),
                "captain_player_id": captain["player_id"],
                "vice_captain_player_id": vice_captain["player_id"],
            }
    return best_lineup
