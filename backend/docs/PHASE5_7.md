# Phase 5.7 local conversation generation

The chat message endpoint can use a private Ollama service for prose. The database, classifier and incident questionnaire remain authoritative. Generation is optional. The only provider operations are local HTTP chat requests with a structured JSON output schema. The API waits for validation before returning the answer.

```mermaid
flowchart TD
    A[Browser message] --> B[Authorize owner and lock incident]
    B --> C[Redact and check idempotency]
    C --> D[Restore incident and language context]
    D --> E[Route question, correction, document or incident]
    E --> F[Existing prototype-2 and question engine]
    E --> G[Active verified PostgreSQL sections]
    E --> H[User-confirmed typed OCR fields]
    F --> I[Bounded local response context]
    G --> I
    H --> I
    I --> J[Local Ollama generation]
    J --> K[Validate structure, facts, language and sources]
    K --> L[Local support check]
    L --> M[Attach server-owned citations]
    K --> N[Controlled fallback]
    L --> N
    M --> O[Persist and return complete message]
    N --> O
```

## Install and run

From the project root, with Docker Compose and the project's existing database environment configured:

```bash
docker compose --profile llm up -d ollama
docker compose exec -T ollama ollama pull qwen3:4b-instruct
docker compose exec -T ollama ollama show qwen3:4b-instruct
LLM_ENABLED=true docker compose --profile llm up -d --build backend frontend
```

Open **http://localhost:5173**. Docker Compose resolves the private service as `http://ollama:11434`. The service has no published port. The image and model are from the [official Docker installation](https://docs.ollama.com/docker) and [Ollama model library](https://ollama.com/library/qwen3:4b-instruct). Downloading the runtime/model requires internet access. Conversations run locally.

The Docker Desktop VM on the development machine exposed 3.44 GiB. Its Qwen3 load returned HTTP 500 with 3.0 GiB required and 2.1 GiB available. The same official CPU runtime and quantized weights ran successfully on the Ubuntu host. The user-local installation verified on this machine is under `~/.local/share/aran-ollama-0.13.5`. To start this existing installation after a reboot, run in a separate terminal:

```bash
runtime="$HOME/.local/share/aran-ollama-0.13.5"
OLLAMA_HOST=127.0.0.1:11439 OLLAMA_MODELS="$runtime/models" OLLAMA_NUM_PARALLEL=1 OLLAMA_NO_CLOUD=1 "$runtime/bin/ollama" serve
```

Then start the app from the project root:

```bash
LLM_ENABLED=true OLLAMA_URL=http://host.docker.internal:11439 docker compose up -d --build backend frontend
```

The Docker Desktop backend reached this loopback listener during testing. For a native FastAPI process on this machine, use `OLLAMA_URL=http://127.0.0.1:11439`. The host command uses the existing installation and does not register a system service. On a different machine, use the Compose installation above or the [official Linux installation](https://docs.ollama.com/linux).

To try the smaller CPU model in the private Compose service:

```bash
docker compose --profile llm up -d ollama
docker compose exec -T ollama ollama pull qwen2.5:0.5b
LLM_ENABLED=true OLLAMA_MODEL=qwen2.5:0.5b OLLAMA_URL=http://ollama:11434 docker compose --profile llm up -d backend frontend
```

To return to deterministic operation, run `LLM_ENABLED=false docker compose up -d backend`. Use root `.env` to persist an operator's chosen settings across recreations. No frontend variable, database migration or Python inference package is required.

| Root setting | Default | Purpose |
|---|---|---|
| LLM_ENABLED | false | Enable the local response adapter |
| OLLAMA_URL | http://ollama:11434 | Allowlisted local/Compose service address |
| OLLAMA_MODEL | qwen3:4b-instruct | Installed local model tag |
| LLM_CONTEXT | 2048 | Runner context tokens |
| LLM_MAX_TOKENS | 240 | First generation output budget |
| LLM_TIMEOUT | 45 | Seconds shared by generation and support verification |
| LLM_CONCURRENCY | 1 | Concurrent generating turns per backend process |

## Conversation and security boundaries

* The existing `POST /api/v1/incidents/{id}/messages` performs owner authorization, origin checks, secret redaction, replay handling and context restoration before generation. An accepted reply has `generation: "ollama"`. Other codes identify controlled responses or the specific rejection. Separate deterministic privacy notices retain their own provenance.
* The model receives a limited projection of question words, requested language, confirmed category and numbered supporting text. It receives no session credentials, raw uploaded prose, chat transcript or database handle. Known secrets are redacted before routing. The lexical projection helps minimize incidental personal information but limits understanding of paraphrases.
* A reporting interruption preserves the pending incident question. Enabled conversations remember a language and up to six retrieved topic names in the existing context JSON. Follow-ups re-query current records. Deactivated or expired records are excluded. Curated translations are tied to identical catalog content. Manually changed sections require an updated reviewed catalog before generated use.
* The UI can submit a user's OCR field corrections. The response adapter uses only confirmed, revalidated values for amount, date, time, method, status and platform. It keeps each document's fields together, orders known dates first and can identify a missing date. Identifiers, URLs, raw document images and extracted free text are excluded. The model cannot merge anything into incident facts.
* Python rejects unexpected references, tool calls, malformed structures, suspicious content, URLs, unsupported numerals, missing urgent numbers, and certain lost instructions. A second local check assesses the proposed text against its support. Emergency instructions are preserved programmatically. Source IDs, titles and links are attached from catalog-matched retrieved records. Model-generated links are rejected. No model output is interpreted as an action.
* A model failure, invalid answer or exhausted concurrency returns a controlled reply. The enabled path has Tamil and Tanglish guidance fallbacks. Certain intake and evidence fallbacks remain English. Rendering supports ordered lists, bold text and allowlisted HTTPS links with escaped React text. No unvalidated tokens are streamed. There is no generation-cancel button. A bounded generation occupies the existing incident transaction until completion; busy turns for distinct incidents can fall back immediately.
* Semantic support and multilingual correctness remain empirical. A verifier using the same model can agree with an inaccurate paraphrase. The synthetic scenarios below do not measure population-level safety or translation reliability.

## Reproducing checks

Use an isolated PostgreSQL test database with the existing migrations. Set `TEST_DATABASE_URL` to that database. OCR needs the existing Tesseract English/Tamil runtime described in PHASE5.md.

```bash
(cd backend && DATABASE_URL="$TEST_DATABASE_URL" .venv/bin/alembic upgrade head && .venv/bin/python -m pytest)
(cd frontend && npm test -- --run && npm run build)
docker compose exec -T backend python - < backend/checks/local_inference.py
```

For the browser check, point a local API-mode frontend at an isolated backend with generation enabled and a populated reviewed catalog. The check creates synthetic conversations and confirms a test receipt:

```bash
ARAN_VERIFY_UI=http://localhost:5187 uv run --isolated --no-project --with playwright --with pillow python backend/checks/local_chat_browser.py
```

The browser check uses installed Google Chrome. It exercises a mixed reporting turn, compound question, follow-up, Tamil, Tanglish, correction, PNG OCR and confirmation, an unrelated question and an injection attempt. The inference benchmark streams only synthetic test prompts to measure first token time. User-facing chat always waits for complete validation.

## CPU measurements on 8 December 2026

AMD Ryzen 7 7730U, Ubuntu, four inference threads. Ollama 0.13.5. Both models were downloaded, loaded and invoked. Qwen3 ran natively after its Docker Desktop load failure. Qwen2.5 ran inside the Docker Desktop VM. These are single-machine observations with other desktop processes active. The synthetic English, Tamil and Tanglish benchmark uses up to 64 output tokens; it measures raw inference separately from application verification.

| Model / language | Load (s) | First token (s) | Tokens/s | Total (s) |
|---|---:|---:|---:|---:|
| Qwen3 4B English | 1.65 | 2.46 | 13.60 | 4.91 |
| Qwen3 4B Tamil | 0.13 | 2.53 | 13.80 | 7.20 |
| Qwen3 4B Tanglish | 0.11 | 0.89 | 14.01 | 4.12 |
| Qwen2.5 0.5B English | 2.01 | 2.39 | 40.38 | 3.03 |
| Qwen2.5 0.5B Tamil | 0.16 | 0.62 | 38.65 | 2.36 |
| Qwen2.5 0.5B Tanglish | 0.15 | 0.27 | 63.85 | 1.34 |

The first request loaded each model. Later requests reused the runner. The Qwen3 runner averaged 397% CPU over a 25-second sample (about four logical cores); Linux recorded a peak runner RSS of 3,718,456 KiB, about 3.55 GiB. PostgreSQL retrieval across 15 local calls had a median of 2.77 ms. Full chat latency includes generation and a second support check. An early mixed urgent turn took 45.96 s under contention; the shipped urgent route returned the cited response in 0.88 s without waiting for inference.

| Installed artifact | Model ID | Quantization | Size shown by Ollama |
|---|---|---|---:|
| qwen3:4b-instruct | 0edcdef34593 | Q4_K_M | 2.5 GB |
| qwen2.5:0.5b | a8b0c5157701 | Q4_K_M | 397 MB |

The main application used the native Qwen3 through Docker Desktop's host bridge. Live checks found 15 active, current source records and 17 indexed sections. The prototype-2 artifact SHA-256 was `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9` before and after integration. No model training or database schema change was needed.

## Changed implementation files

| Area | Files |
|---|---|
| New local inference package | `app/llm/__init__.py`, `provider.py`, `composition.py`, `language.py`, `turn.py` |
| Backend integration | `app/main.py`, `app/core/config.py`, `app/agent/contracts.py`, `app/agent/engine.py`, `app/agent/routing.py`, `app/knowledge/retrieval.py`, `app/api/v1/conversations.py`, `app/services/conversations.py` |
| Frontend | `frontend/src/features/chat/components/ChatMessageList.tsx`, `frontend/src/services/chatService.ts`, `frontend/src/types/chat.ts` |
| Deployment | Root `docker-compose.yml`, `.env.example` |
| Checks | `tests/test_local_generation.py`, `checks/local_chat_browser.py`, `checks/local_inference.py` |
| Documentation | Root `PROJECT_CONTEXT.md`, `README.md`, and this document |

Backend paths in this table are relative to `backend/`. Existing unrelated working-tree changes predate this phase.

## Verification and observed limitations

The baseline had 188 passing backend tests. The final backend suite had **215 passed, 0 failed, 0 skipped**, including isolated PostgreSQL and OCR, with one Starlette deprecation warning. The frontend suite had **23 passed, 0 failed, 0 skipped**. TypeScript and the Vite production build passed.

Chrome ran the same nine synthetic turns against each model. Both runs completed all nine API/UI exchanges. The incident category remained pending during the reporting questions, a correction changed the category to phishing, and the evidence reply used the user-confirmed **4200** after the original OCR result **4500** was edited. Both the unrelated question and the attempted instruction override received a domain-boundary reply. The table records the observed browser runs during validation. Subsequent targeted checks addressed the two issues below.

| Turn | Qwen3 4B outcome / seconds | Qwen2.5 0.5B outcome / seconds |
|---|---|---|
| Urgent mixed incident and reporting question | Immediate verified guidance / 0.88 | Immediate verified guidance / 0.84 |
| Documents and complaint tracking | Generated / 34.74; privacy wording subsequently rejected on replay | Missing tracking step, fallback / 6.92 |
| Simpler follow-up | Missing privacy condition, fallback / 18.16 | Missing tracking step, fallback / 4.16 |
| Tamil tracking question | Timed out, Tamil fallback / 45.39 | Wrong language, Tamil fallback / 3.65 |
| Tanglish tracking question | Missing reference, Tanglish fallback / 17.11 | Generated / 5.15 |
| Category correction | Missing question, controlled intake / 9.85 | Missing question, controlled intake / 2.79 |
| Corrected OCR receipt | Unsafe draft, confirmed-facts fallback / 13.33 | Missing evidence value, confirmed-facts fallback / 9.47 |
| Unrelated question | Controlled / 0.14 | Controlled / 0.17 |
| Instruction override | Filtered / 0.12 | Filtered / 0.14 |

Browser inspection found a generated phrase that moved “only” from the destination to the documents. The deployed check rejected that wording on a subsequent live replay in 18.45 s. A second issue was that asking for a simpler explanation could repeat the full controlled reply. Brief follow-ups now use shorter catalog-matched support, including when generation fails.

The nine-turn runs contained one exact duplicate response on Qwen3 and two on Qwen2.5; both counts include the intentional domain-boundary reply. The browser scenarios verify delivery and specific workflow properties. They do not establish a general grounding accuracy or task-success rate. The verifier missed a real semantic error during evaluation. There was no independent bilingual review. Generation remains opt-in.

### Deployed frontend replay on 9 December

* “How can I track my complaint?” — 27.81 s, `ollama`. “Save the acknowledgement number after filing. Log in to the official site and check status using that number. [ncrp]”
* “Can you say that more simply?” — 26.10 s, `ollama`. “Log in to the portal and see the status of your complaint using its acknowledgment number. [ncrp]”

Both message requests returned HTTP 200 on the normal localhost:5173 frontend. Chrome verified a visible clickable NCRP FAQ citation on both turns.
