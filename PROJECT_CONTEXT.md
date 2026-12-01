# ARAN AI — Project Context

## Status

Phase 2 (backend foundation) completed on 2026-11-30. Frontend files and behaviour remain unchanged.

## Current repository state

- `frontend/` is a Vite + React 19 + TypeScript application.
- It defaults to clearly labelled in-browser mock services (`VITE_DATA_SOURCE=mock`).
- The frontend already defines a prospective REST contract rooted at `/api/v1` and an API client.
- `backend/` now contains the FastAPI application, configuration, SQLAlchemy domain models, Alembic configuration and initial migration, contract schemas, API documentation, and pytest tests.
- Existing frontend tests pass: 22 tests in 4 files; TypeScript typecheck passes.

## Phase 1 decisions

- Build a modular FastAPI monolith under `backend/app/`, with separate API, domain, persistence, agent, ML, knowledge, evidence, and reporting modules.
- PostgreSQL is the system of record. Conversation ownership in the unauthenticated MVP will be enforced with a server-issued opaque anonymous-session cookie, not public incident IDs alone.
- The existing, actively used incident/chat/evidence/report paths are the Phase 2 integration contract. Existing auth, metadata, and direct-PDF paths are placeholders and will not be implemented unless the frontend starts using them or the contract is agreed to change.
- Conversation orchestration is separate from classification. Classification will return a calibrated proposal and alternatives; low-confidence results prompt a clarifying question rather than assign a category.
- Sensitive values (passwords, OTPs, PINs, CVVs, full card/account numbers, authentication tokens) are rejected before persistence and redacted from logs and generated reports. Server-side controls are authoritative; frontend checks are only user-experience assistance.
- Evidence remains optional. It will accept PNG, JPEG, WebP, and PDF only, with server-side extension, MIME, magic-byte, size, count, filename, and access validation. Malware scanning must not be claimed until an actual scanner is integrated.
- PDFs will be generated server-side with ReportLab in accordance with project requirements. The current frontend preview/print flow can remain unchanged initially; a direct download endpoint is reserved for a later small frontend integration change.

## Outstanding decisions before Phase 2

1. Confirm whether incident data and evidence should survive an anonymous-session cookie reset/browser change. The secure MVP default is no recovery without authentication.
2. Confirm whether the frontend’s report action should remain browser print-to-PDF temporarily, or be wired to the server-generated ReportLab download endpoint in Phase 7.
3. Confirm retention and deletion policy for incident data and evidence. The MVP must support per-conversation deletion; automatic retention requires a specified duration.
4. Confirm the final production frontend origin(s) for strict CORS and cookie configuration.

## Known integration inconsistencies

- The endpoint registry lists authentication and metadata routes, but no active page or service calls them.
- The endpoint registry lists `/incidents/{id}/report.pdf`, but the active UI creates a JSON report and invokes the browser print dialog.
- The UI says reports are “generated locally” and clearing a chat removes data “from this browser”; neither statement is true after backend persistence is enabled and should be corrected during Phase 7.
- The frontend invokes message reset with `DELETE /incidents/{id}/messages`, but labels it “clear conversation” while retaining incident fields. This is a valid semantic contract, but its copy needs to state that server-stored messages are deleted.

## Phase 2 implementation

- Added `GET /health` and `GET /api/v1/health`, with database readiness checks and safe `503` responses.
- Added strict Pydantic contracts for approved incident/chat/report shapes, including length limits, unknown-field rejection, and server-side sensitive-text rejection. Workflow routes remain deferred.
- Added explicit CORS allow-list configuration for `localhost:5173` and `127.0.0.1:5173`; wildcard origins are rejected.
- Added database transaction helpers and models for anonymous sessions, incidents, fields, messages, assessments, evidence metadata, and report snapshots.
- Added Alembic revision `20261130_0001` and offline PostgreSQL SQL validation.
- Added `.env.example`; root `.gitignore` excludes all `.env` files while retaining `.env.example`.
- Installed: FastAPI 0.115.12, Uvicorn, SQLAlchemy, psycopg, Alembic, pydantic-settings, pytest, and httpx. FastAPI was pinned after the newest release's local test transport hung in this environment.

## Verification and limitation

- Python compilation passed; pytest passed 6/6 using temporary SQLite databases.
- Alembic generated PostgreSQL SQL successfully in offline mode.
- No PostgreSQL server/client is available here. Live PostgreSQL connectivity, `alembic upgrade head`, and PostgreSQL integration tests remain unexecuted.
