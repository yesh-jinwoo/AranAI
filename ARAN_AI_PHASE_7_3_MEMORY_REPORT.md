# ARAN AI Phase 7.3 — Conversation memory and reference resolution

14 December 2026 · Synthetic local tests

## Scope and behavior

The [Phase 7.2 handoff](ARAN_AI_PHASE_7_2_COMPLETION.md) defines this phase. A reference now resolves against the current, authorized incident. The system keeps the user's description of a transfer, the recorded loss and a confirmed amount on a particular receipt separate. A read never confirms a category, accepts a document proposal, edits a loss or approves a report.

Before this change the bounded prompt history also acted as the practical limit for several callbacks. The generic recall path could treat a question about any amount as a request for the recorded loss. The message handler also persisted the incident on ordinary read turns. That advanced the revision even if only the conversation changed, potentially invalidating report approval.

~~~mermaid
flowchart LR
    A[Owner check and incident lock] --> B[Sanitize and check retries]
    B --> C[Recognize objective and protected actions]
    C --> D[Eligible read request]
    D --> E[Rebuild current referents]
    E --> F{Unique current match?}
    F -->|Yes| G[Render with status]
    F -->|No| H[Clarify or explain absence]
    C --> I[Existing safety, intake, RAG and report paths]
    G --> J[Persist scoped turn metadata]
    H --> J
    I --> J
~~~

## Implementation and trust boundaries

- `backend/app/llm/references.py` rebuilds a transient set of field, entity, source marker, status, revision and display value. A source marker can be a client message ID, edit marker or absent. It is never an authorization credential. Transaction mentions need explicit currency in the current description. Conditional and negative text is conservatively excluded. Confirmed receipt amounts must agree with the live attachment and its confirmed incident fact. A removed attachment cannot be recalled by its old focus.
- `backend/app/api/v1/conversations.py` runs this read path after ownership, sanitization and objective recognition. The existing assistant metadata records the selected field, entity discriminator, resolution status, revision and timing. The resolver adds no private values to diagnostics. Assistant replies and sanitized user messages retain their normal persistence and retry semantics. Material changes still use the incident persistence service. Conversation-only changes persist without advancing the incident revision.
- `backend/app/llm/memory.py` excludes stale revisions from prompt history. Bare callbacks use the previous focus. Explicit requests for a previous amount can look past intervening topics within the same revision. The query selects a single assistant result for that incident. Legacy turns have less provenance and no reliable focus.
- `backend/app/llm/turn.py` can obtain earlier server citation IDs beyond the prompt window for website callbacks. The existing active-source, age and reviewed-content checks still apply. No old user-supplied URL is accepted as an official reference.
- `backend/app/agent/objective.py` preserves the period in the rupee abbreviation during clause splitting. `backend/app/agent/semantics.py` recognizes a narrowly scoped first-person correction of an existing loss. Neither change authorizes mutation from an ambiguous receipt or transaction reference.
- Tests live in `backend/tests/test_phase73.py` and `backend/checks/intent73_browser.py`. No migration, frontend redesign, model retraining or threshold change. Prototype-2 on disk and in the running image matched SHA-256 `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9`.

## Paired observations

The same synthetic messages went through FastAPI TestClient with isolated SQLite databases, seeded knowledge and generation disabled before and after. Short excerpts below measure deterministic routing only.

|Prompt and context|Before|After|
|---|---|---|
|“What was the transaction amount?” after ₹8100 transaction and ₹3100 loss|Reported loss: INR 3100|Transaction you described: INR 8100.00|
|“What amount did I mention?” with both available|You reported a loss of INR 3100.00.|Which amount or detail do you mean? Reported loss / Transaction you described 1|
|“What is the amount on the receipt?” without an attachment|Reported loss: INR 3100|I have no confirmed receipt amount for that reference. Review the attachment first.|
|“Can you repeat that number?” after a correction to 4200 and recall|Which best describes the incident…|You reported a loss of INR 4200.00.|
|“அதை மீண்டும் சொல்லுங்கள்” following platform recall|This may fit Online Financial Fraud.|செயலி: Google Pay|
|“Which website did you mention earlier?” after six privacy questions|Which earlier answer would you like me to use?|https://cybercrime.gov.in/ with reviewed references|

In the first conversation four reads previously advanced the revision from 2 to 6. It now remains at 2. A PostgreSQL review test checks that an approved report stays export-eligible across recall, reporting, clarification and citation turns. A genuine correction to Rs. 2,340 changes the stored loss and makes the old report stale.

## Runtime evidence

The final browser run used Chrome against the existing React UI and a rebuilt local FastAPI image with PostgreSQL and Ollama. A and B ran concurrently in independent browser contexts. C ran separately. The Chrome check asserted HTTP success, visible reply prefixes and expected or forbidden response fragments. It recorded 19 turns, including six repeated privacy interruptions. The timer spans send click through receipt of the JSON response. Concurrent regression testing on the same host affects timing.

Median across 19 requests was 0.165 s. The 13 incident_record responses had a median of 0.148 s and include privacy answers. There were two controlled replies, two clarifications, one verified_links reply and one unsupported_claim fallback. Of one eligible reporting request, Qwen3 produced **zero accepted answers** in this run. Ollama returned HTTP 200 after 35.49 s. The validator rejected that output and the application displayed controlled reporting guidance. An earlier run timed out after roughly 45 s. This phase demonstrates deterministic memory improvements only.

|Case|Synthetic user turn|Reply excerpt|Provenance|Incident revision|Seconds|
|---|---|---|---|---:|---:|
|B|My GPay account had an unauthorized debit of 5000.|This may fit Online Financial Fraud. Please confirm or change the category.|controlled|2|1.067|
|A|My transaction was ₹8100 but my actual loss was ₹3100.|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise,…|controlled|2|1.057|
|A|What amount did I mention?|Which amount or detail do you mean? Reported loss / Transaction you described 1|clarification|2|0.215|
|B|Actually, I lost Rs. 4,200.|I’ve updated your reported loss to INR 4200.00.|incident_record|3|0.232|
|B|Can you repeat that number?|You reported a loss of INR 4200.00. Please review it before filing.|incident_record|3|0.207|
|A|The transaction|Transaction you described: INR 8100.00|incident_record|2|0.239|
|B|Which platform did I mention?|You mentioned Google Pay.|incident_record|3|0.216|
|A|And the other amount?|You reported a loss of INR 3100.00. Please review it before filing.|incident_record|2|0.179|
|A|What is the amount on the receipt?|I have no confirmed receipt amount for that reference. Review the attachment first.|clarification|2|0.153|
|B|அதை மீண்டும் சொல்லுங்கள்|செயலி: Google Pay|incident_record|3|0.165|
|B|Loss evlo?|You reported a loss of INR 4200.00. Please review it before filing.|incident_record|3|0.148|
|C|How do I file a complaint?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online fina…|unsupported_claim|1|36.022|
|C|What personal information have you saved? (six consecutive turns, first shown)|This session stores chat messages after sensitive-value filtering, including this question. Filtering can miss priv…|incident_record|1|0.106|
|C|Which website did you mention earlier?|https://cybercrime.gov.in/|verified_links|1|0.079|

An additional direct local API check inspected the corresponding PostgreSQL assistant metadata. After six privacy questions, “Repeat the previous figure please” returned transaction INR 9345.00. “And the other amount?” returned loss INR 2030.00. These used revision 2. “Change the financial loss to Rs. 2,450” advanced to revision 3 and “What was the latest correction?” returned INR 2450.00. The recall turns used no classifier, knowledge retrieval or generation. A separate client received 404 for that incident.

## Regression evidence

The pre-change Phase 7 subset passed 102 tests. During implementation, the first full run exposed four missing empty context snapshots and a failed stale-report assertion. Initializing the conversation snapshot independently of the incident revision fixed the former. Handling “Rs.” as a currency abbreviation exposed additional first-person correction cases, including the stale-PDF guard. No existing assertion or validator was removed.

|Check|Result|Evidence|
|---|---|---|
|Backend regression|PASS|515 passed, zero failures or skips, 26 deprecation warnings in 146.24 s. Includes 11 focused memory cases. Dedicated PostgreSQL memory73_test plus isolated SQLite fixtures, schema at 20261212_0005|
|React tests|PASS|26/26 Vitest tests across five files|
|Static typing and production build|PASS|tsc --noEmit and Vite build|
|Browser conversation checks|PASS|19 turns in three contexts, including the two concurrent chats|
|Independent API and PostgreSQL spot check|PASS|Current revision, focus, no inference on reads, peer session denied|
|Prior routing benchmark|PASS|283/300 and macro F1 0.943, unchanged on the frozen Phase 7.2 recognition corpus. These are historical regression examples and do not measure new memory accuracy.|
|Accepted generative reporting answer|FAIL|0/1 in final Chrome run. Verified fallback and subsequent link recall worked.|
|Independent multilingual evaluation|NOT TESTED|Synthetic developer prompts only|

## Reproduction

Use an isolated PostgreSQL database with the test environment variable set privately. The full suite needs the existing OCR runtime. In this run the Tesseract runtime, libraries and English and Tamil data were unpacked into a temporary OCR root. No new project dependencies were added.

~~~bash
cd backend
export DATABASE_URL="${TEST_DATABASE_URL:?Use a dedicated test database}"
export LLM_ENABLED=false
.venv/bin/alembic upgrade head
.venv/bin/python -m pytest -o addopts= -q tests/test_phase73.py
.venv/bin/python -m pytest -o addopts= -q
.venv/bin/python -m checks.intent722 --score
cd ../frontend
npm test
npm run build
~~~

For the browser check start the isolated app separately with the reviewed knowledge catalogue loaded, API mode, Chrome and a reachable local Ollama. Do not reuse the test shell's disabled-generation setting. From `backend` run `python -m checks.intent73_browser` in a Playwright environment. This creates synthetic conversations on the local app at http://localhost:5173.

## Limits and next work

- The resolver is deliberately bounded. It cannot resolve arbitrary narrative events or establish a full financial ledger. A short callback requires a previous scoped focus. Ordinals for two payments follow mention order. Competing values need clarification. Choices and multi-value displays are capped at six.
- A correction to the recorded loss does not rewrite the original description or alter receipt evidence. Historical messages remain subject to the existing retention policy. Invalidating an old focus does not erase the transcript. The prompt window can lose useful context on a revision change.
- Tamil script survived platform recall. “Loss evlo?” retrieved the right value in English. The next multilingual phase should evaluate and improve language selection and phrasing using independently reviewed examples.
- No new model-quality, concurrency or production-readiness claim follows from these tests. Provider latency and rejected generations need separate investigation without relaxing validation.
