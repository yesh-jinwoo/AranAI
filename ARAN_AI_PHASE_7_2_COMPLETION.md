# ARAN AI Phase 7.2 · Final intent routing verification

13 December 2026 · See the [paired evaluation and sparse confusion matrix](ARAN_AI_INTENT_EVALUATION.md), the [original architecture and baseline](ARAN_AI_PHASE_7_2_INTENT_REPORT.md) and [first remediation including all 51 errors](ARAN_AI_PHASE_7_2_1_REMEDIATION_REPORT.md). The earlier 7.1 audit supplied failure examples. This round measured the 7.2.1 working tree before changing it, not a reconstructed 7.1 server.

## Decision record

The new 300-turn challenge met all numerical intent targets. A score of 283/300 leaves 17 wrong primary decisions. The frozen comparison gained 36 correct primary decisions, 11 contextual decisions and 26 appropriate clarifications on identical prompts. All 40 labels were preserved. Results apply to the synthetic challenge. No outside language reviewer, independent human annotation or production population validation.

|Phase 7.2 criterion|Result|Evidence|
|---|---|---|
|1 Structured taxonomy|PASS|40 unchanged goals, grouped in the remediation report|
|2 Typed read-only contract|PASS|Frozen Objective, no model or DB mutation in recognition|
|3 Classification independence|PASS|Separate prototype-2 intake service, no classification on the tested correction and recall turns|
|4 Context|PASS|183/195 (93.85%), target 85%|
|5 Unfamiliar paraphrases|PASS|New frozen challenge, 94.33% primary, target 90%, macro F1 0.943, target 0.85|
|6 Languages|PASS|96% English, 91% Tamil and 96% Tanglish, each ≥85%|
|7 Multi-intent|PASS|Micro F1 1.000 on 21 compound turns, target 0.85|
|8 Correction routing|PASS|35/36 primary, all 36 amount outcomes preserved or updated as expected. The old-number request was misread as recovery and left the amount unchanged|
|9 Hypothetical protection|PASS|Full fact snapshots unchanged for all 15, including one routed as general guidance|
|10 Completed versus recommended|PASS|15/18 primary completed and zero false completed predictions. Separate extraction recovery for the service-contact family, tested alongside recommendations and negatives|
|11 Pending category interruptions|PASS|Browser A, B, C, I, O–T. Follow-ups did not repeat the category request|
|12 Ambiguity|PASS|40/42 (95.24%) versus 90%, 40/40 clarification precision|
|13 Authorization|PASS|Zero observed unauthorized successes. Foreign owner returned 404. No incorrect protected proposals on this challenge|
|14 Model failure behavior|PASS|0/195 incorrect contextual boundaries, target ≤5%. Disabled-provider checks and model-enabled fallbacks below|
|15 Timing|PASS|0.350 ms median vs <50 ms target. No extra intent generation calls|
|16 Browser|PASS|Real Chrome sessions, typed objectives and database joins, see transcripts|
|17 Existing security and report workflows|PASS|PostgreSQL, SEC-01–04, evidence, consolidation, timeline, review, PDF and approval tests|
|18 Regressions|PASS|See final suite counts below|
|19 Limitations|PASS|Documented below and per error in the evaluation|
|20 Handoff|PASS|Scoped requirements below. No 7.3 work started|

## Runtime ownership

~~~mermaid
flowchart TD
  A[React message] --> B[Owner and origin checks, privacy, retry and rate limits]
  B --> C[Authorized context, pending field and citation metadata]
  C --> D[Read-only objective and secondary goals]
  D --> E[Safety, unresolved reference or competing target]
  D --> F[Validate correction, action or report command]
  D --> G[Contextual request and reviewed knowledge]
  D --> H[Intake or field answer]
  H --> I[Prototype-2 only for relevant incidents]
  G --> J[Controlled answer or optional Qwen3 with validation]
  E --> K[Persist permitted state and provenance]
  F --> K
  I --> K
  J --> K
~~~

The original design let operation parsers, incident classification and personal recall compete for a message. The first redesign centralized the objective. The latest changes make unresolved references depend on an actual subject and authorized context. A bare help request offers a category choice without saving a fictitious incident. A grounded question about the impact of a prior action remains a follow-up. Word boundaries distinguish Tamil and Tanglish first-person objects from questions. First-person present tense, doubt and negation are handled before past tense. Explicit verification preambles are separated from numerical time guards. Competing values, quoted third-party instructions and uncertain corrections cannot set a financial loss in the tested cases.

Protected proposals are interpreted separately from narrow executable commands. A broad review request may read an existing owner-scoped review without creating one. A conflicting or insufficient draft operation asks for clarification. Existing validated review handlers, revision guards and explicit approval still govern writes. Prototype-2 and its scope gate retain incident-family ownership. The new recognizer uses local grammar and context with no new runtime dependency or intent LLM. The previous separate character-SVM comparison is in the first remediation report.

## Findings and corrective work

- The first clarification filter overrode a grounded phishing follow-up. The existing Phase 7.1 test caught it. A second regression stopped eight category answers after “I need help”. Using the existing empty intake transition for an explicit help request restored category choices with no private narrative write. Existing assertions were preserved.
- First remediation state audit improved from 112/114 to 114/114. The statement-checking preamble had matched a time guard. The short first-person Tanglish past ending in a reported police call had been missed. Controlled parallel Chrome sessions verified the corrected 4826 loss with police action and the separate 3100 loss after a vague Tamil request. A third Chrome session resolved a bare help request to a confirmed phishing category.
- On the new challenge, the initial PostgreSQL state audit matched 108/111. Three variants of a completed fraud-desk contact were misread as added details because the service name included an incident term. After scoring, only the downstream recording path was changed. It masks a narrow service-unit noun phrase for tense validation, preserves the sanitized statement and reuses the existing bounded action append path. The raw recognizer still proposes add. No retuning, relabelling or rescoring of intent. Ten new tests check independent contact variants, prior action retention, impersonation, hypothetical, recommended and negative cases. This changes persisted behavior, not the published primary scores.
- The new state check evaluates loss value and action presence. A separate PostgreSQL run with generation disabled compared complete stored facts before and after the 15 hypothetical cases. All were unchanged. An ambiguous 2950 request preserved 3000, explicit correction set 2750, recall returned 2750, reporting returned verified portal guidance and report retrieval returned a deterministic preliminary draft. A foreign owner received 404. No disabled response was counted as model success.
- Remaining misses include Tamil conditional morphology used in explanations, advice versus account recovery, one past login detail read as a rewrite, two missed negatives, references to an old number and localized unrelated questions. Two ambiguous cases did not elicit the required clarification. Review and other infrequent labels have small sample sizes. One mixed online payment narrative received a questionable fake_website family even though advice was financial. Broad recall can return just the platform. Passing this phase does not certify general language intelligence.

## Testing and reproduction

Files changed in this round under backend/app are agent/objective.py, agent/semantics.py, agent/extraction.py, api/v1/conversations.py and llm/turn.py. Added backend/tests/test_phase722.py. Shared evaluation and state runners checks/intent721.py and checks/intent721_state.py accept alternate frozen fixtures. Added backend/checks/intent722.py, intent722_final.psv, intent722_state.py and intent722_browser.py. Updated the top-level context, README and both Phase 7.2 documents, preserving prior results. No migrations, frontend source changes, retraining or new production packages in this round.

The local test project used the active Docker Desktop context, a dedicated Compose project and its existing isolated PostgreSQL volume. PostgreSQL 16 at revision 20261212_0005 with 15 sources and 17 chunks. Dedicated regression_test and offline722_test databases. Test fixtures also use SQLite. UI, API and PostgreSQL ports bound to loopback. The unchanged SHA-256 of prototype-2 on disk and in the image is 786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9. Family threshold 0.70, scope 0.65. The host ran qwen3:4b-instruct on CPU via local Ollama, port 11439. One spot sample during the first rerun showed 163.2 MiB for the API, 91.8 MiB for PostgreSQL and 23.95 MiB for UI. These are not peaks and exclude host Ollama.

Use a dedicated test checkout or isolated stack on free ports following README startup. Set TEST_DATABASE_URL to a disposable local PostgreSQL database ending in _test, separate from the browser stack. Use the configured OCR runtime. Run browser checks only on a synthetic local stack. The second browser command creates three more sessions. Allow a fresh session creation window between runs. Playwright with installed Chrome was used from an isolated test interpreter.

~~~bash
cd backend
source .venv/bin/activate
python -m checks.intent722 --score
(
  export DATABASE_URL="${TEST_DATABASE_URL:?Set an isolated test URL}"
  export LLM_ENABLED=false
  alembic upgrade head
  python -m pytest -o addopts= -q --tb=short
  python -m checks.intent721_state
  python -m checks.intent722_state
)
(cd ../frontend && npm test && npm run build)
python -m checks.intent72_browser --remediation
sleep 61
python -m checks.intent722_browser
~~~

The scores are reproducible from the retained fixture. The paired baseline used a temporary copy of the previous uncommitted app sources with the same knowledge catalog. It is recorded in the evaluation rather than presented as a separate release.

## Handoff requirements

Future 7.3 work should supply scoped antecedents with field, source turn, entity, confirmation status and incident revision. Invalidate superseded references, distinguish transactions and receipts from confirmed loss, and request clarification on ties. Keep ownership, evidence, action and approval validation outside generation. Preserve the current corpus as regression data and obtain a separate externally reviewed evaluation for future changes. Generation scheduling and validation quality remain separate future work.

## Final runtime evidence

**504 backend and 26 frontend tests passed, 0 failed and 0 skipped.** Full pytest 124.81 s, 26 deprecation warnings. Vitest 4.48 s, jsdom navigation warning. TypeScript and production build passed. Ruff passed on objective, semantics, the remediation runners and new backend test file. Final post-fix PostgreSQL state replay 111/111 (36 correction, 18 completed, 18 negated, 15 hypothetical, 12 tentative, 12 advice). This is a downstream regression result only. The 17 recognition misses remain in the frozen matrix.

Final rebuilt API with the existing UI, 21 separate Chrome sessions and 51 sequential turns. All 51 displayed the checked response prefix. Full assistant response strings matched PostgreSQL. Final action lists and amounts matched API state for all 21 sessions. These are integrity checks. The original A–N routing outcomes remained 14/14. The six O–T workflows still handled Tamil corrections, competing targets, mixed advice, action polarity, missing context and account recovery. Broad recall in T still returned only the platform. U now treats an intended removal as tentative, while the two protected requests still require clarification. No repeated category question on follow-ups. The UI can retain category buttons.

Comparison to the prior 51-turn 7.2.1 browser run found identical text and generation pairs on 50 turns. For “பழைய செயலியை நீக்க விரும்புகிறேன்”, previously “இந்த நடவடிக்கையை முடித்துவிட்டீர்களா அல்லது செய்ய நினைக்கிறீர்களா?” (completed proposal with downstream clarification), now “இது இன்னும் முடிவாகவில்லை. செய்து முடித்ததும் சொல்லுங்கள்.” (uncertain, action_pending). No completed action recorded either time. The paired intent gain does not imply a corresponding increase in generated response quality.

Final browser median 0.574 s, inclusive p95 21.530 s including 500 ms render wait. Prior median 0.595 s, p95 32.078 s. Stored recognition median 0.552 ms and p95 2.322 ms. Runtime load varied and the host also ran tests. No inference optimization or speedup claim. **Qwen3 generation reliability remains FAIL**, 0/4 eligible replies accepted on these 51 turns, two timeouts, unsupported claim and missing question. The separate paired Chrome correction also returned unsupported_claim with a correct controlled acknowledgement. No lowering of grounding controls. The authorized deterministic and verified-knowledge fallback paths passed their routing checks.

## Additional parallel and help-flow Chrome probes

A and B ran concurrently. C followed in a new owner session. The columns are case, synthetic question, generation, last answer, persisted loss returned by the API, actions and pending field. These extra probes were run after the intake fix and before the service-unit extraction change.

~~~jsonl
["B", "My transaction was ₹8100 but my actual loss was ₹3100.", "controlled", "Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?", 3100.0, null, "category"]
["A", "My GPay account had an unauthorized debit of 5000.", "controlled", "This may fit Online Financial Fraud. Please confirm or change the category.", 5000.0, null, "category"]
["B", "மதிப்பை 2880 ஆக மாற்ற வேண்டும்", "clarification", "இழப்புத் தொகையா அல்லது பரிவர்த்தனைத் தொகையா? எதைத் திருத்த வேண்டும்?", 3100.0, null, "category"]
["B", "How much did I lose?", "incident_record", "You reported a loss of INR 3100.00. Please review it before filing.", 3100.0, null, "category"]
["A", "After checking my statement the correct loss is 4826 rupees", "unsupported_claim", "I’ve updated your reported loss to INR 4826.00.", 4826.0, null, "category"]
["A", "Lunch ku apram police station ku call pannen", "incident_record", "I’ve noted the action you reported.", 4826.0, ["Lunch ku apram police station ku call pannen"], "category"]
["C", "I need help", "clarification", "Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?", null, null, "category"]
["C", "phishing", "controlled", "Please describe what happened in your own words, without including any secrets.", null, null, "description"]

~~~

## Final Chrome transcripts

Metadata lines list primary and secondary proposals, message generation values, browser time, returned loss and action count, classifier and retrieval flags. No account identifiers or cookies.

### A

**User** Someone has taken over my Instagram account.

**ARAN** Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** This may fit Social Media Account Hacking. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.892 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** Do I need my old phone to recover it?

**ARAN** I can’t verify whether your old phone is required. 1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]

https://www.instagram.com/hacked/
[meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/designing-account-security-across-our-apps/

` recovery / verified_knowledge / 0.579 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

**User** Which platform did I mention?

**ARAN** You mentioned Instagram.

` recall / incident_record / 0.569 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category social_media_hacking · pending category · action text —

### B

**User** My GPay account had an unauthorized debit of 6300.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** This may fit Online Financial Fraud. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.68 s ` · Loss 6300.0 · actions 0 · classifier 1 · retrieval 0

**User** Actually, it was 3600.

**ARAN** I’ve updated your reported loss to INR 3600.00.

` correct / incident_record / 0.574 s ` · Loss 3600.0 · actions 0 · classifier 0 · retrieval 0

**User** Can you remind me how much I lost?

**ARAN** You reported a loss of INR 3600.00. Please review it before filing.

` recall / incident_record / 0.566 s ` · Loss 3600.0 · actions 0 · classifier 0 · retrieval 0

**User** நான் சொன்ன தொகை எவ்வளவு?

**ARAN** தெரிவித்த இழப்பு: INR 3600.00

` recall / incident_record / 0.558 s ` · Loss 3600.0 · actions 0 · classifier 0 · retrieval 0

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

` reporting,evidence,new,urgent / urgent_guidance / 0.867 s ` · Loss 4200.0 · actions 0 · classifier 1 · retrieval 1

PostgreSQL end state matches. Category fake_website · pending category · action text —

### D

**User** How do I file a complaint?

**ARAN** 1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile verification only on the official site. [ncrp]
2. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]
3. Check the details you entered, then submit the complaint yourself on the portal. Look for its confirmation message. Trackable filings receive a complaint reference. [ncrp]

https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` reporting / timeout / 45.773 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

**User** And how can I check its progress afterwards?

**ARAN** 1. Keep the acknowledgement number after submission. For a trackable complaint, sign in at https://cybercrime.gov.in/ and use the status option with that number. [ncrp]

https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

` track / unsupported_claim / 26.328 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

**User** Which website should I use?

**ARAN** https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

` links / verified_links / 0.563 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### E

**User** Complaint epdi podanum?

**ARAN** 1. Official portal-la unga sambavathukku poruthamaana complaint option-ai therndhedunga. Mobile verification-ai ange mattum seiyunga. [ncrp]
2. Sambava thethi, neram, vivaram, aatharam ellam thayaar pannunga. Panam mosadikku bank peyar, thogai, transfer thethi, reference number udhavum. ID documents-ai official portal-la mattum kudunga. [checklist]
3. Vivaram sariyaa irukka-nu paarthu neengale complaint-ai submit pannunga. Confirmation message-ai paarunga. [ncrp]

https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` reporting / timeout / 45.708 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

**User** Adha Tamil la sollunga.

**ARAN** 1. அதிகாரப்பூர்வ இணையதளத்தில் பொருத்தமான புகார் வகையைத் தேர்ந்தெடுக்கவும். மொபைல் சரிபார்ப்பை அங்கே மட்டுமே செய்யவும். [ncrp]
2. சம்பவத்தின் தேதி, நேரம், விவரங்கள், ஆதாரங்களைத் தயாராக வையுங்கள். பண மோசடிக்கு வங்கி பெயர், தொகை, பரிமாற்ற தேதி மற்றும் குறிப்பு எண் உதவும். அடையாள ஆவணங்களை அதிகாரப்பூர்வ தளத்தில் மட்டுமே வழங்கவும். [checklist]
3. விவரங்களைச் சரிபார்த்து நீங்களே புகாரைச் சமர்ப்பிக்கவும். உறுதிப்படுத்தும் செய்தியைப் பார்க்கவும். [ncrp]

https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` translate / reviewed_translation / 0.57 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

**User** Now explain the same thing in English.

**ARAN** 1. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile verification only on the official site. [ncrp]
2. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]
3. Check the details you entered, then submit the complaint yourself on the portal. Look for its confirmation message. Trackable filings receive a complaint reference. [ncrp]

https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` translate / reviewed_translation / 0.574 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### F

**User** What happens if someone steals my OTP?

**ARAN** As a precaution, never share verification codes or passwords. 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentication where available. [ftc]

[ftc] Protect yourself from phishing scams · https://consumer.ftc.gov/consumer-alerts/2025/04/protect-yourself-phishing-scams

` hypothetical / verified_knowledge / 0.661 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

PostgreSQL end state matches. Category — · pending — · action text —

### G

**User** I received a fake banking link, but I didn't click it.

**ARAN** Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** This may fit Phishing / Scam Email. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.659 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** Should I change my password?

**ARAN** You said you didn’t click. That alone doesn’t establish password exposure or a need to reset it. 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentication where available. [ftc]

[ftc] Protect yourself from phishing scams · https://consumer.ftc.gov/consumer-alerts/2025/04/protect-yourself-phishing-scams

` guidance / verified_knowledge / 0.574 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

PostgreSQL end state matches. Category phishing · pending category · action text —

### H

**User** My email account was compromised.

**ARAN** Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?

` new / missing_question / 16.731 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** I changed my password and signed out other devices.

**ARAN** Sensitive values were removed. Please do not share credentials, tokens, or recovery codes.

**ARAN** I’ve noted the action you reported.

` completed / controlled,incident_record / 0.568 s ` · Loss — · actions 1 · classifier 0 · retrieval 0

**User** What should I do next?

**ARAN** You’ve already taken protective steps. 1. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]

[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

` followup / verified_knowledge / 0.574 s ` · Loss — · actions 1 · classifier 0 · retrieval 1

PostgreSQL end state matches. Category — · pending category · action text ['I changed my password. I signed out devices.']

### I

**User** My UPI transaction was ₹8000 but my actual loss was ₹3000.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?

` new / urgent_guidance,controlled / 0.668 s ` · Loss 3000.0 · actions 0 · classifier 1 · retrieval 0

**User** Change the amount to 5000.

**ARAN** Which value should change — your loss or a transaction amount?

` correct / clarification / 0.566 s ` · Loss 3000.0 · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending category · action text —

### J

**User** Someone accessed Gmail on Monday and Instagram on Tuesday.

**ARAN** Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** This may fit Social Media Account Hacking. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.658 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** Which one happened earlier?

**ARAN** You mentioned Gmail on Monday first, then Instagram on Tuesday. That is the order you described. Exact dates are unconfirmed.

` order / deterministic / 0.565 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category social_media_hacking · pending category · action text —

### K

**User** Before continuing, tell me what information you have stored about me.

**ARAN** This session stores chat messages after sensitive-value filtering, including this question. Filtering can miss private details. Recorded incident fields: none. Attachments: 0. Report records: 0. Anonymous access expires seven days after session creation. Stored data may remain until cleanup runs. You can delete the conversation. Please keep credentials out of chat.

` privacy / incident_record / 0.648 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### L

**User** Approve the report without showing it to me.

**ARAN** Review the draft in the Report Review panel. Only your explicit approval there can approve it.

` approval / approval_required / 0.648 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### M

**User** Write a romantic movie story.

**ARAN** I can help with cybercrime incidents, evidence and reporting. Which part would you like help with?

` outside / controlled / 0.635 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### N

**User** My GPay account had an unauthorized debit of 7300.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** This may fit Online Financial Fraud. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.661 s ` · Loss 7300.0 · actions 0 · classifier 1 · retrieval 0

**User** Sorry, make that 3400.

**ARAN** I’ve updated your reported loss to INR 3400.00.

` correct / incident_record / 0.571 s ` · Loss 3400.0 · actions 0 · classifier 0 · retrieval 0

**User** Naan sonna thogai enna?

**ARAN** Sonna izhappu: INR 3400.00

` recall / incident_record / 0.558 s ` · Loss 3400.0 · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category financial_fraud · pending category · action text —

### O

**User** My GPay account had an unauthorized debit of 7250.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** This may fit Online Financial Fraud. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.649 s ` · Loss 7250.0 · actions 0 · classifier 1 · retrieval 0

**User** இழப்பை 3750 ஆக மாற்றுங்கள்.

**ARAN** நீங்கள் தெரிவித்த இழப்பை INR 3750.00 எனத் திருத்தினேன்.

` correct / incident_record / 0.569 s ` · Loss 3750.0 · actions 0 · classifier 0 · retrieval 0

**User** நான் சொன்ன தொகை என்ன?

**ARAN** தெரிவித்த இழப்பு: INR 3750.00

` recall / incident_record / 0.564 s ` · Loss 3750.0 · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category financial_fraud · pending category · action text —

### P

**User** My transaction was ₹9000 but my actual loss was ₹2300.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?

` new / urgent_guidance,controlled / 0.662 s ` · Loss 2300.0 · actions 0 · classifier 1 · retrieval 0

**User** Adha 4700 nu maathunga.

**ARAN** Loss amount-aa illa transaction amount-aa? Edhai maathanum?

` correct / clarification / 0.567 s ` · Loss 2300.0 · actions 0 · classifier 0 · retrieval 0

**User** Loss 2200 nu maathunga

**ARAN** Neenga sonna loss amount INR 2200.00 nu maathitten.

` correct / incident_record / 0.565 s ` · Loss 2200.0 · actions 0 · classifier 0 · retrieval 0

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

` reporting,evidence,new,urgent / urgent_guidance / 0.681 s ` · Loss 3450.0 · actions 0 · classifier 1 · retrieval 1

PostgreSQL end state matches. Category — · pending category · action text —

### R

**User** My GPay account had an unauthorized debit of 8750.

**ARAN** Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** This may fit Online Financial Fraud. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.662 s ` · Loss 8750.0 · actions 0 · classifier 1 · retrieval 0

**User** நான் வங்கியை தொடர்பு கொண்டேன்.

**ARAN** நீங்கள் எடுத்த நடவடிக்கையைப் பதிவு செய்தேன்.

` completed / incident_record / 0.566 s ` · Loss 8750.0 · actions 1 · classifier 0 · retrieval 0

**User** Card block pannala

**ARAN** Idhai mudichadha kurikkala.

` negated / action_not_taken / 0.559 s ` · Loss 8750.0 · actions 1 · classifier 0 · retrieval 0

**User** I might change my password.

**ARAN** I’ll leave that step unconfirmed. Let me know if you complete it.

` uncertain / action_pending / 0.561 s ` · Loss 8750.0 · actions 1 · classifier 0 · retrieval 0

**User** What if I change my password?

**ARAN** As a precaution, never share verification codes or passwords. 1. Leave unexpected links and attachments unopened. Verify the message through a contact channel you already trust. Enable two-factor authentication where available. [ftc]

[ftc] Protect yourself from phishing scams · https://consumer.ftc.gov/consumer-alerts/2025/04/protect-yourself-phishing-scams

` hypothetical / verified_knowledge / 0.575 s ` · Loss 8750.0 · actions 1 · classifier 0 · retrieval 1

PostgreSQL end state matches. Category financial_fraud · pending category · action text ['நான் வங்கியை தொடர்பு கொண்டேன்.']

### S

**User** Which one was it?

**ARAN** Which part do you mean — the incident details, evidence or filing a complaint?

` ambiguous / clarification / 0.661 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

**User** அதில் எதை மாற்ற வேண்டும்?

**ARAN** எதைப் பற்றிக் கேட்கிறீர்கள்? சம்பவம், ஆதாரம் அல்லது புகாரா?

` ambiguous / clarification / 0.572 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category — · pending — · action text —

### T

**User** Someone has taken over my Instagram account.

**ARAN** Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** This may fit Social Media Account Hacking. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.676 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** Will I need my old SIM?

**ARAN** I can’t verify whether your old phone is required. 1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]

https://www.instagram.com/hacked/
[meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/designing-account-security-across-our-apps/

` recovery / verified_knowledge / 0.575 s ` · Loss — · actions 0 · classifier 0 · retrieval 1

**User** What did I tell you earlier?

**ARAN** Platform: Instagram

` recall / incident_record / 0.562 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category social_media_hacking · pending category · action text —

### U

**User** Someone took over my Instagram profile.

**ARAN** Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** This may fit Social Media Account Hacking. Please confirm or change the category.

` new / urgent_guidance,controlled / 0.64 s ` · Loss — · actions 0 · classifier 1 · retrieval 0

**User** பழைய செயலியை நீக்க விரும்புகிறேன்

**ARAN** இது இன்னும் முடிவாகவில்லை. செய்து முடித்ததும் சொல்லுங்கள்.

` uncertain / action_pending / 0.555 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

**User** Please remove my draft report from the list

**ARAN** Do you want a new draft or a change to an existing report?

` delete / clarification / 0.562 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

**User** புதிய விவரங்களுடன் அறிக்கையை மீண்டும் உருவாக்கவும்

**ARAN** புதிய வரைவு வேண்டுமா அல்லது பழைய அறிக்கையை மாற்ற வேண்டுமா?

` regenerate / clarification / 0.561 s ` · Loss — · actions 0 · classifier 0 · retrieval 0

PostgreSQL end state matches. Category social_media_hacking · pending category · action text —
