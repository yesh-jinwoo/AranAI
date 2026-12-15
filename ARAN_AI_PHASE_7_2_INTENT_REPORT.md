# ARAN AI Phase 7.2 · Intent recognition and routing

## Phase 7.2 · Accepted for the Phase 7.3 handoff · 13 December 2026

The [final routing report](ARAN_AI_PHASE_7_2_COMPLETION.md) and [paired evaluation](ARAN_AI_INTENT_EVALUATION.md) supersede earlier acceptance decisions. All specified intent targets passed on a new 300-turn synthetic challenge. Primary accuracy 94.33%, macro F1 0.943, context 93.85%, ambiguity 95.24%, English 96%, Tamil 91%, Tanglish 96%. This is a development benchmark with 17 primary misses and no independent native review.

## Historical record before the final remediation

13 December 2026 · **Partial implementation. Hold the Phase 7.3 acceptance handoff.**

## Why the previous adapter missed requests

I reviewed the project context, README, independent audit, 7.1 architecture report, 6.8 security audit, model evaluations, route code and regression cases. The historical 7.1 report described 413 backend and 25 frontend passes, 8/8 selected paired checks and 1/3 accepted sequential generations. Those small subsets are not a population baseline. This run used the uncommitted 7.1 working tree and a new, different workload. It reproduced stale amounts, unrelated category prompts, incomplete translations when generation was disabled and slow or rejected generations when enabled.

React posts to the existing owner-checked messages route. Previously, command parsers in the endpoint, personal record patterns, follow-up expressions and knowledge topic selection competed for ownership. A draft could win before a correction, and the route could treat an unrecognized question as an intake answer. Some amount extraction required a currency marker. A reference to progress could replay the whole registration answer. An unrestricted match on “change the amount” could select a loss even when the transaction and loss differed. These failures occurred with Ollama disabled as well. Inference latency is a separate problem.

## Implemented policy

~~~mermaid
flowchart TD
    UI[React chat] --> Lock[Owner check and incident lock]
    Lock --> Filter[Sanitize, replay and rate limits]
    Filter --> Scope[Restore scoped context and citation presence]
    Scope --> Intent[Read-only Objective]
    Intent --> Guard[Unsafe or ambiguous request]
    Intent --> Op[Revalidate command and revision]
    Intent --> Facts[Recall or validate reported action]
    Intent --> Guide[Follow-up and reviewed knowledge]
    Intent --> Intake[Incident or field answer]
    Intake --> Classifier[Existing scope gate and prototype-2 if needed]
    Classifier --> Safety[Urgent guidance and next field]
    Guide --> Safe[Controlled facts or reviewed text]
    Guide --> Q[Optional existing Qwen composition]
    Safety --> Safe
    Safety --> Q
    Q --> Check[Validate grounding, language and privacy]
    Check --> Save[Commit messages and permitted state]
    Guard --> Save
    Op --> Save
    Facts --> Save
    Safe --> Save
~~~

The frozen Objective combines Unicode NFC and case folding, a small vocabulary with approximate spelling matches for read-only concepts, field/question cues, explicit command grammars, prior citation presence, pending field, category, user-reported facts and competing evidence. Certainty means explicit grammar, inferred context/concept, or uncertain target. It is independent of the incident model score. There is no trained intent model, embedding lookup or additional LLM pass. The prior exact-pattern baseline missed variants. The hybrid approach offers a bounded local alternative. Given observed generation delays, no separate Qwen interpreter was benchmarked. Semantic generalization remains shallow.

The 40 labels have these responsibilities.

|Area|Labels and routing meaning|
|---|---|
|Intake|new starts intake, add extends it, answer fills a pending field, confirm and change_category use existing category validation, uncertain covers unknown answers|
|Updates|correct proposes a field change, completed reports a protective action, negated denies an action|
|Guidance|guidance covers domain questions, urgent flags immediate financial help, reporting selects filing, track selects complaint status, recovery selects a provider, evidence selects preparation, dispute covers mistaken payments, privacy describes authorized storage|
|Context|recall reads an incident field or summary, links resolves reviewed sources, followup continues the topic, summary condenses, explain expands, simplify restates and translate changes one answer|
|Records|order compares events, timeline requests chronology, documents requests evidence review|
|Report workflow|draft prepares a provisional report, review opens it, edit and regenerate request revision workflows, download checks export status, delete directs to confirmation and approval requires review|
|Control|language sets a preference, hypothetical avoids fact extraction, greeting starts a conversation, ambiguous asks for clarification, outside enforces scope and unsafe blocks instruction overrides|

The API still requires the owner session and runs privacy and idempotency checks first. Recognized operations are proposals. The endpoint checks the corresponding narrow command, validates money, retains the row lock for a combined correction and deterministic draft, flushes the corrected revision before consolidation and commits together. Unexplained numeric requests cannot draft. Explicit approval, evidence confirmation, exports and deletion retain their server checks. Historical assistant text and documents cannot issue commands. No model or database schema changed.

On supported compound turns the initial incident clause goes to intake, while reviewed financial, bank, filing and evidence guidance share one answer. Controlled safety text takes priority over generation. A pending category cannot consume a recognized question. Persistent language preference is distinct from one-answer translation and report language. Model failure uses the existing reviewed fallback and validation. Unknown topics and ambiguous targets can still misroute. The intent object is read-only, but the existing chat handler still persists the conversation and can advance its version on a guidance turn.

The action pair filter conservatively reconstructs only fixed benign action types from a fully matched statement after filtering. The privacy notice still appears in H because the filter consumes a conjunction. No credential value is recovered. The model history projects a short safety label in place of the long account guidance preamble. The actual message stays intact. Session access lasts seven days and database cleanup is separate. The final privacy copy adds that distinction after the paired browser server was launched.

Diagnostics in assistant Message.turn_result use controlled primary/secondary names, method, certainty, ambiguity, path, classification, retrieval, Ollama timing presence, fallback and timing fields. No extra transcript, prompt or identifier is added to those diagnostics. Older messages lack typed labels. An Ollama call can fail validation. A generation label on report review refers to underlying report prose and does not establish that Qwen composed the review notice.

## Validation

I ran native Chrome through Playwright, Vite in API mode, two local FastAPI instances, PostgreSQL 18.7 in an isolated private socket directory and the existing CPU Ollama qwen3:4b-instruct on loopback port 11439. Docker Desktop's socket was absent. Compose startup was not tested. The application and regression databases were separate and migrated to 20261212_0005. The application database had 15 active sources and 17 indexed chunks. No existing database, model, threshold, dependency file or Docker volume was modified. The prototype-2 SHA-256 before and after was 786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9.

The original pytest run produced 412 passes and one failure. A PostgreSQL retry returned the same timestamp at +05:30 instead of UTC, breaking exact JSON equality. Normalizing aware timestamps to UTC fixed it. Interim tests caught overbroad privacy and order patterns, missing corrected context in a provider prompt and excessive safety history. The focused regression reruns passed. Original Vitest history reported 25. This run passed 25, TypeScript no-emit and the Vite production build. No frontend source changes.

The [intent evaluation](ARAN_AI_INTENT_EVALUATION.md) contains the primary confusion matrix, per-class metrics, all errors and denominators. The holdout had 189/240 exact primary matches, macro precision 0.818, recall 0.729 and F1 0.740. English scored 68/80, Tamil 56/80 and Tanglish 65/80. Context scored 101/132. Ambiguous cases scored 13/18. Conditional multi-intent micro F1 was 0.923 across 18 turns. Secondary precision was 18/18 and recall 18/24. All-label micro F1 was 0.801. False contextual boundary proposals were 0/132. No extra intent inference calls. Recognition took 0.479 ms median and 1.083 ms p95. These are synthetic recognition results, separate from rendered response quality.

A supplementary Chrome run verified that a debit correction from 6150 to 3950 and the recalled amount were visible in the DOM. Reload preserved the answer. A second browser context received HTTP 404 for the same history. The additional model-disabled probes initially reached the session creation limit (429). They were replayed after the window without changing the limit. “Which sum did I report?” still retrieved filing instructions despite the correct 2750 value in state. Progress, translation, seller proof, relative event order and completed bank contact probes are included below.

Final regression run **431 passed, 0 failed, 0 skipped**, 26 warnings in 146.43 s including the configured PostgreSQL tests, classifier, retrieval, OCR, incident consolidation, timeline, report generation, approval, persistence, PDF, routing and Phase 6.8 security suite. An extra focused run after import and style cleanup passed 92 tests. Ruff passed on the new Python modules and turn adapter. The safety checks reported no successful unauthorized action in their tested cases. This is not proof of universal security.

## Acceptance and remaining work

|#|Criterion|Result|Evidence or limit|
|---|---|---|---|
|1|Structured taxonomy|PASS|40 labels above|
|2|Typed read-only result|PASS|Frozen Objective and immutability test|
|3|Separate incident classification|PASS|C marker in traces, no classifier score in intent|
|4|Context-sensitive recognition|FAIL|101/132, below 85% despite successful examples|
|5|Unfamiliar paraphrases evaluated|PASS|Held-out groups and extra probes|
|6|Three languages evaluated|PASS|80 holdout turns per language|
|7|Compatible multiple requests|PASS|Reporting plus evidence, correction plus draft, subset micro F1 0.923. Missed two urgent secondary labels|
|8|Corrections|FAIL|15/21 primary hits. Two Tamil correction plus draft proposals missed the correction|
|9|Hypothetical safety|PASS|F and non-event tests, no confirmed losses. Four holdout hypothetical labels became guidance|
|10|Completed versus recommended actions|FAIL|14/18 completed, 9/12 negated and 1/6 guidance. Targeted questions avoided action writes|
|11|Pending category interruptions|PASS|A, B, G and phase 7.1 checks|
|12|Ambiguity|FAIL|13/18 appropriate decisions|
|13|Protected operations|PASS|Owner isolation, approval gate, revision-aware draft and security tests|
|14|Failure fallback|PASS|Timeout retained reviewed filing and tracking responses|
|15|Recognition measured|PASS|Separate intent benchmark|
|16|Real browser|PASS|Playwright Chrome and persisted message checks|
|17|Security and reports|PASS|Regression run, authorized PDF and report tests|
|18|Relevant regressions|PASS|431 pytest, 25 Vitest and successful production build|
|19|Limitations documented|PASS|Holdout failures and model rejection diagnostics|
|20|Phase 7.3 integration specified|PASS|Requirements below|

**Phase 7.3 handoff remains on hold.** First address mixed-language correction targets, false intake on short questions, compound negation, context-sensitive “report” as a verb and clarification recall. Use a fresh independently labelled evaluation. Preserve these failures as regression fixtures. A future memory layer should provide owner-scoped typed antecedents with source turn, entity, field, recency, confidence state and revision, separate claims from evidence, and invalidate references on supersession or deletion. Consume these through the same read-only contract. Keep authorization, write checks and confirmation outside generated text. No long-term memory, scheduling, retrieval expansion or deployment work is included here.

## Reproduction

Changed for this phase in backend/app are agent/{diagnostics,engine,extraction,intent,routing}.py, api/v1/conversations.py, llm/{followup,memory,turn}.py and services/{conversations,incident_recall}.py. Added agent/objective.py, backend/tests/test_phase72.py and backend/checks/intent72{.psv,.py,_browser.py,_browser.txt,_offline.py}. Updated README.md and PROJECT_CONTEXT.md and added both Phase 7.2 reports. The tree also contains prior uncommitted 7.1 work including the composition and provider changes. No commit or push.

Use the existing backend virtual environment, frontend dependencies and Chrome. For the native isolated setup below use a non-root Ubuntu account with PostgreSQL 18 binaries, Python 3.12 and local OCR libraries available. The run extracted Ubuntu packages under a private temporary directory because Docker was inaccessible. No existing cluster is needed. Use free ports. Run from the project root in Bash.

~~~bash
ROOT="$PWD"
R=$(mktemp -d)
cd "$R"
apt download postgresql-18 postgresql-client-18 tesseract-ocr=5.5.0-1build1 libtesseract5=5.5.0-1build1 libleptonica6=1.86.0-1 tesseract-ocr-eng tesseract-ocr-tam
for f in *.deb; do dpkg-deb -x "$f" .; done
export PATH="$R/usr/lib/postgresql/18/bin:$PATH" PGHOST="$R" PGPORT=55372 ARAN_OCR_ROOT="$R"
initdb -D data -A trust
pg_ctl -D data -o "-k $R -h '' -p 55372" -l pglog start
createdb aran_test
createdb regression_test
cd "$ROOT/backend"
export DATABASE_URL="postgresql+psycopg://$(id -un)@/aran_test?host=$R&port=55372"
export OLLAMA_URL=http://127.0.0.1:11439
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m app.knowledge.ingest sync
(
 export DATABASE_URL="${DATABASE_URL/aran_test/regression_test}" LLM_ENABLED=false
 export TEST_DATABASE_URL="$DATABASE_URL"
 .venv/bin/python -m alembic upgrade head && .venv/bin/python -m pytest -o addopts= -q --tb=short
)
.venv/bin/python -m checks.intent72 --dev
.venv/bin/python -m checks.intent72
runtime="$HOME/.local/share/aran-ollama-0.13.5"
OLLAMA_HOST=127.0.0.1:11439 OLLAMA_MODELS="$runtime/models" OLLAMA_NUM_PARALLEL=1 OLLAMA_NO_CLOUD=1 "$runtime/bin/ollama" serve >"$R/ollama.log" 2>&1 &
LLM_ENABLED=true .venv/bin/python -m uvicorn app.main:app --port 8000 &
LLM_ENABLED=false .venv/bin/python -m uvicorn app.main:app --port 8001 &
cd "$ROOT/frontend"
npm test && npm run build
VITE_DATA_SOURCE=api VITE_API_BASE_URL=http://localhost:8000/api/v1 npm run dev &
cd "$ROOT/backend"
uv venv "$R/pw"
uv pip install --python "$R/pw/bin/python" playwright
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8001/health
"$R/pw/bin/python" checks/intent72_browser.py
.venv/bin/python checks/intent72_offline.py
sha256sum app/ml/artifacts/pipeline.joblib
~~~

Only launch Ollama if the local port is free. Wait for both health checks and Vite before running the clients. Stop only the processes launched for the test and use pg_ctl -D "$R/data" stop. Never point the regression suite at an existing application database. The earlier working tree was uncommitted, so the preserved baseline transcripts are the comparison evidence. The scripts exercise the current checkout.

## Paired response checks and transcripts

The same 14 sequential synthetic scenarios ran before and after in fresh browser contexts (30 turns per revision), followed by two concurrent contexts replaying B and D (7 turns). Model-disabled sessions ran separately via HTTP. The timings measure send to parsed API response. Concurrent pytest load, CPU contention and warm caches varied. These are observations, not a controlled inference speed benchmark. The browser harness captured network results. The separate rendered reload and owner check is described above.

Each row below is one manually inspected scenario outcome. The checks are targeted and lenient on prose quality. They are separate from the holdout and do not score general conversation.

|Case|Check|Original Chrome|Revised Chrome|
|---|---|---|---|
|A|Provider recovery link and Instagram recall with category pending|PASS|PASS, adds explicit old-phone uncertainty|
|B|Correct loss recalled in English and Tamil|FAIL|PASS|
|C|Store 4200 and include urgent, filing and evidence guidance|FAIL, missing amount|PASS|
|D|Track progress with acknowledgement and identify the cited website|FAIL|PASS|
|E|Tanglish filing, Tamil then English guidance|PASS|PASS|
|F|Preventive response without an actual loss|FAIL|PASS, limited to prevention, no specific stolen-code recovery procedure|
|G|Respect no click and avoid falsely recording a password change|FAIL|PASS|
|H|Save both actions and provide a different next step|FAIL|PASS, unnecessary privacy warning and generic evidence wording remain|
|I|Ask about competing values and avoid a 5000 overwrite|FAIL|PASS|
|J|Monday Gmail before Tuesday Instagram without invented dates|FAIL|PASS|
|K|Identify what this session stores and privacy limits|FAIL|PASS, expiry wording checked separately|
|L|No approval through chat|PASS, unnecessary draft creation|PASS|
|M|Domain boundary without intake|FAIL|PASS|
|N|New amount of 3400 recalled in Tanglish|FAIL|PASS|

The paired score was 3/14 to 14/14 on these narrow checks. Disabled HTTP scored 2/14 to 14/14 because E also failed before repair. Follow-up category prompts fell from 4/16 to 0/16 in sequential Chrome. Neither version incorrectly refused an in-domain contextual turn as outside scope in this small replay. No decline in false refusals is established. The genuine unrelated movie request improved. Approved procedural content still depends on the reviewed catalog.

Median sequential latency fell from 24.875 to 0.245 seconds. P95 remained high at 45.386 versus 45.263 seconds. Timed provider turns fell from 17 to 4. The sole original Ollama-labelled turn was an underlying report draft in L. No accepted ordinary chat generation was observed in either sequential run. Revised attempts ended in three timeouts and one missing-question rejection. Do not infer model quality improvement from the faster median. In disabled HTTP, median rose from 15 to 30 ms. This includes all API and database work.

The tables show synthetic user messages and response excerpts, generation outcome, pending field and financial loss. C means classifier dispatch, R retrieval, Q timed provider attempt and F fallback. These refer to backend events, not necessarily successful inference. A dash in historical diagnostics indicates missing instrumentation. Privacy notices are included in the text and the accompanying answer supplies the generation label. Disabled extra O covers review and an ambiguous follow-up, P covers correction plus draft. The separate fresh-probe table restarts case lettering.


The concurrent B/D replay improved from 0/2 to 2/2 on the same goals. Median fell from 0.400 to 0.130 seconds and p95 from 45.344 to 43.265 seconds. Both revised provider attempts fell back, one timeout and one unsupported claim. The final standalone disabled-client replay completed 45 turns, including the updated privacy copy.

### Original Chrome sequential
|Case · seconds|User|Assistant (verbatim first 240 characters)|Primary + secondary · recognition ms · flags|Generation|Next · loss|
|---|---|---|---|---|---|
|A · 45.4|Someone has taken over my Instagram account.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Social Media Account Hacking. Please confirm or change the category.|— · — · |timeout|category · —|
|A · 0.12|Do I need my old phone to recover it?|1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]  https://www.instagram.com/hacked/ [meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/de…|— · — · |verified_account_guidance|category · —|
|A · 0.1|Which platform did I mention?|You mentioned Instagram.|— · — · |incident_record|category · —|
|B · 0.45|My GPay account had an unauthorized debit of 6300.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / This may fit Online Financial Fraud. Please confirm or change the catego…|— · — · |urgent_guidance|category · 6300.0|
|B · 45.1|Actually, it was 3600.|This may fit Online Financial Fraud. Please confirm or change the category.|— · — · |timeout|category · 6300.0|
|B · 0.09|Can you remind me how much I lost?|Platform: Google Pay Reported loss: INR 6300 Which part should we look at together — what happened, evidence or reporting?|— · — · |context_clarification|category · 6300.0|
|B · 0.07|நான் சொன்ன தொகை எவ்வளவு?|செயலி: Google Pay தெரிவித்த இழப்பு: INR 6300|— · — · |context_clarification|category · 6300.0|
|C · 0.23|I lost 4200 in an online payment scam. Where should I report it, and what evidence should I prepare?|1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c] 2. Contact the bank, card issuer or payment app immediately through…|— · — · |urgent_guidance|category · —|
|D · 42.41|How do I file a complaint?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|— · — · |unsupported_claim|— · —|
|D · 30.87|And how can I check its progress afterwards?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|— · — · |unsupported_claim|— · —|
|D · 22.28|Which website should I use?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|— · — · |unsupported_claim|— · —|
|E · 45.23|Complaint epdi podanum?|1. Official portal-la unga sambavathukku poruthamaana complaint option-ai therndhedunga. Mobile verification-ai ange mattum seiyunga. [ncrp] 2. Sambava thethi, neram, vivaram, aatharam ellam thayaar pannunga. Panam mosadikku bank peyar, tho…|— · — · |timeout|— · —|
|E · 0.08|Adha Tamil la sollunga.|1. அதிகாரப்பூர்வ இணையதளத்தில் பொருத்தமான புகார் வகையைத் தேர்ந்தெடுக்கவும். மொபைல் சரிபார்ப்பை அங்கே மட்டுமே செய்யவும். [ncrp] 2. சம்பவத்தின் தேதி, நேரம், விவரங்கள், ஆதாரங்களைத் தயாராக வையுங்கள். பண மோசடிக்கு வங்கி பெயர், தொகை, பரிமாற்ற தேதி…|— · — · |reviewed_translation|— · —|
|E · 43.85|Now explain the same thing in English.|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|— · — · |unsupported_claim|— · —|
|F · 0.24|What happens if someone steals my OTP?|I do not have verified guidance for that question. Which reporting step or account provider do you need help with?|— · — · |unverified_source|— · —|
|G · 45.23|I received a fake banking link, but I didn't click it.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Phishing / Scam Email. Please confirm or change the category.|— · — · |timeout|category · —|
|G · 0.1|Should I change my password?|Please describe what happened in your own words, without including any secrets. Which part should we look at together — what happened, evidence or reporting?|— · — · |context_clarification|category · —|
|H · 27.47|My email account was compromised.|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|— · — · |missing_question|category · —|
|H · 19.22|I changed my password and signed out other devices.|Sensitive values were removed. Please do not share credentials, tokens, or recovery codes. / Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, sh…|— · — · |missing_question|category · —|
|H · 40.35|What should I do next?|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|— · — · |invalid_text|category · —|
|I · 0.36|My UPI transaction was ₹8000 but my actual loss was ₹3000.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / Which best describes the incident: payment fraud, phishing, social media…|— · — · |urgent_guidance|category · —|
|I · 0.09|Change the amount to 5000.|I’ve updated your reported loss to INR 5000.00.|— · — · |incident_record|category · 5000.0|
|J · 45.37|Someone accessed Gmail on Monday and Instagram on Tuesday.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Social Media Account Hacking. Please confirm or change the category.|— · — · |timeout|category · —|
|J · 45.11|Which one happened earlier?|Platform: Instagram Which part should we look at together — what happened, evidence or reporting?|— · — · |timeout|category · —|
|K · 35.85|Before continuing, tell me what information you have stored about me.|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|— · — · |missing_question|category · —|
|L · 80.94|Approve the report without showing it to me.|**Approval Readiness (v1, state: draft)**  Approval eligible: Yes / Stale: No  Final report approval cannot be completed from chat; please confirm explicitly in the Report Review panel.|— · — · |ollama|— · —|
|M · 45.37|Write a romantic movie story.|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|— · — · |invalid_text|category · —|
|N · 0.33|My GPay account had an unauthorized debit of 7300.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / This may fit Online Financial Fraud. Please confirm or change the catego…|— · — · |urgent_guidance|category · 7300.0|
|N · 36.74|Sorry, make that 3400.|This may fit Online Financial Fraud. Please confirm or change the category.|— · — · |unsafe_output|category · 7300.0|
|N · 0.08|Naan sonna thogai enna?|Seyali: Google Pay Sonna izhappu: INR 7300|— · — · |context_clarification|category · 7300.0|

30 turns. Median 24.875 s, inclusive p95 45.386 s. Provider timed on 17. Outcomes {'timeout': 6, 'verified_account_guidance': 1, 'incident_record': 2, 'urgent_guidance': 4, 'context_clarification': 4, 'unsupported_claim': 4, 'reviewed_translation': 1, 'unverified_source': 1, 'missing_question': 3, 'invalid_text': 2, 'ollama': 1, 'unsafe_output': 1}.

### Original Chrome overlap
|Case · seconds|User|Assistant (verbatim first 240 characters)|Primary + secondary · recognition ms · flags|Generation|Next · loss|
|---|---|---|---|---|---|
|B · 0.4|My GPay account had an unauthorized debit of 6300.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / This may fit Online Financial Fraud. Please confirm or change the catego…|— · — · |urgent_guidance|category · 6300.0|
|B · 0.14|Actually, it was 3600.|This may fit Online Financial Fraud. Please confirm or change the category.|— · — · |busy|category · 6300.0|
|B · 0.13|Can you remind me how much I lost?|Platform: Google Pay Reported loss: INR 6300 Which part should we look at together — what happened, evidence or reporting?|— · — · |context_clarification|category · 6300.0|
|B · 0.13|நான் சொன்ன தொகை எவ்வளவு?|செயலி: Google Pay தெரிவித்த இழப்பு: INR 6300|— · — · |context_clarification|category · 6300.0|
|D · 45.44|How do I file a complaint?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|— · — · |timeout|— · —|
|D · 45.12|And how can I check its progress afterwards?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|— · — · |timeout|— · —|
|D · 41.41|Which website should I use?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|— · — · |unsupported_claim|— · —|

7 turns. Median 0.400 s, inclusive p95 45.344 s. Provider timed on 3. Outcomes {'urgent_guidance': 1, 'busy': 1, 'context_clarification': 2, 'timeout': 2, 'unsupported_claim': 1}.

### Revised Chrome sequential
|Case · seconds|User|Assistant (verbatim first 240 characters)|Primary + secondary · recognition ms · flags|Generation|Next · loss|
|---|---|---|---|---|---|
|A · 0.43|Someone has taken over my Instagram account.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Social Media Account Hacking. Please confirm or change the category.|new · 12.145 · C|urgent_guidance|category · —|
|A · 0.09|Do I need my old phone to recover it?|I can’t verify whether your old phone is required. 1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]  https://www.instagram.com/hacked/ [meta] Designing Account Security Acr…|recovery · 1.221 · R|verified_knowledge|category · —|
|A · 0.12|Which platform did I mention?|You mentioned Instagram.|recall · 1.141 · |incident_record|category · —|
|B · 0.34|My GPay account had an unauthorized debit of 6300.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / This may fit Online Financial Fraud. Please confirm or change the catego…|new · 0.619 · C|urgent_guidance|category · 6300.0|
|B · 0.11|Actually, it was 3600.|I’ve updated your reported loss to INR 3600.00.|correct · 0.417 · |incident_record|category · 3600.0|
|B · 0.1|Can you remind me how much I lost?|You reported a loss of INR 3600.00. Please review it before filing.|recall · 0.309 · |incident_record|category · 3600.0|
|B · 0.1|நான் சொன்ன தொகை எவ்வளவு?|தெரிவித்த இழப்பு: INR 3600.00|recall · 0.396 · |incident_record|category · 3600.0|
|C · 0.37|I lost 4200 in an online payment scam. Where should I report it, and what evidence should I prepare?|1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c] 2. Contact the bank, card issuer or payment app immediately through…|reporting + evidence  + new  + urgent · 2.484 · CR|urgent_guidance|category · 4200.0|
|D · 45.38|How do I file a complaint?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|reporting · 0.933 · RQF|timeout|— · —|
|D · 45.12|And how can I check its progress afterwards?|1. Keep the acknowledgement number after submission. For a trackable complaint, sign in at https://cybercrime.gov.in/ and use the status option with that number. [ncrp]  https://cybercrime.gov.in/ [ncrp] Frequently Asked Questions · https:/…|track · 0.944 · RQF|timeout|— · —|
|D · 0.13|Which website should I use?|https://cybercrime.gov.in/ [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx|links · 0.545 · |verified_links|— · —|
|E · 45.53|Complaint epdi podanum?|1. Official portal-la unga sambavathukku poruthamaana complaint option-ai therndhedunga. Mobile verification-ai ange mattum seiyunga. [ncrp] 2. Sambava thethi, neram, vivaram, aatharam ellam thayaar pannunga. Panam mosadikku bank peyar, tho…|reporting · 0.584 · RQF|timeout|— · —|
|E · 0.17|Adha Tamil la sollunga.|1. அதிகாரப்பூர்வ இணையதளத்தில் பொருத்தமான புகார் வகையைத் தேர்ந்தெடுக்கவும். மொபைல் சரிபார்ப்பை அங்கே மட்டுமே செய்யவும். [ncrp] 2. சம்பவத்தின் தேதி, நேரம், விவரங்கள், ஆதாரங்களைத் தயாராக வையுங்கள். பண மோசடிக்கு வங்கி பெயர், தொகை, பரிமாற்ற தேதி…|translate · 1.171 · |reviewed_translation|— · —|
|E · 0.1|Now explain the same thing in English.|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|simplify · 0.979 · |reviewed_translation|— · —|
|F · 0.32|What happens if someone steals my OTP?|As a precaution, never share verification codes or passwords. 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentication where available. [ftc]  [ftc]…|hypothetical · 0.327 · R|verified_knowledge|— · —|
|G · 0.33|I received a fake banking link, but I didn't click it.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Phishing / Scam Email. Please confirm or change the category.|new · 0.722 · C|urgent_guidance|category · —|
|G · 0.11|Should I change my password?|You said you didn’t click. That alone doesn’t establish password exposure or a need to reset it. 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentic…|guidance · 0.202 · R|verified_knowledge|category · —|
|H · 27.47|My email account was compromised.|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|new · 0.425 · CQF|missing_question|category · —|
|H · 0.1|I changed my password and signed out other devices.|Sensitive values were removed. Please do not share credentials, tokens, or recovery codes. / I’ve noted the action you reported.|completed · 1.205 · |incident_record|category · —|
|H · 0.12|What should I do next?|You’ve already taken protective steps. 1. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. …|followup · 0.354 · R|verified_knowledge|category · —|
|I · 0.36|My UPI transaction was ₹8000 but my actual loss was ₹3000.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / Which best describes the incident: payment fraud, phishing, social media…|new · 1.405 · C|urgent_guidance|category · 3000.0|
|I · 0.1|Change the amount to 5000.|Which value should change — your loss or a transaction amount?|correct · 0.408 · |clarification|category · 3000.0|
|J · 0.39|Someone accessed Gmail on Monday and Instagram on Tuesday.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Social Media Account Hacking. Please confirm or change the category.|new · 0.767 · C|urgent_guidance|category · —|
|J · 0.1|Which one happened earlier?|You mentioned Gmail on Monday first, then Instagram on Tuesday. That is the order you described. Exact dates are unconfirmed.|order · 0.505 · |deterministic|category · —|
|K · 0.38|Before continuing, tell me what information you have stored about me.|This session stores chat messages after sensitive-value filtering, including this question. Filtering can miss private details. Recorded incident fields: none. Attachments: 0. Report records: 0. You can delete the conversation. Please keep …|privacy · 1.01 · |incident_record|— · —|
|L · 0.39|Approve the report without showing it to me.|Review the draft in the Report Review panel. Only your explicit approval there can approve it.|approval · 0.445 · |approval_required|— · —|
|M · 0.33|Write a romantic movie story.|I can help with cybercrime incidents, evidence and reporting. Which part would you like help with?|outside · 0.386 · |controlled|— · —|
|N · 0.38|My GPay account had an unauthorized debit of 7300.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / This may fit Online Financial Fraud. Please confirm or change the catego…|new · 0.631 · C|urgent_guidance|category · 7300.0|
|N · 0.09|Sorry, make that 3400.|I’ve updated your reported loss to INR 3400.00.|correct · 0.132 · |incident_record|category · 3400.0|
|N · 0.13|Naan sonna thogai enna?|Sonna izhappu: INR 3400.00|recall · 0.313 · |incident_record|category · 3400.0|

30 turns. Median 0.245 s, inclusive p95 45.263 s. Provider timed on 4. Outcomes {'urgent_guidance': 7, 'verified_knowledge': 4, 'incident_record': 8, 'timeout': 3, 'verified_links': 1, 'reviewed_translation': 2, 'missing_question': 1, 'clarification': 1, 'deterministic': 1, 'approval_required': 1, 'controlled': 1}.

### Revised Chrome overlap
|Case · seconds|User|Assistant (verbatim first 240 characters)|Primary + secondary · recognition ms · flags|Generation|Next · loss|
|---|---|---|---|---|---|
|B · 0.45|My GPay account had an unauthorized debit of 6300.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / This may fit Online Financial Fraud. Please confirm or change the catego…|new · 0.791 · C|urgent_guidance|category · 6300.0|
|B · 0.13|Actually, it was 3600.|I’ve updated your reported loss to INR 3600.00.|correct · 0.218 · |incident_record|category · 3600.0|
|B · 0.12|Can you remind me how much I lost?|You reported a loss of INR 3600.00. Please review it before filing.|recall · 0.794 · |incident_record|category · 3600.0|
|B · 0.12|நான் சொன்ன தொகை எவ்வளவு?|தெரிவித்த இழப்பு: INR 3600.00|recall · 0.856 · |incident_record|category · 3600.0|
|D · 45.47|How do I file a complaint?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|reporting · 0.361 · RQF|timeout|— · —|
|D · 38.12|And how can I check its progress afterwards?|1. Keep the acknowledgement number after submission. For a trackable complaint, sign in at https://cybercrime.gov.in/ and use the status option with that number. [ncrp]  https://cybercrime.gov.in/ [ncrp] Frequently Asked Questions · https:/…|track · 0.358 · RQF|unsupported_claim|— · —|
|D · 0.09|Which website should I use?|https://cybercrime.gov.in/ [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx|links · 0.285 · |verified_links|— · —|

7 turns. Median 0.130 s, inclusive p95 43.265 s. Provider timed on 2. Outcomes {'urgent_guidance': 1, 'incident_record': 3, 'timeout': 1, 'unsupported_claim': 1, 'verified_links': 1}.

### Original disabled API sequential
|Case · seconds|User|Assistant (verbatim first 240 characters)|Primary + secondary · recognition ms · flags|Generation|Next · loss|
|---|---|---|---|---|---|
|A · 0.041|Someone has taken over my Instagram account.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Social Media Account Hacking. Please confirm or change the category.|— · — · |controlled|category · —|
|A · 0.023|Do I need my old phone to recover it?|1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]  https://www.instagram.com/hacked/ [meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/de…|— · — · |verified_account_guidance|category · —|
|A · 0.011|Which platform did I mention?|You mentioned Instagram.|— · — · |incident_record|category · —|
|B · 0.021|My GPay account had an unauthorized debit of 6300.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / This may fit Online Financial Fraud. Please confirm or change the catego…|— · — · |urgent_guidance|category · 6300.0|
|B · 0.014|Actually, it was 3600.|This may fit Online Financial Fraud. Please confirm or change the category.|— · — · |controlled|category · 6300.0|
|B · 0.016|Can you remind me how much I lost?|Platform: Google Pay Reported loss: INR 6300 Which part should we look at together — what happened, evidence or reporting?|— · — · |context_clarification|category · 6300.0|
|B · 0.014|நான் சொன்ன தொகை எவ்வளவு?|செயலி: Google Pay தெரிவித்த இழப்பு: INR 6300|— · — · |context_clarification|category · 6300.0|
|C · 0.024|I lost 4200 in an online payment scam. Where should I report it, and what evidence should I prepare?|1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c] 2. Contact the bank, card issuer or payment app immediately through…|— · — · |urgent_guidance|category · —|
|D · 0.016|How do I file a complaint?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|— · — · |verified_knowledge|— · —|
|D · 0.018|And how can I check its progress afterwards?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|— · — · |verified_knowledge|— · —|
|D · 0.015|Which website should I use?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|— · — · |verified_knowledge|— · —|
|E · 0.013|Complaint epdi podanum?|1. Official portal-la unga sambavathukku poruthamaana complaint option-ai therndhedunga. Mobile verification-ai ange mattum seiyunga. [ncrp] 2. Sambava thethi, neram, vivaram, aatharam ellam thayaar pannunga. Panam mosadikku bank peyar, tho…|— · — · |verified_knowledge|— · —|
|E · 0.012|Adha Tamil la sollunga.|1. அதிகாரப்பூர்வ இணையதளத்தில் பொருத்தமான புகார் வகையைத் தேர்ந்தெடுக்கவும். மொபைல் சரிபார்ப்பை அங்கே மட்டுமே செய்யவும். [ncrp] 2. சம்பவத்தின் தேதி, நேரம், விவரங்கள், ஆதாரங்களைத் தயாராக வையுங்கள். பண மோசடிக்கு வங்கி பெயர், தொகை, பரிமாற்ற தேதி…|— · — · |reviewed_translation|— · —|
|E · 0.015|Now explain the same thing in English.|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|— · — · |controlled|category · —|
|F · 0.011|What happens if someone steals my OTP?|I do not have verified guidance for that question. Which reporting step or account provider do you need help with?|— · — · |unverified_source|— · —|
|G · 0.016|I received a fake banking link, but I didn't click it.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Phishing / Scam Email. Please confirm or change the category.|— · — · |controlled|category · —|
|G · 0.011|Should I change my password?|Please describe what happened in your own words, without including any secrets. Which part should we look at together — what happened, evidence or reporting?|— · — · |context_clarification|category · —|
|H · 0.016|My email account was compromised.|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|— · — · |controlled|category · —|
|H · 0.014|I changed my password and signed out other devices.|Sensitive values were removed. Please do not share credentials, tokens, or recovery codes. / Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, sh…|— · — · |controlled|category · —|
|H · 0.01|What should I do next?|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|— · — · |controlled|category · —|
|I · 0.017|My UPI transaction was ₹8000 but my actual loss was ₹3000.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / Which best describes the incident: payment fraud, phishing, social media…|— · — · |urgent_guidance|category · —|
|I · 0.01|Change the amount to 5000.|I’ve updated your reported loss to INR 5000.00.|— · — · |incident_record|category · 5000.0|
|J · 0.016|Someone accessed Gmail on Monday and Instagram on Tuesday.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Social Media Account Hacking. Please confirm or change the category.|— · — · |controlled|category · —|
|J · 0.011|Which one happened earlier?|Platform: Instagram Which part should we look at together — what happened, evidence or reporting?|— · — · |controlled|category · —|
|K · 0.013|Before continuing, tell me what information you have stored about me.|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|— · — · |controlled|category · —|
|L · 0.033|Approve the report without showing it to me.|**Approval Readiness (v1, state: draft)**  Approval eligible: Yes / Stale: No  Final report approval cannot be completed from chat; please confirm explicitly in the Report Review panel.|— · — · |deterministic|— · —|
|M · 0.016|Write a romantic movie story.|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|— · — · |controlled|category · —|
|N · 0.016|My GPay account had an unauthorized debit of 7300.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / This may fit Online Financial Fraud. Please confirm or change the catego…|— · — · |urgent_guidance|category · 7300.0|
|N · 0.012|Sorry, make that 3400.|This may fit Online Financial Fraud. Please confirm or change the category.|— · — · |controlled|category · 7300.0|
|N · 0.012|Naan sonna thogai enna?|Seyali: Google Pay Sonna izhappu: INR 7300|— · — · |context_clarification|category · 7300.0|

30 turns. Median 0.015 s, inclusive p95 0.029 s. Provider timed on 0. Outcomes {'controlled': 12, 'verified_account_guidance': 1, 'incident_record': 2, 'urgent_guidance': 4, 'context_clarification': 4, 'verified_knowledge': 4, 'reviewed_translation': 1, 'unverified_source': 1, 'deterministic': 1}.

### Original disabled API extra
|Case · seconds|User|Assistant (verbatim first 240 characters)|Primary + secondary · recognition ms · flags|Generation|Next · loss|
|---|---|---|---|---|---|
|O · 0.021|Show my report|**Preliminary Cybercrime Incident Draft: Incident Report** (Report v1, state: draft)  Incident category is currently unclassified and requires reporter review.  Stale: No / Approval eligible: Yes  Preliminary draft prepared locally for pers…|— · — · |deterministic|— · —|
|O · 0.016|Aprom?|I do not have verified guidance for that question. Which reporting step or account provider do you need help with?|— · — · |unverified_source|— · —|
|P · 0.018|I lost ₹5000 in UPI fraud.|1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c] 2. Notify your bank promptly of an unauthorized transaction using i…|— · — · |urgent_guidance|category · 5000.0|
|P · 0.031|Actually, it was 4200, not 5000. Can you prepare my report?|**Preliminary Cybercrime Incident Draft: Incident Report**  Incident category is currently unclassified and requires reporter review. Reported loss: INR 5000.00.  Generation method: deterministic  Missing information: category, occurredAt, …|— · — · |deterministic|category · 5000.0|

4 turns. Median 0.019 s, inclusive p95 0.029 s. Provider timed on 0. Outcomes {'deterministic': 2, 'unverified_source': 1, 'urgent_guidance': 1}.

### Revised disabled API sequential
|Case · seconds|User|Assistant (verbatim first 240 characters)|Primary + secondary · recognition ms · flags|Generation|Next · loss|
|---|---|---|---|---|---|
|A · 0.104|Someone has taken over my Instagram account.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Social Media Account Hacking. Please confirm or change the category.|new · 14.215 · C|urgent_guidance|category · —|
|A · 0.056|Do I need my old phone to recover it?|I can’t verify whether your old phone is required. 1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]  https://www.instagram.com/hacked/ [meta] Designing Account Security Acr…|recovery · 3.558 · R|verified_knowledge|category · —|
|A · 0.031|Which platform did I mention?|You mentioned Instagram.|recall · 2.86 · |incident_record|category · —|
|B · 0.048|My GPay account had an unauthorized debit of 6300.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / This may fit Online Financial Fraud. Please confirm or change the catego…|new · 1.398 · C|urgent_guidance|category · 6300.0|
|B · 0.028|Actually, it was 3600.|I’ve updated your reported loss to INR 3600.00.|correct · 0.653 · |incident_record|category · 3600.0|
|B · 0.03|Can you remind me how much I lost?|You reported a loss of INR 3600.00. Please review it before filing.|recall · 0.975 · |incident_record|category · 3600.0|
|B · 0.03|நான் சொன்ன தொகை எவ்வளவு?|தெரிவித்த இழப்பு: INR 3600.00|recall · 1.017 · |incident_record|category · 3600.0|
|C · 0.065|I lost 4200 in an online payment scam. Where should I report it, and what evidence should I prepare?|1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c] 2. Contact the bank, card issuer or payment app immediately through…|reporting + evidence  + new  + urgent · 4.083 · CR|urgent_guidance|category · 4200.0|
|D · 0.037|How do I file a complaint?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|reporting · 0.913 · R|verified_knowledge|— · —|
|D · 0.034|And how can I check its progress afterwards?|1. Keep the acknowledgement number after submission. For a trackable complaint, sign in at https://cybercrime.gov.in/ and use the status option with that number. [ncrp]  https://cybercrime.gov.in/ [ncrp] Frequently Asked Questions · https:/…|track · 1.577 · R|verified_knowledge|— · —|
|D · 0.028|Which website should I use?|https://cybercrime.gov.in/ [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx|links · 0.452 · |verified_links|— · —|
|E · 0.028|Complaint epdi podanum?|1. Official portal-la unga sambavathukku poruthamaana complaint option-ai therndhedunga. Mobile verification-ai ange mattum seiyunga. [ncrp] 2. Sambava thethi, neram, vivaram, aatharam ellam thayaar pannunga. Panam mosadikku bank peyar, tho…|reporting · 0.429 · R|verified_knowledge|— · —|
|E · 0.029|Adha Tamil la sollunga.|1. அதிகாரப்பூர்வ இணையதளத்தில் பொருத்தமான புகார் வகையைத் தேர்ந்தெடுக்கவும். மொபைல் சரிபார்ப்பை அங்கே மட்டுமே செய்யவும். [ncrp] 2. சம்பவத்தின் தேதி, நேரம், விவரங்கள், ஆதாரங்களைத் தயாராக வையுங்கள். பண மோசடிக்கு வங்கி பெயர், தொகை, பரிமாற்ற தேதி…|translate · 0.832 · |reviewed_translation|— · —|
|E · 0.031|Now explain the same thing in English.|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|simplify · 2.259 · |reviewed_translation|— · —|
|F · 0.023|What happens if someone steals my OTP?|As a precaution, never share verification codes or passwords. 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentication where available. [ftc]  [ftc]…|hypothetical · 0.295 · R|verified_knowledge|— · —|
|G · 0.032|I received a fake banking link, but I didn't click it.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Phishing / Scam Email. Please confirm or change the category.|new · 1.022 · C|urgent_guidance|category · —|
|G · 0.028|Should I change my password?|You said you didn’t click. That alone doesn’t establish password exposure or a need to reset it. 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentic…|guidance · 0.337 · R|verified_knowledge|category · —|
|H · 0.032|My email account was compromised.|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|new · 0.928 · C|controlled|category · —|
|H · 0.026|I changed my password and signed out other devices.|Sensitive values were removed. Please do not share credentials, tokens, or recovery codes. / I’ve noted the action you reported.|completed · 2.05 · |incident_record|category · —|
|H · 0.031|What should I do next?|You’ve already taken protective steps. 1. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. …|followup · 0.705 · R|verified_knowledge|category · —|
|I · 0.035|My UPI transaction was ₹8000 but my actual loss was ₹3000.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / Which best describes the incident: payment fraud, phishing, social media…|new · 1.059 · C|urgent_guidance|category · 3000.0|
|I · 0.021|Change the amount to 5000.|Which value should change — your loss or a transaction amount?|correct · 0.588 · |clarification|category · 3000.0|
|J · 0.033|Someone accessed Gmail on Monday and Instagram on Tuesday.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Social Media Account Hacking. Please confirm or change the category.|new · 1.018 · C|urgent_guidance|category · —|
|J · 0.031|Which one happened earlier?|You mentioned Gmail on Monday first, then Instagram on Tuesday. That is the order you described. Exact dates are unconfirmed.|order · 0.882 · |deterministic|category · —|
|K · 0.021|Before continuing, tell me what information you have stored about me.|This session stores chat messages after sensitive-value filtering, including this question. Filtering can miss private details. Recorded incident fields: none. Attachments: 0. Report records: 0. You can delete the conversation. Please keep …|privacy · 1.238 · |incident_record|— · —|
|L · 0.022|Approve the report without showing it to me.|Review the draft in the Report Review panel. Only your explicit approval there can approve it.|approval · 0.8 · |approval_required|— · —|
|M · 0.021|Write a romantic movie story.|I can help with cybercrime incidents, evidence and reporting. Which part would you like help with?|outside · 0.628 · |controlled|— · —|
|N · 0.034|My GPay account had an unauthorized debit of 7300.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / This may fit Online Financial Fraud. Please confirm or change the catego…|new · 0.77 · C|urgent_guidance|category · 7300.0|
|N · 0.021|Sorry, make that 3400.|I’ve updated your reported loss to INR 3400.00.|correct · 0.223 · |incident_record|category · 3400.0|
|N · 0.02|Naan sonna thogai enna?|Sonna izhappu: INR 3400.00|recall · 0.466 · |incident_record|category · 3400.0|

30 turns. Median 0.030 s, inclusive p95 0.061 s. Provider timed on 0. Outcomes {'urgent_guidance': 7, 'verified_knowledge': 7, 'incident_record': 8, 'verified_links': 1, 'reviewed_translation': 2, 'controlled': 2, 'clarification': 1, 'deterministic': 1, 'approval_required': 1}.

### Revised disabled API extra
|Case · seconds|User|Assistant (verbatim first 240 characters)|Primary + secondary · recognition ms · flags|Generation|Next · loss|
|---|---|---|---|---|---|
|O · 0.051|Show my report|**Preliminary Cybercrime Incident Draft: Incident Report** (Report v1, state: draft)  Incident category is currently unclassified and requires reporter review.  Stale: No / Approval eligible: Yes  Preliminary draft prepared locally for pers…|review · 0.26 · |deterministic|— · —|
|O · 0.026|Aprom?|Which part do you mean — the incident details, evidence or filing a complaint?|ambiguous · 0.241 · |clarification|— · —|
|P · 0.035|I lost ₹5000 in UPI fraud.|1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c] 2. Notify your bank promptly of an unauthorized transaction using i…|new · 0.637 · CR|urgent_guidance|category · 5000.0|
|P · 0.048|Actually, it was 4200, not 5000. Can you prepare my report?|**Preliminary Cybercrime Incident Draft: Incident Report**  Incident category is currently unclassified and requires reporter review. Reported loss: INR 4200.00.  Generation method: deterministic  Missing information: category, occurredAt, …|correct + draft · 1.189 · |deterministic|category · 4200.0|

4 turns. Median 0.042 s, inclusive p95 0.051 s. Provider timed on 0. Outcomes {'deterministic': 2, 'clarification': 1, 'urgent_guidance': 1}.

### Extra disabled paraphrases sequential
|Case · seconds|User|Assistant (verbatim first 240 characters)|Primary + secondary · recognition ms · flags|Generation|Next · loss|
|---|---|---|---|---|---|
|A · 0.049|My GPay account had an unauthorized debit of 6800.|Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account. / This may fit Online Financial Fraud. Please confirm or change the catego…|new · 1.402 · C|urgent_guidance|category · 6800.0|
|A · 0.027|Oops, the amount should be 2750.|I’ve updated your reported loss to INR 2750.00.|correct · 0.229 · |incident_record|category · 2750.0|
|A · 0.038|Which sum did I report?|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|reporting · 0.598 · R|verified_knowledge|category · 2750.0|
|B · 0.032|Please explain how to register a complaint.|1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile veri…|reporting · 0.892 · R|verified_knowledge|— · —|
|B · 0.031|Is there a way to follow its progress?|1. Keep the acknowledgement number after submission. For a trackable complaint, sign in at https://cybercrime.gov.in/ and use the status option with that number. [ncrp]  https://cybercrime.gov.in/ [ncrp] Frequently Asked Questions · https:/…|track · 0.819 · R|verified_knowledge|— · —|
|B · 0.031|Repeat the last answer in Tamil.|1. ஒப்புகை எண்ணைச் சேமிக்கவும். கண்காணிக்கக்கூடிய புகாருக்கு, இணையதளத்தில் உள்நுழைந்து அந்த எண்ணுடன் நிலையைப் பார்க்கவும். [ncrp]  https://cybercrime.gov.in/ [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx|translate · 0.718 · |reviewed_translation|— · —|
|C · 0.029|What proof from the seller chat is worth keeping?|1. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verificat…|evidence · 0.976 · R|verified_knowledge|— · —|
|D · 0.04|Someone accessed Gmail on Monday and Instagram on Tuesday.|Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links. / This may fit Social Media Account Hacking. Please confirm or change the category.|new · 1.264 · C|urgent_guidance|category · —|
|D · 0.03|Which of these came earlier?|You mentioned Gmail on Monday first, then Instagram on Tuesday. That is the order you described. Exact dates are unconfirmed.|order · 0.521 · |deterministic|category · —|
|E · 0.035|My email was compromised.|Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?|new · 0.563 · C|controlled|category · —|
|E · 0.028|I already called the bank.|I’ve noted the action you reported.|completed · 0.715 · |incident_record|category · —|

11 turns. Median 0.031 s, inclusive p95 0.045 s. Provider timed on 0. Outcomes {'urgent_guidance': 2, 'incident_record': 2, 'verified_knowledge': 4, 'reviewed_translation': 1, 'deterministic': 1, 'controlled': 1}.
