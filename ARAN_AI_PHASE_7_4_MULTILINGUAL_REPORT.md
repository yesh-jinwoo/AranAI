# Phase 7.4 · Multilingual conversation checks

14 December 2026

## Scope

The Phase 7.3 handoff identified a correct amount returned in the wrong language. Phase 7.4 addresses recognition, intake, short follow-ups and controlled responses. This is a synthetic engineering evaluation. No native reviewer or additional training data was available.

- The language resolver recognizes more colloquial Tamil spellings in Latin script and distinguishes an explicit translation from a lasting preference. A request to translate a focused field renders the live fact, without adding it to the report again.
- A localized extractor handles explicit Tamil and Tanglish loss constructions, common platform aliases and simple relative dates and times. It preserves the original sanitized message. It stores relative dates as relative information, with no invented calendar date. Display labels translate known day and time values.
- Pending intake and category questions use the existing localization table even without a generator. Explicit financial loss can trigger the existing protective reminder without waiting for category confirmation. The localized bank reminder retains the credential warning.
- In the first targeted run two malformed values reached the older pending-answer parser after rejection by the localized extractor. The handler now stops that second parse for localized loss expressions.

## Observations

|Synthetic prompt or sequence|Before|After|
|---|---|---|
|Loss evlo? after 5000 debit|You reported a loss of INR 5000.00.|Sonna izhappu: INR 5000.00|
|நேற்று மாலை ஜிபே மூலம் ரூ. 3,450 இழந்தேன். → இழப்பு எவ்வளவு?|அந்த விவரம் தற்போது பதிவாகவில்லை.|தெரிவித்த இழப்பு: INR 3450.00|
|Nethu kaalai GPay-la 2450 roobai izhandhen. → Enna neram sonnen?|Seyali: Google Pay|Sumaar neram: kaalai|
|Say it in English after Tamil loss recall|Returned to the category question|Returned the current loss in English, then resumed Tamil|

The paired TestClient runs used seeded, isolated SQLite databases with Ollama disabled. The browser used a separate local Docker Compose project, PostgreSQL, Chrome and the real message endpoint with Ollama available. Both browser scenarios were deterministic. All 17 turns passed the expected and excluded text checks. No Qwen3 quality claim follows from them. The earlier Phase 7.2 challenge remained at 283/300, macro F1 0.943. That score measures objective recognition, not translation accuracy.

## Verification and scope limits

Run the backend suite with an isolated TEST_DATABASE_URL, existing OCR runtime and migrated schema. From backend run `python -m pytest tests/test_phase74.py`, `python -m checks.intent722 --score`, and, against a separate local API stack, `python -m checks.multilingual74_browser` in a Playwright environment. The frontend passed 26 Vitest tests, TypeScript and Vite production build. See the project context for the combined regression result.

Spelling variants, code switching, complex negation, multiple events, and legal or free-form translation remain limited. No changes to model weights, decision thresholds, public APIs or database schema.
