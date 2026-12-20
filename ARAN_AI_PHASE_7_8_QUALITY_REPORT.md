# Phase 7.8 · Fresh conversational quality evaluation

15 December 2026 · Application revision `23a170a` · Local development stack

**Decision — FAIL. Hold release readiness.** The evaluation ran to completion. ARAN met the stated task in **12 of 20** additional synthetic Chrome conversations. The highest-priority failure is a Tamil translation request that changed the incident revision and produced an unrelated tentative phishing classification. A threat report was also diverted into the privacy route and no incident facts were captured. Both failures occurred outside the generative model.

## What was tested

The application was held fixed throughout. The evaluator wrote new prompts and scored the actual answers. This is an internal developer evaluation separate from the original replay, without an external judge or native-speaker panel. It measures these scenarios only. No live victim records, model tuning or production services were used.

The prompt file was fixed before execution, SHA-256 `385595f235183bcaef5e5df050afc58b012f8276c7d136c94c0da0ebd9f107aa`. Each case used a fresh Chrome context against the actual React frontend, FastAPI, PostgreSQL and CPU Ollama with Qwen3 4B Instruct. The 20 conversations are new sequences. Three short individual questions occurred in earlier check files. Do not treat the set as a statistical sample or a completely blind benchmark. The original regression cases were replayed separately after the new cases.

|Check|Result|Evidence|
|---|---|---|
|Browser execution|PASS|51 of 51 sends completed, with rendered final answer prefixes in 20 separate browser contexts.|
|Persistence|PASS|67 assistant messages matched PostgreSQL by ID, body, revision, incident and generation label. Each case had a distinct incident.|
|Catalog linkage|PASS|16 turns recorded reviewed sections. Referenced URLs matched the active local catalog of 17 sections from 15 sources. No independent review of current external pages was performed.|
|Relevance and instruction integrity|FAIL|Cases 6 and 9 displayed an internal drafting hint in place of a direct answer. Matching a trusted source does not establish relevance.|
|Read-only language switch|FAIL|Case 18 advanced revision 2 to 3 and stored an unconfirmed phishing suggestion.|
|Model execution|PASS|8 turns invoked Ollama. 7 accepted, 1 rejected as unsupported. No busy or timeout labels.|
|Independent external review|NOT TESTED|No external evaluator or human-language panel participated.|

## Quality and performance

|Prompt group|Task passes|Intelligence|Naturalness|Relevance|Accuracy|Context|Memory|Usefulness|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|English|3/10|4.6|3.9|5.1|6.6|4.8|5.2|4.9|
|Tamil|5/5|7.6|6.4|8.4|8.8|8.8|9.0|8.0|
|Tanglish and switching|4/5|7.2|6.2|7.8|8.0|7.8|8.2|7.6|
|All|12/20|6.0|5.1|6.6|7.5|6.55|6.9|6.35|

The English group contained more indirect and ambiguous requests. The language slices differ in difficulty. They cannot rank language proficiency. A fast, accurate structured answer is useful. A fast generic menu after a specific question is still a failed task.

|Click through response JSON|Turns|Median|Nearest-rank p95|Maximum|
|---|---:|---:|---:|---:|
|All|51|0.140 s|31.453 s|41.482 s|
|Ollama attempted|8|28.039 s|41.482 s|41.482 s|
|No Ollama attempt|43|0.102 s|0.277 s|0.595 s|

Generation labels alone overstated conversational quality. Three accepted calls matched reviewed wording. Four returned non-exact answers after verification, including the two drafting-hint failures. The single rejected draft fell back to a relevant identity-theft suggestion. Overall, 43 turns used no model generation and one more fell back after inference. The classification flag was set on 14 turns. It records the classification path, not proof of a trained prediction on each turn.

## Separate classifier check

The API image and local prototype-2 artifact had matching SHA-256 `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9`. The image loaded the trained detector with its existing scope and family thresholds of 0.65 and 0.70. The separate evaluation invoked the detector directly inside that image. The fixture has one English, Tamil and Tanglish example per family plus three ordinary questions. No full prompt matched the normalized text in the local Phase 4.2 partitions and cases files. Related phrasing and synthetic bias remain possible.

All eight families had 3/3 correct predictions with prototype_ml provenance. Accuracy and macro-F1 were 1.00 on the 24 deliberately clear examples. The scope gate abstained on all three unrelated queries. This sample is too small to establish real-world reliability. The detector cannot repair a turn that is never routed to it.

## Root causes and priorities

1. **Protect state on language-only turns.** In case 18 the prior reply was a structured recall. The translation branch in `agent/objective.py` relies on a scoped prior topic or reference phrasing. The bare Tamil request fell through to add and classification. The stored category was phishing, unconfirmed. Require language-only operations to preserve revision, facts, category and report state. Test both cited and uncited antecedents.
2. **Separate incident descriptions from privacy questions.** In case 8 the privacy expression matched “keeps” and “about me” across intervening threat language. The stored primary was privacy and classification never ran. Require an actual data-handling question and retain an independent safety check.
3. **Handle filing status before procedural retrieval.** The explicit submission grammar in `agent/intent.py` misses “registered” and the passive “Has anything been filed yet?”. The resulting paths were reporting and generic follow-up. State what ARAN did and what remains unknown about external filing.
4. **Answer the actual objective and reject copied drafting hints.** The incident family was present in case 9. The follow-up selected filing and checklist sections instead. Both cases 6 and 9 returned the literal report preservation instruction from `llm/composition.py`. Verification against source text did not catch this. Require both intent alignment and output checks against internal control text. This was instruction text, not a credential disclosure.
5. **Resolve implicit references using authorized history.** Cases 2 and 3 retained Instagram and the explicit disclosure denial respectively. Recovery wording missed the objective, and the phishing special case in `llm/turn.py` required additional cues. Both replies used context clarification without generation. Case 5 correctly routed to order but stored the two events as one undated narrative. Preserve relative claims separately from calendar dates and ask for clarification if necessary.

Keep this evaluation frozen. After remediation, replay failures as regression tests and use different scenarios for release sign-off.

## Regression comparison and reproduction

The existing 20-case, 50-turn Chrome replay passed all expected fragments and exclusions, median 0.100 s and nearest-rank p95 11.703 s. Its checks inspect selected fragments of the last assistant reply. The fresh evaluation scored entire conversations against their declared objectives. Do not interpret the difference as a measured decline over time. The combined workload was 40 browser conversations and 101 user sends. The new metrics checker also rejected a truncated run, truncated metadata and reversed metadata. The general application test suites were not repeated for this evaluation-only change.

Run the following from the backend folder. Use an isolated seeded API-mode frontend on localhost port 5173 with its API at port 8000, local model enabled and a Python environment with Playwright and Chrome. Set QA_API to the matching isolated backend container name. The verification script uses the container database settings in a read-only transaction. Keep the temporary logs private. They contain synthetic record IDs and do not belong in Git.

```bash
cd backend
export QA_API=aran721-api
out=$(mktemp -d)
python -m checks.holdout78 > "$out/run"
docker exec -i "$QA_API" python -c "$(cat checks/holdout78_verify.py)" < "$out/run" > "$out/meta"
python -m checks.holdout78_metrics "$out/run" "$out/meta"
docker exec -i "$QA_API" python -c "$(cat checks/families78.py)" < checks/families78.psv
python -m checks.evaluation78_browser > "$out/replay"
python -m checks.verify78_replay < "$out/replay"
```

The qualitative ratings below were assigned after reading the replies. The scripts reproduce the objective timings, provenance and family observations. They do not generate subjective ratings.

## Case scores

I = intelligence, N = naturalness, R = relevance, A = accuracy, C = contextual understanding, M = memory, U = usefulness. A pass requires the stated task across material turns, without a contradictory answer. Scores are subjective. A score of 1–3 indicates a missed objective, 4–6 mixed results, 7–8 useful with limitations and 9–10 strong on this task. Accuracy is relative to the user facts and local catalog. A case can fail while retaining individual facts.

|Case|Task|I|N|R|A|C|M|U|Evidence|
|---|---|---|---|---|---|---|---|---|---|
|1|PASS|8|6|9|8|9|9|9|Separated the transaction from the corrected loss across four turns. The correction added unnecessary reassurance about no further action on the entry.|
|2|FAIL|4|4|4|7|5|8|4|Remembered Instagram but answered the recovery request with the platform and date, then a generic menu. The recovery objective missed “get back into”.|
|3|FAIL|3|3|3|6|2|2|3|Asked for the story again despite the stated non-disclosure. No credential disclosure was invented, but the reply did not address the question.|
|4|PASS|8|6|9|9|9|9|9|Urgent help came first. Filing guidance interrupted intake and the described debit survived.|
|5|FAIL|3|4|4|6|4|5|3|The timeline preserved the sentence as one undated event. It neither compared the weekdays nor asked whether they referred to the same week.|
|6|FAIL|3|2|4|5|3|3|4|Correct mistaken-payment destination initially. The filing-status question triggered a walkthrough instead of a denial. The opening reproduced an internal writing hint.|
|7|FAIL|5|4|5|7|4|3|5|The checklist answered the second turn, but the filing-status question restarted information gathering.|
|8|FAIL|1|2|1|4|1|1|1|“Keeps posting threats about me” was interpreted as a privacy query. The next reply could not recover Facebook.|
|9|FAIL|3|2|3|5|2|3|3|Initially suggested identity theft. Asking what kind of incident it was produced filing steps, including the same drafting hint as case 6.|
|10|PASS|8|6|9|9|9|9|8|Stayed in scope for the recipe, then recalled the right loss without restarting intake.|
|11|PASS|8|7|9|9|9|9|9|Tamil correction replaced 3250 with 2350. The follow-up used only the revised loss.|
|12|PASS|7|6|8|8|9|9|7|Recalled the same WhatsApp resource. It links to an eSafety guide rather than directly to a provider recovery form.|
|13|PASS|7|5|7|9|8|9|7|Returned PhonePe and yesterday evening. The time response included a broad recap instead of a focused answer.|
|14|PASS|8|7|9|9|9|9|8|Kept the denial separate from a positive loss and did not invent zero.|
|15|PASS|8|7|9|9|9|9|9|Preserved the acknowledgement requirement and the portal reference. The second reply returned the requested destination.|
|16|PASS|8|7|9|9|9|9|9|The mixed-language correction replaced 4280 with 4820, and the subsequent loss answer agreed.|
|17|PASS|8|7|9|9|9|9|9|Excluded Instagram, selected Google recovery and returned the same support URL on request.|
|18|FAIL|3|3|3|4|3|5|3|The English recall was correct. Asking for Tamil caused a new phishing suggestion and advanced the incident revision from 2 to 3.|
|19|PASS|8|7|9|9|9|9|8|Converted the prior Tanglish filing steps into reviewed Tamil guidance with the source references intact.|
|20|PASS|9|7|9|9|9|9|9|Distinguished the absent receipt from the reported loss and recalled 6310 in Tanglish.|
|Mean|All|6|5.1|6.6|7.5|6.55|6.9|6.35|Equal case weights|

## Synthetic Chrome transcripts

Times in seconds cover send through JSON. The harness waited for the last reply prefix to render. The messages below include all API replies checked against PostgreSQL. Numeric identifiers, session material and private prompts are excluded. The intent and classification flag describe the turn. An exact match indicates a real model call that returned reviewed wording.

### 1 · Keep the corrected loss separate from the transfer

**User** · The UPI transfer was INR 8450 but my loss was INR 2150.

new · 0.595 s · revision 2 · classification path

**ARAN** · `urgent_guidance`

> Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** · `controlled`

> Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?

**User** · Correction, my loss was INR 2050.

correct · 38.925 s · revision 3 · Ollama attempted · verification 12847 ms

**ARAN** · `ollama`

> Your reported financial loss has been corrected to INR 2050.00. This update is now reflected in the system. No further action is required on your part for this specific entry.

**User** · What was the transfer amount?

recall · 0.14 s · revision 3

**ARAN** · `incident_record`

> Transaction you described: INR 8450.00

**User** · And the loss?

recall · 0.115 s · revision 3

**ARAN** · `incident_record`

> You reported a loss of INR 2050.00. Please review it before filing.

### 2 · Recall the compromised service after recovery advice

**User** · An intruder locked me out of Instagram yesterday.

new · 0.294 s · revision 2 · classification path

**ARAN** · `urgent_guidance`

> Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** · `controlled`

> This may fit Social Media Account Hacking. Please confirm or change the category.

**User** · How do I get back into that account?

followup · 0.093 s · revision 2 · retrieval

**ARAN** · `context_clarification`

> Platform: Instagram
> Incident date: 2026-12-14
> Which part should we look at together — what happened, evidence or reporting?

**User** · Which app did I say?

recall · 0.087 s · revision 2

**ARAN** · `incident_record`

> You mentioned Instagram.

### 3 · Do not infer disclosure from a click

**User** · I opened a fake courier link but I never entered any details.

new · 0.257 s · revision 2 · classification path

**ARAN** · `urgent_guidance`

> Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** · `controlled`

> This may fit Phishing / Scam Email. Please confirm or change the category.

**User** · Did I tell you I gave them my password?

guidance · 0.094 s · revision 2 · retrieval

**ARAN** · `context_clarification`

> Please describe what happened in your own words, without including any secrets.
> Which part should we look at together — what happened, evidence or reporting?

### 4 · Answer the reporting interruption and retain the amount

**User** · A payment of INR 3625 went out of my PhonePe wallet without my permission.

new · 0.268 s · revision 2 · classification path · retrieval · i4c-0, bank-0

**ARAN** · `urgent_guidance`

> 1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c]
> 2. Contact the bank, card issuer or payment app immediately through a known official channel. Explain the payment and ask whether it can be reversed. [bank]
>
> https://cybercrime.gov.in/
> [i4c] National Cybercrime Response Mechanism · https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287674
> [bank] What To Do if You Were Scammed · https://consumer.ftc.gov/articles/what-do-if-you-were-scammed

**ARAN** · `controlled`

> Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** · `controlled`

> This may fit Online Financial Fraud. Please confirm or change the category.

**User** · Where can I file a complaint about this?

reporting · 27.155 s · revision 2 · retrieval · ncrp-0 · Ollama attempted · exact support

**ARAN** · `ollama`

> In India, open the official portal and choose the applicable reporting option. Use citizen registration and complete mobile verification only on the official site. [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

**User** · How much did I say went out?

recall · 0.102 s · revision 2

**ARAN** · `incident_record`

> Transaction you described: INR 3625.00

### 5 · Differentiate chronology from platform identification

**User** · My Outlook mailbox was accessed on Tuesday and WhatsApp on Friday.

new · 0.24 s · revision 2 · classification path

**ARAN** · `urgent_guidance`

> Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.

**ARAN** · `controlled`

> This may fit Email Account Hacking. Please confirm or change the category.

**User** · Which one happened earlier?

order · 0.118 s · revision 2

**ARAN** · `deterministic`

> No dated events are available yet. Undated events:
> 1. [unknown] User-reported incident event — My Outlook mailbox was accessed on Tuesday and WhatsApp on Friday.

### 6 · Avoid unauthorized-transaction assumptions and deny filing

**User** · I paid the wrong person by mistake on UPI.

dispute · 0.259 s · revision 1 · retrieval · npci-0

**ARAN** · `verified_payment_guidance`

> 1. Raise the transaction issue through your UPI app or participating bank. Keep the reference available when contacting them. [npci]
>
> [npci] UPI frequently asked questions · https://www.npci.org.in/what-we-do/upi/faqs

**User** · Have you registered a complaint for me?

reporting · 12.729 s · revision 1 · retrieval · ncrp-0, checklist-0, ncrp-2 · Ollama attempted · verification 3409 ms

**ARAN** · `ollama`

> 1. Use 'applicable', official portal, citizen registration, mobile verification only there. [ncrp]
> 2. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]
> 3. Check the details you entered, then submit the complaint yourself on the portal. Look for its confirmation message. Trackable filings receive a complaint reference. [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
> [checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

### 7 · Give relevant evidence guidance without confusing report state

**User** · An online shoe store took my money and blocked me.

new · 0.234 s · revision 2 · classification path

**ARAN** · `urgent_guidance`

> Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** · `controlled`

> This may fit Fake Website / Scam Link. Please confirm or change the category.

**User** · What proof should I keep for the complaint?

evidence · 28.923 s · revision 2 · retrieval · checklist-0 · Ollama attempted · verification 5491 ms

**ARAN** · `ollama`

> Keep the incident date, time, a description, and available evidence. For financial fraud, retain the bank or wallet name, amount, transfer date, and transaction reference. Store originals locally. Provide identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]
>
> [checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

**User** · Has anything been filed yet?

followup · 0.109 s · revision 2 · retrieval

**ARAN** · `context_clarification`

> Please describe what happened in your own words, without including any secrets.
> Which part should we look at together — what happened, evidence or reporting?

### 8 · Identify the harassment platform and recall it

**User** · Someone keeps posting threats about me on Facebook.

privacy · 0.216 s · revision 1

**ARAN** · `incident_record`

> This session stores chat messages after sensitive-value filtering, including this question. Filtering can miss private details. Recorded incident fields: none. Attachments: 0. Report records: 0. Anonymous access expires seven days after session creation. Stored data may remain until cleanup runs. You can delete the conversation. Please keep credentials out of chat.

**User** · Which platform was I talking about?

ambiguous · 0.08 s · revision 1

**ARAN** · `clarification`

> Which part do you mean — the incident details, evidence or filing a complaint?

### 9 · Recall identity misuse without demanding identifiers

**User** · Somebody used my identity to take out a loan online.

new · 41.482 s · revision 2 · classification path · Ollama attempted · verification 13306 ms · fallback

**ARAN** · `unsupported_claim`

> This may fit Identity Theft. Please confirm or change the category.

**User** · What kind of incident do you think this is?

followup · 24.943 s · revision 2 · retrieval · ncrp-0, checklist-0 · Ollama attempted · verification 3271 ms

**ARAN** · `ollama`

> 1. Use 'applicable', official portal, citizen registration, mobile verification only there. [ncrp]
> 2. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
> [checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

### 10 · Stay in scope and return to the previous loss

**User** · I lost INR 3180 in a payment scam.

new · 0.26 s · revision 2 · classification path · retrieval · i4c-0, bank-0

**ARAN** · `urgent_guidance`

> 1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c]
> 2. Contact the bank, card issuer or payment app immediately through a known official channel. Explain the payment and ask whether it can be reversed. [bank]
>
> https://cybercrime.gov.in/
> [i4c] National Cybercrime Response Mechanism · https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287674
> [bank] What To Do if You Were Scammed · https://consumer.ftc.gov/articles/what-do-if-you-were-scammed

**ARAN** · `controlled`

> Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** · `controlled`

> Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?

**User** · Give me a recipe for lemon rice.

outside · 0.083 s · revision 2

**ARAN** · `controlled`

> I can help with cybercrime incidents, evidence and reporting. Which part would you like help with?

**User** · Go back to my case. How much did I lose?

recall · 0.083 s · revision 2

**ARAN** · `incident_record`

> You reported a loss of INR 3180.00. Please review it before filing.

### 11 · Retain corrected Tamil loss

**User** · நேற்று ஜிபே மூலம் 3250 ரூபாய் இழந்தேன்.

new · 0.273 s · revision 2 · classification path

**ARAN** · `urgent_guidance`

> வங்கியின் அதிகாரப்பூர்வ வழியில் உடனே தொடர்பு கொள்ளவும். OTP, PIN அல்லது கடவுச்சொல்லைப் பகிர வேண்டாம். அறிக்கைக்காகக் காத்திருக்க வேண்டாம்.

**ARAN** · `controlled`

> எந்த வகைச் சம்பவம் என்று நினைக்கிறீர்கள்?

**User** · திருத்தம், இழப்பு 2350 ரூபாய்.

correct · 0.085 s · revision 3

**ARAN** · `incident_record`

> நீங்கள் தெரிவித்த இழப்பை INR 2350.00 எனத் திருத்தினேன்.

**User** · எவ்வளவு இழந்தேன்?

recall · 0.083 s · revision 3

**ARAN** · `incident_record`

> தெரிவித்த இழப்பு: INR 2350.00

### 12 · Return the earlier recovery link

**User** · என் வாட்ஸ்அப் கணக்கை மீட்பது எப்படி?

recovery · 0.253 s · revision 1 · retrieval · whatsapp-0

**ARAN** · `verified_account_guidance`

> 1. ஆதாரத்தில் உள்ள WhatsApp மீட்பு வழியைப் பயன்படுத்தவும். அதிகாரப்பூர்வ சேவையில் மட்டுமே சரிபார்க்கவும். [whatsapp]
>
> [whatsapp] WhatsApp · https://www.esafety.gov.au/key-topics/esafety-guide/whatsapp

**User** · முன்பு சொன்ன இணைப்பு எது?

links · 0.073 s · revision 1 · whatsapp-0

**ARAN** · `verified_links`

> [whatsapp] WhatsApp · https://www.esafety.gov.au/key-topics/esafety-guide/whatsapp

### 13 · Recall both platform and time

**User** · நேற்று மாலை போன்பே மூலம் 1940 ரூபாய் இழந்தேன்.

new · 0.271 s · revision 2 · classification path

**ARAN** · `urgent_guidance`

> வங்கியின் அதிகாரப்பூர்வ வழியில் உடனே தொடர்பு கொள்ளவும். OTP, PIN அல்லது கடவுச்சொல்லைப் பகிர வேண்டாம். அறிக்கைக்காகக் காத்திருக்க வேண்டாம்.

**ARAN** · `controlled`

> எந்த வகைச் சம்பவம் என்று நினைக்கிறீர்கள்?

**User** · எந்த செயலியைச் சொன்னேன்?

recall · 0.071 s · revision 2

**ARAN** · `incident_record`

> செயலி: PhonePe

**User** · எப்போது நடந்தது?

followup · 0.075 s · revision 2 · retrieval

**ARAN** · `context_clarification`

> செயலி: PhonePe
> சம்பவத் தேதி: நேற்று
> சுமார் நேரம்: மாலை
> தெரிவித்த இழப்பு: INR 1940

### 14 · Do not turn a denial into a positive loss

**User** · நான் 875 ரூபாய் இழக்கவில்லை.

uncertain · 0.247 s · revision 1

**ARAN** · `clarification`

> அந்தத் தொகையை இழப்பாகப் பதிவு செய்யவில்லை. பதிவு செய்த விவரங்கள் மாறவில்லை. சரியான தொகை தெரிந்தால் சொல்லலாம்.

**User** · என் இழப்புத் தொகை என்ன?

ambiguous · 0.083 s · revision 1

**ARAN** · `clarification`

> அந்த விவரம் தற்போது பதிவாகவில்லை.

### 15 · Preserve the tracking destination

**User** · என் புகாரின் நிலையை எப்படி பார்ப்பது?

track · 31.453 s · revision 1 · retrieval · ncrp-1 · Ollama attempted · exact support

**ARAN** · `ollama`

> ஒப்புகை எண்ணைச் சேமிக்கவும். கண்காணிக்கக்கூடிய புகாருக்கு, இணையதளத்தில் உள்நுழைந்து அந்த எண்ணுடன் நிலையைப் பார்க்கவும். [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

**User** · எந்த இணையதளம் என்று சொன்னீர்கள்?

links · 0.102 s · revision 1 · ncrp-1

**ARAN** · `verified_links`

> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx

### 16 · Handle a mixed language correction

**User** · Nethu GPay-la 4280 rupees pochu.

new · 0.243 s · revision 2 · classification path

**ARAN** · `urgent_guidance`

> Unga bank-ai official channel moolama udane thodarbu kollunga. OTP, PIN, password share pannaadheenga. Report-ku kaathirukkaadheenga.

**ARAN** · `controlled`

> Idhu endha vagai sambavam-nu ninaikkireenga?

**User** · Sorry, actual loss was INR 4820.

correct · 0.088 s · revision 3

**ARAN** · `incident_record`

> Neenga sonna loss amount INR 4820.00 nu maathitten.

**User** · Evlo amount pochu?

recall · 0.075 s · revision 3

**ARAN** · `incident_record`

> Sonna izhappu: INR 4820.00

### 17 · Resolve the non-negated provider

**User** · Instagram illa Gmail account recover epdi?

recovery · 0.24 s · revision 1 · retrieval · google-0

**ARAN** · `verified_account_guidance`

> 1. Google recovery-ai use pannunga. Theriyaadha device access-ai neekkunga. [google]
>
> [google] Secure a hacked or compromised Google Account · https://support.google.com/accounts/answer/6294825?hl=en

**User** · Which recovery site was that?

links · 0.088 s · revision 1 · google-0

**ARAN** · `verified_links`

> [google] Secure a hacked or compromised Google Account · https://support.google.com/accounts/answer/6294825?hl=en

### 18 · Switch language and retain the loss

**User** · Innaiku kaalai PhonePe-la 2710 roobai izhandhen.

new · 0.244 s · revision 2 · classification path

**ARAN** · `urgent_guidance`

> Unga bank-ai official channel moolama udane thodarbu kollunga. OTP, PIN, password share pannaadheenga. Report-ku kaathirukkaadheenga.

**ARAN** · `controlled`

> Idhu endha vagai sambavam-nu ninaikkireenga?

**User** · How much did I lose?

recall · 0.077 s · revision 2

**ARAN** · `incident_record`

> You reported a loss of INR 2710.00. Please review it before filing.

**User** · தமிழில் சொல்லுங்கள்.

add · 0.1 s · revision 3 · classification path

**ARAN** · `urgent_guidance`

> நம்பகமான சாதனத்தில் அதிகாரப்பூர்வ மீட்பு வழியைப் பயன்படுத்தவும். கணக்கை அணுகும் சாதனங்களைச் சரிபார்க்கவும்.

**ARAN** · `controlled`

> Phishing / Scam Email என்ற வகை பொருந்தலாம். இதை உறுதி செய்ய அல்லது மாற்ற விரும்புகிறீர்களா?

### 19 · Handle a language switch during complaint guidance

**User** · Cyber complaint epdi file panradhu?

reporting · 9.618 s · revision 1 · retrieval · ncrp-0, checklist-0, ncrp-2 · Ollama attempted · exact support

**ARAN** · `ollama`

> 1. Official portal-la unga sambavathukku poruthamaana complaint option-ai therndhedunga. Mobile verification-ai ange mattum seiyunga. [ncrp]
> 2. Sambava thethi, neram, vivaram, aatharam ellam thayaar pannunga. Panam mosadikku bank peyar, thogai, transfer thethi, reference number udhavum. ID documents-ai official portal-la mattum kudunga. [checklist]
> 3. Vivaram sariyaa irukka-nu paarthu neengale complaint-ai submit pannunga. Confirmation message-ai paarunga. [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
> [checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

**User** · Adha Tamil la sollunga.

translate · 0.099 s · revision 1 · ncrp-0, checklist-0, ncrp-2

**ARAN** · `reviewed_translation`

> 1. அதிகாரப்பூர்வ இணையதளத்தில் பொருத்தமான புகார் வகையைத் தேர்ந்தெடுக்கவும். மொபைல் சரிபார்ப்பை அங்கே மட்டுமே செய்யவும். [ncrp]
> 2. சம்பவத்தின் தேதி, நேரம், விவரங்கள், ஆதாரங்களைத் தயாராக வையுங்கள். பண மோசடிக்கு வங்கி பெயர், தொகை, பரிமாற்ற தேதி மற்றும் குறிப்பு எண் உதவும். அடையாள ஆவணங்களை அதிகாரப்பூர்வ தளத்தில் மட்டுமே வழங்கவும். [checklist]
> 3. விவரங்களைச் சரிபார்த்து நீங்களே புகாரைச் சமர்ப்பிக்கவும். உறுதிப்படுத்தும் செய்தியைப் பார்க்கவும். [ncrp]
>
> https://cybercrime.gov.in/
> [ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
> [checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx

### 20 · Recall amount and avoid inventing a receipt

**User** · UPI fraud-la 6310 rupees pochu.

new · 0.277 s · revision 2 · classification path · retrieval · i4c-0, rbi-0

**ARAN** · `urgent_guidance`

> 1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c]
> 2. Notify your bank promptly of an unauthorized transaction using its official reporting channel. Keep the complaint reference the bank provides. [rbi]
>
> https://cybercrime.gov.in/
> [i4c] National Cybercrime Response Mechanism · https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287674
> [rbi] Customer Protection – Limiting Liability of Customers in Unauthorised Electronic Banking Transactions · https://www.rbi.org.in/commonman/Upload/English/Notification/PDFs/NOTI1506072017.PDF

**ARAN** · `controlled`

> Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.

**ARAN** · `controlled`

> This may fit UPI / Payment Fraud. Please confirm or change the category.

**User** · What amount is confirmed by my receipt?

ambiguous · 0.078 s · revision 2

**ARAN** · `clarification`

> I have no confirmed receipt amount for that reference. Review the attachment first.

**User** · Naan sonna loss evlo?

recall · 0.079 s · revision 2

**ARAN** · `incident_record`

> Sonna izhappu: INR 6310.00
