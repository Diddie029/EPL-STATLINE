# EPL STATLINE

EPL STATLINE is a full-stack English Premier League and Fantasy Premier League analytics foundation built with React, FastAPI, PostgreSQL, and SQLAlchemy.

Phase 1 provides theme management, public, FPL, and administrative layouts, JWT authentication, role-based authorization, database setup, health endpoints, and clearly marked placeholder states.

## Technology stack

- React 19, Vite, React Router, Tailwind CSS, Lucide React, Recharts
- Python, FastAPI, SQLAlchemy, Pydantic, Alembic
- PostgreSQL
- JWT authentication and bcrypt password hashing
- pytest and Vitest

## Prerequisites

- Windows 11 with PowerShell
- Python 3.11 or newer
- Node.js 20 or newer
- PostgreSQL 14 or newer
- npm

## Project structure

```text
EPL-STATLINE/
  backend/
    app/
      api/routes/
      api/dependencies/
      core/
      database/
      models/
      schemas/
      services/
      integrations/
      analytics/
      predictions/
      tasks/
    alembic/
    tests/
  frontend/
    src/
      components/
      layouts/
      pages/
      services/
      hooks/
      context/
      config/
  docs/
```

## Backend setup

```powershell
cd "C:\Users\Didmus\OneDrive\Desktop\Desktop Trash\Python\EPL-STATLINE"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Update `backend\.env` with your PostgreSQL credentials. Create the database:

```sql
CREATE DATABASE epl_statline;
```

Run migrations:

```powershell
cd backend
alembic upgrade head
```

Start the backend:

```powershell
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API documentation is available at `http://127.0.0.1:8000/docs`.

The backend runs an initial Premier League data sync at startup. The admin dashboard also provides a manual full-sync action and shows sync history and system health. League standings are calculated from completed fixtures stored for the current season.

## Frontend setup

```powershell
cd "C:\Users\Didmus\OneDrive\Desktop\Desktop Trash\Python\EPL-STATLINE\frontend"
npm install
npm run dev
```

Open `http://localhost:5173`.

Optional frontend environment file:

```text
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

## Backend environment variables

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL SQLAlchemy connection URL |
| `JWT_SECRET_KEY` | Secret used to sign access tokens |
| `JWT_ALGORITHM` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access token lifetime |
| `CORS_ORIGINS` | JSON-style list of frontend origins |
| `FPL_ENABLED` | Enables the public Fantasy Premier League provider |
| `FPL_BASE_URL` | Fantasy Premier League API base URL |
| `FOOTBALL_DATA_ENABLED` | Enables the football-data.org provider |
| `FOOTBALL_DATA_BASE_URL` | football-data.org API base URL |
| `FOOTBALL_DATA_API_KEY` | Secret football-data.org `X-Auth-Token` credential |
| `INTEGRATION_TIMEOUT_SECONDS` | Provider HTTP timeout |
| `INTEGRATION_RETRY_LIMIT` | Maximum provider retry attempts |
| `INTEGRATION_RETRY_BACKOFF_SECONDS` | Initial exponential-backoff delay |
| `SYNC_ENABLED` | Enables the background synchronization scheduler |
| `SYNC_INTERVAL_MINUTES` | Incremental synchronization interval |

## Tests

```powershell
cd "C:\Users\Didmus\OneDrive\Desktop\Desktop Trash\Python\EPL-STATLINE\backend"
python -m pytest tests -v
```

## Admin account

There is no default admin username or password. Register your account at `/register`, then promote that account in the same PostgreSQL database configured by `backend\.env` (for example, in pgAdmin's Query Tool):

```sql
UPDATE users
SET role = 'ADMIN'
WHERE email = 'your-email@example.com';
```

Sign out and back in. The **Admin** link will appear for accounts with the `ADMIN` or `SUPER_ADMIN` role.

Administrative user changes and manual synchronization runs are recorded in the **Admin → Audit Log** view, with actor, request ID, result, and safe before/after fields. Admin and super-admin roles are both permitted to view these records; only super-admins can modify another super-admin account. Apply database migrations before running the updated backend:

```powershell
cd "C:\Users\Didmus\OneDrive\Desktop\Desktop Trash\Python\EPL-STATLINE\backend"
alembic upgrade head
```

The Admin Control Centre includes allowlisted football-data editing, synchronization history and retry, process-local scheduler controls, request/system/provider monitoring, security events, incident and notification handling, feature flags, usage analytics, a read-only database inspector, and an API explorer. Data edits and administrative actions are audited, and request logs do not include query-string values.

Operational limits are reported explicitly: the scheduler is process-local and needs a distributed lock before multi-worker deployment; CPU/memory/disk monitoring depends on host metrics not currently exposed by this app; and backup creation/restore are disabled until a protected storage integration is implemented. Analytics only represents authenticated page views actually collected by the application, not inferred or unavailable metrics.

Frontend tests and build:

```powershell
cd "C:\Users\Didmus\OneDrive\Desktop\Desktop Trash\Python\EPL-STATLINE\frontend"
npm test
npm run build
```

## API endpoints

- `GET /health`
- `GET /api/v1/health`
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `GET /api/v1/admin/overview`
- `GET /api/v1/leagues`
- `GET /api/v1/seasons`
- `GET /api/v1/gameweeks`
- `GET /api/v1/clubs`
- `GET /api/v1/players`
- `GET /api/v1/player-club-history`
- `GET /api/v1/fixtures`
- `GET /api/v1/match-statistics`
- `GET /api/v1/player-match-statistics`
- `GET /api/v1/fpl/players`
- `GET /api/v1/fpl/gameweeks`
- `GET /api/v1/fpl/events`
- `GET /api/v1/fpl/manager`
- `POST /api/v1/fpl/manager`
- `DELETE /api/v1/fpl/manager`
- `GET /api/v1/fpl/manager/history`
- `GET /api/v1/fpl/manager/picks?gameweek={gameweek}`
- `GET /api/v1/fpl/scout-picks?gameweek={gameweek}`
- `GET /api/v1/fpl/optimizer?gameweek={gameweek}`
- `GET /api/v1/premier-league/overview`
- `GET /api/v1/premier-league/standings`
- `GET /api/v1/premier-league/fixtures`
- `GET /api/v1/premier-league/results`
- `GET /api/v1/premier-league/clubs`
- `GET /api/v1/premier-league/clubs/{club_id}`
- `GET /api/v1/premier-league/players`
- `GET /api/v1/premier-league/players/{player_id}`
- `GET /api/v1/premier-league/seasons`
- `GET /api/v1/premier-league/statistics`
- `GET /api/v1/premier-league/predictions`
- `POST /api/v1/admin/sync/full`
- `POST /api/v1/admin/sync/clubs`
- `POST /api/v1/admin/sync/players`
- `POST /api/v1/admin/sync/fixtures`
- `POST /api/v1/admin/sync/gameweeks`
- `POST /api/v1/admin/sync/fpl`
- `POST /api/v1/admin/sync/managers`
- `POST /api/v1/admin/sync/gameweek-points/{gameweek_id}`
- `GET /api/v1/admin/sync/history`
- `GET /api/v1/admin/sync/status`

Synchronization operations require an `ADMIN` or `SUPER_ADMIN` account.

The FPL pages support public manager-ID lookup, team and gameweek history, all synchronized gameweek scout picks, and a 15-player squad/linked-team lineup optimizer. The squad optimizer enforces the FPL position, budget, and three-per-club limits but uses a budget-aware heuristic rather than guaranteeing a global optimum. Projections are estimates based on synchronized FPL form, points-per-game, and fixture data. EPL STATLINE does not submit transfers, captain changes, chips, or other actions to an official FPL account; use the official FPL link to make those changes.

## Phase 4 public dashboard

The public Premier League dashboard uses synchronized PostgreSQL records for club and player directories, player profiles, fixture views, overview metrics, and FPL-supported statistics. It does not calculate official standings or fabricate fixture, score, or performance data.

The following public pages are available:

- `/` overview
- `/standings` official standings status
- `/fixtures` upcoming fixtures and results
- `/clubs` and `/clubs/{club_id}` club directory and profiles
- `/players` and `/players/{player_id}` player directory and profiles
- `/statistics` charts for synchronized FPL total points
- `/predictions` estimates for upcoming fixtures based on this season's completed scores. A team needs at least three completed matches; estimates use smoothed home/away goal rates and a Poisson model, and are not guarantees.

Current Phase 4 limitation: no season and fixture synchronization is available from the unconfigured football-data.org provider, and no official standings table has been stored. Those areas remain explicit unavailable states.

## Phase 2 database architecture

Phase 2 adds normalized competition, club, player, fixture, match-statistics, FPL, manager, squad, and transfer models. Historical values are preserved through separate player-club history and FPL gameweek tables. FPL prices use integer tenths of a million, and statistical and percentage values use database `NUMERIC` types where exact precision is important.

See [Database architecture](/C:/Users/Didmus/OneDrive/Desktop/Desktop%20Trash/Python/EPL-STATLINE/docs/database.md) for relationships and migration details.

## Data policy

EPL STATLINE does not fabricate live scores, standings, players, or fixtures. Until a source is connected, interfaces show explicit unavailable states.