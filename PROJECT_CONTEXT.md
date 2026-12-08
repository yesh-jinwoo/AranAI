# ARAN AI — Project Context

## Phase 4.2 verification and release promotion

**Promoted active model: `prototype-2`** (Multinomial NB with word+char TF-IDF scope gate; SHA-256 `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9`).

- **Root-cause diagnosis of Phase 4.1 failures**:
  1. `train` contained 172 short 1-sentence `clinc-finance` negatives (`clarify`) and zero short 1-sentence disputed-payment/cybercrime positives, causing the scope gate to reject 93/96 `BANKING77` `FINANCE` queries.
  2. `train` had a severe language-vs-scope confound: Tamil (`ta`) had 36 incidents vs. 6 `clarify` and Tanglish had 40 incidents vs. 6 `clarify`, causing the character-n-gram gate to over-accept Tamil general questions (`fresh-55`).
- **Dataset & pipeline improvements (`backend/ml/phase42/`)**:
  - Kept frozen `test` (60 rows: 48 incidents + 12 probes) and `external` (256 rows: 96 `FINANCE` + 160 `BENIGN`) 100% untouched.
  - Added 62 curated, `Overlap`-screened (`>= 0.85` blocked) short English, Tamil, and Tanglish incident and `clarify` examples to `train` and `validation` (`925` total rows).
  - Tuned both the 8-class family estimator (Multinomial NB, `alpha=0.25`, `char` 3–5 grams, 3-fold sigmoid `refit`, threshold `0.70`) and the binary scope gate (Logistic Regression, `word+char`, `C=2.0`, `class_weight=None`, threshold `0.65`) on `validation` only.
- **Frozen evaluation results (`backend/ml/phase42/results/final.json`)**:
  - Forced-choice Macro-F1: **0.8968** vs. **0.6542** (`prototype-1`), Accuracy: **0.8958** vs. **0.6042**, Log loss: **0.5636** vs. **1.1688**, Brier: **0.2197** vs. **0.4990**.
  - Local decisions (48 incidents + 12 probes): **22/48** correct (up from 8/48), **0** wrong-family, **0** false accepts.
  - External BANKING77 (96 `FINANCE` + 160 `BENIGN`): **7/96** correct (up from 5/96), **0** wrong-family, **0** false accepts.
  - **All 5 acceptance criteria passed (`eligible: true`)**.
- **Rollback**: `backend/ml/phase41/rollback/prototype-1/` remains intact (`69c8398b7094b3bb71a83745e8d1ba9f60e8d9275a96067fd15b212b7d5900c5`) and can be restored via `cp ml/phase41/rollback/prototype-1/{manifest.json,pipeline.joblib} app/ml/artifacts/`.
- **Verification**: **123/123 backend pytest tests** passed on isolated PostgreSQL 16, **23/23 frontend Vitest tests** + TypeScript + Vite build passed, and live headless Chrome + FastAPI + PostgreSQL 16 end-to-end check passed (`0.7770269784178127`). ARAN AI is ready for **Phase 5**.

## Phase 4.1 verification and release decision (historical)

The [subsequent optimization audit](backend/ml/phase41/optimization/README.md) retained the deployed model. The offline Naive Bayes candidate passed four of five original checks but accepted only one of 96 fresh disputed-payment examples, below the incumbent’s five.

The deployed classifier remains `prototype-1`. Three offline candidates trained on an expanded multilingual corpus. The validation-winning Linear SVM improved held-out synthetic macro-F1 from 0.698 to 0.876, but accepted 11 of 50 routine external banking prompts versus two for the incumbent. It failed the promotion criteria. Live category clarification, mistaken-payment routing and verification-code filtering were updated independently. The [Phase 4.1 guide](backend/ml/phase41/README.md) records data provenance, metrics, reproduction commands, the verified rollback bundle and the official-source manifest.

## Phase 4 implementation

The agent now loads the bundled classifier at FastAPI startup. After ownership checks, redaction and context restoration, the orchestrator calls the detector on an incident description or category clarification. User confirmations and ordinary field answers bypass prediction. An accepted suggestion passes to the existing questions and confirmation flow. The existing JSON context holds the method and optional family probability. No schema migration, new endpoint or environment variable was added.

The training corpus contains 200 AI-authored synthetic incidents in eight balanced families, including 96 training, 32 validation, 32 retired pilot and 40 fresh final cases. Another 28 examples assess clarification behavior. Training uses word and character TF-IDF, three-fold stratified tuning and out-of-fold sigmoid calibration. Validation macro-F1 selected Logistic Regression (0.908) over Linear SVM (0.874) and Multinomial NB (0.808). Model, dataset version, runtime versions, hyperparameters and digest are recorded with the release.

On the final synthetic test, forced-choice macro-F1 was 0.872. At the validation-selected 0.70 threshold, only six of 40 incidents received suggestions, all six correct. Two of 12 clarification probes incorrectly received suggestions. Real-world performance and mixed-language generalization remain unknown. A missing or damaged release uses keyword rules. Safety cues and user confirmation remain independent of model availability.

Phase 4 verification passed 101 backend tests (including all 77 previous tests) on an isolated PostgreSQL 16 instance, 22 frontend tests, a frontend production build and a live HTTP create/classify/reload/delete check. The implementation supports Phase 5 prototype development. The [reproduction guide](backend/ml/README.md) and [evaluation report](backend/ml/evaluation/REPORT.md) contain the commands, labelling policy, model comparison, confusion matrix and limitations.

## Phase 3 implementation (historical)

Progress checklist:
- [x] A: Cookie session ownership, origin checks, redaction and authorization tests.
- [x] B: Persistent context, additive migration, restart restoration and corrections.
- [x] C: Deterministic detection/extraction, category-specific questions and responses.
- [x] D: PostgreSQL row locking, retry snapshots, rollback and concurrency tests.
- [x] E: Live create/list/detail/message/progress/edit/delete endpoints.
- [x] F: API-mode frontend, stable retry IDs, server state, nullable confidence.
- [x] G: Automated scenarios and real browser verification.

Latest results: **77 backend tests passed** against isolated PostgreSQL 16 and
**22 frontend tests passed**, with no failures or skips. The frontend build
passed. The actual frontend service modules ran in API mode over HTTP against
FastAPI. A synthetic correction to ₹4,500 was verified directly in PostgreSQL.
The browser control service was unavailable for a fresh visual run.

Audit fixes: password disclosures without separators are redacted before writing
new turns and when rendering older records. Stored data from older versions can
still contain values previously missed by filtering. Existing records were not
bulk rewritten. Confirmed categories survive unrelated follow-ups. Amounts that
are merely requested, disputed, or ambiguous do not become loss figures. A retry
reuses the original reply but returns the current incident state, and the frontend
ignores older state versions. Distinct concurrent turns, duplicate turns, and
cleared incident fields have regression coverage.

```mermaid
flowchart LR
    React --> API
    API --> Ownership[Cookie ownership and origin validation]
    Ownership --> Privacy[Secret redaction]
    Privacy --> Engine[Orchestrator]
    Engine --> Detector[Replaceable rule detector]
    Engine --> Extractor[Fact extraction]
    Engine --> Questions[Missing fields and follow-up selection]
    Engine --> State[Controlled transitions]
    API --> DB[(PostgreSQL context and idempotent turns)]
```

Domain interfaces and the state machine are connected to the conversation routes,
PostgreSQL context, and React frontend. API is the default data source; tests select
mock mode explicitly. Existing environment consolidation changes were preserved.

The domain represents explicit unknown and skipped answers separately from
inferences. Category detection is a replaceable protocol with no numeric
confidence requirement. Safety guidance is intended as an interrupt that does
not discard the current workflow state; guidance composition is still pending.

```mermaid
stateDiagram-v2
    [*] --> new_conversation
    new_conversation --> incident_identification
    new_conversation --> clarification_required
    incident_identification --> clarification_required
    incident_identification --> information_gathering
    clarification_required --> incident_identification
    clarification_required --> information_gathering
    clarification_required --> report_ready
    information_gathering --> clarification_required
    information_gathering --> incident_identification
    information_gathering --> report_ready
    report_ready --> information_gathering
    report_ready --> clarification_required
    report_ready --> incident_identification
    report_ready --> completed
    completed --> information_gathering
    completed --> incident_identification
```

Tests: baseline 28 backend tests passed / 4 PostgreSQL tests skipped; frontend
baseline 22 tests passed. After adding domain tests, 35 backend tests passed /
4 PostgreSQL tests skipped. Tests cover invalid transitions, category confirmation
before review, correction transitions, and explicit unknown/skipped answers.

Implemented: hashed opaque anonymous-session cookies (HttpOnly, SameSite Strict,
Secure under HTTPS/production), seven-day expiry, ownership on every incident
operation, origin checks, best-effort secret redaction, bounded messages, per-incident
turn limits, PostgreSQL row locks, idempotent client message IDs, and stale-edit
version checks. Read-only requests do not create anonymous sessions. Creation is
limited to 20 per address and 300 total per minute per worker. Production needs
HTTPS and a shared upstream rate limit when using multiple workers.

Migration `20261207_0002` adds JSON conversation context to incidents and nullable
turn-result snapshots to messages. No existing tables are dropped. Applied to
the isolated PostgreSQL test database and the local Compose application database.

Modules: `agent/detector.py` implements provisional rules behind CategoryDetector;
`extraction.py` extracts conservative facts; `questions.py` selects missing fields;
`engine.py` composes responses and transitions; `privacy.py` redacts secrets;
`services/ownership.py` authorizes sessions; `services/conversations.py` maps
domain context to the frontend; `api/v1/conversations.py` owns transactions.

Routes: POST/GET /api/v1/incidents; GET/PATCH/DELETE /api/v1/incidents/{id};
GET/POST/DELETE /api/v1/incidents/{id}/messages;
POST /api/v1/incidents/{id}/classification/confirm; GET /api/v1/incidents/{id}/progress.
DELETE messages retains incident facts; DELETE incident cascades private records.
PATCH accepts expectedVersion; clients should send it to detect stale editing.
No PDF or upload processing is implemented. UI controls for these are disabled
where capability flags are available. No automatic submission occurs.

Runtime browser verification: created a synthetic UPI incident through the real
Compose frontend, confirmed category, corrected loss from 5000 to 4500, and
reloaded the conversation. A synthetic example remains in that browser session.
Isolated PostgreSQL tests verify retries, concurrent duplicate sends, restoration
after application recreation, rollback and cascading deletion.

Retention: expired cookies lose access immediately. `python -m app.services.retention`
is an explicit maintenance command to remove expired sessions and associated data;
it has NOT been run on the application database. Schedule only under the adopted
retention policy. Local downloaded files are unaffected.

Limitations: English rules cover common patterns, not general language reasoning.
Regex filtering cannot detect all secrets. Unknown/skipped values remain null.
Category ambiguity requests clarification. Classification confidence is null;
Phase 4 can replace CategoryDetector without changing ownership or persistence.
No trained ML, external LLM, RAG, PDF generation, or deployment is included.

## Current implementation status

The React 19 + Vite frontend defaults to API mode. FastAPI serves the incident
and conversation routes, SQLAlchemy persists their state in PostgreSQL, and
Alembic manages the schema. Set `VITE_DATA_SOURCE=mock` explicitly for demo use.

## Environment configuration

As of 2026-12-06, configuration is centralized in the root `.env` file.

- `.env.example` is the safe, trackable template.
- `backend/app/core/config.py` resolves the root `.env` via an absolute path, independently of the process working directory.
- `frontend/vite.config.ts` uses the repository root as Vite's `envDir`.
- Docker Compose automatically reads the root `.env`.
- Only `VITE_` variables are made available to the frontend build.
- The old backend `.env` and folder-level `.env.example` templates were removed after migration.

## Security notes

- Root `.env` is ignored by Git.
- Database and backend configuration must never use the `VITE_` prefix.
- Docker Compose requires PostgreSQL credentials from root `.env`; it does not contain fallback passwords.

## Verification

- Backend root-environment load: passed.
- Docker Compose configuration interpolation: passed.
- Backend test suite: 28 passed, 4 live-PostgreSQL tests skipped because no `TEST_DATABASE_URL` was supplied.
- Frontend build and tests: passed (22 tests).
- Frontend build check found no database/credential/secret identifiers.
