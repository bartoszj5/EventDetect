# EventDetect

Dockerized multi-service system for camera event detection with YOLO, rule-based filtering, and real-time dashboard updates.

## Architecture

- `ai_processor` (Python): reads camera stream, runs motion/object detection, sends events.
- `ai_scheduler` (Python): keeps one AI processor container per active camera.
- `backend` (FastAPI + SQLAlchemy): REST API, auth, rules/events/cameras, notifications.
- `frontend` (React + TypeScript + Vite): admin UI for rules, cameras, events, dashboard.
- `db` (PostgreSQL): persistent storage.

## Prerequisites

- Docker + Docker Compose
- Git
- Optional for local dev (without Docker):
  - Python 3.10+
  - Node.js 20+

## Quick Start (Docker)

1. Clone repository:
```bash
git clone https://github.com/bartoszj5/EventDetect
cd EventDetect
```

2. Create environment file:
```bash
cp .env.example .env
```

3. Edit `.env` and set required values:
- `POSTGRES_PASSWORD`

`POSTGRES_DB` and `POSTGRES_USER` have defaults (`eventdetect`, `postgres`) but can be overridden.
For Docker Compose, `DATABASE_URL` is assembled automatically from `POSTGRES_*`.
For local backend run (without Docker), set `DATABASE_URL` manually.

`JWT_SECRET_KEY` is optional. If not provided, backend generates it automatically on first startup.

4. (Optional) set bootstrap admin credentials for first startup:
- `INITIAL_ADMIN_USERNAME`
- `INITIAL_ADMIN_PASSWORD`

If both values are left empty, backend creates default account `admin/admin`.

5. Start stack:
```bash
docker-compose up --build
```

6. Open:
- Frontend: `http://localhost:3000`
- Backend API docs: `http://localhost:8000/docs`

## Required Environment Variables

Required (Docker Compose):
- `POSTGRES_PASSWORD`

Required (local backend run without Docker):
- `DATABASE_URL`

Optional:
- `POSTGRES_DB` (default: `eventdetect`)
- `POSTGRES_USER` (default: `postgres`)
- `JWT_SECRET_KEY` (if omitted, backend auto-generates and persists a secret key)
- `JWT_SECRET_FILE` (path to persisted key file, default: `~/.eventdetect/jwt_secret.key`)
- `INITIAL_ADMIN_USERNAME`
- `INITIAL_ADMIN_PASSWORD`
- `CORS_ALLOWED_ORIGINS` (comma-separated, e.g. `http://localhost:3000,http://localhost:5173`)
- SMTP settings (`SMTP_SERVER`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `FROM_EMAIL`, `TO_EMAIL`)

Reference values are in `.env.example`.

## Development Commands

Frontend:
```bash
cd frontend
npm ci
npm run dev
npm run lint
npm run build
```

Backend tests:
```bash
# Ensure env vars are set
set DATABASE_URL=sqlite:///:memory:
pytest backend/tests/integration -q
```

Docker logs:
```bash
docker-compose logs -f backend
docker-compose logs -f frontend
docker-compose logs -f ai_scheduler
```

## CI

GitHub Actions workflow: `.github/workflows/ci.yml`

- Backend matrix: Python 3.10 / 3.11, integration tests.
- Frontend: Node 20, lint + build.

## Security Notes

- No hardcoded JWT secret: backend uses `JWT_SECRET_KEY` when provided, otherwise generates one on first startup and stores it in a secret file.
- Initial admin creation can be configured via env vars:
  - `INITIAL_ADMIN_USERNAME`
  - `INITIAL_ADMIN_PASSWORD`
- If both `INITIAL_ADMIN_*` variables are empty, backend bootstraps default `admin/admin`.
- CORS is env-driven via `CORS_ALLOWED_ORIGINS`.
- Do not commit `.env` or database dumps.

## License

MIT. See `LICENSE`.
