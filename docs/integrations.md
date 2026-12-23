# Phase 3 External Integrations

## Providers

### Fantasy Premier League

The public FPL adapter retrieves bootstrap data, fixtures, player summaries, live gameweek points, and public manager endpoints from `https://fantasy.premierleague.com/api/`.

No official FPL password is requested or stored.

An authenticated EPL STATLINE user can link a manager ID after its public profile is verified. The My Team page reads the manager profile, available picks, and gameweek history. Scout picks and squad/lineup optimization are available for synchronized gameweeks. The squad optimizer enforces the FPL positional, budget, and three-per-club constraints but is a budget-aware heuristic, not a guaranteed global optimum. Projection scores combine synchronized points-per-game, form, and fixture context; they are estimates, not official FPL projections.

The FPL tools are read-only. They never submit transfers, captain changes, chips, or other edits to an official FPL account. Users must make official team changes on the FPL website.

### football-data.org

The football-data.org adapter uses `FOOTBALL_DATA_API_KEY` in the `X-Auth-Token` header. A key is required for authenticated competition, team, match, standings, and scorer endpoints.

## Configuration

Set provider values in `backend/.env`. The repository commit only contains `backend/.env.example`, never credentials.

```text
FPL_ENABLED=true
FPL_BASE_URL=https://fantasy.premierleague.com/api/
FOOTBALL_DATA_ENABLED=true
FOOTBALL_DATA_API_KEY=
INTEGRATION_TIMEOUT_SECONDS=20
INTEGRATION_RETRY_LIMIT=3
INTEGRATION_RETRY_BACKOFF_SECONDS=1
INTEGRATION_RATE_LIMIT_PER_MINUTE=30
SYNC_ENABLED=true
SYNC_INTERVAL_MINUTES=60
```

Provider credentials are not included in API responses or returned synchronization status.

## Synchronization

The synchronization service uses SQLAlchemy transactions and provider mappings to prevent duplicate clubs and players. FPL and provider external IDs are stored explicitly, while FPL gameweek rows preserve historical snapshots.

Synchronization audit records are stored in `sync_logs`. Cross-provider internal ID links are stored in `provider_mappings`.

Manual synchronization requires an authenticated admin or super-admin:

```powershell
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Trigger operations through `/api/v1/admin/sync/*`, for example:

```text
POST /api/v1/admin/sync/clubs
POST /api/v1/admin/sync/players
POST /api/v1/admin/sync/fixtures
POST /api/v1/admin/sync/gameweeks
POST /api/v1/admin/sync/fpl
GET /api/v1/admin/sync/history
GET /api/v1/admin/sync/status
```

## Scheduling

APScheduler runs incremental FPL/player or football synchronization when `SYNC_ENABLED=true`. Jobs run no more than once per interval and use `max_instances=1` and `coalesce=True`. Set `SYNC_INTERVAL_MINUTES` to at least 15.

Multiple application workers should use an external distributed job lock before enabling the scheduler in production. The current implementation prevents overlaps inside one Python process.

## Reliability

- HTTP requests use configurable timeout, retry count, and exponential backoff.
- 401/403 responses are reported as authentication failures.
- 429 responses stop without treating the provider as successful.
- 404 and 5xx responses become provider-unavailable errors.
- Invalid JSON is rejected.
- Database changes are committed only after synchronization operations succeed or are preserved in partial/failed audit logs.

## Testing

Live external APIs are not required by ordinary tests:

```powershell
cd backend
python -m pytest -v
```

Provider adapters and synchronization behavior are tested with mocked responses.
