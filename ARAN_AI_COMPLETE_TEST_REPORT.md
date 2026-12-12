# ARAN AI application audit through Phase 6.6

## Verdict on 12 December 2026

**Ready for a supervised local demonstration of intake, evidence review, retrieval and approved PDF export. Unattended multilingual or public use has not met the readiness bar.** The principal issue in the live conversation was the frequency with which local generation timed out or failed validation. The application retained the confirmed evidence and supplied controlled answers.

The application was built from the working tree, including the pre-existing uncommitted Phase 6.6 work. Chrome loaded the actual Compose frontend at localhost:5173 and observed a successful request to the incident API. The production-shaped backend health response reported database available. Alembic reported revision `20261210_0004`. Synthetic workflows, mutation tests and database constraint tests used disposable PostgreSQL 16 databases. The workstation's model weights and user database were excluded from training and destructive test operations.

## Counts and coverage

| Test population | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Backend pytest, including live PostgreSQL and OCR | 391 | 0 | 0 |
| Frontend Vitest | 25 | 0 | 0 |
| **Final automated suite total** | **416** | **0** | **0** |

Pytest took 142.74 s and emitted 26 deprecation warnings. TypeScript and the Vite production build passed. The first backend run on December 11 had 386 passes and one failing calendar-dependent PDF assertion. The final count includes four additional regression cases. Repeated runs, grouped browser journeys, model examples, and benchmarks are reported separately to avoid inflating the test count.

| Feature | Result | Evidence |
|---|---|---|
| Foundation, contracts and database | PASS | The live HTTP audit compared successful method/path pairs with OpenAPI. It exercised all 32 declared operations, including read, create, patch, confirm, approve, regenerate, download and delete. Both the versioned and unversioned health endpoints responded. |
| Anonymous sessions and persistence | PASS on exercised cases | Suite covers cross-owner and expired access, restart, rollback, concurrent writes, retries, stale revisions and deletion. A worksheet deletion regression now checks the separate review survives. |
| Browser intake and navigation | PASS on listed journeys | Chrome exercised all eight starter buttons, empty send, newline and Enter submission, sidebar collapse/expand, partial incident edit, draft regeneration, legacy worksheet editing and confirmation, conversation clearing, reload and deletion. The mobile Details control opened at 390 px. |
| Reporting and category routing | PASS on scripted cases | Eight Phase 5 browser groups passed, plus the separate routing regression. Consecutive reporting and evidence questions received cited answers while a category remained pending. The sequence then confirmed and corrected the category. |
| OCR and evidence | PASS on fixtures | Chrome uploaded a synthetic screenshot and a scanned receipt PDF, edited 4500 to 4200, confirmed the amount, and checked it after reload. Untrusted document text did not become a clickable external action. Four benchmark images had 13/13 matched word positions and seven correctly extracted fields, zero false positives and zero missed fields. |
| Consolidation, timeline and references | PASS on exercised cases | PostgreSQL and API tests cover revisions, stable evidence references, separate receipt and loss amounts, conflicts, uncertain dates, provenance and deletion. Browser chat returned confirmed INR 4200 with EVID-001. |
| Draft, review and export | PASS on exercised cases | Two real Chrome downloads followed a user edit and explicit approval. The pre-approval control was disabled. The title-only PATCH contained one narrative field and no incident facts. PDF tests cover concurrent exports and invalidation. |
| Visual PDF inspection | PASS for shaping and pagination in these files | Visually inspected all three English A4 pages and both Tamil A4 pages. The English file was 31,631 bytes and the Tamil file was 43,320 bytes. The edited title, Tamil vowel signs, table borders and approval block were visible without apparent clipping. The Tamil file recorded language ta and used Tamil narrative and advice. Static section headings, some status values and source titles remained English. |
| Browser coverage outside these cases | NOT TESTED exhaustively | Browser checks do not establish coverage of every error-only button, every conditional component state, every assistive technology or other browser engines. |

## Prototype-2

The checksum-checked deployed artifact loaded as prototype-2 with a scope threshold of 0.65 and family threshold of 0.70. The audit used 24 newly authored synthetic incident descriptions, one per family per language, plus six ordinary or authorized-payment controls. The script checks the incident strings against the local ML text corpus for exact overlap. The size supports inspection of examples, not a real-world accuracy estimate.

| Language | Forced correct | Forced macro-F1 | Suggested | Wrong suggestions | Median decision time |
|---|---:|---:|---:|---:|---:|
| English | 8/8 | 1.000 | 6/8 | 0 | 9.97 ms |
| Tamil | 8/8 | 1.000 | 8/8 | 0 | 10.61 ms |
| Tanglish | 7/8 | 0.833 | 7/8 | 0 | 9.96 ms |

Overall forced accuracy was 23/24 (95.8%). At the deployed thresholds, 21/24 incidents received a suggestion (87.5% coverage) and 0/6 controls received one. The Tanglish identity-theft example about a loan in someone else's name ranked as Other and was rejected. The English ticket debit and Outlook sent-mail descriptions also triggered abstention. The probe prints each family's actual prediction, accepted decision, method and available confidence.

## Qwen3 and conversation quality

The configured backend reached the host's Ollama runtime and its Qwen3 4B Instruct Q4_K_M model, digest prefix `0edcdef34593`. Three direct streaming CPU inferences completed.

| Request | Model load | Time to first token | Tokens/s | Total |
|---|---:|---:|---:|---:|
| English | 2.51 s | 4.07 s | 6.83 | 8.94 s |
| Tamil | 0.29 s | 5.80 s | 6.11 | 16.36 s |
| Tanglish | 0.30 s | 2.20 s | 5.58 | 10.31 s |

In the nine-turn Chrome chat, five turns attempted generative composition. Three reached the 45 s deadline, one failed the Tanglish language check and one omitted a required question. **Five of five attempted generations fell back in this conversation.** Four turns used intentional controlled paths for urgent help, confirmed evidence, an unrelated question and an instruction override. Median latency across these nine turns was 22.85 s. Urgent UPI advice took 1.59 s. One host sample during inference showed 321% CPU and 3,250,196 KiB RSS for the runner. This was a point measurement during concurrent checks.

The user-visible replies addressed filing, evidence preparation and tracking, retained the pending question and later returned the confirmed receipt value. The language fallback supplied Tamil and Tanglish text when generation failed. This conversation does not demonstrate fluent model-authored dialogue. The provider spends a shared time budget on generation and, for paraphrases, a second support check. Output that loses a question or fails the language check is rejected. No inference thresholds or safety checks were relaxed.

## Retrieval, citations and performance

A separate 16-turn Chrome context test passed, including a three-point summary, complaint tracking, Tamil and Tanglish follow-ups, and recall of a corrected INR 4500 loss. Qwen supplied two validated replies about tracking in 25.41 s and 36.86 s. Three generations timed out and two omitted the pending question. The remaining nine turns used controlled paths. The Tanglish check now recognizes the reviewed tracking translation and verifies the acknowledgement reference and source citation. Across the two browser conversations, 2 of 12 attempted generations reached the user.

All 18 labelled synthetic queries ranked the expected publisher first and within the top three. Median database retrieval time was 6.21 ms. Fresh ingestion took 224.61 ms and populated 15 sources and 17 sections. Six live messages in deterministic mode took 58.85 ms median. The four-image OCR benchmark took 911.22 ms median end to end. Benchmark children consumed 5.77 CPU-seconds with a maximum reported RSS of 92,440 KiB.

Primary-source verification has a narrower result than retrieval ranking. The tested Gmail account-recovery response corresponds to Google's instructions to recover access and review security events and devices. A fresh GET probe of the 15 citation URLs returned nine HTTP 200 responses, one redirect, three HTTP 403 responses and two timeouts. HEAD and GET differed on several sites. The audit did not independently reconfirm every procedural statement or expiry date. [Google account recovery guidance](https://support.google.com/accounts/answer/6294825?hl=en)

## Security findings and repairs

- **Late replies could appear in the wrong visible conversation within one session.** Chrome delayed delivery of a real message response until the second conversation had loaded, then observed the first conversation’s citation there. React reused the mounted chat component across route changes. The chat is now keyed by incident ID. The same delayed-response check passed, the second history remained empty, and the navigation and partial-edit journey passed after the change.

- **Worksheet deletion could remove a separate review.** The legacy delete query matched every report-generation row for an incident. A new regression reproduced a subsequent 404. Deletion now includes the worksheet generator version. The same review remained accessible in the final HTTP workflow.
- **PDF approval integrity and authorization.** The exporter now recomputes the approved content fingerprint and rechecks the active session after rendering. PDF links require a permitted HTTPS host. The resource-fetch error omits the supplied URL. Tests cover altered content, forbidden schemes or hosts, cross-session reads, expiration, stale reports and sensitive content.
- **Edits could silently rewrite unrelated facts.** The report editor sent all displayed fields even for a title change. The incident editor also required unknown fields, including the incident date, before accepting a platform correction. Both forms now send changed fields only. Chrome verified their actual PATCH bodies.
- **Output fidelity.** Export now prints the approved title, groups the approval details on one page and deduplicates repeated source URLs in the PDF. Standalone language preference now persists in deterministic mode. The mobile Details button has an accessible name.
- **Reproducibility.** The dependency lock includes the PDF engine. The filename regression now checks the exact date from the approved snapshot and the report ID. A browser assertion now compares rendered headings with visible text after Markdown formatting.
- Existing automated checks exercised SQL-like input as data, script markup, direct and document-borne instruction overrides, synthetic secret redaction, origin restrictions, upload validation, storage isolation and PDF escaping. Results apply to the tested values. Regex redaction and generated-text validation have incomplete coverage of arbitrary input. Docker Compose publishes database and API ports on all host interfaces by default. Public deployment requires a separate security assessment.

## Running and reproducing

The workstation startup procedure and actual URLs are in the [root README](README.md#run-locally-on-the-existing-ubuntu-workstation). For testing, supply an isolated migrated database, a local API-mode frontend and a test backend using the same schema. Use separate databases for pytest and browser fixtures. OCR requires Tesseract with English and Tamil language data. Browser checks use Playwright, Chrome and Pillow.

```bash
cd backend
DATABASE_URL="$TEST_DATABASE_URL" .venv/bin/alembic upgrade head
.venv/bin/python -m pytest -o addopts='' -q
.venv/bin/python -m checks.classifier_audit
ARAN_VERIFY_API=http://127.0.0.1:38614 .venv/bin/python -m checks.api_audit
ARAN_VERIFY_API=http://127.0.0.1:38614 .venv/bin/python -m checks.phase5_metrics
cd ../frontend
npm test
npm run build
```

The browser scripts in `backend/checks/` accept `ARAN_VERIFY_UI`. The report download check additionally uses `ARAN_VERIFY_OUTPUT` for synthetic files. `local_inference.py` accepts `OLLAMA_URL`. No model retraining, automatic complaint submission or Phase 6.7 work was performed.
