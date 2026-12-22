from sqlalchemy.orm import Session

from app.models.football import Player
from app.models.football import PlayerPosition
from app.models.fpl import FPLSquadPlayer


class SquadValidationError(ValueError):
    pass


def validate_squad_composition(db: Session, squad_id: int, entries: list[FPLSquadPlayer]) -> None:
    if len(entries) != 15:
        raise SquadValidationError("An FPL squad must contain exactly 15 players")
    if len({entry.player_id for entry in entries}) != 15:
        raise SquadValidationError("A player cannot appear more than once in a squad")

    starting = [entry for entry in entries if entry.is_starting]
    substitutes = [entry for entry in entries if not entry.is_starting]
    if len(starting) != 11:
        raise SquadValidationError("An FPL squad must have exactly 11 starting players")
    if len(substitutes) != 4:
        raise SquadValidationError("An FPL squad must have exactly 4 substitutes")

    counts = {position: 0 for position in PlayerPosition}
    for entry in entries:
        player = db.get(Player, entry.player_id)
        if player is None:
            raise SquadValidationError("Every squad player must reference an existing player")
        counts[player.position] += 1

    if counts[PlayerPosition.GOALKEEPER] != 2:
        raise SquadValidationError("An FPL squad must contain exactly 2 goalkeepers")
    if counts[PlayerPosition.DEFENDER] != 5:
        raise SquadValidationError("An FPL squad must contain exactly 5 defenders")
    if counts[PlayerPosition.MIDFIELDER] != 5:
        raise SquadValidationError("An FPL squad must contain exactly 5 midfielders")
    if counts[PlayerPosition.FORWARD] != 3:
        raise SquadValidationError("An FPL squad must contain exactly 3 forwards")

    if sum(entry.is_captain for entry in entries) != 1:
        raise SquadValidationError("A squad must have exactly one captain")
    if sum(entry.is_vice_captain for entry in entries) != 1:
        raise SquadValidationError("A squad must have exactly one vice-captain")
