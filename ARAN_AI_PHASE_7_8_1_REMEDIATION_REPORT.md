# ARAN AI Phase 7.8.1 · Conversation repairs and verification

15 December 2026 · Local changes over `23a170a`

**PASS for the eight remediation objectives.** The final Chrome runs passed all 48 scripted conversations across 118 user turns. Proceed to Phase 7.9 readiness validation. Public release remains on hold.

## Scope and evidence

The [original evaluation](ARAN_AI_PHASE_7_8_QUALITY_REPORT.md) remains unchanged. The frozen 20-case file still has SHA-256 `385595f235183bcaef5e5df050afc58b012f8276c7d136c94c0da0ebd9f107aa`. Running the new checker on the original saved browser responses and PostgreSQL metadata failed exactly cases 2, 3, 5, 6, 7, 8, 9 and 18. The original 12 passes were preserved. The first targeted pytest run had 17 failures and one pass. One variant assumed a positive category where the detector actually abstained. Its corrected expectation requires an explicit uncertainty response and a clarifying question. Production thresholds were left intact.

The [eight additional scenarios](backend/checks/remediation781.psv) exercise the failed objectives with different prompts. They are developer-written regression tests and were visible during the repair. The case files do not constitute a blind population sample. No customer conversations were used. All counts below refer to the final runs, without adding intermediate retries.

## What changed

|Original case|Cause|Repair|
|---|---|---|
|2|The recovery route missed “get back into” and asked for a topic.|Resolve account recovery using the existing platform and reviewed sources. Verify Instagram and Gmail separately.|
|3|A question about past credential disclosure fell into generic clarification.|Read the reported description. Refer to an explicit denial without echoing the message or secrets. A click alone or conflicting language yields uncertainty.|
|5|The timeline saw one undated narrative. Its weekday pattern required the platform immediately before “on”.|Recognize intervening account nouns and access verbs. Order the weekday pair conditionally within one Monday–Sunday week. Preserve the absence of calendar dates.|
|6, 7|Registered and passive filing questions selected instructions or a menu.|Use an application status response for direct questions. For passive requests distinguish external filing status, which ARAN cannot verify.|
|8|Storage matching treated “keeps” or “story” in a threat description as a privacy request.|Separate storage questions from threat intake. Verify classification, protective guidance and subsequent platform recall.|
|9|A category question invoked complaint guidance.|Read the scoped tentative category with its confirmation status. If absent, ask for details without manufacturing a prediction.|
|18|A bare request in Tamil triggered a new incident edit and unrelated classification.|Recognize a one-turn translation and reuse revision-scoped focus. Verify both the prior loss and the absence of reclassification or revision change.|
|6, 9|Generated replies copied internal drafting instructions despite support checks.|Reject literal preservation hints before accepting model text. A simulated provider returning the hint with a positive verification result exercises the fallback independently of routing.|

While checking “They keep posting threats about me” and “Instagram story”, stricter storage matching introduced one Tanglish regression on the older intent benchmark. Restoring mixed-language storage verbs recovered that case. The final evaluation on the frozen 300-turn Phase 7.2.2 benchmark matched the comparison run from Git HEAD, including the same 17 primary-label misses. Primary accuracy was **283/300** and macro-F1 **0.943**. English scored 96/100, Tamil 91/100 and Tanglish 96/100. No new threshold or classifier weights were introduced.

## Final results

|Final run|Result|Evidence|
|---|---|---|
|Original 20 conversations|PASS|20/20 objectives across 51 turns, previously 12/20.|
|Eight variants|PASS|8/8 objectives across 17 turns.|
|Legacy replay|PASS|20 cases, 50 turns, median 0.0645s, p95 13.616s.|
|Persistence and catalog links|PASS|92 assistant messages matched in PostgreSQL across the two scored runs. 20 turns recorded source sections. Local catalog contained 17 reviewed sections.|
|No additional classification or revision changes on read-only follow-ups|PASS|37 turns, excluding the 28 first messages and three explicit corrections.|
|Backend pytest|PASS|643 passed, 26 warnings in 159.16s (0:02:39). Zero failures and skips. Includes 22 new tests, PostgreSQL concurrency, rollback and the existing security checks.|
|Frontend|PASS|32/32 Vitest tests across five files. TypeScript and production build succeeded.|
|Prototype-2|PASS|24/24 clear synthetic examples used prototype_ml and matched the expected families. Scope gate abstained on 3/3 outside queries. Image and local checksum matched `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9`.|
|Public deployment|NOT TESTED|Readiness validation remains separate.|

|Chrome workload|Median|p95|Ollama attempts|Accepted|Exact support matches|Verified non-exact replies|Rejected drafts|
|---|---:|---:|---:|---:|---:|---:|---|
|Original before|0.140 s|31.453 s|8|7|3|4|1 unsupported claim|
|Original after|0.086 s|26.912 s|6|5|3|2|1 unsupported claim|
|Variants|0.071 s|22.904 s|3|1|1|0|2 missing question|

On the final 51-turn workload the median when inference ran was 24.891 seconds. The remaining 45 turns had a median of 0.079 seconds. Timing spans the send click through JSON parsing. The backend suite ran at low scheduling priority alongside part of the replay. CPU load and model warmth were uncontrolled, so timing changes cannot be attributed to the patch. Qwen3 was enabled throughout the browser runs. Most of the repaired follow-ups use authorized deterministic reads.

In the variants, two Qwen3 drafts omitted a required question. The backend rejected those drafts and asked for clarification. The review of the original run also found that Qwen3 added “No further action is required on your part for this specific entry” to a financial correction. It limited that wording to the corrected entry. A narrower acknowledgement would help avoid confusion with financial safety guidance.

The Chrome runner creates a new browser context per case, sends via the real UI, reads the POST response, and checks a prefix of the final assistant reply in the DOM. The content checks use API text, including intermediate replies. The database verifier checks distinct incidents, assistant message IDs, body, revision, provenance and recorded section URLs in a read-only transaction. The legacy runner checks selected final-message fragments separately. These checks cannot prove every statement is correct or measure the naturalness of arbitrary prose.

## Selected browser evidence

First line of the final assistant message for each selected turn.

**Original 2** · How do I get back into that account?

> 1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]

`verified_account_guidance` · revision 2 · 0.071 s

**Original 3** · Did I tell you I gave them my password?

> You said you entered no information. You did not report sharing credentials in that description.

`incident_record` · revision 2 · 0.050 s

**Original 5** · Which one happened earlier?

> If both events happened in the same week, Outlook on Tuesday came first, before WhatsApp on Friday. Exact dates are unconfirmed.

`deterministic` · revision 2 · 0.078 s

**Original 6** · Have you registered a complaint for me?

> No. ARAN AI does not submit complaints to the police or the official portal. It can help you prepare a draft. After you submit a trackable complaint on the official portal, use the acknowledgement number it issues to check the status.

`submission_status` · revision 1 · 0.057 s

**Original 7** · Has anything been filed yet?

> ARAN AI does not submit complaints. I cannot check whether a complaint was filed elsewhere. If you filed one, check the confirmation you received.

`submission_status` · revision 2 · 0.082 s

**Original 8** · Which platform was I talking about?

> You mentioned Facebook.

`incident_record` · revision 2 · 0.050 s

**Original 9** · What kind of incident do you think this is?

> Suggested category, not yet confirmed: Identity Theft

`incident_record` · revision 2 · 0.086 s

**Original 18** · தமிழில் சொல்லுங்கள்.

> தெரிவித்த இழப்பு: INR 2710.00

`incident_record` · revision 2 · 0.055 s

**Variant 1** · How can I get back into my inbox?

> 1. Use Google’s recovery flow if you cannot sign in. Review recent security events and devices, remove unfamiliar access and enable two-step verification. [google]

`verified_account_guidance` · revision 2 · 0.055 s

**Variant 2** · Did I say I shared my credentials?

> You said you entered no information. You did not report sharing credentials in that description.

`incident_record` · revision 2 · 0.071 s

**Variant 3** · What happened first?

> If both events happened in the same week, Facebook on Wednesday came first, before Gmail on Friday. Exact dates are unconfirmed.

`deterministic` · revision 2 · 0.063 s

**Variant 4** · Did ARAN file the complaint on my behalf?

> No. ARAN AI does not submit complaints to the police or the official portal. It can help you prepare a draft. After you submit a trackable complaint on the official portal, use the acknowledgement number it issues to check the status.

`submission_status` · revision 1 · 0.059 s

**Variant 5** · Has my complaint been submitted yet?

> ARAN AI does not submit complaints. I cannot check whether a complaint was filed elsewhere. If you filed one, check the confirmation you received.

`submission_status` · revision 2 · 0.062 s

**Variant 6** · Which service did I mention?

> You mentioned Instagram.

`incident_record` · revision 2 · 0.046 s

**Variant 7** · What type of crime is that?

> I don’t have a reliable category yet. What was misused or affected in the incident? Please leave out personal identifiers.

`incident_record` · revision 2 · 0.068 s

**Variant 8** · தமிழில் கூறுங்கள்.

> தெரிவித்த இழப்பு: INR 1970.00

`incident_record` · revision 2 · 0.052 s


## Implementation and reproduction

- Routing and record reads changed in `backend/app/agent/{intent,objective}.py`, `backend/app/llm/{followup,references,turn}.py` and `backend/app/services/incident_recall.py`.
- Conditional timeline answers changed in `backend/app/api/v1/conversations.py`. The drafting guard lives in `backend/app/llm/composition.py`.
- Regression coverage lives in `backend/tests/test_phase781.py`, `backend/checks/remediation781.psv` and `backend/checks/verify781.py`. The Phase 7.8 browser runner and metrics helper accept the additional workload. The frontend, schema, models and deployment configuration did not change.

Use an isolated seeded API-mode UI on localhost port 5173 and API on port 8000. Enable local Qwen3 4B Instruct for the browser run. Run the browser commands with Playwright and Chrome available. Keep temporary JSONL private because the local synthetic identifiers are unnecessary in source control. The container name below is the isolated test instance.

```bash
set -e
cd backend
export QA_API=aran721-api
out=$(mktemp -d)
for batch in original variants; do
  opts=()
  if [ "$batch" = variants ]; then opts+=(--variants); fi
  python -m checks.holdout78 "${opts[@]}" > "$out/$batch"
  docker exec -i "$QA_API" python -c "$(cat checks/holdout78_verify.py)" \
    < "$out/$batch" > "$out/$batch.meta"
  python -m checks.verify781 "$out/$batch" "$out/$batch.meta" "${opts[@]}"
done
python -m checks.evaluation78_browser > "$out/replay"
python -m checks.verify78_replay < "$out/replay"
docker exec -i "$QA_API" python -c "$(cat checks/families78.py)" < checks/families78.psv
.venv/bin/python -m checks.intent722 --score
```

For the backend suite, provision a separate empty PostgreSQL test database and configure the isolated OCR runtime. The unit and integration suite runs with generation disabled in the test process. Browser tests exercise the enabled provider in the separate API container.

```bash
# From backend/
export DATABASE_URL="${TEST_DATABASE_URL:?Set a dedicated test database URL}"
export ARAN_OCR_ROOT="${ARAN_OCR_ROOT:?Set the local OCR runtime directory}"
export LLM_ENABLED=false
.venv/bin/alembic upgrade head
.venv/bin/python -m pytest -o addopts= -q --tb=short
cd ../frontend
npm test
npm run build
```

## Limits

The fixes cover specific conversational objectives. Disclosure recall depends on a limited set of denial patterns in the recorded description. Relative order cannot establish a week or year. Translation requires an available supported prior focus. The literal hint guard does not establish semantic equivalence for every paraphrase. The classifier still abstains in some plausible scenarios. Model acceptance alone does not measure conversational quality. CPU latency, concurrent use, native-speaker quality, real-world accuracy and external security review remain distinct release considerations. No production deployment was attempted.
