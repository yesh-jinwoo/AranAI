# ARAN AI backend

## Current release — Phase 5

The API-mode chat retrieves official reporting guidance and analyzes redacted PNG, JPEG, PDF and TXT evidence locally. Users review extracted fields before they enter incident context. Prototype-2 remains active. See the [Phase 5 setup, API contracts, tests and limitations](docs/PHASE5.md). Earlier release sections below are historical.

Phase 4 adds local trained classification to the conversation routes. See the [training and test commands](ml/README.md) and [evaluation report](ml/evaluation/REPORT.md).

Phase 3 adds anonymous session ownership, persistent deterministic conversations,
incident editing, history, progress, deletion and retry protection. Evidence processing,
PDFs and external LLMs remain deferred. See PROJECT_CONTEXT.md
at the repository root for module responsibilities, state transitions and limitations.

For isolated PostgreSQL verification (never point tests at a database containing user data):

```bash
DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:55439/aran_phase3_test .venv/bin/python -m alembic upgrade head
TEST_DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:55439/aran_phase3_test .venv/bin/python -m pytest
```

The development-only `aran-phase3-test` container listens on loopback port 55439
and uses trust authentication. Stop it when not testing. Do not deploy this setup.

## Run

```bash
cd backend
../backend/.venv/bin/python -m alembic upgrade head
../backend/.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

Set a real PostgreSQL `DATABASE_URL` in the root `.env` before migrations. Run tests with `../backend/.venv/bin/python -m pytest`. Tests use isolated SQLite databases and do not replace PostgreSQL integration tests.

## Implemented API

- `GET /health`
- `GET /api/v1/health`

Both report database readiness. Errors use `{"error":{"code":"…","message":"…","details":[]}}`. Contract schemas for later incident, chat, and report endpoints are in `app/schemas/`; no placeholder endpoints fabricate workflow data.

