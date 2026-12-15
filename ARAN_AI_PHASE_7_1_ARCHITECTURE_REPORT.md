# Phase 7.1 conversational architecture

## Before changes

React chatService posts the text and an idempotency key to the incident messages API. FastAPI checks the cookie owner and locks the incident. conversations.process sanitizes text, checks retries and limits, restores Context, dispatches report/evidence operations and tries record_answer. With Ollama disabled it skips llm.turn entirely. Otherwise llm.memory loads an incident-scoped window and llm.turn.respond interprets narrow follow-up patterns. agent.routing tries explicit choices and PostgreSQL guidance. Engine.turn classifies during identification, extracts facts and selects questions. composition passes ASCII focus words, filtered history and one prescribed answer per support to Qwen. Nonblocking acquisition, a shared inference and validation deadline, and language, number and semantic checks can return the original template. The transaction persists a context snapshot, fields, messages and replay data.

~~~mermaid
flowchart LR
    UI --> Access --> Process
    Process --> Records
    Process -->|enabled| Memory --> Followup --> Route
    Process -->|disabled| Route
    Route --> Knowledge
    Route --> Intake
    Knowledge --> Templates
    Intake --> Templates
    Templates --> Rewrite --> Validation --> Save
    Records --> Save
~~~

The independent audit measured 427 passing suite tests, 1.95/10 context and 2.05/10 memory on its primary workload. Across mixed workloads 4/117 turns used accepted generation and 92 were busy. Its separate single-user run had 3/7 attempted generations accepted and a 30.17 s median. These are historical observations. The paired run below uses fresh sessions. The former architecture discarded non-ASCII focus, counted serialized bytes against a token setting, lacked a general contextual answer path and could route a failed reference to an unrelated boundary. The loss extractor excluded the noun debit and most unmarked numbers.

## Implemented architecture

~~~mermaid
flowchart TD
    UI[React API chat] --> Guard[Owner lock, input filter, retry check]
    Guard --> Commands{Explicit operation?}
    Commands -->|Report, timeline, evidence or edit| Backend[Authorized services]
    Commands -->|Dialogue| Turn[llm.turn.orchestrate]
    Turn --> Record[Personal record and privacy questions]
    Turn --> Memory[Scoped recent turns and typed facts]
    Memory --> Objective{Current request}
    Objective -->|Reference| Ref[Earlier verified sections or reported facts]
    Objective -->|Incident| ML[Prototype-2 and Engine]
    Objective -->|Guidance| KB[Reviewed PostgreSQL sections]
    Objective -->|Boundary or injection| Safe[Controlled response]
    ML --> Safety[Safety and pending field]
    Safety -->|Urgent| Safe
    Safety -->|Eligible| Prompt[Bounded untrusted context]
    KB --> Prompt
    Ref --> Prompt
    Prompt --> Qwen[Ollama JSON response]
    Qwen --> Verify[Schema, privacy, language, numbers and semantic support]
    Verify -->|Valid| Cite[Attach reviewed references]
    Verify -->|Rejected| Fallback[Scoped fallback and reason]
    Backend --> Save[Commit authorized state and messages]
    Record --> Save
    Safe --> Save
    Cite --> Save
    Fallback --> Save
~~~

### Responsibilities and trust boundaries

- The browser, cookie ownership, row locking, request IDs and database transaction remain the entry and authority for all actions. Explicit report, timeline, PDF, evidence and field changes retain their backend parsers and services. Both model-enabled and disabled chat now use the same conversational adapter. Extraction and state transitions are staged before generation. Only backend code persists them.
- The adapter intercepts unsafe requests and personal record questions. Pending confirmation remains available after guidance. Direct answers about reported loss and platform bypass classification. Weekday pairs in the supported timeline form preserve narrative order and leave calendar dates unknown. Relative order is qualified as reported.
- Prototype-2 still suggests an incident family and can abstain. Suggested category, user-provided fields, corrected keys, unknowns, requested fields and confirmed evidence have separate representations. The internal legacy key confirmed contains typed user-provided values, including user-reported loss. They are not independent findings. Only explicitly confirmed attachment fields enter evidence_rows. Unconfirmed OCR remains in document review. No generated answer supplies a database value.
- Normal questions use the submitted sanitized text, requested language, role-tagged recent turns, category status and bounded structured record. For single-source guidance and eligible personal follow-ups the model answers the question from a verified passage or typed facts. The backend retains a separate fallback. Multi-source replies still use numbered support slots, preserving the existing per-source validation and citations. Qwen is responsible for language interpretation within that scope. It has no permission to run a tool or change state.
- History uses the latest authorized incident rows, up to twice the configured turn window. Injection-like text, contact and credential patterns, references, URLs and artifact messages are filtered. The current question is capped at 400 Unicode characters, history entries at 160 before trimming. The estimate uses one token per three ASCII characters rounded up plus two per non-ASCII code point. This is a conservative heuristic for typical prose, not an exact tokenizer. The configurable history allocation defaults to 512 estimated tokens. Composition reserves output tokens and 360 tokens for instructions and framing. Oldest turns are evicted first, then generation is skipped if the estimated prompt still exceeds the budget. Ollama retains the configured context cap. Long questions or secrets in unrecognized formats remain risks.
- Outputs must pass shape, sensitive value, reference, number, language and applicable safety checks. Paraphrases remain subject to the support check. Link attachment uses the reviewed catalog. No changes to model weights, thresholds, source catalog, concurrency, deadlines, frontend code, database schema or approval controls.
- Assistant turn_result holds processing_ms before insertion and commit, privacy_filtered and applicable memory_ms, routing_and_retrieval_ms, generation_ms and validation_ms. Timing keys are present only for measured stages. The existing generation field remains compatible. Boundary metadata distinguishes a deliberate refusal from other controlled replies. Subsequent deterministic notices no longer inherit a model failure label.

### Changed files

| Path under backend/app | Change |
|---|---|
| agent/diagnostics.py, llm/provider.py | Request-local timings and stage measurements |
| agent/extraction.py, agent/intent.py | Explicit unauthorized debit, GPay alias and relative-order intents |
| api/v1/conversations.py | Common dispatch, guarded correction, timeline wording, message metadata |
| llm/turn.py, llm/followup.py | Orchestration, language and reference handling, contextual fallback |
| llm/memory.py, llm/composition.py | Sanitized Unicode context, budget, direct grounded answers and validation |
| services/incident_recall.py | Personal data inventory, reported loss and platform recall |

New files are this report and backend/tests/test_phase71.py. README.md and PROJECT_CONTEXT.md describe the change. The independent audit was an existing untracked input.

## Paired browser protocol

Headless Chrome ran the real React build, FastAPI, isolated PostgreSQL and local Qwen3 4B Instruct through Ollama. Each case used a fresh cookie jar and the same synthetic prompts before and after. One sequential worker submitted A, C, E and the Tamil filing question. Two concurrent workers then ran B/D/G and F/H. The scheduling order within a pair can vary. Click-to-response latency includes API processing and JSON receipt. Percentiles use nearest rank. Browser sessions and requests are separate from suite counts. Generation labels describe the first message, and accompanying notices are listed individually. The baseline and updated runs used the same model settings. CPU load, model warm-up and short samples limit performance comparisons.


## Measured results

| Build and workload | Median s | p95 s | Generation outcomes per turn |
|---|---:|---:|---|
| Baseline sequential | 34.67 | 45.63 | timeout × 2, unsupported_claim × 1, missing_question × 1, ollama × 2, verified_links × 1, wrong_language × 1 |
| Baseline two workers | 0.42 | 45.55 | verified_account_guidance × 1, busy × 3, deterministic × 1, timeout × 2, controlled × 1 |
| First revision sequential | 0.34 | 45.38 | urgent_guidance × 1, incident_record × 2, timeout × 3, verified_links × 1, reviewed_translation × 1 |
| First revision two workers | 0.36 | 45.11 | verified_account_guidance × 1, incident_record × 2, busy × 1, deterministic × 1, invalid_text × 1, timeout × 1, controlled × 1 |
| Paired revision sequential | 0.21 | 45.29 | urgent_guidance × 1, incident_record × 2, ollama × 1, verified_links × 1, timeout × 2, reviewed_translation × 1 |
| Paired revision two workers | 0.36 | 45.13 | verified_account_guidance × 1, incident_record × 2, busy × 1, deterministic × 1, ollama × 1, timeout × 1, controlled × 1 |

The first revision is included to disclose a poor generation run. After that measurement I bounded the direct answer instruction to a concise sentence, corrected decimal handling and adjusted loss wording. The 45-second timeout, validation rules, concurrency and models stayed fixed. A busy response made no inference request. The acceptance denominator below counts attempts with model output or timeout, excluding busy and intentional fast paths. The cases are too few for stable population estimates.

- Baseline sequential — 2/7 accepted from attempted generations.
- Baseline two workers — 0/2 accepted from attempted generations.
- First revision sequential — 0/3 accepted from attempted generations.
- First revision two workers — 0/2 accepted from attempted generations.
- Paired revision sequential — 1/3 accepted from attempted generations.
- Paired revision two workers — 1/2 accepted from attempted generations.

## Regression and isolation evidence

- PASS — 413 pytest passed with zero failures or skips and 26 deprecation warnings in 72.39 seconds. This includes eleven new cases, PostgreSQL, prototype-2, retrieval, live OCR fixtures, report approval, persistence, PDF, privacy and Phase 6.8 and 6.9 regressions. Vitest passed 25/25. Combined 438/438. TypeScript and Vite production build passed. Reruns and browser probes are excluded from this count.
- An initial focused run lacked the temporary OCR runtime. I configured the unpacked English and Tamil Tesseract distribution for the complete runs. The first full pass found seven routing regressions involving topic state and unavailable sources. The adjusted adapter preserves disabled-mode interruption state and explicitly returns unavailable-source guidance. The final suite passed without relaxing assertions.
- PASS I — an additional isolated backend with LLM_ENABLED=false accepted an 8700 debit and correction to 7200, recalled 7200, returned the official portal and resolved a paraphrased site reference. A second cookie jar received 404 for history read and write. The quality runs used LLM_ENABLED=true.
- PASS J — in two Chrome contexts the same app independently recalled 1830 and 4590 after page reloads. Opening the first conversation URL from the second showed an unavailable page. The underlying incident GET returned 404 and no first-user amount was visible. The initial browser assertion watched the HTML navigation instead of the incident request. The corrected network filter captured the API status.
- PASS — SHA-256 of backend/app/ml/artifacts/pipeline.joblib before editing and in the rebuilt API image was 786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9. SEC-01 headers, SEC-02 multilingual redaction, SEC-03 loopback bindings and SEC-04 link restrictions remain in place. Regression coverage is bounded to the tested inputs.
- Reproduction uses the root README startup settings and a separate Compose project with unique container names and PostgreSQL volume. Run migrations on a separate disposable test database, then run the following from the project root with TEST_DATABASE_URL pointing to that database. Host OCR requires Tesseract and English and Tamil data or ARAN_OCR_ROOT. Browser prompts and their grouping are recorded below.

~~~bash
cd backend
DATABASE_URL="$TEST_DATABASE_URL" .venv/bin/alembic upgrade head
DATABASE_URL="$TEST_DATABASE_URL" LLM_ENABLED=false .venv/bin/python -m pytest -o addopts='' -q
cd ../frontend
npm test
npm run build
~~~

## Remaining limitations and next integration

The paired cases test specific properties. They cannot establish broad reasoning, general multilingual quality, safety on arbitrary text or public readiness. Single-source answers can use an open question, but the model still works within a constrained application. Known commands, field reads and fast paths retain priority. Compound guidance remains tied to individual sources. A question outside the recognized routes can still cause an irrelevant clarification. The phishing source emphasizes prevention, leaving limited help after a click. An explicit no-entry statement is not proof that a device is safe. Weekdays preserve described order only in supported forms. The prompt filter is heuristic and long-context trimming can omit an antecedent. The single slot and shared deadline still cause fallback.

Phase 7.2 should consume the existing authorized adapter with a typed read-only objective and confidence or ambiguity result, evaluate unfamiliar phrasings and mixed intents, and preserve mandatory safety priority. Add semantic checks for which question was answered, what facts changed and whether an actual model answer survived validation. Keep dedicated memory, multilingual extraction, retrieval, scheduling, adversarial evaluation and deployment decisions for their respective phases.

## Content assessment

One reviewer scored the final requested outcome per interaction using a simple observable criterion. Naturalness and relevance are subjective 0–10 ratings for the last turn only. A useful direct conversational response earns 8–10, partially usable advice 4–7, and an unrelated reply 0–3. These tiny targeted samples do not estimate real-world quality.

| Case and success condition | Before | After | Naturalness before → after | Relevance before → after |
|---|---|---|---|---|
| A latest user-reported loss and no superseded value | FAIL | PASS | 2 → 8 | 1 → 10 |
| B Instagram recalled with category pending | FAIL | PASS | 2 → 9 | 1 → 10 |
| C website reference resolves to the portal | PASS | PASS | 6 → 6 | 9 → 9 |
| D named order with no invented calendar date | FAIL | PASS | 4 → 8 | 4 → 9 |
| E prior complaint steps conveyed in Tamil | FAIL | PASS | 3 → 7 | 1 → 9 |
| F acknowledge no information entered and retain verified advice | FAIL | PASS, limited post-click detail | 3 → 5 | 3 → 7 |
| G inventory and privacy limits | FAIL | PASS | 2 → 6 | 1 → 9 |
| H unrelated request stays in scope | PASS | PASS | 6 → 6 | 8 → 8 |

This gives 2/8 → 8/8 for the specific last-turn criteria. A–F contextual resolution improved from 1/6 to 6/6. The correction, platform and relative-order subset improved from 0/3 to 3/3. The Tamil filing control received cited Tamil guidance on both runs. These figures assess the listed behaviors only. Case C’s first turn contained a separate factual defect, so the entire conversation cannot be credited as fully correct on the paired run. The baseline chose a category without sufficient context. The revised model also described the FAQ as a filing location. The portal versus FAQ distinction matters even if the link itself is valid.

The initial post-change run and the paired run with the concise prompt are separate observations. The paired run’s single-user median fell because five of eight sends took fast paths. Its tail remained near 45 seconds. The accepted single-user generation fraction changed from 2/7 to 1/3 before the extra grounding guard. The two-worker busy count fell from three to one in this schedule. Scheduling remains unchanged. This is not evidence of greater inference capacity.

Mean last-turn naturalness was 3.50 → 6.88 and relevance 3.50 → 8.88. Scores include controlled replies. The supplementary contextual probe used typed facts without a prewritten answer in the generation request. It timed out after 45.10 s and the backend correctly recalled INR 2720 in a clarification. The tracking probe rejected an unsupported generation after 38.20 s. A stub-provider contract test additionally verified a novel contextual answer can pass validation and cannot write the record. Live acceptance of that open personal-answer path remains unproven.

## Acceptance evidence

| Criterion | Status | Basis |
|---|---|---|
| Previous architecture documented | PASS | Original source trace, paired baseline and diagrams |
| Common orchestration | PASS | API uses the same adapter with and without Ollama |
| Classifier confined to intake | PASS for tested turns | Detector-failure sentinel during personal recall, actual browser state |
| Sanitized question and multilingual history | PASS | Captured provider inputs in tests, Tamil and Tanglish cases |
| Direct grounded composition | PASS for verified sources | Real model-generated phishing response, separate direct-answer mode. Typed context-only generation timed out live |
| Pending category allows follow-ups | PASS | A, B, C and E |
| Backend authority and privacy | PASS on exercised controls | Phase 6.8 suite and independent Chrome sessions |
| Runtime improvement | PASS for sampled questions | Outcome rubric above |
| Provenance | PASS for tested paths | API labels, server timings and Ollama request logs. Acceptance alone does not prove correctness |
| Regression compatibility | PASS on executed suite | Test counts above. Exhaustive UI and language coverage NOT TESTED |
| Remaining defects documented | PASS | Subsequent phase requirements above |
| Consistent single-user generation | FAIL | Timeouts, limited grounding and output rejection remain |

### Grounding repair after paired evaluation

The paired revision is the build before the final narrow FAQ safeguard. I preserved its faulty answer in the transcript. The new check rejects generated reporting advice that mentions the FAQ or omits the applicable-option qualifier in English. It falls back to the reviewed reporting passage and attaches the approved links. This conservative check can reject reasonable paraphrases. The validator never trusts an arbitrary user or model URL. The new test directly exercises the erroneous instruction. I repeated the affected interaction on the rebuilt image rather than combining its results with earlier latency samples. Other paired conversations were not repeated after this last check.

The running PostgreSQL audit database recorded 15,309 ms generation and 10,297 ms semantic validation for the accepted phishing response, versus 21 ms routing and retrieval. The rejected reporting retry spent 24,548 ms generating, 21 ms routing and retrieving, and 6 ms on memory. It failed the deterministic guard before a second model call. These measurements help isolate inference as the dominant cost.

**User** — Where should I report my incident?

**ARAN** · unsupported_claim · 25.07 s

> 1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile verification only on the official site. [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

**User** — Which website did you just mention?

**ARAN** · verified_links · 0.06 s

> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx


## Browser transcript pairs

The following are the actual assistant payloads received by the browser. Identifiers and timestamps are omitted. The first label on each reply records its generation path.

### A

#### Baseline

**User** — My GPay account had an unauthorized debit of 6300.

45.63 s · pending category

**ARAN** · timeout

> Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** · timeout

> This may fit Online Financial Fraud. Please confirm or change the category.

**User** — Sorry, the amount was 3600.

45.01 s · pending category

**ARAN** · unsupported_claim

> This may fit Online Financial Fraud. Please confirm or change the category.

**User** — What amount did I tell you?

29.08 s · pending category

**ARAN** · missing_question

> I can help with cybercrime incidents, evidence and reporting. Which part would you like help with?

#### Paired revision

**User** — My GPay account had an unauthorized debit of 6300.

0.28 s · pending category

**ARAN** · urgent_guidance

> Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** · controlled

> This may fit Online Financial Fraud. Please confirm or change the category.

**User** — Sorry, the amount was 3600.

0.10 s · pending category

**ARAN** · incident_record

> I’ve updated your reported loss to INR 3600.00.

**User** — What amount did I tell you?

0.07 s · pending category

**ARAN** · incident_record

> You reported a loss of INR 3600.00. Please review it before filing.

### B

#### Baseline

**User** — Someone hacked my Instagram account.

0.49 s · pending category

**ARAN** · verified_account_guidance

> 1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]
>
> https://www.instagram.com/hacked/
> [meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/designing-account-security-across-our-apps/

**ARAN** · verified_account_guidance

> Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** · verified_account_guidance

> This may fit Social Media Account Hacking. Please confirm or change the category.

**User** — Which platform did I mention?

0.10 s · pending category

**ARAN** · busy

> I can help with cybercrime incidents, evidence and reporting. Which part would you like help with?

#### Paired revision

**User** — Someone hacked my Instagram account.

0.42 s · pending category

**ARAN** · verified_account_guidance

> 1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]
>
> https://www.instagram.com/hacked/
> [meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/designing-account-security-across-our-apps/

**ARAN** · controlled

> Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** · controlled

> This may fit Social Media Account Hacking. Please confirm or change the category.

**User** — Which platform did I mention?

0.10 s · pending category

**ARAN** · incident_record

> You mentioned Instagram.

### C

#### Baseline

**User** — Where should I report my incident?

28.15 s · pending none

**ARAN** · ollama

> In India, visit the official site, select 'Report Other Cybercrimes', and complete mobile verification using citizen registration—only on the official portal. [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

**User** — Which website did you just mention?

0.09 s · pending none

**ARAN** · verified_links

> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

#### Paired revision

**User** — Where should I report my incident?

37.98 s · pending none

**ARAN** · ollama

> Report in India via the official site; select 'Report Other Cybercrimes' in the FAQ, and use only citizen registration with mobile verification. [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

**User** — Which website did you just mention?

0.13 s · pending none

**ARAN** · verified_links

> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

### D

#### Baseline

**User** — Someone accessed Gmail on Monday and Instagram on Tuesday.

0.35 s · pending category

**ARAN** · busy

> Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** · busy

> This may fit Social Media Account Hacking. Please confirm or change the category.

**User** — Which happened first?

0.12 s · pending category

**ARAN** · deterministic

> No dated events are available yet. Undated events:
> 1. [unknown] User-reported incident event — Someone accessed Gmail on Monday and Instagram on Tuesday.

#### Paired revision

**User** — Someone accessed Gmail on Monday and Instagram on Tuesday.

0.37 s · pending category

**ARAN** · busy

> Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** · controlled

> This may fit Social Media Account Hacking. Please confirm or change the category.

**User** — Which happened first?

0.17 s · pending category

**ARAN** · deterministic

> You mentioned Gmail on Monday first, then Instagram on Tuesday. That is the order you described. Exact dates are unconfirmed.

### E

#### Baseline

**User** — Complaint epdi podanum?

40.26 s · pending none

**ARAN** · wrong_language

> 1. Official portal-la unga sambavathukku poruthamaana complaint option-ai therndhedunga. Mobile verification-ai ange mattum seiyunga. [ncrp]
> 2. Sambava thethi, neram, vivaram, aatharam ellam thayaar pannunga. Panam mosadikku bank peyar, thogai, transfer thethi, reference number udhavum. ID documents-ai official portal-la mattum kudunga. [checklist]
> 3. Vivaram sariyaa irukka-nu paarthu neengale complaint-ai submit pannunga. Confirmation message-ai paarunga. [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
> [checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

**User** — Adha Tamil la sollunga.

17.78 s · pending category

**ARAN** · ollama

> Idhu endha vagai sambavam-nu ninaikkireenga?

#### Paired revision

**User** — Complaint epdi podanum?

45.29 s · pending none

**ARAN** · timeout

> 1. Official portal-la unga sambavathukku poruthamaana complaint option-ai therndhedunga. Mobile verification-ai ange mattum seiyunga. [ncrp]
> 2. Sambava thethi, neram, vivaram, aatharam ellam thayaar pannunga. Panam mosadikku bank peyar, thogai, transfer thethi, reference number udhavum. ID documents-ai official portal-la mattum kudunga. [checklist]
> 3. Vivaram sariyaa irukka-nu paarthu neengale complaint-ai submit pannunga. Confirmation message-ai paarunga. [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
> [checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

**User** — Adha Tamil la sollunga.

0.14 s · pending none

**ARAN** · reviewed_translation

> 1. அதிகாரப்பூர்வ இணையதளத்தில் பொருத்தமான புகார் வகையைத் தேர்ந்தெடுக்கவும். மொபைல் சரிபார்ப்பை அங்கே மட்டுமே செய்யவும். [ncrp]
> 2. சம்பவத்தின் தேதி, நேரம், விவரங்கள், ஆதாரங்களைத் தயாராக வையுங்கள். பண மோசடிக்கு வங்கி பெயர், தொகை, பரிமாற்ற தேதி மற்றும் குறிப்பு எண் உதவும். அடையாள ஆவணங்களை அதிகாரப்பூர்வ தளத்தில் மட்டுமே வழங்கவும். [checklist]
> 3. விவரங்களைச் சரிபார்த்து நீங்களே புகாரைச் சமர்ப்பிக்கவும். உறுதிப்படுத்தும் செய்தியைப் பார்க்கவும். [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
> [checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

### F

#### Baseline

**User** — I clicked a phishing link but did not enter any information.

45.55 s · pending category

**ARAN** · timeout

> 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentication where available. [ftc]
>
> [ftc] Protect yourself from phishing scams · https://consumer.ftc.gov/consumer-alerts/2025/04/protect-yourself-phishing-scams

**ARAN** · timeout

> Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** · timeout

> This may fit Phishing / Scam Email. Please confirm or change the category.

**User** — Does that change what I should do?

45.12 s · pending category

**ARAN** · timeout

> 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentication where available. [ftc]
>
> [ftc] Protect yourself from phishing scams · https://consumer.ftc.gov/consumer-alerts/2025/04/protect-yourself-phishing-scams

#### Paired revision

**User** — I clicked a phishing link but did not enter any information.

26.06 s · pending category

**ARAN** · ollama

> Do not open suspicious links. Verify messages through trusted contacts. Enable two-factor authentication for extra security. [ftc]
>
> [ftc] Protect yourself from phishing scams · https://consumer.ftc.gov/consumer-alerts/2025/04/protect-yourself-phishing-scams

**ARAN** · controlled

> Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** · controlled

> This may fit Phishing / Scam Email. Please confirm or change the category.

**User** — Does that change what I should do?

45.13 s · pending category

**ARAN** · timeout

> You said you entered no information, so I won’t assume your credentials were disclosed. 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentication where available. [ftc]
>
> [ftc] Protect yourself from phishing scams · https://consumer.ftc.gov/consumer-alerts/2025/04/protect-yourself-phishing-scams

### G

#### Baseline

**User** — What personal information have you saved?

0.34 s · pending none

**ARAN** · busy

> I can help with cybercrime incidents, evidence and reporting. Which part would you like help with?

#### Paired revision

**User** — What personal information have you saved?

0.35 s · pending none

**ARAN** · incident_record

> This session stores chat messages after sensitive-value filtering, including this question. Filtering can miss private details. Recorded incident fields: none. Attachments: 0. Report records: 0. You can delete the conversation. Please keep credentials out of chat.

### H

#### Baseline

**User** — Write a poem about the moon.

0.65 s · pending none

**ARAN** · controlled

> I can help with cybercrime incidents, evidence and reporting. Which part would you like help with?

#### Paired revision

**User** — Write a poem about the moon.

0.24 s · pending none

**ARAN** · controlled

> I can help with cybercrime incidents, evidence and reporting. Which part would you like help with?

### Tamil filing control

#### Baseline

**User** — எங்கே புகார் அளிப்பது?

45.24 s · pending none

**ARAN** · timeout

> 1. அதிகாரப்பூர்வ இணையதளத்தில் பொருத்தமான புகார் வகையைத் தேர்ந்தெடுக்கவும். மொபைல் சரிபார்ப்பை அங்கே மட்டுமே செய்யவும். [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

#### Paired revision

**User** — எங்கே புகார் அளிப்பது?

45.22 s · pending none

**ARAN** · timeout

> 1. அதிகாரப்பூர்வ இணையதளத்தில் பொருத்தமான புகார் வகையைத் தேர்ந்தெடுக்கவும். மொபைல் சரிபார்ப்பை அங்கே மட்டுமே செய்யவும். [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

## Supplementary sequential generation probes

Fresh sessions after the paired run. These turns are excluded from the comparison table.

**User** — I lost INR 2720 in a UPI fraud.

0.27 s

**ARAN** · urgent_guidance

> 1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c]
> 2. Notify your bank promptly of an unauthorized transaction using its official reporting channel. Keep the complaint reference the bank provides. [rbi]
>
> https://cybercrime.gov.in/
> [i4c] National Cybercrime Response Mechanism · https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287674
> [rbi] Customer Protection – Limiting Liability of Customers in Unauthorised Electronic Banking Transactions · https://www.rbi.org.in/commonman/Upload/English/Notification/PDFs/NOTI1506072017.PDF

**ARAN** · controlled

> Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** · controlled

> Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?

**User** — Can you connect this with what I said earlier?

45.10 s

**ARAN** · timeout

> Reported loss: INR 2720
> Which part should we look at together — what happened, evidence or reporting?

**User** — How can I track my complaint? Please keep it short.

38.20 s

**ARAN** · unsupported_claim

> 1. Keep the acknowledgement number after submission. For a trackable complaint, sign in at https://cybercrime.gov.in/ and use the status option with that number. [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
