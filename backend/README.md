# ARAN AI backend

Phase 2 provides FastAPI configuration, PostgreSQL SQLAlchemy models, Alembic migration, input schemas, safe errors, CORS, and health endpoints. AI, classification, evidence processing, PDFs, authentication, and incident workflow routes are intentionally deferred.

## Run

```bash
cd backend
cp .env.example .env
../backend/.venv/bin/python -m alembic upgrade head
../backend/.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

Set a real PostgreSQL `DATABASE_URL` in `.env` before migrations. Run tests with `../backend/.venv/bin/python -m pytest`. Tests use isolated SQLite databases and do not replace PostgreSQL integration tests.

## Implemented API

- `GET /health`
- `GET /api/v1/health`

Both report database readiness. Errors use `{"error":{"code":"…","message":"…","details":[]}}`. Contract schemas for later incident, chat, and report endpoints are in `app/schemas/`; no placeholder endpoints fabricate workflow data.

