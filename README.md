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

## Tests

```powershell
cd "C:\Users\Didmus\OneDrive\Desktop\Desktop Trash\Python\EPL-STATLINE\backend"
python -m pytest tests -v
```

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
- `GET /api/v1/fpl/manager`

## Phase 2 database architecture

Phase 2 adds normalized competition, club, player, fixture, match-statistics, FPL, manager, squad, and transfer models. Historical values are preserved through separate player-club history and FPL gameweek tables. FPL prices use integer tenths of a million, and statistical and percentage values use database `NUMERIC` types where exact precision is important.

See [Database architecture](/C:/Users/Didmus/OneDrive/Desktop/Desktop%20Trash/Python/EPL-STATLINE/docs/database.md) for relationships and migration details.

## Data policy

EPL STATLINE does not fabricate live scores, standings, players, or fixtures. Until a source is connected, interfaces show explicit unavailable states.