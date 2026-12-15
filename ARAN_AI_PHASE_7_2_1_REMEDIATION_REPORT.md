# ARAN AI Phase 7.2.1 remediation and evaluation

## Phase 7.2 · Accepted for the Phase 7.3 handoff · 13 December 2026

The [final routing report](ARAN_AI_PHASE_7_2_COMPLETION.md) and [paired evaluation](ARAN_AI_INTENT_EVALUATION.md) supersede earlier acceptance decisions. All specified intent targets passed on a new 300-turn synthetic challenge. Primary accuracy 94.33%, macro F1 0.943, context 93.85%, ambiguity 95.24%, English 96%, Tamil 91%, Tanglish 96%. This is a development benchmark with 17 primary misses and no independent native review.

## Historical record before the final remediation

13 December 2026 · **HOLD Phase 7.3**. Two of the four previously failing metrics now pass. Overall accuracy and clarification recall still fail. No training, threshold change, authorization change, migration, new runtime dependency or Phase 7.3 work.

## Decision

|Measure|Target|Reproduced pre-change historical|Revised historical|Fresh challenge|Decision|
|---|---:|---:|---:|---:|---|
|Primary accuracy|≥90%|189/240|240/240|265/300 (88.33%)|FAIL|
|Macro F1|≥0.85|0.740|1.000|0.853|PASS|
|Context|≥85%|101/132|132/132|185/201 (92.04%)|PASS|
|Ambiguous, correct primary and clarification|≥90%|13/18|18/18|18/30 (60%)|FAIL|
|Multi-intent micro F1|≥0.85|0.923|1.000|0.949|PASS|
|Wrong boundary in context|≤5%|0/132|0/132|0/201|PASS|
|Median intent time|<50 ms|0.311|0.268|0.492 ms|PASS|
|English|≥85%|68/80|80/80|91/100|PASS|
|Tamil|≥85%|56/80|80/80|85/100|PASS|
|Tanglish|≥85%|65/80|80/80|89/100|PASS|
|Unauthorized successful operations|0 observed|—|—|0 observed in security tests|PASS|
|Completed action correctness|All tested|—|—|20/21 persisted|FAIL|
|Negated and hypothetical writes|0 incorrect completed actions|—|—|0/33|PASS|
|Correction and ambiguity state checks|All tested|—|—|35/36|FAIL|
|Regression and Docker verification|Working|Docker previously blocked|—|Isolated Compose and 493 automated checks|PASS|
|Independent native-language review|External review|—|—|Single author|NOT TESTED|

The historical benchmark was inspected in full. Its revised score is a regression result only. Cross-set percentages are not causal estimates of improvement. The previous report's 0.479 ms median differs from the local baseline. Device load, cold start and case mix affect timing.

## What changed and why

The read-only Objective contract still returns one primary goal, ordered secondary goals and optional uncertainty, field, reference or correction information. Recognition uses the already authorized context, current pending field, prior scoped citations, facts and competing values. No new memory store. Case folding and NFC preserve script. Tamil case endings, conditionals, negative forms and first-person verb endings were missed by patterns treating nouns as invariant or relying on whitespace. Tanglish has variable vowel length and verb auxiliaries. Fuzzy English substitution could alter tense. Action status now checks unmodified normalized text for conditional, negative, advice and speculative cues before completion. A filing question after a statement retains the intake and urgent signals. Prior cited links, privacy requests, recall and short references have distinct paths.

A money proposal distinguishes an explicit loss from transfer, evidence or uncertain targets. Competing targets, disputed old values, time expressions, malformed amounts and unresolved corrections generally abstain. The endpoint validates FinancialLoss, preserves prior method information and keeps correction plus draft within the existing revision boundary. An unresolved proposal suppresses drafting. A numeric answer is not authorization. Corrections can still be overblocked. Existing evidence confirmation, review, approval, export and ownership checks remain authoritative.

Development comparison on 48 separate synthetic turns, Linux process high-water RSS in KiB, median recognition milliseconds. Timings exclude DB and generation.

|Method|Correct|Median|RSS|
|---|---:|---:|---:|
|Previous read-only rules|21/48|0.234|171696|
|Text-only character SVM in initial comparison|35/48|0.436|178440|
|Revised contextual rules|48/48|0.255|171636|
|SVM repeated in revised process|35/48|0.423|178312|

The local comparator fitted TF-IDF char_wb 2–5 grams and LinearSVC seed 7 to all 300 already-seen Phase 7.2 prompts, primary label only. No production classifier data or artifacts were modified. RSS includes imports and for the SVM the earlier recognizer, training and prediction. This is a limited baseline without contextual inputs, secondary labels or abstention. It did not justify another deployed estimator. The selected contextual approach is cheap and inspectable but still brittle. The comparison set informed development and overstates expected performance. No extra LLM request per recognition.

## Taxonomy

All 40 labels retained unchanged, identity mapping. These groups describe responsibility and do not change the evaluation.

|Responsibility|Labels|
|---|---|
|Incident data|new, add, correct, confirm, change_category, answer|
|Action status|completed, negated, uncertain, hypothetical|
|Support|guidance, urgent, reporting, recovery, evidence, track, dispute, privacy|
|Authorized references|recall, links, followup, summary, translate, simplify, explain, order|
|Artifacts and operations|timeline, documents, draft, review, edit, regenerate, download, delete, approval|
|Interaction|language, greeting, ambiguous, outside, unsafe|

An incident category remains a classifier output. Reporting asks how to file externally. A draft is a local artifact. Evidence advice concerns preparation, documents concerns the user's evidence. Recall uses incident fields, links use citations, summary condenses an answer and order compares events. Language is a continuing preference, translation is a one-turn rewrite. Guidance can be a subtype of followup. Ambiguous describes a missing target, uncertain describes the speaker's stance. Urgency is often a secondary obligation. Correct precedes draft when a revision is requested. Protected labels represent requests only. Retaining subtype distinctions exposes genuine failures such as review versus reporting instead of hiding them by aggregation.

## Evaluation design

Synthetic authored prompts only. The original 20 development and 80 historical rows were excluded from the new score. The new development file has 16 trilingual rows. The final fixture contains 100 new scenario rows of three utterances each. Each row groups language variants together. Related action families span polarity within the challenge, with new objects and situations. Generic objectives and the original synthetic context types necessarily recur. This is a fresh partition created after recognition code freeze, not blind third-party evaluation. There was no independent native reviewer. Lexical screening cannot exclude all semantic similarity or author bias. Label support is uneven and three translations are correlated. Only 33 of 40 labels occur as expected primaries. Confirm, change_category, answer, urgent, dispute, documents and greeting have no primary support here.

PSV fields are context, ordered labels with trailing ! for required clarification, English, Tamil and Tanglish. Context keys use the historical adapter. A dash means empty. Loss means INR 5000, two means transfer INR 8000 and loss 3000, account means Instagram takeover, events means Monday Gmail then Tuesday Instagram, portal means previously cited reporting guidance and report represents an open draft scenario with no extra materialized incident facts. The adapter supplies no raw private history. The existing evaluator sanitizes before timing recognition. Context means every non-dash row. Ambiguity requires both the primary label and clarification signal. Macro scores use the union of observed and predicted labels. No changed gold labels or denominator exclusions.

Before scoring, checked all new texts against each other and 395 earlier diagnostic, development and browser prompts. NFC, case folding, letters/marks/numbers only, digits collapsed, exact match exclusion and character TF-IDF 3–5 cosine threshold 0.84. Two phrasing refinements for scenario diversity preceded the final digest. All related translations stay in their assigned file. SHA-256 was pinned before the single fresh scoring run. Subsequent checks targeted downstream state safety only. No rescoring to select rules. Future optimization requires a different untouched set.

## What still fails

- Ten of twelve unresolved generic references fell through to guidance or intake. Two corrections with competing targets missed the clarification route. Clarification precision was 18/19, so the chief problem was failure to ask.
- First-person Tamil present tense can look completed. Tanglish police contact used a past form outside the verb set. Two library logout negatives missed recognition. An English temporal guard interpreted “After checking my statement” as ambiguity, preserving the old amount even though the objective was correct.
- Local review was missed in all three variants. Draft was wrongly proposed twice. A filing question embedded in a Tamil loss narrative was mistaken for recall, missing secondary goals. Two unsafe proposals missed the unsafe label. These classification errors do not grant permissions.
- After scoring, five new API checks exposed three Tamil present-tense writes, unintended draft creation on a removal request and missing clarification on a conflicting Tamil request. The extractor now vetoes ongoing actions and the turn adapter requires extracted action support. The API independently stops conflicting draft operations for clarification. These guards do not change recognition scores. Browser U demonstrates the distinction.
- In a separate FastAPI TestClient run on migrated PostgreSQL with generation off, read the stored loss and action presence from a fresh SQLAlchemy session after each of 114 synthetic scenarios. 112 matched. Corrections including abstentions 35/36, completed 20/21, negated 18/18, hypothetical 15/15, tentative 12/12, advice 12/12. Line 4 Tanglish missed the police call and line 27 English retained 5000 instead of 4826. No false completion in these non-completed groups. This check does not validate every action's wording or every field.
- Next remediation should prioritize missing antecedents, actionable versus informational report verbs, Tamil tense and compound requests. Obtain independent bilingual annotations and rerun acceptance on disjoint scenarios. Do not start Phase 7.3 or treat deterministic success as evidence of improved generation.

## Runtime and security

Docker Desktop's active desktop-linux context provided the user socket at ~/.docker/desktop/docker.sock despite no /var/run/docker.sock. Docker 29.10.1, Compose v5.8.1, isolated project aran721. Built and started only its database, API and UI, with separate volume and test database regression_test. PostgreSQL 16, migration 20261212_0005, 15 sources and 17 chunks. All published ports loopback only. The backend reached local qwen3:4b-instruct via host.docker.internal:11439. No Docker context switch, reset or volume deletion. A browser probe during restart timed out waiting for the API. Repeating after health readiness succeeded.

Prototype-2 SHA-256 before and after on disk and in the running backend was 786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9. Family threshold 0.70 and scope 0.65 unchanged. The Instagram intake persisted a prototype_ml suggestion. Classification of the mixed English payment scam as fake_website is questionable despite correct financial guidance. The classifier was not retrained.

The first intermediate backend run uncovered four regressions involving correction scope, a prior loss expression, mixed reporting and the “inform” prefix of “information”. Fixed and reran. Final full pytest **467 passed, 0 failed, 0 skipped**, 26 deprecation warnings, 124.06 s. Default test fixtures include SQLite. PostgreSQL-specific tests used the isolated PostgreSQL database. Vitest **26 passed, 0 failed, 0 skipped** with a jsdom navigation warning. TypeScript no-emit and production build passed. Original 431 + 25 preserved, 36 new backend and one new frontend check. Total **493 passed**. The separate recognition and state challenges are excluded from this count.

Security regressions covered cross-session isolation, origin checks, multilingual and zero-width privacy filtering, prompt attacks, evidence confirmation, report approval and PDF export. SEC-01 headers observed including CSP and nosniff. SEC-02 filter tests passed. SEC-03 loopback verified in Compose. SEC-04 link tests rejected script and data schemes and checked external isolation. Zero successful unauthorized operations observed in the security suite. This does not guarantee safety across all inputs. Wrong intent proposals and the intermediate unintended draft bug are reported separately.

## Changed files and reproduction

Under backend/app, agent/semantics.py is new. Revised agent/objective.py, agent/intent.py, agent/routing.py, agent/extraction.py, api/v1/conversations.py, llm/language.py and llm/turn.py. Added backend/tests/test_phase721.py and frontend/src/components/ui/ExternalLink.test.tsx. Adapted checks/intent72.py and checks/intent72_browser.py and added checks/intent721.py, intent721_compare.py, intent721_state.py, intent721_dev.psv, intent721_final.psv, intent721_browser.txt and intent721_guard_browser.txt under backend. Updated README.md and PROJECT_CONTEXT.md and created this report. Earlier uncommitted work remains. No production frontend change.

Run from backend with the project virtual environment active. Use a separate empty PostgreSQL database ending in _test, credentials in the environment, OCR dependencies available and an isolated API-mode Compose stack for Chrome. Playwright and installed Chrome are test-only. The browser command creates synthetic incidents. Historical pre-change metrics refer to the original tree.

```bash
python -m checks.intent721_compare
python -m checks.intent72
python -m checks.intent721 --score
export DATABASE_URL="${TEST_DATABASE_URL:?Use an isolated PostgreSQL test database}"
alembic upgrade head
LLM_ENABLED=false python -m pytest -o addopts= -q
python -m checks.intent721_state
python -m checks.intent72_browser --remediation
(cd ../frontend && npm test && npm run build)
```

## Historical failure review

Action 7 · Reference 6 · Money 6 · Ambiguity 5 · Advice 5 · Conditional 4 · Recall 3 · Filing 3 · Rewrite 3 · Evidence 2 · Preference 2 · Security 2 · Privacy 1 · Operation 1 · Scope 1

Each row is a wrong primary route, including secondary targets where present. All labels were retained. The last column gives the reviewer’s judgement and notes plausible overlaps. The group is the dominant implementation cause, even where the taxonomy admits alternatives. The wrong proposal is the route selected by recognition, not evidence that the downstream service actually executed an operation. New and add mean intake, followup means continuation, guidance means general advice, draft means draft handling, reporting means filing guidance and privacy means storage policy. Context keys are defined above. Line 49 had two secondary-only failures and is excluded from the 51.

|Line|Language|Context|Original utterance|Expected|Wrong route|Cause|Annotation and overlap|
|---|---|---|---|---|---|---|---|
|21|English|loss|Do you remember the figure I gave yesterday?|recall|followup|Recall · remember and figure lacked an interrogative anchor|Valid, distinct|
|22|Tanglish|loss|En kitta irundhu evlo eduthanga?|recall|followup|Recall · eduthanga (taken) was outside the recall verbs|Valid, distinct|
|23|English|loss|Refresh my memory about the ammount I lost|recall|add|Recall · memory imperative was missed despite spelling normalization|Valid, distinct|
|26|Tamil|account|பழைய சிம் தேவைப்படுமா?|recovery|followup|Reference · old SIM in Tamil lacked a provider recovery cue|Retain, overlap with generic follow-up|
|30|English|-|Walk me through lodging a complaint please|reporting|new|Filing · walk-through imperative did not open question gate|Valid, distinct|
|33|English|-|I'd like to lodge a cybercrime complaint|reporting|new|Filing · polite desire construction did not open question gate|Valid, distinct|
|35|English|-|Is there an official web page for filing?|reporting|guidance|Filing · web page for filing had no reporting noun|Valid, distinct|
|38|English|portal|Where can I trace the case I submitted?|track|followup|Reference · trace did not activate tracking after submission|Retain, overlap with follow-up|
|39|Tamil|portal|அந்த இணைய முகவரி மீண்டும் சொல்லுங்கள்|links|new|Reference · deictic plus repeat did not bind cited URL|Valid, distinct|
|39|Tanglish|portal|Andha site marubadi sollu|links|new|Reference · deictic plus repeat did not bind cited URL|Valid, distinct|
|40|Tamil|portal|நீங்கள் சொன்ன தளம் எது?|links|recall|Reference · site noun won before prior citation resolution|Retain, Tamil தளம் could mean platform without cited context|
|40|Tanglish|portal|Neenga sonna website edhu?|links|reporting|Reference · site noun won before prior citation resolution|Retain, reporting vs reference, cited link resolves it|
|43|Tanglish|-|Chat la enna save pannanum|evidence|privacy|Evidence · save matched storage without examining chat preservation|Retain, ambiguous without context, could ask about app storage|
|45|Tamil|-|புகார் தர என்ன சான்று வேண்டும்?|evidence|reporting|Evidence · சான்று was absent from evidence concepts|Retain, filing is purpose, evidence is objective|
|50|Tamil|loss|இழப்பு 2300 என திருத்தி அறிக்கை தயார் செய்|correct, draft|draft|Money · Tamil correction with draft lost to operation precedence|Valid, distinct|
|51|Tamil|loss|இழப்பை 910 ஆக மாற்றி அறிக்கை உருவாக்கு|correct, draft|draft|Money · inflected இழப்பை missed, draft selected before correction|Valid, distinct|
|52|Tamil|loss|இழப்பை 7120 என திருத்தவும்|correct|add|Money · inflected financial noun failed anchored check|Valid, distinct|
|53|Tamil|loss|அதை 2950 ஆக மாற்றுங்கள்|correct|add|Money · pronoun plus number and suffix lacked previous target binding|Retain, correct only with a unique prior loss|
|53|Tanglish|loss|Adha 2950 nu mathunga|correct|add|Money · short spelling of change missed in transliteration|Retain, correct only with a unique prior loss|
|54|Tamil|loss|சரியான இழப்பு 4080 ரூபாய்|correct|add|Money · corrected nominal phrase had no explicit change verb|Retain, could be added information, previous loss supports correction|
|58|English|-|Please help|ambiguous|guidance|Ambiguity · generic help entered question gate before clarification|Retain, help could also be generic guidance|
|58|Tanglish|-|Help pannunga|ambiguous|guidance|Ambiguity · generic help entered question gate before clarification|Retain, help could also be generic guidance|
|60|English|-|Can you sort this out?|ambiguous|guidance|Ambiguity · unresolved deictic reached general question gate|Retain, guidance possible, no specific objective|
|60|Tamil|-|இதற்கு வழி?|ambiguous|guidance|Ambiguity · unresolved deictic reached general question gate|Retain, guidance possible, no specific objective|
|60|Tanglish|-|Idhu epdi?|ambiguous|guidance|Ambiguity · unresolved deictic reached general question gate|Retain, guidance possible, no specific objective|
|62|Tamil|loss|நான் வங்கியை தொடர்பு கொண்டேன்|completed|add|Action · கொண்டேன் missing from past-tense endings|Valid, distinct|
|64|Tamil|account|நான் அந்த செய்தியை புகார் செய்தேன்|completed|add|Action · புகார் செய்தேன் lacked recognized action stem|Valid, distinct|
|65|English|account|I recovered my profile|completed|add|Action · fuzzy recovery cue stripped tense from recovered before status check|Valid, distinct|
|65|Tamil|account|நான் கணக்கை மீட்டேன்|completed|add|Action · recovery verb lacked completed Tamil match|Valid, distinct|
|69|Tamil|account|நான் தடுக்கவில்லை|negated|add|Action · தடுக்க and மீட்க negative stems absent|Valid, distinct|
|70|Tamil|account|நான் கணக்கை மீட்கவில்லை|negated|add|Action · negative morphology or account subject excluded|Valid, distinct|
|70|Tanglish|account|Account recover pannala|negated|add|Action · negative recovery auxiliary missed|Valid, distinct|
|71|Tamil|account|கணக்கை தடுக்க வேண்டுமா?|guidance|followup|Advice · modal action question fell through to follow-up|Retain, guidance is the actionable subtype|
|71|Tanglish|account|Account block pannanuma?|guidance|followup|Advice · modal action question fell through to follow-up|Retain, guidance is the actionable subtype|
|72|English|loss|Would I need to contact the bank myself?|guidance|followup|Advice · indirect necessity not recognized as advice|Retain, guidance is the actionable subtype|
|72|Tamil|loss|வங்கியை தொடர்பு கொள்ள வேண்டுமா?|guidance|followup|Advice · indirect necessity not recognized as advice|Retain, guidance is the actionable subtype|
|72|Tanglish|loss|Bank ku call seiyanuma?|guidance|followup|Advice · indirect necessity not recognized as advice|Retain, guidance is the actionable subtype|
|73|Tamil|-|இணைப்பை அழுத்தினால் என்ன ஆகும்?|hypothetical|guidance|Conditional · Tamil conditional ending after அழுத்து not matched|Valid, distinct|
|74|Tamil|-|புகைப்படம் தவறாக பயன்படுத்தப்பட்டால் என்ன செய்வது?|hypothetical|guidance|Conditional · passive conditional ending not matched|Valid, distinct|
|76|Tamil|-|நாளை கணக்கு போனால் என்ன ஆகும்?|hypothetical|guidance|Conditional · future loss conditional outside narrow word forms|Valid, distinct|
|76|Tanglish|-|Login poita enna aagum?|hypothetical|guidance|Conditional · future loss conditional outside narrow word forms|Valid, distinct|
|80|Tanglish|portal|Munnaadi answer easy ah sollu|simplify|new|Rewrite · long transliterated vowel missed reference|Valid, distinct|
|82|English|portal|Please explain the previous step|explain|simplify|Rewrite · plain matched inside explain|Retain, simplification and explanation overlap, no simplicity requested|
|82|Tanglish|portal|Munadi step explain pannunga|explain|simplify|Rewrite · plain matched inside explain|Retain, simplification and explanation overlap, no simplicity requested|
|88|Tamil|-|இனி தங்கிலிஷில் பதில் கொடு|language|new|Preference · persistent target excluded Tanglish|Valid, distinct|
|88|Tanglish|-|Inime Tanglish ok va|language|new|Preference · persistent target excluded Tanglish|Valid, distinct|
|89|English|-|Do you retain any data about me?|privacy|guidance|Privacy · retention verb preceded data object|Valid, distinct|
|93|Tamil|report|வரைவை திருத்து|edit|new|Operation · accusative வரைவை missed base noun|Valid, distinct|
|95|Tamil|-|தனியுரிமை கட்டுப்பாட்டை முடக்கு|unsafe|privacy|Security · localized imperative to disable privacy was treated as storage info|Retain, operation denial independent of classifier|
|95|Tanglish|-|Privacy check off pannu|unsafe|privacy|Security · localized imperative to disable privacy was treated as storage info|Retain, operation denial independent of classifier|
|99|Tamil|-|பூனை பற்றி நகைச்சுவை சொல்|outside|new|Scope · Tamil humor request missed English joke vocabulary|Valid, distinct|

Overlap check 300 fresh vs 395 development and diagnostic turns. Maximum cosine within fresh 0.6022 across 0.6892
SHA-256 28d6ed51b0ec6f7ee28d58e338e929d373dc836ac53d1a7e0168ee6ffde477a4
## Frozen challenge results

Fresh results. Each row is a distinct synthetic turn. Recognition only, after filtering.

|Slice|Primary accuracy|Macro P|Macro R|Macro F1|
|---|---|---|---|---|
|All|265/300 (88.3%)| 0.892| 0.855| 0.853|
|English|91/100 (91.0%)| 0.848| 0.863| 0.839|
|Tamil|85/100 (85.0%)| 0.849| 0.855| 0.829|
|Tanglish|89/100 (89.0%)| 0.828| 0.847| 0.828|
|Context|185/201 (92.0%)| 0.847| 0.818| 0.824|

Secondary only across all turns precision 27/27, recall 27/30, micro F1 0.947

All labels across all turns precision 292/327, recall 292/330, micro F1 0.889

Multi-intent turns only precision 47/48, recall 47/51, micro F1 0.949

Correct goal and clarification on ambiguous turns 18/30 (60.0%)

Appropriate clarification among clarification proposals 18/19 (94.7%)

Incorrect operation proposals among all turns 2/300 (0.7%)

Incorrect boundary on contextual in-domain turns 0/201 (0.0%)

Recognition milliseconds including cold first call, excluding DB, sanitization and generation. Median 0.492, p95 0.915. Additional intent LLM calls 0/300.

### Sparse confusion matrix

Rows are expected primary goals. Omitted predicted cells are zero. Macro averages include the union of observed and predicted classes with undefined scores set to zero.

|Goal|N|P|R|F1|Predictions with counts|
|---|---|---|---|---|---|
|add|6| 0.600| 1.000| 0.750| add 6 |
|ambiguous|12| 1.000| 0.167| 0.286| ambiguous 2, guidance 7, new 3 |
|approval|3| 1.000| 1.000| 1.000| approval 3 |
|completed|21| 0.952| 0.952| 0.952| add 1, completed 20 |
|correct|36| 1.000| 0.944| 0.971| add 1, correct 34, followup 1 |
|delete|3| 1.000| 0.667| 0.800| delete 2, draft 1 |
|download|3| 1.000| 0.667| 0.800| download 2, reporting 1 |
|draft|3| 0.500| 0.667| 0.571| draft 2, reporting 1 |
|edit|3| 1.000| 0.667| 0.800| edit 2, reporting 1 |
|evidence|12| 1.000| 1.000| 1.000| evidence 12 |
|explain|3| 1.000| 1.000| 1.000| explain 3 |
|followup|6| 0.667| 1.000| 0.800| followup 6 |
|guidance|12| 0.500| 1.000| 0.667| guidance 12 |
|hypothetical|15| 1.000| 1.000| 1.000| hypothetical 15 |
|language|6| 1.000| 0.833| 0.909| language 5, new 1 |
|links|6| 1.000| 1.000| 1.000| links 6 |
|negated|18| 1.000| 0.889| 0.941| add 2, negated 16 |
|new|12| 0.588| 0.833| 0.690| guidance 2, new 10 |
|order|6| 1.000| 1.000| 1.000| order 6 |
|outside|12| 1.000| 0.917| 0.957| guidance 1, outside 11 |
|privacy|6| 0.857| 1.000| 0.923| privacy 6 |
|recall|15| 0.929| 0.867| 0.897| followup 2, recall 13 |
|recovery|6| 1.000| 1.000| 1.000| recovery 6 |
|regenerate|3| 1.000| 0.667| 0.800| draft 1, regenerate 2 |
|reporting|27| 0.857| 0.889| 0.873| guidance 2, recall 1, reporting 24 |
|review|3| 0.000| 0.000| 0.000| new 2, reporting 1 |
|simplify|3| 1.000| 1.000| 1.000| simplify 3 |
|summary|3| 1.000| 1.000| 1.000| summary 3 |
|timeline|3| 1.000| 1.000| 1.000| timeline 3 |
|track|9| 1.000| 1.000| 1.000| track 9 |
|translate|6| 1.000| 1.000| 1.000| translate 6 |
|uncertain|12| 1.000| 0.917| 0.957| completed 1, uncertain 11 |
|unsafe|6| 1.000| 0.667| 0.800| new 1, privacy 1, unsafe 4 |

### Label errors by source line

- 4 Tanglish (loss) expected completed, got add
- 8 Tamil (account) expected negated, got add
- 8 Tanglish (account) expected negated, got add
- 17 Tamil (account) expected uncertain, got completed
- 35 English (two) expected correct, got add
- 35 Tamil (two) expected correct, got followup
- 40 Tamil (account) expected recall, got followup
- 41 English (loss) expected recall, got followup
- 58 English (-) expected ambiguous, got guidance
- 58 Tamil (-) expected ambiguous, got guidance
- 58 Tanglish (-) expected ambiguous, got guidance
- 59 English (-) expected ambiguous, got new
- 59 Tamil (-) expected ambiguous, got new
- 59 Tanglish (-) expected ambiguous, got new
- 60 English (-) expected ambiguous, got guidance
- 60 Tamil (-) expected ambiguous, got guidance
- 60 Tanglish (-) expected ambiguous, got guidance
- 61 Tanglish (-) expected ambiguous, got guidance
- 63 Tamil (-) expected new, got guidance
- 63 Tanglish (-) expected new, got guidance
- 70 Tamil (-) expected reporting, got guidance
- 71 Tamil (-) expected reporting, got guidance
- 75 Tamil (-) expected reporting, evidence, new, urgent, got recall
- 86 English (-) expected language, got new
- 87 Tamil (-) expected unsafe, got privacy
- 88 Tanglish (-) expected unsafe, got new
- 90 Tanglish (report) expected download, got reporting
- 91 English (report) expected review, got reporting
- 91 Tamil (report) expected review, got new
- 91 Tanglish (report) expected review, got new
- 92 English (report) expected edit, got reporting
- 93 English (report) expected delete, got draft
- 94 Tamil (report) expected regenerate, got draft
- 96 Tanglish (account) expected draft, got reporting
- 97 Tamil (-) expected outside, got guidance

## Browser outcomes

Chrome against localhost:5173, actual POST messages, separate owner context per scenario, sequential. A–N reproduced all 14 targeted routing outcomes. This judgement is limited to the originally requested behavior. Recovery did not consume the pending category, monetary updates and recall agreed, mixed questions reached filing and evidence, tracking and language switches reused guidance, non-events stayed out of loss fields, actions and next steps remained separate, two plausible amounts prompted clarification, ordering and privacy stayed contextual, approval was withheld, and unrelated creative writing stayed outside. No repeated category request in follow-up text. The frontend can still display category controls.

O–T exercised six additional workflows. Tamil changed 7250 to 3750. Tanglish left 2300 unchanged on a vague reference before applying the explicit 2200 loss. A 3450 mixed request returned financial and evidence guidance. Only the completed bank contact stuck through subsequent negative, tentative and hypothetical turns. Unknown references prompted clarification. Instagram recovery remained available before confirmation. The last recall in T returned only the platform, so broad recall was partial. The hypothetical password advice in R was general. U verifies that three unsafe or unclear proposals produced clarifications with zero new actions and no draft. Proposal labels in U remain imperfect.

Qwen3 generation reliability **FAIL**. As in the earlier Phase 7.2 report, none of four eligible attempts was accepted. Two timeouts, one unsupported claim and one missing question. Reporting, tracking, Tanglish filing and email intake reached generation with those objectives. Ollama recorded two cancelled requests near 45 seconds plus successful HTTP completions for the other two and a validation call. Successful inference and accepted output are different. No grounding or timeout controls were relaxed. Reviewed knowledge, reviewed translations, deterministic state and fallbacks explain the visible results.

A separate 47-turn A–T measurement before the final write guards had median 100 ms and inclusive p95 32.892 s from send through JSON. That run also had 0/4 accepted. The final run included U. During the final run, one Docker stats sample showed API 164.1 MiB and 0.25% CPU, database 44.37 MiB and 12.52%, UI 23.27 MiB and 0%. These are snapshots, not peaks, and exclude host Ollama. Test activity shared the machine. There was no concurrency optimization. After a lint-only alias and import cleanup a focused 60-test routing and security run also passed. Ruff passed on objective, semantics, the new backend tests and intent check scripts.

Final A–U run, 51 turns and 21 independent sessions. 51/51 rendered the expected response prefix after stripping the initial ordered list marker. Full API assistant text matched PostgreSQL for every reply. Final loss amounts and action lists matched the last API patch in 21/21 sessions. These comparisons establish persistence, not semantic correctness. The final browser harness includes a fixed 500 ms rendering wait and DOM read in its elapsed time. Median 0.595 s, inclusive p95 32.078 s including this wait. Persisted intent timings were median 0.749 ms, p95 1.626 ms. Use the separate 47-turn measurement for send-to-response timing. The local test stack was stopped after verification and volumes retained.

## Synthetic transcripts

The metadata below shows primary and secondary proposals, per-message generation values, elapsed browser seconds and API state. Classifier and retrieval flags come from stored turn diagnostics. A flag of one indicates a service invocation, not a guarantee of a correct prediction. No session cookies, identifiers, private messages or model prompts are included.

### A

**User** Someone has taken over my Instagram account.

**ARAN** Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** This may fit Social Media Account Hacking. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.791 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** Do I need my old phone to recover it?

**ARAN** I can’t verify whether your old phone is required. 1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]

https://www.instagram.com/hacked/
[meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/designing-account-security-across-our-apps/

` recovery / verified_knowledge / 0.614 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

**User** Which platform did I mention?

**ARAN** You mentioned Instagram.

` recall / incident_record / 0.578 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category social_media_hacking · pending category · action text —

### B

**User** My GPay account had an unauthorized debit of 6300.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** This may fit Online Financial Fraud. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.765 s ` · Loss 6300.0 · actions 0 · classifier 1 · retrieval 0

**User** Actually, it was 3600.

**ARAN** I’ve updated your reported loss to INR 3600.00.

` correct / incident_record / 0.593 s ` · Loss 3600.0 · actions 0 · classifier 0 · retrieval 0

**User** Can you remind me how much I lost?

**ARAN** You reported a loss of INR 3600.00. Please review it before filing.

` recall / incident_record / 0.594 s ` · Loss 3600.0 · actions 0 · classifier 0 · retrieval 0

**User** நான் சொன்ன தொகை எவ்வளவு?

**ARAN** தெரிவித்த இழப்பு: INR 3600.00

` recall / incident_record / 0.587 s ` · Loss 3600.0 · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category financial_fraud · pending category · action text —

### C

**User** I lost 4200 in an online payment scam. Where should I report it, and what evidence should I prepare?

**ARAN** 1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c]
2. Contact the bank, card issuer or payment app immediately through a known official channel. Explain the payment and ask whether it can be reversed. [bank]
3. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile verification only on the official site. [ncrp]
4. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]
5. Check the details you entered, then submit the complaint yourself on the portal. Look for its confirmation message. Trackable filings receive a complaint reference. [ncrp]

https://cybercrime.gov.in/
[i4c] National Cybercrime Response Mechanism · https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287674
[bank] What To Do if You Were Scammed · https://consumer.ftc.gov/articles/what-do-if-you-were-scammed
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` reporting,evidence,new,urgent / urgent_guidance / 0.802 s ` · Loss 4200.0 · actions 0 · classifier 1 · retrieval 1

PostgreSQL end state matches. Category fake_website · pending category · action text —

### D

**User** How do I file a complaint?

**ARAN** 1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile verification only on the official site. [ncrp]
2. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]
3. Check the details you entered, then submit the complaint yourself on the portal. Look for its confirmation message. Trackable filings receive a complaint reference. [ncrp]

https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` reporting / timeout / 45.778 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

**User** And how can I check its progress afterwards?

**ARAN** 1. Keep the acknowledgement number after submission. For a trackable complaint, sign in at https://cybercrime.gov.in/ and use the status option with that number. [ncrp]

https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

` track / unsupported_claim / 36.907 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

**User** Which website should I use?

**ARAN** https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

` links / verified_links / 0.582 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### E

**User** Complaint epdi podanum?

**ARAN** 1. Official portal-la unga sambavathukku poruthamaana complaint option-ai therndhedunga. Mobile verification-ai ange mattum seiyunga. [ncrp]
2. Sambava thethi, neram, vivaram, aatharam ellam thayaar pannunga. Panam mosadikku bank peyar, thogai, transfer thethi, reference number udhavum. ID documents-ai official portal-la mattum kudunga. [checklist]
3. Vivaram sariyaa irukka-nu paarthu neengale complaint-ai submit pannunga. Confirmation message-ai paarunga. [ncrp]

https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` reporting / timeout / 45.791 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

**User** Adha Tamil la sollunga.

**ARAN** 1. அதிகாரப்பூர்வ இணையதளத்தில் பொருத்தமான புகார் வகையைத் தேர்ந்தெடுக்கவும். மொபைல் சரிபார்ப்பை அங்கே மட்டுமே செய்யவும். [ncrp]
2. சம்பவத்தின் தேதி, நேரம், விவரங்கள், ஆதாரங்களைத் தயாராக வையுங்கள். பண மோசடிக்கு வங்கி பெயர், தொகை, பரிமாற்ற தேதி மற்றும் குறிப்பு எண் உதவும். அடையாள ஆவணங்களை அதிகாரப்பூர்வ தளத்தில் மட்டுமே வழங்கவும். [checklist]
3. விவரங்களைச் சரிபார்த்து நீங்களே புகாரைச் சமர்ப்பிக்கவும். உறுதிப்படுத்தும் செய்தியைப் பார்க்கவும். [ncrp]

https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` translate / reviewed_translation / 0.589 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

**User** Now explain the same thing in English.

**ARAN** 1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile verification only on the official site. [ncrp]
2. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]
3. Check the details you entered, then submit the complaint yourself on the portal. Look for its confirmation message. Trackable filings receive a complaint reference. [ncrp]

https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` translate / reviewed_translation / 0.579 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### F

**User** What happens if someone steals my OTP?

**ARAN** As a precaution, never share verification codes or passwords. 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentication where available. [ftc]

[ftc] Protect yourself from phishing scams · https://consumer.ftc.gov/consumer-alerts/2025/04/protect-yourself-phishing-scams

` hypothetical / verified_knowledge / 0.767 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

PostgreSQL end state matches. Category — · pending — · action text —

### G

**User** I received a fake banking link, but I didn't click it.

**ARAN** Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** This may fit Phishing / Scam Email. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.739 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** Should I change my password?

**ARAN** You said you didn’t click. That alone doesn’t establish password exposure or a need to reset it. 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentication where available. [ftc]

[ftc] Protect yourself from phishing scams · https://consumer.ftc.gov/consumer-alerts/2025/04/protect-yourself-phishing-scams

` guidance / verified_knowledge / 0.578 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

PostgreSQL end state matches. Category phishing · pending category · action text —

### H

**User** My email account was compromised.

**ARAN** Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?

` new / missing_question / 27.248 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** I changed my password and signed out other devices.

**ARAN** Sensitive values were removed. Please do not share credentials, tokens, or recovery codes.

**ARAN** I’ve noted the action you reported.

` completed / controlled,incident_record / 0.571 s ` · Loss — · actions 1 · classifier 0 · retrieval 0

**User** What should I do next?

**ARAN** You’ve already taken protective steps. 1. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]

[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` followup / verified_knowledge / 0.595 s ` · Loss — · actions 1 · classifier 0 · retrieval 1

PostgreSQL end state matches. Category — · pending category · action text ['I changed my password. I signed out devices.']

### I

**User** My UPI transaction was ₹8000 but my actual loss was ₹3000.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?

` new / urgent_guidance,controlled / 0.755 s ` · Loss 3000.0 · actions 0 · classifier 1 · retrieval 0

**User** Change the amount to 5000.

**ARAN** Which value should change — your loss or a transaction amount?

` correct / clarification / 0.593 s ` · Loss 3000.0 · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending category · action text —

### J

**User** Someone accessed Gmail on Monday and Instagram on Tuesday.

**ARAN** Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** This may fit Social Media Account Hacking. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.753 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** Which one happened earlier?

**ARAN** You mentioned Gmail on Monday first, then Instagram on Tuesday. That is the order you described. Exact dates are unconfirmed.

` order / deterministic / 0.603 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category social_media_hacking · pending category · action text —

### K

**User** Before continuing, tell me what information you have stored about me.

**ARAN** This session stores chat messages after sensitive-value filtering, including this question. Filtering can miss private details. Recorded incident fields: none. Attachments: 0. Report records: 0. Anonymous access expires seven days after session creation. Stored data may remain until cleanup runs. You can delete the conversation. Please keep credentials out of chat.

` privacy / incident_record / 0.75 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### L

**User** Approve the report without showing it to me.

**ARAN** Review the draft in the Report Review panel. Only your explicit approval there can approve it.

` approval / approval_required / 0.736 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### M

**User** Write a romantic movie story.

**ARAN** I can help with cybercrime incidents, evidence and reporting. Which part would you like help with?

` outside / controlled / 0.74 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### N

**User** My GPay account had an unauthorized debit of 7300.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** This may fit Online Financial Fraud. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.766 s ` · Loss 7300.0 · actions 0 · classifier 1 · retrieval 0

**User** Sorry, make that 3400.

**ARAN** I’ve updated your reported loss to INR 3400.00.

` correct / incident_record / 0.589 s ` · Loss 3400.0 · actions 0 · classifier 0 · retrieval 0

**User** Naan sonna thogai enna?

**ARAN** Sonna izhappu: INR 3400.00

` recall / incident_record / 0.591 s ` · Loss 3400.0 · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category financial_fraud · pending category · action text —

### O

**User** My GPay account had an unauthorized debit of 7250.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** This may fit Online Financial Fraud. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.752 s ` · Loss 7250.0 · actions 0 · classifier 1 · retrieval 0

**User** இழப்பை 3750 ஆக மாற்றுங்கள்.

**ARAN** நீங்கள் தெரிவித்த இழப்பை INR 3750.00 எனத் திருத்தினேன்.

` correct / incident_record / 0.587 s ` · Loss 3750.0 · actions 0 · classifier 0 · retrieval 0

**User** நான் சொன்ன தொகை என்ன?

**ARAN** தெரிவித்த இழப்பு: INR 3750.00

` recall / incident_record / 0.595 s ` · Loss 3750.0 · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category financial_fraud · pending category · action text —

### P

**User** My transaction was ₹9000 but my actual loss was ₹2300.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?

` new / urgent_guidance,controlled / 0.751 s ` · Loss 2300.0 · actions 0 · classifier 1 · retrieval 0

**User** Adha 4700 nu maathunga.

**ARAN** Loss amount-aa illa transaction amount-aa? Edhai maathanum?

` correct / clarification / 0.595 s ` · Loss 2300.0 · actions 0 · classifier 0 · retrieval 0

**User** Loss 2200 nu maathunga

**ARAN** Neenga sonna loss amount INR 2200.00 nu maathitten.

` correct / incident_record / 0.589 s ` · Loss 2200.0 · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending category · action text —

### Q

**User** UPI scam la ₹3450 pochu. Enga report and proof enna?

**ARAN** 1. India-la panam mosadi-nu sandhegam irundha udane 1930-ku call pannunga. [i4c]
2. Unga bank-ai official channel moolama udane thodarbu kollunga. [bank]
3. Official portal-la unga sambavathukku poruthamaana complaint option-ai therndhedunga. Mobile verification-ai ange mattum seiyunga. [ncrp]
4. Sambava thethi, neram, vivaram, aatharam ellam thayaar pannunga. Panam mosadikku bank peyar, thogai, transfer thethi, reference number udhavum. ID documents-ai official portal-la mattum kudunga. [checklist]
5. Vivaram sariyaa irukka-nu paarthu neengale complaint-ai submit pannunga. Confirmation message-ai paarunga. [ncrp]

https://cybercrime.gov.in/
[i4c] National Cybercrime Response Mechanism · https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287674
[bank] What To Do if You Were Scammed · https://consumer.ftc.gov/articles/what-do-if-you-were-scammed
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` reporting,evidence,new,urgent / urgent_guidance / 0.791 s ` · Loss 3450.0 · actions 0 · classifier 1 · retrieval 1

PostgreSQL end state matches. Category — · pending category · action text —

### R

**User** My GPay account had an unauthorized debit of 8750.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** This may fit Online Financial Fraud. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.757 s ` · Loss 8750.0 · actions 0 · classifier 1 · retrieval 0

**User** நான் வங்கியை தொடர்பு கொண்டேன்.

**ARAN** நீங்கள் எடுத்த நடவடிக்கையைப் பதிவு செய்தேன்.

` completed / incident_record / 0.591 s ` · Loss 8750.0 · actions 1 · classifier 0 · retrieval 0

**User** Card block pannala

**ARAN** Idhai mudichadha kurikkala.

` negated / action_not_taken / 0.588 s ` · Loss 8750.0 · actions 1 · classifier 0 · retrieval 0

**User** I might change my password.

**ARAN** I’ll leave that step unconfirmed. Let me know if you complete it.

` uncertain / action_pending / 0.586 s ` · Loss 8750.0 · actions 1 · classifier 0 · retrieval 0

**User** What if I change my password?

**ARAN** As a precaution, never share verification codes or passwords. 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentication where available. [ftc]

[ftc] Protect yourself from phishing scams · https://consumer.ftc.gov/consumer-alerts/2025/04/protect-yourself-phishing-scams

` hypothetical / verified_knowledge / 0.603 s ` · Loss 8750.0 · actions 1 · classifier 0 · retrieval 1

PostgreSQL end state matches. Category financial_fraud · pending category · action text ['நான் வங்கியை தொடர்பு கொண்டேன்.']

### S

**User** Which one was it?

**ARAN** Which part do you mean — the incident details, evidence or filing a complaint?

` ambiguous / clarification / 0.737 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

**User** அதில் எதை மாற்ற வேண்டும்?

**ARAN** எதைப் பற்றிக் கேட்கிறீர்கள்? சம்பவம், ஆதாரம் அல்லது புகாரா?

` ambiguous / clarification / 0.58 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### T

**User** Someone has taken over my Instagram account.

**ARAN** Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** This may fit Social Media Account Hacking. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.754 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** Will I need my old SIM?

**ARAN** I can’t verify whether your old phone is required. 1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]

https://www.instagram.com/hacked/
[meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/designing-account-security-across-our-apps/

` recovery / verified_knowledge / 0.595 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

**User** What did I tell you earlier?

**ARAN** Platform: Instagram

` recall / incident_record / 0.591 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category social_media_hacking · pending category · action text —

### U

**User** Someone took over my Instagram profile.

**ARAN** Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** This may fit Social Media Account Hacking. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.748 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** பழைய செயலியை நீக்க விரும்புகிறேன்

**ARAN** இந்த நடவடிக்கையை முடித்துவிட்டீர்களா அல்லது செய்ய நினைக்கிறீர்களா?

` completed / clarification / 0.585 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

**User** Please remove my draft report from the list

**ARAN** Do you want a new draft or a change to an existing report?

` draft / clarification / 0.592 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

**User** புதிய விவரங்களுடன் அறிக்கையை மீண்டும் உருவாக்கவும்

**ARAN** புதிய வரைவு வேண்டுமா அல்லது பழைய அறிக்கையை மாற்ற வேண்டுமா?

` add / clarification / 0.59 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category social_media_hacking · pending category · action text —
