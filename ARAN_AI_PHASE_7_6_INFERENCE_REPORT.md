# Phase 7.6 · Local inference and concurrency

15 December 2026 · Development environment · Synthetic conversations

## What changed

The earlier [inference experiment](ARAN_AI_PHASE_7_5_TO_7_9_REPORT.md#76--local-generation) left throughput unresolved. I repeated the existing Chrome check against the current image before rebuilding it. One filing request ran out of time during drafting, the evidence answer failed the unsupported-claim check before verification, and a second browser received an immediate busy fallback. Both accepted tracking paraphrases omitted the source's qualification that a filing must be trackable. The new results below distinguish a model call from newly written prose.

- **Generation** · The backend gives Qwen3 the current filtered question. For a filing walkthrough Qwen3 composes the first instruction and the backend attaches the remaining reviewed steps in order. For English evidence guidance the backend restores the source's exact missing-information condition after validation. It still rejects generated attempts to reverse that condition. Citations come from reviewed retrieval results.
- **Prompt cost** · Direct, standalone guidance can omit an empty intake record and unrelated history. Follow-ups with reported facts retain the record. Guidance drafting and verification use a common instruction and source prefix so Ollama can reuse prompt computation. Verification receives a separate task and candidate without the conversation, user question or drafting hints. There is no application response cache. Exact reviewed wording skips the second call as before. Paraphrases still require semantic approval.
- **Admission** · Each local slot allows one waiter. Waiting consumes at most 60% of the remaining deadline, capped at 27 seconds. The previous limit was 750 ms. Drafting and verification share the remaining time. Excess arrivals still receive controlled guidance. One worker may wait longer while holding a conversation transaction. The semaphore is per process and does not coordinate multiple API replicas.
- **Telemetry** · The assistant message metadata records numeric draft and verifier token counts, load, prefill, decode and queue time when available. Drafted sections, exact matches and attached sections are counted separately on successful guidance. No prompt logging or new database tables.
- **Preservation** · Prototype-2 SHA-256 matched the earlier report on disk and in the test image at `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9`. No model retraining, classifier threshold change, UI redesign or source catalog changes.

## Method

Chrome ran the existing UI with the live API, an isolated PostgreSQL instance and local Ollama 0.13.5. The check timed the send action through the JSON response and waited for rendered answer text. Replies and incident revisions were compared with stored records. Citation links were checked against the local catalog of 17 active sections from 15 sources. This does not independently recertify external pages.

The host was a Ryzen 7 7730U with CPU inference, Qwen3 4B Instruct Q4_K_M, context 2048, up to 240 generated tokens, four threads, one slot and a 45-second budget. A short 121-input and 22-output token probe took 10.65, 11.92 and 11.56 seconds at four, eight and six threads respectively. Reload overhead varied from 0.14 to 2.35 seconds. This small probe does not establish an optimal thread count. Defaults remain unchanged.

## Reproduction

Use an isolated, seeded development stack with the Chrome frontend at localhost port 5173 and the API at port 8000. Enable local inference on the backend with the settings above. Do not point the test suite at a personal database. Use the backend Python environment with the existing test dependencies and a separate Playwright environment with Chrome for the browser checks.

```bash
cd backend
# TEST_DATABASE_URL and DATABASE_URL must target the isolated migrated test database.
LLM_ENABLED=false .venv/bin/python -m pytest -o addopts= -q
# The browser uses the independently running LLM-enabled API.
python -m checks.generation76_browser > /tmp/aran76-main.jsonl
python -m checks.generation76_extended > /tmp/aran76-extra.jsonl
python -m checks.verify76 /tmp/aran76-main.jsonl /tmp/aran76-extra.jsonl
cd ../frontend
npm test
npm run build
```

The checker rejects incomplete case sets, non-Ollama outcomes, missing terms and unexpected link hosts. It rejected all three original fallback cases in a negative control. Review actual wording separately. A matching source and a successful HTTP response alone cannot establish conversational quality.

## Regression and overload checks

- **PASS** · 585 backend tests passed on isolated PostgreSQL in 154.57 seconds. No failures or skips. There were 26 Starlette/AnyIO deprecation warnings. The suite used the isolated OCR runtime, migrations at head and live inference disabled for repeatability. Live model results are separate below.
- **PASS** · 26 Vitest tests across five files, TypeScript and the Vite production build passed. No UI change.
- **PASS** · An intermediate build processed two eligible users in 14.833 and 23.815 seconds. PostgreSQL recorded 13.409 seconds of queue time on the second. A third eligible browser immediately received reviewed checklist guidance with a busy label in 0.503 seconds. Urgent financial guidance bypassed the slot in 0.586 seconds. Run `python -m checks.generation76_pressure` to exercise these four arrivals. The first test harness incorrectly assumed the final message was the urgent reply. Database inspection showed three messages. The corrected browser check verified that the first rendered message contained the urgent action. The pressure check ran during regression tests and is separate from the paired benchmark.
- **PASS** · The first revised Chrome run had nine accepted calls across both orderings, Tamil and Tanglish. Main sequential times were 23.858, 22.966 and 11.348 seconds. Overlapping tracking and evidence took 6.388 and 29.479 seconds. The second client queued for 5.950 seconds. Subsequent changes requested retention of citizen registration, instrumented exact source matches and allowed a full checklist request to finish ahead of another user under the same deadline.

## Paired browser results

Both runs began with an unloaded model. Each ran three sequential turns in one browser context, then two simultaneous independent contexts. Browser timings are in seconds. A fallback is recorded as such even when it contained useful reviewed text.

|Request|Before|Final|Final draft|Final verification|
|---|---|---|---|---|
|Filing|45.657 timeout|24.122 composed lead and two reviewed steps|19.284|4.131|
|Payment evidence|24.058 unsupported claim|22.101 composed and verified|15.652|6.270|
|Tracking|28.732 paraphrase|9.571 exact support|9.404|Not required|
|Concurrent tracking|35.282 paraphrase|5.456 exact support|5.082|Not required|
|Concurrent evidence|1.197 busy|26.848 composed and verified|15.352|6.056|

**PASS** · Five accepted calls versus two. Three final calls produced distinct wording and two returned source wording. The sequential median fell 23.1%, from 28.732 to 22.101 seconds. The overlapping evidence user waited 5.077 seconds in the queue and received a validated answer instead of an immediate fallback. Their individual wait increased. The slower of the two concurrent responses took 26.848 seconds versus 35.282 previously. Consecutive identical tracking prompts benefited from a warm Ollama prefix. The second draft's prefill took 97 ms versus 4,388 ms for the first. No API result was reused.

For “How do I file a complaint?” the revised first line was “Open the official portal in India and select the applicable reporting option. Complete citizen registration and mobile verification only on the official site.” The backend added the evidence checklist and the user's own submission step. Tracking retained “For a trackable complaint” in both browser contexts. The evidence answer kept amount, transfer date, transaction reference, the official-only identity restriction and the reviewed unknown-data wording.

## Additional final cases

**PASS** · Tanglish tracking took 11.568 seconds and Tamil tracking took 34.858 seconds. The reverse-order concurrent checklist and status requests completed in 16.623 and 26.031 seconds, including 15.391 seconds queued for status. All four matched the reviewed source wording. Across the main and additional runs all nine calls reached Ollama and were accepted. Three produced new wording. Six returned exact source wording. All nine API replies matched PostgreSQL, with current reviewed source links and matching incident revisions.

**PASS · Final overload replay** · The two admitted users received accepted replies in 14.251 and 22.874 seconds. PostgreSQL recorded 12.993 seconds waiting for the second user. The excess request received reviewed guidance in 0.574 seconds with a busy label and no model call. The urgent financial response rendered in 0.505 seconds without joining the queue. This four-client test was separate from the nine cases above.

The measured gains apply to this small development workload. A 35-second Tamil response remains slow. These samples do not establish general multilingual fluency, sustained throughput, production p95, independent factual verification or readiness for public deployment. The semantic verifier still relies on the same local model. Keep the backend checks and reviewed fallback. Do not use model-call counts as a proxy for conversational intelligence.

## Changed areas

- `backend/app/llm/composition.py` and `provider.py` handle guidance composition, request layout and admission.
- `backend/app/agent/diagnostics.py` stores bounded counters in existing turn metadata.
- `backend/tests/test_phase76.py` covers admission, verification separation, evidence safeguards and exact matches.
- `backend/checks/intent73_browser.py` supports selecting the relevant reply. `generation76_extended.py`, `generation76_pressure.py` and `verify76.py` add browser checks and result verification alongside the existing main benchmark.
- README, project context and the previous combined report point to this retest.
