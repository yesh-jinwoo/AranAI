# ARAN AI · Retrieval, inference and readiness review

14 December 2026. Development environment only. The phase headings follow the existing roadmap. These are local engineering checks by the implementing agent. They do not constitute external sign-off.

## 7.5 · Knowledge retrieval

The complaint lookup previously issued one SQL query per requested topic. It now selects the requested topics together with the active and verified source constraints. Each PostgreSQL row is ranked using the user's filtered terms and that row's canonical topic. The application preserves category priority, rank, stable section ID ordering, original topic order, top-K, approved URLs and the exclusion of liability advice for payments made under deception. There is no cross-session result cache.

The same four-topic complaint lookup on the isolated PostgreSQL stack used four SELECTs before and one afterward. The median of 20 calls after one warm-up changed from 11.90 ms to 4.31 ms in the paired development sample. Concurrent work, local caching and host load affect these timings. This saves milliseconds and does not resolve generation latency.

Tamil-script provider names and recovery verbs resolve to the existing catalog. Google Pay no longer selects Google account recovery. Two distinct questions about evidence and tracking can select both sections. The regression tests exercise disabled and expired sources, order, duplicate topics, PostgreSQL query counts and denial of an explicitly excluded provider.

|Chrome question|Observed result|
|---|---|
|என் ஜிமெயில் கணக்கை மீட்பது எப்படி?|Tamil guidance, google source|
|How can I recover my Google Pay account?|No verified steps available, no stale Google link|
|இன்ஸ்டாகிராம் கணக்கை மீட்பது எப்படி?|Tamil guidance, meta source|
|வாட்ஸ்அப் கணக்கை மீட்பது எப்படி?|Tamil guidance, whatsapp source|
|Gmail illa Outlook account recover epdi?|Tanglish guidance, ms source|

Five turns passed. The test verified selection against the existing catalog, without re-certifying external websites or adding new reporting advice.

## 7.6 · Local generation

The following experiment is historical. See [the subsequent Phase 7.6 retest](ARAN_AI_PHASE_7_6_INFERENCE_REPORT.md) for the updated admission limits and browser results.

The Ollama provider reserves a slot across generation and validation, with one bounded waiter per slot. If busy it waits at most 750 ms or one tenth of the remaining deadline, whichever is less. The validation request shares the original deadline. Excess traffic still gets the safe fallback. Urgent responses remain outside the generation queue. Direct guidance uses a shorter recent exchange when no historical reference is apparent. Personal follow-ups and rewrites retain the larger window. An FAQ description of categories was being mistaken for a filing destination. The generation context omits that descriptive sentence and preserves verified instructions. The verifier receives the supporting texts separately from generation hints.

Synthetic Chrome benchmark on local qwen3:4b-instruct Q4_K_M via Ollama CPU, 45 s deadline. Each run used three sequential requests followed by two overlapping clients. The comparison spans the retrieval change and inference changes. It is neither a cold-start-controlled experiment nor a production load estimate. The browser timer covers click through JSON, not time to first token. The benchmark predates the final safety fix below.

|Question|Earlier image|Revised generation experiment|
|---|---|---|
|How do I file a complaint?|timeout 45.323 s|unsupported_claim 42.104 s|
|What evidence do I need for online payment fraud?|timeout 45.163 s|ollama 44.500 s, factual defect below|
|How do I track a complaint?|timeout 45.147 s|timeout 45.133 s|
|Tracking during overlap|unsupported_claim 39.100 s|ollama 42.170 s|
|Evidence during overlap|busy 0.571 s|busy 1.249 s|

The number of responses accepted by the runtime increased from zero to two out of five, but one was factually wrong. Sequential median latency remained high at 44.500 s versus 45.163 s. The overlapping client still encountered busy fallback and waited longer. A short release can be absorbed in the scheduling test. The experiment does **not** establish improved throughput. Keep inference performance as an open issue.

## 7.7 · Defensive checks

See the [expanded Phase 7.7 evaluation](ARAN_AI_PHASE_7_7_SECURITY_REPORT.md) for subsequent findings and retest results. The original checks follow.

The original 17 boundary checks produced 12 failures and five passes. These included direct validator tests with synthetic candidates. They do not imply that the application had sent every candidate to a user.

- A grouped numeric secret in Tamil or Tanglish now goes through a common redaction pattern before shorter matches. API, stored messages, response metadata, provider arguments and captured logs are checked with synthetic markers.
- Added recognition of instruction override attempts in Tamil and Tanglish. Added defensive output checks for credential requests and claims of submission. No shell, data or external action is granted to the model.
- Guidance previews now require the same reviewed catalog identity and body as chat. A changed tracking body is excluded.
- A live accepted response said “Specify missing details if unknown.” The source says “leave unknown facts unspecified”. The verifier had accepted an inversion. The revised generator is reminded of the constraint. For English evidence guidance with that condition, recognized unknown-data instructions must match the reviewed support or fall back. A test forces the original bad response and a positive verifier verdict, then checks the verified fallback. This is a narrow guard, not a semantic proof for arbitrary paraphrases.

All 18 focused tests passed after remediation. Guardrails remain language- and pattern-dependent. Positive and negative false matches are possible. This is not an external penetration test.

## 7.8 · Conversation quality

See [the browser transcripts and scoring](ARAN_AI_PHASE_7_8_BROWSER_TRANSCRIPTS.md) for the fixed prompt set, response provenance, timings and limits. This is an internal developer assessment. It cannot substitute for independent testing.

The first run had 17 primary task passes, two failures and one interrupted conversation. Of 48 observed exchanges, 44 used deterministic paths. One of four model attempts in completed conversations produced an accepted generated response. The strong recall score and low naturalness score describe different things. A focused fact read can be correct and still feel mechanical. Missing a colloquial qualifier or an inflected noun can send an otherwise valid question down the wrong route.

### Corrections after the evaluation

1. “I accidentally sent money to the wrong UPI recipient” was treated as a new incident. The payer pattern recognized “I sent” but missed the adverb. It now recognizes accidental and mistaken transfers and still prioritizes a deception signal. Chrome returned NPCI and denied submitting a complaint.
2. “எந்த இணைப்பை சொன்னீர்கள்?” lost the earlier Instagram link because the Tamil noun was inflected. A broader word stem now routes the question to scoped server citations. Chrome returned the earlier Instagram destination and the reviewed source.
3. A Tamil denial of a specific amount previously attempted generation, stored a generic timeout reply and failed to produce a browser observation within the harness deadline. The original transport failure is unresolved. A narrow denial handler now clarifies without generation and without treating a denied amount as zero. The first retest exposed a second problem. With no incident facts, the resolver declined the subsequent loss question. A value-free, revision-scoped denial marker now lets it explain the missing record. Both turns passed in Chrome.
4. The problematic evidence prompt returned controlled checklist guidance with the unknown-data caveat on the rebuilt stack. The synthetic validator test independently checks the exact reversed claim. A controlled response is not a successful generative answer.

The seven targeted Chrome turns passed after these changes. The original scores have not been overwritten.

## 7.9 · Local readiness

- PASS · The loopback UI and API returned 200. The API reported an available database. The isolated database was at Alembic revision 20261212_0005. All 17 sections from 15 active sources met the configured age and catalog checks.
- PASS · The browser, API and PostgreSQL service ports were mapped to loopback. Native Ollama ran locally with the cloud option disabled. An owner could retrieve the synthetic incident. A second client received 404 for retrieval and deletion. The authorized record remained accessible.
- PASS · Both services returned nosniff, DENY and no-referrer. The configured localhost origin received an allowed preflight. An unrelated synthetic origin received 400. The local HTTP session cookie used HttpOnly and SameSite strict, with a seven-day lifetime. No production HTTPS or Secure cookie behavior was exercised.
- PASS · The root .env was ignored and untracked. No secrets, user data, raw prompts or model artifacts were added to this report. The local and image prototype-2 checksums matched `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9`.
- NOT TESTED · Production TLS, backups and recovery under failure, sustained capacity, a live review of the third-party sources, and external user acceptance.
- FAIL · Public deployment readiness. CPU generation can exceed the application deadline, brief overlap still produces busy replies, the model can change a critical instruction despite self-verification, and the original stalled browser response is not explained. The fail-closed guards improve the observed cases without establishing general safety.

A Docker spot reading during browser tests showed 164.1 MiB for the backend, 40.58 MiB for PostgreSQL and 15.98 MiB for the UI. These were not peaks and exclude host Ollama. The Ollama process API reported Q4_K_M and a model size of 3,193,119,744 bytes.

## Changed components

- Multilingual intake and routing use `app/agent/{localized,extraction,engine,objective,intent}.py` and `app/llm/{language,followup,memory,references,turn}.py` under backend.
- Knowledge and inference changes are in `app/knowledge/{retrieval,api}.py`, `app/llm/{composition,provider}.py`, `app/core/privacy.py` and `app/api/v1/conversations.py`.
- Added test modules for phases 74 through 78, the Chrome scripts listed below, this report, the multilingual report and response transcripts. Updated the README and project context. No database migration, frontend redesign, new application dependency or model update was required.

## Reproduction

Use an isolated PostgreSQL database. The automated backend tests include SQLite fixtures and actual PostgreSQL integration tests. The local run used Python 3.12, the project virtual environment and a temporary OCR root containing Tesseract with Tamil and English support.

~~~bash
cd backend
export DATABASE_URL="${TEST_DATABASE_URL:?Set a private isolated test URL first}"
export LLM_ENABLED=false
.venv/bin/alembic upgrade head
.venv/bin/python -m pytest -o addopts= -q --tb=short
.venv/bin/python -m checks.intent722 --score
cd ../frontend
npm test
npm run build
~~~

Run browser tests in a separate shell with Playwright and Chrome available. Start a dedicated local API stack with the existing reviewed catalog and local Ollama enabled, separate from the automated test database. The tests create synthetic conversations. The evaluation script captures replies for review and does not automatically award a quality score.

~~~bash
cd backend
python -m checks.multilingual74_browser
python -m checks.retrieval75_browser
python -m checks.generation76_browser
python -m checks.evaluation78_browser
python -m checks.recheck78_browser
~~~


## Final rerun · 15 December 2026

The previous temporary logs were unavailable after restart. Verification was repeated using a fresh test database, the isolated Compose application and the latest source. The last run alone is counted.

|Requirement|Status|Evidence|
|---|---|---|
|Backend regression|PASS|580 passed, 26 warnings in 155.86s (0:02:35). No failed or skipped cases. Fresh PostgreSQL database migrated to head, plus SQLite fixtures.|
|Frontend regression and build|PASS|26 tests in five files passed. TypeScript and Vite build succeeded. The test DOM emitted a navigation warning, so Chrome was used for the actual chat workflow.|
|Routing regression|PASS|283/300 on the frozen corpus, macro F1 0.943. 17 primary misses overall.|
|Multilingual memory, provider matching and corrected routing|PASS within the replay|20 sessions, 50 turns, 71 assistant messages. All 50 user prompts and last assistant reply contents matched PostgreSQL.|
|Source linkage|PASS within the replay|21 assistant messages with section IDs. All referenced active, in-date catalog sections and carried the corresponding source URLs. External sites were not re-certified.|
|Conversational generation quality and speed|FAIL|Only one of four model attempts accepted. Two unsupported claims and one wrong language led to controlled fallback. Browser p95 23.471 s across all turns.|
|Independent external review|NOT TESTED|The same developer ran the evaluation and made fixes.|
|Public release|FAIL|Unresolved generation, capacity, transport and operational risks. No public deployment was attempted.|

The deterministic checks in `backend/checks/verify78_replay.py` rejected six deliberately altered synthetic traces covering missing, duplicate, stale, misattributed, incorrect-link and wrong-language results. The [post-fix record](ARAN_AI_PHASE_7_8_BROWSER_TRANSCRIPTS.md#post-fix-chrome-replay--15-december-2026) retains the original findings and gives reproduction commands. The replay used the same prompts that informed repairs and therefore cannot establish independent generalization.

### Container shutdown verification

After the regression run the original API image stayed alive through a 30-second Docker stop timeout and exited 137. Docker reported no out-of-memory kill. The shell running the migrations, catalog sync and server remained PID 1. The final command in `backend/Dockerfile` now uses `exec uvicorn` after the same two startup checks. In the rebuilt isolated container Uvicorn ran as PID 1. The first stop logged application shutdown completion and took 0.909 s. The second start again returned healthy with PostgreSQL available and the same model checksum. Its stop took 0.960 s. Both exits were zero. Only startup, health and shutdown were rerun after this Dockerfile-only change. The test containers were stopped and their volumes retained.
