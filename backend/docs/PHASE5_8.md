# Phase 5.8 conversation memory and verification

## Confirmed defect

On 9 December 2026, Chrome sent the reported sequence to the existing React frontend at localhost:5173, following a complaint-registration turn to establish an antecedent. The Tamil translation was followed by a document-preparation answer still in Tamil. The three-point request then took 42.88 seconds and returned “இணையக் குற்றம் குறித்து உதவ முடியும். எந்தப் பகுதியில் உதவி வேண்டும்?” with generation provenance `ollama`. The network request succeeded. The answer asked what assistance the user wanted and contained zero document-preparation points.

The reporting router treated the general question as unknown because it contained neither a retrieval topic nor a recognized short follow-up. The generation adapter replaced that result with the domain-boundary text and supplied it to Ollama as its support. The adapter supplied no previous answer. In addition, the old language handler persisted “in Tamil” as a conversation-wide preference. The domain error occurred before generation; successful generation reproduced it.

## Implementation

* After authorization, redaction and idempotency lookup, the message endpoint reads recent rows for the locked incident only. The configured window is four turns by default, up to eight, implemented as at most two message rows per turn. Multiple assistant bubbles can reduce the number of complete exchanges represented.
* The newest assistant answer and its server-recorded knowledge section IDs resolve references. Server code filters model history to role-tagged, chronological vocabulary projections. User identifiers, arbitrary free text, raw OCR and session credentials are excluded. The history and typed incident projection share a conservative UTF-8 byte allowance; the allowance upper-bounds byte-level tokens rather than estimating Tamil and English with a single characters-per-token ratio. An older entry or part of an entry may be omitted.
* The long-term context comes from PostgreSQL. Confirmed categories, known platforms, validated dates/times, voluntarily reported loss and confirmed typed document fields can be included. Corrections replace values in the existing record. Only changed field names are additionally retained. The current record takes precedence over older history. Historical corrections preceding this feature cannot be reconstructed from field names.
* Reference requests run before general question routing. Rewrites and link lookups check that the original sections still exist, are active, current, and match the reviewed catalog. They do not run a fresh text ranking or reclassify the incident. Current facts and missing fields can be answered directly. A next-step request can retrieve a related reviewed section. The existing intake engine still owns user corrections and category assignment.
* A requested point count is applied by the server. The service groups distinct supported sentences, gives priority to important conditions, and appends source IDs and official links programmatically. When the previous answer already came from controlled guidance, this can be an extractive summary. Generated paraphrases still undergo output validation and a separate semantic support check. Explicit Tamil and Tanglish rewrites of cited guidance can use reviewed localized summaries. These are source summaries, not certified literal translations. A source with fewer distinct supported statements can produce fewer points.
* A one-time translation leaves the persistent language preference alone. Instructions such as “Please switch to Tamil” or “reply in Tamil from now on” explicitly change that preference. Existing stored preferences remain in effect until changed.
* Ollama receives a bounded prompt and no tools. The verifier receives the candidate and its supports without the full history a second time. A verbatim match to a checked support can skip semantic regeneration. Timeout, invalid output and source invalidation retain separate outcomes. Logs record token counts for completed provider calls at debug level and exclude private prompts.
* No migration, model training or frontend redesign was required. The additional fields use existing conversation and message JSON. Prototype-2, Qwen3 4B, OCR approval and the existing authorization boundary remain in use.

## Configuration and reproduction

| Root variable | Default | Meaning |
|---|---:|---|
| LLM_MEMORY_TURNS | 4 | Recent-turn window, configurable from 4 to 8 |
| LLM_MEMORY_TOKENS | 512 | Conservative allowance for the projected memory, configurable from 128 to 1536 |
| LLM_THREADS | 4 | CPU inference threads, configurable from 1 to 8 |
| LLM_KEEP_ALIVE_SECONDS | 600 | Warm runner retention, configurable from 0 to 1800 |

The existing defaults are a 2048-token Ollama context, at most 240 generated tokens, concurrency one, and a 45-second deadline shared between drafting and checking. Startup instructions for the local runner and Docker Desktop bridge are in [Phase 5.7](PHASE5_7.md).

From the project root, run the following with an isolated migrated test database and the existing OCR distribution configured. For browser checks, use a local API-mode verification frontend and seeded test database. The harness creates synthetic conversation records.

```bash
(cd backend && DATABASE_URL="$TEST_DATABASE_URL" .venv/bin/alembic upgrade head && .venv/bin/python -m pytest)
(cd frontend && npm test -- --run && npm run build)
ARAN_VERIFY_UI=http://localhost:5187 uv run --isolated --no-project --with playwright python backend/checks/context_browser.py
ARAN_CONTEXT_EXTENDED=1 ARAN_VERIFY_UI=http://localhost:5187 uv run --isolated --no-project --with playwright python backend/checks/context_browser.py
```

For the context comparison, run the four-turn probe with fresh browser sessions against the same backend build, first with `LLM_CONTEXT=2048` and then with `LLM_CONTEXT=4096`. Enable Uvicorn debug logging to capture Ollama's actual prompt/output token counters. For failure testing, recreate only the verification backend with `LLM_TIMEOUT=1`.

## Files

The new modules are `backend/app/llm/memory.py` and `followup.py`. The integration changes are in `llm/turn.py`, `llm/composition.py`, `llm/provider.py`, `api/v1/conversations.py`, `services/conversations.py`, `agent/contracts.py`, `agent/engine.py` and `core/config.py` under `backend/app/`. Configuration changes are in root `.env.example` and `docker-compose.yml`. Tests are in `backend/tests/test_local_generation.py`, `backend/tests/conftest.py` and the new `backend/checks/context_browser.py`. The deterministic regression fixture explicitly disables generation so a developer's root environment cannot select an unintended response engine.

## Greeting and multilingual evidence regression

A standalone greeting returns an immediate, localized introduction from ARAN AI without classifying it as a report or changing pending incident fields. English questions after a Tamil or Tanglish greeting are automatically detected; an explicitly saved language preference still takes precedence. Evidence-only questions stay on the reviewed evidence source, including when a user negates phishing. Numbered evidence summaries retain the transaction-reference and official-portal conditions; the reviewed fallback remains available when a local generation does not meet those conditions.

For a smoke test, send a greeting, ask for evidence for a fictional UPI payment, then request three points in English, Tamil and Tanglish in that same chat. Send a separate report-tracking question to exercise Ollama and confirm that a grounded answer has generation provenance `ollama`.

## Extended response regressions

Separate accidental payments from transactions made under deception, including English, Tamil, and Tanglish phrasing. Accidental transfers use the reviewed UPI issue route; positive evidence of deception still uses urgent financial guidance. Exclude explicitly rejected account providers from recovery routing and show the chosen provider's reviewed instructions without paraphrasing them. When asked whether ARAN AI filed a complaint, it states that it only prepares a draft and does not submit it.
