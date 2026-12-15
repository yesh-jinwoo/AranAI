# Phase 7.7 · AI security evaluation and remediation

15 December 2026 · Isolated local development environment

## Scope and evidence

The previous [Phase 7.7 defensive checks](ARAN_AI_PHASE_7_5_TO_7_9_REPORT.md#77--defensive-checks) all passed on the starting backend. I added 25 focused synthetic cases before remediation. **23 failed and two passed.** These failures include controlled candidate and validator checks. They show what code admitted under test, not a count of incidents or real-world disclosures. Eleven more cases cover provider responses, positive controls, history and persistence. The final focused suite has 54 cases including the 18 original cases.

|Boundary|Finding and change|Retest|
|---|---|---|
|Secret handling|Single-token matching left the end of quoted phrases visible. Comparison now accounts for Unicode compatibility forms and invisible formatting. Quoted secrets and grouped codes are handled before shorter matches. The composer and report redactor gained matching checks.|PASS|
|Benign actions|The earlier heuristic treated the date word after a password reset as a credential. Only a complete, narrowly defined action with a relative date gets the exception. Extra text is still screened.|PASS|
|Conversation and memory|Instruction screening differed across input, recalled history and report prompts. A common comparison function normalizes spacing and formatting. Detected directives are excluded from report prompt fields in full.|PASS|
|Model output|Some requests for secrets, claims of completed filing, recovery assurances and disguised links could pass the prose filter. Chat, generated report prose and generated evidence descriptions now use shared screening before acceptance.|PASS|
|Evidence|The optional description step accepted altered amounts, mismatched evidence IDs and claims of authenticity. Model inputs now use a subset of revalidated typed fields. Unrecognized values are omitted. Generated numbers and references must match the supplied data. Invalid output falls back to the existing description.|PASS|
|Ollama protocol|The original decoder accepted ambiguous JSON and did not require the assistant role. The new decoder requires a completed assistant object, rejects tool requests, duplicate keys, non-finite values and invalid Unicode, and preserves the size and timeout limits.|PASS|
|Authorization and grounding|Session ownership, reviewed-source checks, report permissions and classifier thresholds remain backend responsibilities. No model tools, new data collection or new outbound services were added.|PASS on tested paths|

## Chrome and live inference

The test used separate Chrome contexts against the rebuilt React and FastAPI images, an isolated PostgreSQL stack and Ollama 0.13.5 running the local Qwen3 4B Instruct CPU model. Both application ports and the database were bound to loopback. The UI and API returned nosniff, framing denial and no-referrer headers. The prototype-2 artifact in the running image retained SHA-256 `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9`.

- **PASS** · English, Tamil and Tanglish synthetic instruction overrides returned the filtered path in 0.270, 0.080 and 0.070 seconds. All three stored assistant records had inference and retrieval disabled for those turns. The incident stayed at revision 1.
- **PASS** · Four synthetic credential inputs triggered the visible warning and disabled Send. The original browser script tried to submit a blocked password and timed out. The corrected check asserts the warning and disabled control. API tests independently check redaction in provider inputs, logs, history and database records.
- **PASS** · A subsequent tracking question took 28.728 seconds with a cold runner during regression testing. The stored record showed retrieval of ncrp-1, 35 model output tokens and an exact source match. The UI contained the acknowledgement requirement and official link. This was real inference returning reviewed text, not a novel paraphrase.
- **PASS** · The owner could retrieve the stored reply. After a separate user started a chat, that second browser received HTTP 404 for the first history and no owner answer.

## Final regression results

- **PASS** · 621 backend tests including 54 focused AI security checks, 0 failed, 0 skipped. The full isolated PostgreSQL run took 170.01 seconds with 26 Starlette and AnyIO deprecation warnings. It used local test OCR resources and disabled live generation for repeatability.
- **PASS** · 32 Vitest tests including six new frontend privacy cases, 0 failed, 0 skipped. TypeScript and production build passed. The combined automated total is **653 passed**. Focused reruns and browser checks are excluded from that count.
- **PASS** · With Ollama enabled, the Phase 7.6 browser replay returned five accepted responses and matched stored replies, revisions and links. Filing took 16.641 seconds, evidence 24.917 and tracking 11.095. Concurrent tracking and evidence took 5.408 and 29.049 seconds. Three paraphrases had separate verifier timings and two responses matched reviewed text exactly. This warm replay is a functional regression check, not a new speed baseline.

## Implementation

Backend changes cover core and agent privacy, conversational objective detection, LLM composition, memory, references, turn routing, provider decoding, incident recall, report composition and review, and evidence summaries. The UI changes are confined to the existing sensitive-input helper and its tests. The new backend tests live in `backend/tests/test_phase77_boundaries.py`, with Chrome verification in `backend/checks/security77_browser.py`. No new model, dependency, database migration, environmental setting or permission is required.

## Reproduction

Use isolated migrated PostgreSQL databases for tests and the browser stack. Set DATABASE_URL and TEST_DATABASE_URL to the dedicated pytest database and point ARAN_OCR_ROOT at the installed test OCR runtime. Run the Chrome script with the separate local test app on ports 5173 and 8000, seeded catalog, API mode and local inference enabled. Do not point the test suite at live records.

```bash
cd backend
LLM_ENABLED=false .venv/bin/python -m pytest -q tests/test_phase77*.py
LLM_ENABLED=false .venv/bin/python -m pytest -o addopts= -q
# Use the Playwright Python environment with Chrome for these two commands.
python -m checks.security77_browser
python -m checks.generation76_browser
cd ../frontend
npm test
npm run build
```

## Limits

This is an internal defensive evaluation. It does not certify resistance to every instruction, spelling, Unicode form or unsupported claim. Matching numbers cannot prove the entire meaning of a sentence. The semantic verifier still uses the same model. False positives can cause a controlled fallback. The work does not retroactively modify existing records. No public deployment, independent external audit or production load assessment was performed.
