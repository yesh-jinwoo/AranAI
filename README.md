# ARAN AI — Cyber Crime Reporting Assistant

## Deployment rehearsal

Use the [release runbook](ops/RELEASE.md) for an isolated HTTPS stack with a restricted database account. Use synthetic data only. The [verification results](ARAN_AI_RELEASE_REHEARSAL.md) distinguish local checks from internet deployment.

## Updating a saved report

When you change incident details after generating a worksheet, reopen **Review report**. Choose **Keep draft** or **Use latest** for each difference. Updating uses the current attachment references and leaves suggestions unconfirmed. Select **Update draft**, review the result and confirm it before copying or saving a PDF. If another tab changes the incident or report, reopen it and compare again. Existing downloaded files do not update automatically.

### Run the worksheet checks

Use the rebuilt local demo, Chrome, Node, Poppler tools and a Python environment with Playwright. The command runs frontend tests, TypeScript, browser revision checks and print checks in order. It stops on failure and leaves four synthetic incidents in the demo database. It does not rebuild the application. To use an existing Python environment, set `ARAN_BROWSER_PYTHON` to its interpreter and run `bash ops/check-worksheet.sh`. With uv available, another option is

```bash
uv run --no-project --with playwright==1.66.0 bash ops/check-worksheet.sh
```

A conflict during comparison reloads the current values and clears earlier choices. If you are editing text, keep a copy of any unsaved changes before closing the form.

## Voice typing · Local demo · 20 December 2026

Run `bash ops/start-demo.sh` from the project root and open [ARAN AI](http://localhost:5173). Select **Speak**, allow the microphone, press **Stop**, review the draft and send it. Audio is processed in the browser. English voice typing passed a small synthetic smoke test. Tamil is experimental and failed the tested synthetic sentence. The demo uses an isolated database and API port 18000. Public release remains on hold.

[Setup, model sources, limitations and tests](ARAN_AI_VOICE_DEMO.md) cover 660 backend passes, 42 frontend passes, a production frontend build and the real Chrome voice workflow. Run `npm --prefix frontend run voice:setup` before a fresh build to provision the ignored speech files.

## Phase 7.9 · Local deployment rehearsal · 15 December 2026

[Readiness results, HTTPS setup and recovery drills](ARAN_AI_PHASE_7_9_READINESS_REPORT.md). Local verification passed with 660 backend and 32 frontend tests, the production build, Chrome over loopback TLS, real Ollama inference, an outage fallback and two PostgreSQL restore drills. The new operator command is `python -m app.readiness` inside the QA backend. It intentionally fails in development mode. Public deployment remains on hold. Normal local development still uses the existing Compose configuration.

## Phase 7.8.1 · Conversation repairs · 15 December 2026

[Final browser evidence and reproduction commands](ARAN_AI_PHASE_7_8_1_REMEDIATION_REPORT.md). All eight previously failed objectives now pass. The final local run covered 20 original conversations, eight variants and 20 legacy replays. The backend passed 643 tests and the frontend passed 32, TypeScript and the build. Read-only follow-ups preserved incident revisions across the scored cases. The older intent benchmark still has 17 misses in 300 turns. Proceed to Phase 7.9 validation. Public deployment remains on hold.

## Phase 7.8 · Conversational quality evaluation · 15 December 2026

**Release hold.** [Fresh case scores, transcripts and diagnostics](ARAN_AI_PHASE_7_8_QUALITY_REPORT.md) cover revision `23a170a`. All 20 legacy browser cases passed their fragment checks, while 12 of 20 additional conversations met their full objectives. A request for Tamil changed an incident revision and introduced an unrelated tentative category. A Facebook threat report was routed to privacy information. These were the pre-repair results. See Phase 7.8.1 above for the retest.

## Phase 7.7 · Local AI security checks · 15 December 2026

[Security report and reproduction steps](ARAN_AI_PHASE_7_7_SECURITY_REPORT.md). The backend screens instruction changes across chat, history and report prompts, checks model JSON before using it, and narrows evidence descriptions to revalidated fields. The existing composer warns about additional multilingual credential patterns. The backend remains responsible for privacy and authorization.

The isolated suite passed 621 backend tests including 54 Phase 7.7 checks, plus 32 frontend tests, TypeScript and the production build. Chrome verified multilingual filtering, four blocked credential examples, live Qwen3 tracking guidance, owner history and cross-session denial. These results cover the tested local cases. Public deployment remains on hold.

## Phase 7.6 · Local inference retest · 15 December 2026

See the [paired browser comparison and reproduction steps](ARAN_AI_PHASE_7_6_INFERENCE_REPORT.md). The three sequential Chrome requests had a median response time of 22.101 seconds, down from 28.732 seconds in the same workload. This is a small local measurement. The 585 backend and 26 frontend tests passed, as did TypeScript and the production build.

Qwen3 drafts the filing instruction while the backend preserves the remaining reviewed steps. The verifier can reuse the source prefix. One additional request per inference slot may wait for up to 60% of its remaining budget, capped at 27 seconds. A saturated queue still returns reviewed guidance. Urgent safety messages bypass this queue. Accepted generation can match source text exactly. See the report for the distinction between generated wording and exact matches. Public deployment remains on hold.

## Phase 7.4–7.9 · Local verification · 15 December 2026

**Local regression checks passed. Public deployment remains on hold.** The earlier run passed 580 backend tests and 26 frontend tests, TypeScript and the production build. Chrome completed all 20 previously used synthetic scenarios. The 50 user turns matched their stored replies in PostgreSQL. One of four Qwen3 attempts was accepted. The remaining 46 turns used deterministic paths. These are developer regression results, not an independent estimate of real-world quality.

- [Multilingual intake and recall](ARAN_AI_PHASE_7_4_MULTILINGUAL_REPORT.md) covers Tamil and Tanglish amounts, relative time, language preferences and corrections.
- [Retrieval, inference, security and release checks](ARAN_AI_PHASE_7_5_TO_7_9_REPORT.md) documents the PostgreSQL lookup, bounded Ollama waiting, privacy checks and remaining blockers.
- [Original browser assessment and post-fix replay](ARAN_AI_PHASE_7_8_BROWSER_TRANSCRIPTS.md) separates the initial failures from the retest and explains the generation labels.

See [local startup instructions](#run-locally-on-the-existing-ubuntu-workstation) to run the normal app. Use a separate test database for regression checks.

## Phase 7.3 · Conversation memory and reference resolution · 14 December 2026

ARAN distinguishes reported losses, described transactions and confirmed receipt amounts. Ask “What was the transaction amount?” and then “And the other amount?” to switch between two distinct figures. When several values fit, the assistant asks which one you mean. Read-only turns preserve report approval. Material corrections invalidate stale approval.

The [memory report](ARAN_AI_PHASE_7_3_MEMORY_REPORT.md) covers the implementation, before-and-after responses, verification and remaining limitations. The final run passed 515 backend tests, 26 frontend tests, TypeScript checks and the production build. Chrome verified 19 turns across three isolated conversations. The reporting turn fell back to reviewed guidance after generation validation. A Tanglish recall returned the right amount in English. No schema or model changes.

## Phase 7.2 · Accepted for the Phase 7.3 handoff · 13 December 2026

The [final routing report](ARAN_AI_PHASE_7_2_COMPLETION.md) and [paired evaluation](ARAN_AI_INTENT_EVALUATION.md) supersede earlier acceptance decisions. All specified intent targets passed on a new 300-turn synthetic challenge. Primary accuracy 94.33%, macro F1 0.943, context 93.85%, ambiguity 95.24%, English 96%, Tamil 91%, Tanglish 96%. This is a development benchmark with 17 primary misses and no independent native review.


The read-only router separates unresolved references, action modality, financial targets and report commands from prototype-2 classification. Owner-scoped services verify writes. The isolated Docker and Chrome run covered 21 sessions and 51 turns. All 504 backend and 26 frontend tests passed. The final PostgreSQL state replay matched 111/111 after an extractor correction. Qwen3 still fell back on 4/4 requests in that browser workload. Do not infer production readiness. Phase 7.3 has not started.

API mode remains the default. Follow [local startup](#run-locally-on-the-existing-ubuntu-workstation). Run the frozen score with `cd backend && .venv/bin/python -m checks.intent722 --score`. The earlier phase summaries below are historical.

## Historical Phase 7.2.1 results

The [remediation report](ARAN_AI_PHASE_7_2_1_REMEDIATION_REPORT.md) records the 51 historical misses, 300 fresh prompts and Chrome transcripts. Fresh primary accuracy was 88.33% and ambiguity handling was 60%. Verify monetary changes and action status before relying on a report. A successful reply may come from reviewed guidance or deterministic fallback. Phase 7.3 remains on hold.

From `backend`, use `.venv/bin/python -m checks.intent721` to check the frozen fixture, append `--score` to reproduce the historical snapshot of this challenge, or run `.venv/bin/python -m checks.intent721_compare` for the separate development comparison. See the report for isolated PostgreSQL and Chrome commands. No new application dependencies.

## Historical Phase 7.2 intent routing

API mode is the default. An anonymous owner cookie protects PostgreSQL incidents. Prototype-2 handles incident families. A read-only intent proposal routes other turns to authorized services, reviewed guidance or validated local generation. Evidence review, draft editing, approval, persistence and backend PDF export are implemented. Mock mode is an explicit browser demo.

See the [routing report](ARAN_AI_PHASE_7_2_INTENT_REPORT.md) for real browser outcomes, setup, regression counts and limitations, and the [held-out intent evaluation](ARAN_AI_INTENT_EVALUATION.md) for synthetic results. Primary recognition reached 189/240, below target. In particular, check a multilingual correction before relying on its draft. The startup instructions below are authoritative. Earlier phase results and counts are historical.

## Phase 7.1 conversation routing (historical)

The existing chat API handles personal questions, corrections, cited follow-ups and incident intake through a shared adapter. Report actions and evidence confirmation remain backend operations. Qwen receives a bounded, filtered question and recent context for eligible answers. The chat can also use reviewed guidance and typed facts during inference failures. A successful HTTP response alone does not establish model use. Check each assistant message’s `generation` value.

See [the architecture report](ARAN_AI_PHASE_7_1_ARCHITECTURE_REPORT.md) for paired Chrome transcripts, latency, validation failures and the test setup. Run the focused tests from `backend` with `.venv/bin/python -m pytest tests/test_phase71.py tests/test_local_generation.py tests/test_routing_repair.py`. The existing local startup configuration applies.

## Run locally on the existing Ubuntu workstation

Start Docker Desktop. The current root `.env` selects API mode and connects the backend to the host's local Qwen3 installation at `http://host.docker.internal:11439`. After a reboot, start Ollama in one terminal and leave it open. If the tags endpoint already lists the model, the server is running and this step is unnecessary.

```bash
runtime="$HOME/.local/share/aran-ollama-0.13.5"
OLLAMA_HOST=127.0.0.1:11439 OLLAMA_MODELS="$runtime/models" OLLAMA_NUM_PARALLEL=1 OLLAMA_NO_CLOUD=1 "$runtime/bin/ollama" serve
```

In a second terminal, start the project from its root with the existing configuration.

```bash
cd /home/jinwoo/Desktop/cyber_ai_project
docker compose up -d --build --wait postgres backend frontend
docker compose ps
curl -fsS http://localhost:8000/health
```

Open [ARAN AI](http://localhost:5173). The [API documentation](http://localhost:8000/docs) is also available. PostgreSQL data lives in the existing Compose volume. The backend applies migrations and synchronizes the local knowledge catalog during startup. A healthy backend returns `{"status":"ok","database":"available","version":"0.1.0"}`. To verify the configured model separately, run `curl -fsS http://127.0.0.1:11439/api/tags`. To stop the application while keeping its database, run `docker compose stop`, then press Ctrl+C in the Ollama terminal.

For machines configured to run Ollama **inside** Compose, use the separate [Phase 5.7 setup](backend/docs/PHASE5_7.md). For the current audit results, see [the end-to-end test report](ARAN_AI_COMPLETE_TEST_REPORT.md).

## Phase 6 history (6.1–6.7)

ARAN AI now implements the Phase 6.1–6.7 reporting pipeline on top of the Phase 5 RAG + Document Intelligence stack and `prototype-2` classifier (`82,721` parameters) + local `qwen3:4b-instruct` Ollama provider:
- **Phase 6.1 — Incident Information Consolidation Engine:** Deterministic, owner-authorized canonical incident consolidation (`GET /api/v1/incidents/{id}/consolidated`) with provenance, conflict detection, and category-aware completeness ([PHASE6_1.md](backend/docs/PHASE6_1.md)).
- **Phase 6.2 — Intelligent Report Generation:** Structured `ReportDraft` composition (`POST /api/v1/incidents/{id}/reports/draft`) with `qwen3:4b-instruct` prose, deterministic grounding/hallucination validation, and offline fallback ([PHASE6_2.md](backend/docs/PHASE6_2.md)).
- **Phase 6.3 — Incident Timeline Generation:** Chronological event extraction and normalization (`GET /api/v1/incidents/{id}/timeline`) supporting English, Tamil, and Tanglish temporal expressions ([PHASE6_3.md](backend/docs/PHASE6_3.md)).
- **Phase 6.4 — Evidence Summary & Reference Management:** Monotonic `EVID-xxx` references (`20261210_0004_evidence_references.py`), SHA-256 integrity boundaries, exact/semantic duplicate detection, and fact/timeline traceability ([PHASE6_4.md](backend/docs/PHASE6_4.md)).
- **Phase 6.5 — Interactive Report Preview, Editing & User Approval:** Lifecycle-controlled report review (`POST /reports/review`, `PATCH /reports/{report_id}`, `POST .../validate`, `POST .../regenerate`, `POST .../approve`), optimistic concurrency (`409`), and immutable `ApprovedReportSnapshot` with SHA-256 `contentFingerprint` ([PHASE6_5.md](backend/docs/PHASE6_5.md)).
- **Phase 6.6 — Professional PDF Report Generation:** In-memory A4 PDF rendering (`GET /api/v1/incidents/{id}/reports/{report_id}/pdf`) via WeasyPrint + Pango/HarfBuzz (`Noto Sans` / `Noto Sans Tamil`), `_blocked_url_fetcher`, `pypdf` metadata sanitization, and authorized browser download ([PHASE6_6.md](backend/docs/PHASE6_6.md)).
- **Phase 6.7 — Secure Report Persistence & Download Management:** PostgreSQL-backed approved report snapshot persistence (`ARAN-RPT-YYYY-XXXXXX`), `GET /api/v1/incidents/{id}/reports` & `DELETE /api/v1/incidents/{id}/reports/{report_id}`, bounded retention (`MAX_RETAINED_REPORTS_PER_INCIDENT = 5`), staleness & `latestReport` reload recovery, and UI delete/download controls ([PHASE6_7.md](backend/docs/PHASE6_7.md)).
- **Phase 6.8 — Comprehensive Privacy & Security Validation:** Threat model, attack surface & security test matrix ([ARAN_AI_PHASE_6_8_SECURITY_AUDIT.md](ARAN_AI_PHASE_6_8_SECURITY_AUDIT.md), [ARAN_AI_THREAT_MODEL.md](ARAN_AI_THREAT_MODEL.md)), HTTP security headers, zero-width & Tamil/Tanglish privacy hardening, `127.0.0.1` Docker port bindings, and 64-case AI adversarial evaluation (`tests/test_phase6_8_security.py`).
- **Phase 6.9 — Final End-to-End Acceptance Validation:** Independent 240-case ML eval, 40-query RAG eval, live Qwen3 multi-turn eval, Docker OCR verification, concurrency/failure recovery, Desktop+Mobile browser E2E, and final acceptance artifacts ([ARAN_AI_PHASE_6_9_ACCEPTANCE_REPORT.md](ARAN_AI_PHASE_6_9_ACCEPTANCE_REPORT.md), [ARAN_AI_MODEL_EVALUATION.md](ARAN_AI_MODEL_EVALUATION.md)).

See [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) for full architecture, test results, and phase boundaries. Earlier release sections below are historical.

## Phase 5 (historical)

The API-mode chat retrieves official reporting guidance and analyzes redacted PNG, JPEG, PDF and TXT evidence locally. Users review extracted fields before they enter incident context. Prototype-2 remains active. See the [Phase 5 setup, API contracts, tests and limitations](backend/docs/PHASE5.md). Earlier release sections below are historical.

## Phase 4.1 verification and release decision (historical)

The deployed classifier remains `prototype-1`. Three offline candidates trained on an expanded multilingual corpus. The validation-winning Linear SVM improved held-out synthetic macro-F1 from 0.698 to 0.876, but accepted 11 of 50 routine external banking prompts versus two for the incumbent. It failed the promotion criteria. Live category clarification, mistaken-payment routing and verification-code filtering were updated independently. The [Phase 4.1 guide](backend/ml/phase41/README.md) records data provenance, metrics, reproduction commands, the verified rollback bundle and the official-source manifest.

## Phase 4 history

FastAPI now loads a local sigmoid-calibrated Logistic Regression classifier for the eight incident families. The prototype learned word and character TF-IDF features from 96 synthetic training cases. On 40 fresh synthetic test cases it achieved 0.872 forced-choice macro-F1. Its conservative threshold proposed six categories and requested clarification for the other 34. See the [training, provenance and reproduction guide](backend/ml/README.md) and [model comparison and confusion matrix](backend/ml/evaluation/REPORT.md).

Real conversations run in API mode and persist in PostgreSQL.
Anonymous session cookies control access. The conversation engine supports category
confirmation, follow-up questions, corrections, unknown/skipped answers, and deletion.
See [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) for the implemented architecture,
test results and limitations. Earlier demo/PDF descriptions below describe mock mode;
Phase 6 subsequently delivered API-mode PDF export and evidence processing.

Run the current stack with `docker compose up --build -d`, then open
http://localhost:5173. To run tests, use `cd backend && .venv/bin/python -m pytest`
and `cd frontend && npm test -- --run`. Supply an isolated TEST_DATABASE_URL to run
PostgreSQL tests, as documented in backend/README.md.

**ARAN AI** is an AI-assisted cybercrime reporting workspace designed to help victims document online incidents clearly, receive immediate safety guidance, avoid sharing sensitive credentials, and prepare structured incident reports for official reporting channels (such as [cybercrime.gov.in](https://cybercrime.gov.in/) and India's `1930` financial fraud helpline).

---

## Problem & Purpose

People who experience cybercrime (UPI fraud, phishing, social media or email hacking, online harassment, fake websites, or identity theft) often struggle to organize the facts, timelines, platform details, and evidence needed to file an official complaint—especially under stress. They also risk accidentally typing sensitive secrets (OTPs, PINs, passwords, full card numbers) when seeking help.

**Intended Users:**
- Everyday citizens and victims documenting a cybercrime incident before filing an official report.
- Researchers, developers, and evaluators exploring privacy-conscious, structured intake workflows for cybercrime reporting.

**Why an AI-Powered Assistant Helps:**
- Guides users step-by-step through required incident fields without overwhelming forms.
- Suggests incident categories and collects structured timelines, suspect identifiers, financial impact, and actions taken.
- Proactively blocks and redacts sensitive secrets before they enter chat logs or generated reports.

---

## Historical feature inventory through Phase 2

### Completed
- **Conversational Intake UI (Frontend)**:
  - Light-themed, responsive React interface with collapsible conversation history sidebar, desktop/tablet/mobile layouts, and 8 quick-start incident templates.
  - Interactive composer supporting `Enter` to send, `Shift + Enter` for newlines, empty-message prevention, and contextual reply suggestions.
  - Conversation management: create new chats, switch between sessions, delete individual conversations, or clear all browser-stored history.
- **Privacy & Secret Protection**:
  - Client-side (`sensitiveInput.ts`) and backend (`privacy.py`) pattern detection that blocks sending passwords, OTPs, UPI/ATM PINs, CVVs, and full card/bank/Aadhaar numbers, and redacts detected patterns from generated reports.
- **Incident Review, Editing & PDF Report Preview**:
  - Progress tracking (`0%–100%`), provenance tagging (user-provided vs. AI-suggested vs. confirmed), editable incident details dialog, and local evidence attachment/preview UI.
  - Printable A4 report preview (`ReportPreviewDialog`) with browser **Save as PDF** support (`@media print`).
- **Backend Foundation (Phase 2)**:
  - FastAPI service with strict Pydantic v2 request/response contracts (`extra="forbid"`), CORS allow-listing, request body size limits (`413`), safe JSON error handlers (`404`, `405`, `422`, `500`, `503`), and database-backed health checks (`/health`, `/api/v1/health`).
  - PostgreSQL 16 schema and Alembic migration (`20261130_0001`) covering `anonymous_sessions`, `incidents`, `incident_fields`, `messages`, `classification_assessments`, `evidence`, and `report_generations`.
- **Automated Testing**:
  - Frontend: 30 Vitest + React Testing Library tests across 5 suites.
  - Backend: 32 Pytest tests across 4 suites (including live PostgreSQL CRUD, foreign-key, cascade, unique constraint, and rollback tests).

### Under development at Phase 2
- **Live Backend Workflow Endpoints**: Currently, the frontend operates in `VITE_DATA_SOURCE=mock` mode using an in-browser deterministic rule-based engine (`src/services/mocks/`) and `sessionStorage`. Backend incident, chat, evidence, and report API routes are defined as Pydantic schemas and database models, with route handlers scheduled for the next development phase.

### Planned at Phase 2
- Trained ML/NLP cybercrime classification model integration.
- RAG-backed contextual safety and legal-channel guidance.
- Server-side evidence file storage, signed URLs, and malware scanning.
- Server-side PDF report generation and optional user authentication.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS 4, React Router 7, Lucide Icons, Zod 4 |
| **Frontend Testing** | Vitest 5, Testing Library (`@testing-library/react`, `@testing-library/jest-dom`, `user-event`), jsdom |
| **Backend** | Python 3.12, FastAPI `0.115.12`, Uvicorn, Pydantic Settings 2, SQLAlchemy 2, Alembic `1.14+`, `psycopg[binary]` 3 |
| **Backend Testing** | Pytest 8, HTTPX |
| **Database** | PostgreSQL 16 |
| **Containerization** | Docker & Docker Compose, Nginx (for containerized frontend) |

---

## Architecture

```mermaid
flowchart LR
    User["User Browser"] -->|"HTTP :5173"| Frontend["React + Vite Frontend (ARAN AI)"]
    Frontend -->|"Mock Mode (Default): sessionStorage + Rule Engine"| Mock["In-Browser Demo Engine"]
    Frontend -->|"API Mode: REST JSON (:8000)"| Backend["FastAPI Backend"]
    Backend -->|"Health & Schema Validation"| API["/health & /api/v1/health"]
    Backend -->|"SQLAlchemy 2 + psycopg"| DB[("PostgreSQL 16 (:5432)")]
```

---

## Project Structure

```text
cyber_ai_project/
├── .env.example                 # Root Docker Compose environment template
├── .gitignore                   # Git exclusion rules for secrets, venvs, builds, PDFs, dumps
├── docker-compose.yml           # Multi-service setup (postgres, backend, frontend)
├── README.md                    # Project documentation
├── backend/
│   ├── .env.example             # Backend environment variable template
│   ├── .gitignore               # Backend-specific ignore rules
│   ├── Dockerfile               # FastAPI + Alembic container image
│   ├── alembic.ini              # Alembic configuration
│   ├── alembic/
│   │   ├── env.py               # Migration runner reading DATABASE_URL from Settings
│   │   └── versions/            # Database schema migrations
│   ├── app/
│   │   ├── main.py              # FastAPI app factory, CORS, body-limit, exception handlers
│   │   ├── api/v1/router.py     # /api/v1/health endpoint
│   │   ├── core/                # config.py, errors.py, privacy.py
│   │   ├── db/                  # SQLAlchemy Base and session management
│   │   ├── models/              # ORM domain models (7 tables)
│   │   └── schemas/             # Pydantic v2 API contracts
│   ├── docs/API.md              # Backend API notes
│   ├── pyproject.toml           # Python 3.12 dependencies and pytest config
│   ├── uv.lock                  # Locked Python dependencies
│   └── tests/                   # Pytest suites (app, models, validation, postgres)
└── frontend/
    ├── .env.example             # Frontend Vite environment template
    ├── .gitignore               # Frontend ignore rules
    ├── Dockerfile               # Multi-stage Node + Nginx container image
    ├── index.html               # HTML entry point
    ├── package.json             # npm scripts and dependencies
    ├── tsconfig.json            # TypeScript configuration
    ├── vite.config.ts           # Vite & Vitest configuration
    └── src/
        ├── components/          # Brand, chat layout/sidebar, reusable UI primitives
        ├── context/             # Toast notification provider
        ├── data/                # Cybercrime safety guidance data
        ├── features/            # Chat session, evidence panel, incident dialogs, PDF report
        ├── hooks/               # Media query, focus trap, document title hooks
        ├── lib/                 # Constants, env, error formatting, sensitive-input detector
        ├── pages/               # Home, Conversation, 404, and RouteError pages
        ├── services/            # API client, endpoints, and mock engines
        ├── styles/              # Tailwind CSS theme and A4 print stylesheet
        ├── test/                # Vitest unit, component, navigation, and e2e tests
        └── types/               # TypeScript domain definitions
```

---

## Prerequisites

- **Node.js** `22+` and **npm**
- **Python** `3.12` (`>=3.12,<3.13`)
- **Docker** and **Docker Compose** (or a local **PostgreSQL 16** server)

---

## Installation and Local Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yesh-jinwoo/AranAI.git
   cd AranAI
   ```

2. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   Edit the root `.env` and set your local PostgreSQL credentials. The frontend, backend, and Docker Compose load this centralized file.

3. **Install frontend dependencies:**
   ```bash
   cd frontend
   npm install
   cd ..
   ```

4. **Set up the Python 3.12 virtual environment:**
   ```bash
   cd backend
   python3.12 -m venv .venv
   ```

5. **Install backend dependencies:**
   ```bash
   .venv/bin/pip install --upgrade pip
   .venv/bin/pip install -e ".[test]"
   cd ..
   ```

6. **Start PostgreSQL (via Docker):**
   ```bash
   docker compose up -d postgres
   ```
   *(Credentials are read from the root `.env`.)*

7. **Run database migrations:**
   ```bash
   cd backend
   .venv/bin/python -m alembic upgrade head
   cd ..
   ```

8. **Start the FastAPI backend:**
   ```bash
   cd backend
   .venv/bin/python -m uvicorn app.main:app --reload --port 8000
   ```

9. **Start the frontend (in a new terminal):**
   ```bash
   cd frontend
   npm run dev
   ```

10. **Open the application in a browser:**
    Visit `http://localhost:5173`.

---

## Docker Setup

To run PostgreSQL, the FastAPI backend (with automatic Alembic migrations), and the Nginx-served frontend together:

1. **Create the root `.env` file:**
   ```bash
   cp .env.example .env
   ```
   Update `POSTGRES_PASSWORD` in the root `.env` before starting.

2. **Start all services:**
   ```bash
   docker compose up --build -d
   ```
   - Frontend: `http://localhost:5173`
   - Backend API: `http://localhost:8000`
   - PostgreSQL: `localhost:5432` (persisted in the `aran_pgdata` volume)

3. **Stop all services:**
   ```bash
   docker compose down
   ```

---

## Testing

### Frontend Tests & Build
```bash
cd frontend
npm test            # Run all Vitest suites (30 tests)
npm run typecheck   # Run TypeScript type check
npm run build       # Verify production build
```

### Backend Tests
Run the default suite (uses isolated SQLite databases; PostgreSQL tests are skipped unless `TEST_DATABASE_URL` is set):
```bash
cd backend
PYTHONPATH=. .venv/bin/pytest -v
```

Run the full suite including live PostgreSQL integration tests (against a dedicated test database):
```bash
docker exec aran-postgres psql -U aran_app -d postgres -c "DROP DATABASE IF EXISTS aran_ai_test;" -c "CREATE DATABASE aran_ai_test OWNER aran_app;"
cd backend
DATABASE_URL=postgresql+psycopg://aran_app:your-local-password@localhost:5432/aran_ai_test .venv/bin/python -m alembic upgrade head
TEST_DATABASE_URL=postgresql+psycopg://aran_app:your-local-password@localhost:5432/aran_ai_test PYTHONPATH=. .venv/bin/pytest -v
```

---

## API Documentation

Currently implemented Phase 2 endpoints:
- `GET /health` — Service and database readiness check.
- `GET /api/v1/health` — Versioned service and database readiness check.

**Interactive Swagger UI:**
- Disabled by default (`ARAN_DEBUG=false`).
   - To enable Swagger UI locally, set `ARAN_DEBUG=true` in the root `.env`, restart Uvicorn, and open `http://localhost:8000/docs`.

---

## Privacy and Security

- **What is stored:**
  - In **Demo/Mock mode** (`VITE_DATA_SOURCE=mock`), synthetic/demo conversations and messages are stored locally in the browser's `sessionStorage` and never leave your browser tab.
  - In **PostgreSQL**, the Phase 2 schema is designed to store `anonymous_sessions`, `incidents`, `incident_fields`, `messages`, `classification_assessments`, `evidence` metadata, and `report_generations`.
- **What is never requested or accepted:**
  - The UI explicitly warns users never to share passwords, OTPs, UPI/ATM PINs, CVVs, or full card/bank/Aadhaar numbers.
  - Both client-side validation (`sensitiveInput.ts`) and backend Pydantic validation (`privacy.py`) reject messages matching secret patterns, and report generation applies client-side redaction.
- **Conversation deletion:** Users can delete individual conversations or clear all browser-stored conversations from the sidebar.
- **Evidence handling:** In mock mode, evidence files are previewed locally in the browser via object URLs (`blob:`) and are not uploaded to external servers.
- **External transmission:** In mock mode, no incident data is transmitted to external services. Official complaint filing is **never** performed automatically—users download their report and submit it themselves at [cybercrime.gov.in](https://cybercrime.gov.in/).

---

## Limitations and Future Improvements

- **Mock Backend Mode:** Set `VITE_DATA_SOURCE=mock` explicitly to use the browser demo. API mode is the default for live incident and chat routes. API mode supports evidence processing and report generation.
- **PDF export** requires an approved current report in API mode. The browser print preview is a demo feature.
- **Access** uses anonymous owner sessions. There is no named user login or cross-device account recovery.
- **Evidence Persistence:** Browser `blob:` preview URLs expire on page reload in mock mode; production deployment will require object storage (e.g., S3/GCS) with short-lived signed URLs.

---

## Contribution Guidelines

1. Fork the repository on GitHub.
2. Clone your fork locally (`git clone <your-fork-url>`).
3. Create a feature branch (`git checkout -b feat/your-feature`).
4. Make your changes and run both `frontend` (`npm test && npm run build`) and `backend` (`pytest`) test suites.
5. Ensure no `.env` files, secrets, or generated artifacts are staged (`git status`).
6. Commit using clear, conventional commit messages and open a Pull Request against `main`.

---

## License

No open-source license is currently specified for this repository. Please contact the repository owner before redistributing or licensing this project.

### Optional local conversation generation

The existing chat supports Ollama with Qwen3 4B on CPU. The verified Ubuntu host runs the model on loopback; the alternative Compose profile keeps Ollama on a private bridge. Configuration, startup commands, browser checks, benchmarks and fallback limitations are documented in [Phase 5.7 local generation](backend/docs/PHASE5_7.md).
