# Phase 2 Database Architecture

## Entity relationships

```mermaid
erDiagram
    USERS ||--o| FPL_MANAGERS : links
    LEAGUES ||--o{ SEASONS : contains
    SEASONS ||--o{ GAMEWEEKS : contains
    SEASONS ||--o{ FIXTURES : contains
    SEASONS ||--o{ PLAYER_CLUB_HISTORY : scopes
    CLUBS ||--o{ PLAYERS : has_current
    PLAYERS ||--o{ PLAYER_CLUB_HISTORY : has_history
    CLUBS ||--o{ PLAYER_CLUB_HISTORY : employs
    CLUBS ||--o{ FIXTURES : plays_as_home
    CLUBS ||--o{ FIXTURES : plays_as_away
    FIXTURES ||--o{ MATCH_STATISTICS : has_club_stats
    FIXTURES ||--o{ PLAYER_MATCH_STATISTICS : has_player_stats
    PLAYERS ||--o| FPL_PLAYERS : has_fpl_record
    FPL_PLAYERS ||--o{ FPL_PLAYER_GAMEWEEKS : has_history
    GAMEWEEKS ||--o{ FPL_PLAYER_GAMEWEEKS : groups
    FPL_MANAGERS ||--o{ FPL_SQUADS : creates
    GAMEWEEKS ||--o{ FPL_SQUADS : groups
    FPL_SQUADS ||--o{ FPL_SQUAD_PLAYERS : contains
    PLAYERS ||--o{ FPL_SQUAD_PLAYERS : appears_in
    FPL_MANAGERS ||--o{ FPL_TRANSFERS : makes
```

## Model groups

### Competition and football data

- `League`, `Season`, and `Gameweek` establish competition hierarchy.
- `Club` stores a stable club record and external API identifier.
- `Player` stores a player's current club and active status.
- `PlayerClubHistory` preserves historical club membership across seasons.
- `Fixture` stores scheduled and completed matches.
- `MatchStatistics` stores club-level fixture statistics.
- `PlayerMatchStatistics` stores player-level fixture statistics.

### FPL data

- `FPLPlayer` stores the current FPL record for a football player.
- `FPLPlayerGameweek` preserves historical FPL player gameweek values and points.
- `FPLManager` links an official FPL manager ID to an EPL STATLINE user.
- `FPLSquad` and `FPLSquadPlayer` preserve manager squads and captain selections.
- `FPLTransfer` preserves historical transfer activity.

The official FPL manager password is never stored, and EPL STATLINE never performs transfers against the official FPL account.

## Integrity rules

- Gameweek numbers are unique within a season.
- Club codes and external identifiers are unique where provided.
- External fixture and FPL player identifiers prevent duplicate imported records.
- A fixture must use two different clubs.
- Match and player-gameweek records have unique fixture/player or player/gameweek keys.
- A user can link one FPL manager and an FPL manager ID can link only once.
- Squads are enforced by service-level composition validation: 15 players, 11 starters, four substitutes, and the standard 2/5/5/3 positional split.

FPL prices use integer tenths of a million. For example, an FPL API value of `75` represents 7.5 million.

## Migration

The Phase 2 migration is `03c577c00272_create_phase_2_analytics_and_fpl_tables.py`.

```powershell
cd backend
python -m alembic upgrade head
python -m alembic current
python -m alembic heads
```

To reverse only Phase 2:

```powershell
python -m alembic downgrade 20261221_001
```

This preserves the existing users migration and users table.

## Adding future models

1. Add a module under `backend/app/models/`.
2. Import and expose the model through `backend/app/models/__init__.py`.
3. Add Pydantic create, update, and response schemas.
4. Add modular routes and service validation where needed.
5. Generate and review an Alembic migration:

```powershell
python -m alembic revision --autogenerate -m "describe the change"
```

6. Inspect the generated migration, run upgrade/downgrade, and add focused tests.
