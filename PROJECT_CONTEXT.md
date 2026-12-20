# ARAN AI — Project Context

## Isolated deployment candidate · 20 December 2026

[Rehearsal results](ARAN_AI_RELEASE_REHEARSAL.md) and [runbook](ops/RELEASE.md) cover a separate loopback TLS stack with a restricted runtime role, one-shot migrations, PostgreSQL recovery, Chrome, Qwen3, OCR, report and throttling checks. Regression suites passed 678 backend and 47 frontend tests. The earlier timeout and failed immediate post-burst pair remain documented. No public launch or model changes.

## Browser verification and worksheet export · 20 December 2026

Chrome passed stale print rejection, explicit selection, persistence after reload and renewed confirmation checks on synthetic incidents. A second incident edit during comparison previously left the first tab showing obsolete values. On HTTP 409 the client now fetches the latest comparison and resets choices without retrying the write. Active text edits instead stay in the form with a warning. They do not survive closing or reloading.

A4 print spacing and page breaks reduced the short English and Tamil samples from two pages to one each and the long synthetic narrative from three pages to two. Poppler page images were inspected. All 120 repeated test phrases remained present. The test intercepts the OS print dialog and uses Chrome PDF rendering with print CSS. It verifies an empty native draft print, excludes a synthetic private marker and checks the Tamil font. It does not test a physical printer or translate the worksheet labels.

The sequential check in `ops/check-worksheet.sh` passed including 47 frontend tests, TypeScript and browser runs against the rebuilt local demo. The production build passed separately. Backend application code was unchanged in this round. The preceding backend run passed 678 tests.

## Report revision review · 20 December 2026

The legacy worksheet at `/api/v1/incidents/{id}/report` used to accept confirmation after the incident changed. The existing GET and generation responses now provide a comparison when stale. PATCH accepts either manual edits or an explicit selection for every difference with both revision and source version. The server builds the update from authorized records while holding the incident lock. It refreshes attachment references, preserves selected draft values and their provenance, and requires renewed confirmation. Outdated edits, partial selections and stale confirmations return 409. The review dialog checks freshness before copying and printing. The separate structured report lifecycle is unchanged.

The local API test against PostgreSQL kept a manual narrative and took a newer platform, verified the saved draft on reload and rejected the previous revision. Tests used synthetic records. Backend 678 passed with 26 deprecation warnings. Frontend 45 passed and the production build succeeded. The new comparison UI was exercised in component tests, without a separate browser replay. No migration, automatic rewrite of existing drafts or public rollout.

## Report worksheet repair · 20 December 2026

The intake engine no longer locks a short unclassified Latin token into the narrative. The worksheet uses direct replies for matching date and platform values and distinguishes explicitly reported absence of actions from missing details. Parsed details remain suggestions. A category already in the reporter account no longer appears as an unconfirmed assessment. Existing snapshots require explicit edits. No automatic backfill or approval.

A synthetic live API replay with PostgreSQL and Ollama enabled verified the saved draft after retrieval. The browser review also retained explicit edits after reopening. Backend 676 passed with 26 deprecation warnings, frontend 43 passed, production frontend build passed. This check covers the worksheet and draft review, not a new PDF export.

## Financial correction latency · 20 December 2026

Standalone loss corrections now acknowledge the validated amount directly. [Chrome replay and regression evidence](ARAN_AI_CONTEXT_REPAIR.md#follow-up--financial-correction-latency) show 38.761 s before and 0.097 s after on the matched correction. Median latency over five post-change corrections was 0.082 s. A separate generated filing answer took 30.499 s. Backend 675 passed, frontend 42 passed, TypeScript passed.

## Conversation repair · 20 December 2026

[Browser transcripts and limitations](ARAN_AI_CONTEXT_REPAIR.md) cover corrected loss recall, hypothetical debits, Tamil service and source references, denial handling and refund limits. Original prompts improved from 7/14 to 14/14. Eleven additional checks passed. PostgreSQL matched all 33 replies. Qwen3 was accepted on two of three attempts. Backend 672 passed, frontend 42 passed, TypeScript passed. Local synthetic demo only.

## Voice typing · Local demo · 20 December 2026

Run `bash ops/start-demo.sh` from the project root and open [ARAN AI](http://localhost:5173). Select **Speak**, allow the microphone, press **Stop**, review the draft and send it. Audio is processed in the browser. English voice typing passed a small synthetic smoke test. Tamil is experimental and failed the tested synthetic sentence. The demo uses an isolated database and API port 18000. Public release remains on hold.

[Setup, model sources, limitations and tests](ARAN_AI_VOICE_DEMO.md) cover 660 backend passes, 42 frontend passes, a production frontend build and the real Chrome voice workflow. Run `npm --prefix frontend run voice:setup` before a fresh build to provision the ignored speech files.

## Phase 7.9 · Local deployment rehearsal · 15 December 2026

[Readiness results, HTTPS setup and recovery drills](ARAN_AI_PHASE_7_9_READINESS_REPORT.md). Local verification passed with 660 backend and 32 frontend tests, the production build, Chrome over loopback TLS, real Ollama inference, an outage fallback and two PostgreSQL restore drills. The new operator command is `python -m app.readiness` inside the QA backend. It intentionally fails in development mode. Public deployment remains on hold. Normal local development still uses the existing Compose configuration.

## Phase 7.8.1 · Conversation repairs · 15 December 2026

[Final browser evidence and reproduction commands](ARAN_AI_PHASE_7_8_1_REMEDIATION_REPORT.md). All eight previously failed objectives now pass. The final local run covered 20 original conversations, eight variants and 20 legacy replays. The backend passed 643 tests and the frontend passed 32, TypeScript and the build. Read-only follow-ups preserved incident revisions across the scored cases. The older intent benchmark still has 17 misses in 300 turns. Proceed to Phase 7.9 validation. Public deployment remains on hold.

## Phase 7.8 · Conversational quality evaluation · 15 December 2026

**Release hold.** [Fresh case scores, transcripts and diagnostics](ARAN_AI_PHASE_7_8_QUALITY_REPORT.md) cover revision `23a170a`. All 20 legacy browser cases passed their fragment checks, while 12 of 20 additional conversations met their full objectives. A request for Tamil changed an incident revision and introduced an unrelated tentative category. A Facebook threat report was routed to privacy information. These were the pre-repair results. See Phase 7.8.1 above for the retest.

## Phase 7.7 · Local AI security checks · 15 December 2026

[Security report and reproduction steps](ARAN_AI_PHASE_7_7_SECURITY_REPORT.md). The backend screens instruction changes across chat, history and report prompts, checks model JSON before using it, and narrows evidence descriptions to revalidated fields. The existing composer warns about additional multilingual credential patterns. The backend remains responsible for privacy and authorization.

The isolated suite passed 621 backend tests including 54 Phase 7.7 checks, plus 32 frontend tests, TypeScript and the production build. Chrome verified multilingual filtering, four blocked credential examples, live Qwen3 tracking guidance, owner history and cross-session denial. These results cover the tested local cases. Public deployment remains on hold.

## Phase 7.6 · Local inference retest · 15 December 2026

See the [paired browser comparison and reproduction steps](ARAN_AI_PHASE_7_6_INFERENCE_REPORT.md). The three sequential Chrome requests had a median response time of 22.101 seconds, down from 28.732 seconds in the same workload. This is a small local measurement. The 585 backend and 26 frontend tests passed, as did TypeScript and the production build.

Qwen3 drafts the filing instruction while the backend preserves the remaining reviewed steps. The verifier can reuse the source prefix. One additional request per inference slot may wait for up to 60% of its remaining budget, capped at 27 seconds. A saturated queue still returns reviewed guidance. Urgent safety messages bypass this queue. Accepted generation can match source text exactly. See the report for the distinction between generated wording and exact matches. Public deployment remains on hold.

## Phase 7.4–7.9 · Local verification · 15 December 2026

**Local regression checks passed. Public deployment remains on hold.** The earlier run passed 580 backend tests and 26 frontend tests, TypeScript and the production build. Chrome completed all 20 previously used synthetic scenarios. The 50 user turns matched their stored replies in PostgreSQL. One of four Qwen3 attempts was accepted. The remaining 46 turns used deterministic paths. These are developer regression results, not an independent estimate of real-world quality.

- [Multilingual intake and recall](ARAN_AI_PHASE_7_4_MULTILINGUAL_REPORT.md) covers Tamil and Tanglish amounts, relative time, language preferences and corrections.
- [Retrieval, inference, security and release checks](ARAN_AI_PHASE_7_5_TO_7_9_REPORT.md) documents the PostgreSQL lookup, bounded Ollama waiting, privacy checks and remaining blockers.
- [Original browser assessment and post-fix replay](ARAN_AI_PHASE_7_8_BROWSER_TRANSCRIPTS.md) separates the initial failures from the retest and explains the generation labels.

The current message path keeps authorization, privacy, evidence confirmation, incident changes, approval and exports in backend code. Reference resolution can use a value-free denial marker for the current revision. An explicit denial does not set zero loss. Prior citations are resolved only against reviewed records. Generation and verification share one deadline. The provider records queue time and the retrieval service records lookup time. The prototype-2 checksum, public endpoints and database schema remain unchanged. No migration beyond 20261212_0005 is needed.

The backend Dockerfile now replaces its startup shell with Uvicorn after migrations and knowledge synchronization. The previous stop timed out at 30 seconds. Two rebuilt-image start, health and shutdown cycles exited cleanly in under one second per stop.

The duplicate reporting and safety wording, long inference tail and rejection rate remain open. The first browser timeout on a Tamil denial did not recur after adding a deterministic response. Its transport cause is still unknown. A fresh independent multilingual evaluation and production operations validation are outstanding. Earlier sections below are dated milestones.

## Phase 7.3 · Conversation memory and reference resolution · 14 December 2026

ARAN distinguishes reported losses, described transactions and confirmed receipt amounts. Ask “What was the transaction amount?” and then “And the other amount?” to switch between two distinct figures. When several values fit, the assistant asks which one you mean. Read-only turns preserve report approval. Material corrections invalidate stale approval.

The [memory report](ARAN_AI_PHASE_7_3_MEMORY_REPORT.md) covers the implementation, before-and-after responses, verification and remaining limitations. The final run passed 515 backend tests, 26 frontend tests, TypeScript checks and the production build. Chrome verified 19 turns across three isolated conversations. The reporting turn fell back to reviewed guidance after generation validation. A Tanglish recall returned the right amount in English. No schema or model changes.

The message endpoint resolves references against current incident facts and live confirmed evidence after authorization. Assistant metadata records revision and controlled focus identifiers. Explicit callbacks can look beyond the prompt window for a monetary focus or a verified website. Old focus metadata cannot authorize edits. New regression checks live in `backend/tests/test_phase73.py` and `backend/checks/intent73_browser.py`. The Phase 7.2 handoff below is historical.

## Phase 7.2 · Accepted for the Phase 7.3 handoff · 13 December 2026

The [final routing report](ARAN_AI_PHASE_7_2_COMPLETION.md) and [paired evaluation](ARAN_AI_INTENT_EVALUATION.md) supersede earlier acceptance decisions. All specified intent targets passed on a new 300-turn synthetic challenge. Primary accuracy 94.33%, macro F1 0.943, context 93.85%, ambiguity 95.24%, English 96%, Tamil 91%, Tanglish 96%. This is a development benchmark with 17 primary misses and no independent native review.


The read-only router separates unresolved references, action modality, financial targets and report commands from prototype-2 classification. Owner-scoped services verify writes. The isolated Docker and Chrome run covered 21 sessions and 51 turns. All 504 backend and 26 frontend tests passed. The final PostgreSQL state replay matched 111/111 after an extractor correction. Qwen3 still fell back on 4/4 requests in that browser workload. Do not infer production readiness. Phase 7.3 has not started.

## Historical record before the final remediation

## Phase 7.2.1 · 13 December 2026 · Hold Phase 7.3

See the [remediation report](ARAN_AI_PHASE_7_2_1_REMEDIATION_REPORT.md). Read-only intent recognition now considers Tamil and Tanglish action status, references to previously cited guidance, competing monetary targets and mixed requests. Existing server-side validation controls writes. A separate extractor check prevents ongoing Tamil actions from becoming completed steps and conflicting draft commands require clarification. No schema, prototype-2, threshold or Qwen3 change.

Original baseline reproduced at 189/240. All 240 inspected historical cases now match on primary intent. The frozen 300-case synthetic challenge scored 265/300, macro F1 0.853, contextual 185/201, ambiguity 18/30, multi-intent F1 0.949, English 91%, Tamil 85%, Tanglish 89%. Primary and ambiguity targets remain unmet. Use new independently reviewed data for future acceptance. The persisted-state challenge passed 112/114 checks. A reported police call and a corrected loss were missed. Report review and ambiguous requests need further remediation.

Docker Desktop verification succeeded with an isolated Compose project, PostgreSQL 16, real Chrome and local Ollama. Both the 47-turn run and final 51-turn run accepted 0/4 provider attempts each. Final Chrome replies matched stored messages in 21 sessions. The automated suite passed 467 pytest and 26 Vitest checks plus TypeScript and the production build. This evidence does not establish conversational or generative reliability. Earlier entries are historical.

## Phase 7.2 · 13 December 2026 · Partial, hold acceptance

The [intent report](ARAN_AI_PHASE_7_2_INTENT_REPORT.md) documents the current owner-checked orchestration, diagnostics, synthetic Chrome transcripts and limitations. Use the top-level [README startup instructions](README.md) for API mode. The sections below this entry are historical snapshots. Prototype-2 still handles incident families. Anonymous sessions, reviewed knowledge, evidence, report approval and server-side PDF export remain active. Mock mode is opt-in.

An immutable objective now separates question routing from classification and carries secondary goals. Approved services handle state changes. A validated loss correction and provisional draft share the same revision. Ambiguous money targets and unexplained numbers in draft requests require clarification. Anonymous access expires after seven days and cleanup remains a separate operation. UTC serialization makes identical retries stable across PostgreSQL timezone settings.

This run used native Chrome, PostgreSQL 18.7 in an isolated cluster, FastAPI, Vite and local Qwen3. Docker Desktop was unavailable. There were 431 pytest and 25 Vitest passes, no failures or skips, plus successful TypeScript and production build checks. Four repeated category prompts fell to zero on 16 follow-ups. The targeted sequential browser outcomes improved from 3/14 to 14/14, but all four revised provider attempts fell back. Median latency was 245 ms and p95 remained 45.263 s.

The [intent evaluation](ARAN_AI_INTENT_EVALUATION.md) scored 189/240 primary matches and macro F1 0.740. Tamil corrections, ambiguous requests, action polarity and contextual references remain unreliable. Phase 7.3 readiness is unconfirmed pending fresh independent evaluation. No new model, threshold, migration or runtime dependency was introduced.

## Phase 7.1 — Conversational architecture, 12 December 2026

The chat API now shares an authorized conversational adapter across enabled and disabled generation. It handles personal record questions before incident intake, keeps a filtered multilingual question and recent context, and separates direct grounded answers from backend-controlled edits and urgent instructions. The active prototype-2 checksum and thresholds are unchanged.

Final results were 413 pytest and 25 Vitest passes with zero failures or skips. TypeScript and the production build passed. The eight targeted last-turn checks improved from two to eight passes in paired Chrome runs. The sequential median changed from 34.67 to 0.21 seconds, mainly through fast paths. The revised paired run still had a 45.29-second p95 and one accepted answer in three sequential generation attempts. That accepted answer misstated the role of the FAQ. A subsequent guard rejected the unsupported advice on live retest and supplied reviewed guidance. No general model reliability improvement is established.

[Architecture report, transcripts and limitations](ARAN_AI_PHASE_7_1_ARCHITECTURE_REPORT.md)

## Phase 6.9 Complete End-to-End Testing and Final Acceptance Validation — 12 December 2026

Completed independent Phase 6.9 acceptance validation across the full ARAN AI stack (`ARAN_AI_PHASE_6_9_ACCEPTANCE_REPORT.md`, `ARAN_AI_FINAL_TEST_MATRIX.md`, `ARAN_AI_MODEL_EVALUATION.md`, `ARAN_AI_PERFORMANCE_BENCHMARK.md`, `backend/checks/phase6_9_eval.py`, `backend/checks/phase6_9_llm_eval.py`, `backend/tests/test_phase6_9_reliability.py`). Verified `prototype-2` (`82,721` params, SHA-256 verified) on `240` fresh synthetic cases (`80.21%` raw acc, `92.52%` accepted acc at `55.73%` coverage, `2.08%` OOS false accept, `1.868 ms` median), PostgreSQL RAG on `40` queries (`P@1=0.5500`, `P@3=0.6500`, `MRR=0.5958`, `100%` valid URLs, `1.740 ms` median), live `qwen3:4b-instruct` 10-turn inference (`15.66–45.40 s`) + `30/30` multi-turn scenarios (`150` turns), Docker Tesseract OCR (`868.7 ms` median across PNG/JPG/scanned PDF/TXT/Tamil PNG), `5`-user concurrency + Ollama-down fallback (`3/3` in `test_phase6_9_reliability.py`), and Desktop (`1280x800`) + Mobile (`390x844`) browser E2E (`0` console/HTTP errors).

## Phase 6.8 Comprehensive Privacy and Security Validation — 12 December 2026

Completed systematic privacy, web/API, database, document-sandbox, AI/RAG, and Docker security validation (`ARAN_AI_PHASE_6_8_SECURITY_AUDIT.md`, `ARAN_AI_THREAT_MODEL.md`, `ARAN_AI_SECURITY_TEST_MATRIX.md`, `backend/tests/test_phase6_8_security.py`). Remediated 4 findings: added HTTP security headers (`backend/app/main.py`, `frontend/Dockerfile`), closed zero-width and Tamil/Tanglish secret-filter bypasses (`backend/app/core/privacy.py`, `backend/app/agent/privacy.py`), bound `docker-compose.yml` ports to `127.0.0.1`, and enforced `href` scheme allowlisting in `frontend/src/components/ui/ExternalLink.tsx`. Verified `6/6` Phase 6.8 security tests (`0/60` adversarial attack success, `0/4` legitimate false blocks; `11.30 ms` auth median, `0.0271 ms` privacy validation median, `163.19 ms` PDF export median), `0` `npm audit` vulnerabilities, `25/25` frontend Vitest + `tsc --noEmit` + `vite build`.

## Phase 6.7 Secure Report Persistence and Download Management — 12 December 2026

Implemented durable PostgreSQL persistence and lifecycle management for reviewed/approved cybercrime reports (`report_generations` + Alembic migration `20261212_0005_report_persistence.py`), adding `report_reference` (`ARAN-RPT-YYYY-XXXXXX`, unique constraint `uq_report_generations_reference`), `report_revision`, `lifecycle_status` (including `"superseded"`), `approved_at`, and index `ix_report_generations_incident_version`. Added `GET /api/v1/incidents/{id}/reports` (compact listing), `DELETE /api/v1/incidents/{id}/reports/{report_id}` (deleting only the report while preserving incident/evidence), `latestReport` on `GET /api/v1/incidents/{id}` for browser-refresh recovery, `MAX_RETAINED_REPORTS_PER_INCIDENT = 5` retention pruning, and `ReportReviewDialog.tsx` / `ChatConversationPage.tsx` persisted-report & explicit-delete UI. Verified on PostgreSQL 16 (`tests/test_phase6_7_persistence.py` `2 passed`, median `7.39 ms` list, `8.76 ms` detail, `170.99 ms` PDF export; full suite `388 passed`, with `5` host OCR tests in `tests/test_phase5.py` requiring Docker/Tesseract or `ARAN_OCR_ROOT`), frontend `25/25` Vitest + `tsc --noEmit` + `vite build`, and live Chromium E2E. Known limitations: Phases 6.8–6.9 remain deferred; host-only OCR tests require `tesseract` (`ARAN_OCR_ROOT`); CPU-only `qwen3:4b-instruct` inference can still hit timeout fallbacks during optional prose regeneration, while report persistence, retrieval, and PDF export run deterministically without Ollama. See [Phase 6.7 documentation](backend/docs/PHASE6_7.md).

## Verification through Phase 6.6 — 12 December 2026

The isolated PostgreSQL audit passed 391 backend and 25 frontend tests. Chrome exercised synthetic incident intake, corrections, OCR review, reporting guidance, approval and English and Tamil PDF downloads. The live API audit covered all 32 OpenAPI operations. Prototype-2 suggested the right family on 21 of 24 new synthetic incidents and abstained on the other three and all six controls.

The audit corrected worksheet deletion scope, PDF approval and link validation, partial edits and conversation switching. A delayed answer could briefly appear in another open chat in the same session. Keying the React conversation by incident ID fixed the reproduced issue. Chrome repeated the delayed-response test and navigation journey successfully.

The rebuilt Compose application passed its database health check. The host runs Qwen3 through Ollama on port 11439. Timed generation and rejected output still cause frequent fallback on this workstation. The README has the verified startup commands. See [the full test report](ARAN_AI_COMPLETE_TEST_REPORT.md) for measurements and coverage limitations.

## Phase 6.6 Professional PDF Report Generation — 10 December 2026

Implemented and verified in-memory A4 PDF generation (`app/schemas/pdf_export.py`, `app/services/pdf_export.py`) using WeasyPrint `70.0` + Pango/HarfBuzz (`Noto Sans`, `Noto Sans Tamil`, `DejaVu Sans Mono`), non-root Docker runtime dependencies (`backend/Dockerfile`), `GET /api/v1/incidents/{incident_id}/reports/{report_id}/pdf` (`run_in_threadpool` + `asyncio.Semaphore(2)`), EN/TA/Tanglish NL download triggers, and `ReportReviewDialog.tsx` / `ChatConversationPage.tsx` `"Download PDF"` integration. Enforces `approved && !stale` eligibility (`409`), revalidates against prohibited secrets/XSS/limits (`422`), blocks all network/file fetches via `_blocked_url_fetcher`, strips generator metadata via `pypdf`, wraps full 64-character SHA-256 hashes, prevents table row page splits, and omits Section 5 for non-financial incidents without financial data.

- **Verification, Docker & Performance:** **7** Phase 6.6 unit tests, **78** API/draft tests, **3** PostgreSQL 16 integration tests (`test_phase6_6_integration.py`), and **25** frontend Vitest tests + `typecheck` + `vite build` passed. Non-root Docker (`USER aran`) verified `Noto Sans Tamil` and mixed EN/TA PDF rendering (`9,644 B`). 6-case / 12-run PDF evaluation confirmed exact A4 (`595.28 x 841.89` pts), embedded subsetted fonts, full 64-char SHA-256 extraction, **337.96 ms** median / **715.61 ms** p95 rendering latency, and `2–4` pages (`33,357.5 B` median). Phases 6.7–6.9 remain deferred. See [Phase 6.6 documentation](backend/docs/PHASE6_6.md).

## Phase 6.5 Interactive Report Preview, Editing and User Approval — 10 December 2026

Implemented and verified the persistent report review, editing, validation, selective regeneration, and explicit approval workflow (`app/schemas/report_review.py`, `app/services/report_review.py`, `/api/v1/incidents/{id}/reports/{review,{report_id},{report_id}/validate,{report_id}/regenerate,{report_id}/approve}`, NL review/correction routing, and `ReportReviewDialog.tsx`). Persists review state in `ReportGeneration` (`generator_version="phase6-review-v1"`), enforces `EDITABLE_REPORT_FIELDS` vs `PROTECTED_REPORT_FIELDS` (`422` on mass assignment/XSS/secrets), detects contradictory narrative amounts/dates and unknown `[EVID-xxx]` references, protects `manualEdits` during selective regeneration (`overwriteManualEdits`), enforces optimistic concurrency (`expectedReportRevision`, `expectedIncidentRevision` -> `409`), and produces an immutable `ApprovedReportSnapshot` with a local SHA-256 `contentFingerprint` (invalidated to `stale` on subsequent incident/evidence changes; never auto-approved from chat).

- **Verification & Performance:** **13** Phase 6.5 unit tests, **120** API/routing tests, **3** PostgreSQL 16 integration tests (`test_phase6_5_integration.py`), and **25** frontend Vitest tests + `typecheck` + `vite build` passed. 9-case (8 categories + Tamil) PostgreSQL 16 evaluation scored **9/9 (100%)** on fact correction, narrative preservation, contradiction detection, stale invalidation, approval/fingerprint, and XSS rejection, with deterministic latencies: `get_review` **5.89 ms**, `validate_review` **2.76 ms**, `update_review` **63.54 ms**, `approve_review` **31.59 ms** (`qwen3:4b-instruct` selective regen: `75.20 s` EN `ollama`, `90.10 s` TA `fallback_timeout`). Phases 6.6–6.9 remain deferred. See [Phase 6.5 documentation](backend/docs/PHASE6_5.md).

## Phase 6.4 Intelligent Evidence Summary and Reference Management — 10 December 2026

Implemented and verified stable monotonic `EVID-xxx` reference allocation (`20261210_0004_evidence_references.py`, `Incident.next_evidence_seq`, `Evidence.reference_code`), read-only `build_evidence_summary` (`app/schemas/evidence_summary.py`, `app/services/evidence_summary.py`), `GET /api/v1/incidents/{incident_id}/evidence-summary`, NL evidence triggers (`intent.py`, `routing.py`, `conversations.py`), programmatic `[EVID-xxx]` integration into `TimelineEvent.evidenceReferences` and `ReportDraft.evidenceSummary`, and `EvidenceSummaryPanel.tsx` / `TimelineList.tsx` / `EvidencePanel.tsx`. Tracks 15 `EvidenceCategory` values, 9 `EvidenceLifecycleState` values, exact SHA-256 `duplicateOf` + `potentialDuplicates`, fact/timeline/conflict links, sanitized `displayName`, SHA-256 byte-identity boundaries (`limitationsStatement`), and EN/TA deterministic + optional Qwen3 descriptions.

- **Verification & Performance:** **31** Phase 6.2–6.4 unit tests, **102** API/routing tests, **4** PostgreSQL 16 integration tests (`test_phase6_4_integration.py`), and **24** frontend Vitest tests + `typecheck` + `vite build` passed. Synthetic 10-case (21-item) evaluation achieved **21/21** `EVID-xxx` correctness, **1.0000** fact precision / **0.9250** recall, **1.0000** timeline precision & recall, **100%** duplicate/conflict detection, and **16.07 ms** median / **27.59 ms** p95 PostgreSQL 16 total latency (`build_evidence_summary` median **2.77 ms**, `6` SQL queries). Phases 6.5–6.9 remain deferred. See [Phase 6.4 documentation](backend/docs/PHASE6_4.md).

## Phase 6.3 Intelligent Incident Timeline Generation Engine — 9 December 2026

Implemented and verified the deterministic, privacy-safe Incident Timeline Generation Engine (`app/schemas/timeline.py`, `app/services/timeline.py`, `GET /api/v1/incidents/{incident_id}/timeline`, NL timeline routing in `intent.py`/`routing.py`/`conversations.py`, `ReportDraft.timeline` integration, and `TimelineList.tsx`). `build_timeline` extracts events from `ConsolidatedIncident`, sanitized `MessageRole.user` rows, and confirmed `Evidence` fields across a 23-value `EventType` taxonomy, resolving English/Tamil/Tanglish relative dates via `ZoneInfo` + `Message.created_at` only when a valid timezone is provided, separating `undatedEvents` and `uncertainOrderEvents`, deduplicating while keeping distinct same-amount transactions separate, applying `user_corrected` date/amount updates, and flagging confirmed-evidence date conflicts.

- **Verification & Performance:** **25** Phase 6.2+6.3 unit tests, **79** API/routing tests, **4** PostgreSQL 16 integration tests (`test_phase6_3_integration.py`), and **24** frontend Vitest tests + `typecheck` + `vite build` passed. Synthetic 12-case evaluation across 8 categories (`en`/`ta`/`ta-Latn`) achieved **Precision `0.6905`**, **Recall `0.9062`**, **F1 `0.7838`**, **21/21** chronological ordering, **1/1** correction, **1/1** conflict, **0** leaks, with PostgreSQL 16 total latency **4.76 ms** median / **9.88 ms** p95 (`4` SQL queries, `2,609 B` median / `5,207 B` max payload). Phases 6.4–6.9 remain deferred. See [Phase 6.3 documentation](backend/docs/PHASE6_3.md).

## Phase 6.2 LLM-Powered Intelligent Cybercrime Report Generation — 9 December 2026

Implemented and verified bounded, grounded, privacy-safe preliminary `ReportDraft` composition (`app/schemas/report_draft.py`, `app/services/report_composition.py`), `POST /api/v1/incidents/{incident_id}/reports/draft`, natural-language draft routing (`app/agent/intent.py`, `app/agent/routing.py`, `app/api/v1/conversations.py`), and minimal frontend preview/regeneration (`ReportDraftDialog.tsx`). `compose_report_draft` consumes `ConsolidatedIncident` from a lock-free snapshot, retrieves active/reviewed/URL-approved knowledge sections, isolates victim data in `untrusted_incident_data`, enforces deterministic `_validate_prose` checks (`privacy_violation`, `injection_detected`, `invented_url`, `invented_legal_finding`, `invented_action`, `invented_date`, `invented_number`, language/script), and falls back deterministically while recording exact `generationMethod` provenance (`ollama`, `deterministic`, `fallback_*`).

- **Verification:** **16** Phase 6.2 unit tests, **119** draft API/routing/conversation tests, and **6** PostgreSQL 16 integration tests passed (`0` failed); frontend **24/24** Vitest tests, `typecheck`, and `vite build` passed. Real `qwen3:4b-instruct` 9-case evaluation recorded **0 timeouts** (**2/9** `ollama`, **3/9** caught by `_validate_prose`, **4/9** `num_predict` `incomplete` fallback; total median **44.46 s**, p95 **66.41 s**). Phases 6.3–6.7 remain deferred. See [Phase 6.2 documentation](backend/docs/PHASE6_2.md).

## Phase 6.1 Incident Information Consolidation Engine — 9 December 2026

Implemented and verified the deterministic Incident Information Consolidation Engine (`app/schemas/consolidated.py`, `app/services/consolidation.py`, `app/services/incident_recall.py`, `GET /api/v1/incidents/{incident_id}/consolidated`). Consolidation aggregates authorized incident records, restored conversation context, `prototype-2` / rule classification metadata, user-confirmed evidence fields, and verified PostgreSQL guidance references into a typed, privacy-redacted `ConsolidatedIncident` (`schemaVersion="1"`) without requiring LLM inference or database schema migrations.

Key capabilities verified:
- **Provenance & Reconciliation:** Tracks `user`, `user_corrected`, `user_confirmed`, `inference`, and `unknown` origins with `sourceMessageId`; preserves relative/approximate dates separately from ISO dates; normalizes INR `Decimal` amounts (including `PATCH` payloads omitting default currency); excludes unconfirmed OCR proposals; detects duplicate `sha256` evidence (`duplicateOf`) without double-counting conflicts; and keeps `guidanceGiven` separate from `actionsTaken`.
- **Category-Aware Completeness & Conversation Recall:** Reuses `app.agent.questions.required` across all 8 cybercrime families without blocking draft preparation on optional/unknown fields. `incident_recall.py` answers recall, missing-info, confirmed-evidence, loss, date, and readiness questions from the consolidated record, and `engine.py`/`routing.py` support prefixed category corrections (e.g. `"Actually, change the category to ..."`).
- **Verification:** **250/250** backend pytest tests passed on isolated PostgreSQL 16 (including `tests/test_phase6_1_consolidation.py`), **23/23** frontend Vitest tests + `tsc --noEmit` + `vite build` passed, and live Chromium E2E verified correction, recall, and `IncidentDetailsDialog` review rendering. Measured PostgreSQL consolidation performance (5 attachments, 20 turns): **16.15 ms** median, **19.58 ms** p95, **5.00** queries/read, **4,673 bytes** payload. See [Phase 6.1 documentation](backend/docs/PHASE6_1.md).

## Phase 5.7 local conversational generation — 9 December 2026

The authorized message route supports optional local Ollama generation over active PostgreSQL knowledge, with server-attached citations, persisted language/topic context, and user-confirmed typed OCR values. The existing prototype-2 classifier remains the category authority. The agent serves urgent financial or physical safety guidance immediately and preserves the pending intake state during reporting questions. The development configuration tested uses a loopback native Qwen3 4B Q4_K_M runner reached from Docker Desktop. The shared default keeps generation optional.

Verification included 215 passing backend tests, 23 passing frontend tests, the production frontend build and nine synthetic Chrome scenarios on each of two local models. Browser testing exposed incomplete tracking steps, lost intake questions and a change in the meaning of an identity-document instruction. The response validator rejects those cases. Model latency and multilingual quality still cause frequent fallbacks. Installation, configuration, measured inference speeds, browser outcomes and changed files are in [Phase 5.7 verification](backend/docs/PHASE5_7.md).

## Historical Compose runtime — Phase 5 routing repair, 8 December 2026

Chrome reproduced the three-turn UPI confirmation loop on the normal localhost:5173 frontend. All three message POSTs reached FastAPI. The serving image lacked both app.ml and app.knowledge; its PostgreSQL schema was at 0002. Earlier Phase 5 browser checks exercised a separate verification image. Rebuilding and recreating only the Compose backend/frontend applied the existing additive migration to 0003 and seeded 15 active, in-date sources (17 chunks) on the existing database volume.

The message route now separates category decisions, field answers, guidance interruptions and mixed incident/question turns. Specific document requests take precedence over the word “complaint”. Guidance turns preserve pending questions. On the exact first turn the classifier accepted the financial family and rules refined it to UPI; the registration and evidence turns retrieved sources without classification. The session kept the pending category through all three. Natural-language confirmation resumed at occurredAt. The UI suppresses the confirmation card for a guidance reply, including when loaded from history.

Verification: 188 backend tests passed (isolated PostgreSQL, zero failed/skipped); 23 frontend tests passed (zero failed/skipped); TypeScript and Vite production build passed. The same-session Chrome reproduction, additional API-mode browser scenarios and the eight prior Phase 5 browser scenarios passed on the normal Compose UI. An isolated browser run verified missing-model fallback and disabled-checklist handling. The deployed model checksum and thresholds are unchanged. Historical results below refer to the earlier verification build.

## Historical implementation — Phase 5

Prototype-2 remains active (SHA-256 786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9). Phase 5 prototype verified against isolated PostgreSQL 16. Final results: 175 backend tests, 23 frontend tests and eight live Chrome scenarios passed. The rebuilt non-root backend image ingested 15 official-source summaries and 17 sections. See [Phase 5 implementation and verification](backend/docs/PHASE5.md) for the current checklist. Earlier sections are historical.

## Phase 4.4 external dataset acquisition and retraining (retained `prototype-2`)

- **External sources screened & acquired (`backend/ml/phase44/acquire.py`)**:
  - `milesbutler/consumer_complaints` (`MIT` license, CFPB narratives via HuggingFace `datasets-server`): acquired `1,226` screened rows (`459` `financial_fraud`, `305` `identity_theft`, `77` `phishing`, `285` routine `clarify`), strictly mapped by issue/narrative checks.
  - `clinc/oos-eval` (`CC BY 3.0`): acquired `1,500` non-crime routine `clarify` queries.
  - `sidddd625/adaption-fraud-and-cyber-safety` (no license specified), UCI SMS Spam (sender-side), and I4C CyberGuard (no public redistribution license) were skipped.
- **Deduplicated Phase 4.4 corpus (`backend/ml/phase44/partitions.tsv`)**: `2,098` rows (`+1,173` added to `phase42`, `216` overlap rows rejected at `>= 0.85`, frozen `test` = `60` and frozen `external` = `256` untouched). Train split has `1,475` rows (`899` `clarify`, `576` positives across 8 classes; `1,328` EN, `84` TA, `63` Tanglish).
- **Capacity experiments (`backend/ml/phase44/run.py`)**:
  - `tier_100k` (Multinomial NB, `103,525` params): Acc `0.6875`, Macro-F1 `0.6755`, local `1/48` (`1` err), ext `0/96` (`0` err), `1.238 MB`, `1.75 ms` median, `eligible: False`.
  - `tier_250k` (Linear SVM, `270,025` params): Acc `0.8958`, Macro-F1 `0.8945`, local `2/48` (`0` err), ext `1/96` (`0` err), `2.997 MB`, `1.46 ms` median, `eligible: False`.
  - `tier_500k` (Linear SVM, `479,089` params): Acc **`0.9167`**, Macro-F1 **`0.9178`** (EN `1.000`, Tanglish `1.000`, TA `0.750` acc / `0.733` median prob), local `7/48` (`1` err), ext `1/96` (`0` err), `4.283 MB`, `1.43 ms` median, `eligible: False`.
- **Release decision**: **Retain `prototype-2`** (`82,721` params, `0.8968` Macro-F1, `22/48` local `0` err, `7/96` ext `0` err). While `tier_500k` achieved `100%` forced-choice accuracy on English and Tanglish (`0.9178` Macro-F1), it did not meet `+0.03` Macro-F1 over `prototype-2` (`0.9268`), lost recall on `phishing`, and its high validation thresholds (`0.85`/`0.80`, driven by long CFPB narratives) reduced short-text coverage. Rollback backup remains at `backend/ml/phase42/rollback/prototype-2/`.

## Phase 4.3 capacity & dataset expansion audit (retained `prototype-2`)

- **Dataset expansion (`backend/ml/phase43/`)**: Expanded `train` negatives to **2,000** `clarify` examples using pinned `CLINC150` (`CC BY 3.0`, +1,711 screened rows) and expanded `train` positives to **240** across 8 classes (+50 curated EN/TA/Tanglish rows), keeping `test` (60 rows) and `external` (256 rows) 100% frozen (`2,686` total rows). Reaching 8,000 genuine victim incident positives was not possible without fabricating data or using unlicensed/off-domain sources.
- **Capacity experiments (`tier_100k`, `tier_250k`, `tier_500k`, `tier_1m`)**:
  - `tier_100k` (Linear SVM, `81,025` fitted params): Test Macro-F1 `0.8761`, local `15/48` (0 err), ext `8/96` (2 err), `0.731 MB`, `0.91 ms` median, `eligible: False`.
  - `tier_250k` (Logistic Regression, `149,753` fitted params): Test Macro-F1 `0.8783`, local `16/48` (0 err), ext `7/96` (1 err), `1.263 MB`, `1.66 ms` median, `eligible: False`.
  - `tier_500k` (Logistic Regression, `185,372` fitted params): Test Macro-F1 `0.8783`, local `16/48` (0 err), ext `9/96` (1 err), `1.456 MB`, `1.42 ms` median, `eligible: False`.
  - `tier_1m` (Linear SVM, `170,498` fitted params — uncapped real corpus vocabulary): Test Macro-F1 `0.8761`, local `22/48` (0 err), ext `11/96` (2 err), `1.267 MB`, `1.01 ms` median, `eligible: False`.
- **Release decision**: **Retain `prototype-2`** (`82,721` fitted params, `0.8968` Macro-F1, `22/48` local with `0` errors, `7/96` external with `0` errors). All Phase 4.3 candidates failed `macro_f1_gain_at_least_0.03` and `external_no_regression` due to the 8.3:1 `clarify` imbalance and lower generalization than `prototype-2`. Rollback backup is preserved in `backend/ml/phase42/rollback/prototype-2/`.

## Phase 4.2 verification and release promotion

**Promoted active model: `prototype-2`** (Multinomial NB with word+char TF-IDF scope gate; SHA-256 `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9`).

- **Root-cause diagnosis of Phase 4.1 failures**:
  1. `train` contained 172 short 1-sentence `clinc-finance` negatives (`clarify`) and zero short 1-sentence disputed-payment/cybercrime positives, causing the scope gate to reject 93/96 `BANKING77` `FINANCE` queries.
  2. `train` had a severe language-vs-scope confound: Tamil (`ta`) had 36 incidents vs. 6 `clarify` and Tanglish had 40 incidents vs. 6 `clarify`, causing the character-n-gram gate to over-accept Tamil general questions (`fresh-55`).
- **Dataset & pipeline improvements (`backend/ml/phase42/`)**:
  - Kept frozen `test` (60 rows: 48 incidents + 12 probes) and `external` (256 rows: 96 `FINANCE` + 160 `BENIGN`) 100% untouched.
  - Added 62 curated, `Overlap`-screened (`>= 0.85` blocked) short English, Tamil, and Tanglish incident and `clarify` examples to `train` and `validation` (`925` total rows).
  - Tuned both the 8-class family estimator (Multinomial NB, `alpha=0.25`, `char` 3–5 grams, 3-fold sigmoid `refit`, threshold `0.70`) and the binary scope gate (Logistic Regression, `word+char`, `C=2.0`, `class_weight=None`, threshold `0.65`) on `validation` only.
- **Frozen evaluation results (`backend/ml/phase42/results/final.json`)**:
  - Forced-choice Macro-F1: **0.8968** vs. **0.6542** (`prototype-1`), Accuracy: **0.8958** vs. **0.6042**, Log loss: **0.5636** vs. **1.1688**, Brier: **0.2197** vs. **0.4990**.
  - Local decisions (48 incidents + 12 probes): **22/48** correct (up from 8/48), **0** wrong-family, **0** false accepts.
  - External BANKING77 (96 `FINANCE` + 160 `BENIGN`): **7/96** correct (up from 5/96), **0** wrong-family, **0** false accepts.
  - **All 5 acceptance criteria passed (`eligible: true`)**.
- **Rollback**: `backend/ml/phase41/rollback/prototype-1/` remains intact (`69c8398b7094b3bb71a83745e8d1ba9f60e8d9275a96067fd15b212b7d5900c5`) and can be restored via `cp ml/phase41/rollback/prototype-1/{manifest.json,pipeline.joblib} app/ml/artifacts/`.
- **Verification**: **123/123 backend pytest tests** passed on isolated PostgreSQL 16, **23/23 frontend Vitest tests** + TypeScript + Vite build passed, and live headless Chrome + FastAPI + PostgreSQL 16 end-to-end check passed (`0.7770269784178127`). ARAN AI is ready for **Phase 5**.

## Phase 4.1 verification and release decision (historical)

The [subsequent optimization audit](backend/ml/phase41/optimization/README.md) retained the deployed model. The offline Naive Bayes candidate passed four of five original checks but accepted only one of 96 fresh disputed-payment examples, below the incumbent’s five.

The deployed classifier remains `prototype-1`. Three offline candidates trained on an expanded multilingual corpus. The validation-winning Linear SVM improved held-out synthetic macro-F1 from 0.698 to 0.876, but accepted 11 of 50 routine external banking prompts versus two for the incumbent. It failed the promotion criteria. Live category clarification, mistaken-payment routing and verification-code filtering were updated independently. The [Phase 4.1 guide](backend/ml/phase41/README.md) records data provenance, metrics, reproduction commands, the verified rollback bundle and the official-source manifest.

## Phase 4 implementation

The agent now loads the bundled classifier at FastAPI startup. After ownership checks, redaction and context restoration, the orchestrator calls the detector on an incident description or category clarification. User confirmations and ordinary field answers bypass prediction. An accepted suggestion passes to the existing questions and confirmation flow. The existing JSON context holds the method and optional family probability. No schema migration, new endpoint or environment variable was added.

The training corpus contains 200 AI-authored synthetic incidents in eight balanced families, including 96 training, 32 validation, 32 retired pilot and 40 fresh final cases. Another 28 examples assess clarification behavior. Training uses word and character TF-IDF, three-fold stratified tuning and out-of-fold sigmoid calibration. Validation macro-F1 selected Logistic Regression (0.908) over Linear SVM (0.874) and Multinomial NB (0.808). Model, dataset version, runtime versions, hyperparameters and digest are recorded with the release.

On the final synthetic test, forced-choice macro-F1 was 0.872. At the validation-selected 0.70 threshold, only six of 40 incidents received suggestions, all six correct. Two of 12 clarification probes incorrectly received suggestions. Real-world performance and mixed-language generalization remain unknown. A missing or damaged release uses keyword rules. Safety cues and user confirmation remain independent of model availability.

Phase 4 verification passed 101 backend tests (including all 77 previous tests) on an isolated PostgreSQL 16 instance, 22 frontend tests, a frontend production build and a live HTTP create/classify/reload/delete check. The implementation supports Phase 5 prototype development. The [reproduction guide](backend/ml/README.md) and [evaluation report](backend/ml/evaluation/REPORT.md) contain the commands, labelling policy, model comparison, confusion matrix and limitations.

## Phase 3 implementation (historical)

Progress checklist:
- [x] A: Cookie session ownership, origin checks, redaction and authorization tests.
- [x] B: Persistent context, additive migration, restart restoration and corrections.
- [x] C: Deterministic detection/extraction, category-specific questions and responses.
- [x] D: PostgreSQL row locking, retry snapshots, rollback and concurrency tests.
- [x] E: Live create/list/detail/message/progress/edit/delete endpoints.
- [x] F: API-mode frontend, stable retry IDs, server state, nullable confidence.
- [x] G: Automated scenarios and real browser verification.

Latest results: **77 backend tests passed** against isolated PostgreSQL 16 and
**22 frontend tests passed**, with no failures or skips. The frontend build
passed. The actual frontend service modules ran in API mode over HTTP against
FastAPI. A synthetic correction to ₹4,500 was verified directly in PostgreSQL.
The browser control service was unavailable for a fresh visual run.

Audit fixes: password disclosures without separators are redacted before writing
new turns and when rendering older records. Stored data from older versions can
still contain values previously missed by filtering. Existing records were not
bulk rewritten. Confirmed categories survive unrelated follow-ups. Amounts that
are merely requested, disputed, or ambiguous do not become loss figures. A retry
reuses the original reply but returns the current incident state, and the frontend
ignores older state versions. Distinct concurrent turns, duplicate turns, and
cleared incident fields have regression coverage.

```mermaid
flowchart LR
    React --> API
    API --> Ownership[Cookie ownership and origin validation]
    Ownership --> Privacy[Secret redaction]
    Privacy --> Engine[Orchestrator]
    Engine --> Detector[Replaceable rule detector]
    Engine --> Extractor[Fact extraction]
    Engine --> Questions[Missing fields and follow-up selection]
    Engine --> State[Controlled transitions]
    API --> DB[(PostgreSQL context and idempotent turns)]
```

Domain interfaces and the state machine are connected to the conversation routes,
PostgreSQL context, and React frontend. API is the default data source; tests select
mock mode explicitly. Existing environment consolidation changes were preserved.

The domain represents explicit unknown and skipped answers separately from
inferences. Category detection is a replaceable protocol with no numeric
confidence requirement. Safety guidance is intended as an interrupt that does
not discard the current workflow state; guidance composition is still pending.

```mermaid
stateDiagram-v2
    [*] --> new_conversation
    new_conversation --> incident_identification
    new_conversation --> clarification_required
    incident_identification --> clarification_required
    incident_identification --> information_gathering
    clarification_required --> incident_identification
    clarification_required --> information_gathering
    clarification_required --> report_ready
    information_gathering --> clarification_required
    information_gathering --> incident_identification
    information_gathering --> report_ready
    report_ready --> information_gathering
    report_ready --> clarification_required
    report_ready --> incident_identification
    report_ready --> completed
    completed --> information_gathering
    completed --> incident_identification
```

Tests: baseline 28 backend tests passed / 4 PostgreSQL tests skipped; frontend
baseline 22 tests passed. After adding domain tests, 35 backend tests passed /
4 PostgreSQL tests skipped. Tests cover invalid transitions, category confirmation
before review, correction transitions, and explicit unknown/skipped answers.

Implemented: hashed opaque anonymous-session cookies (HttpOnly, SameSite Strict,
Secure under HTTPS/production), seven-day expiry, ownership on every incident
operation, origin checks, best-effort secret redaction, bounded messages, per-incident
turn limits, PostgreSQL row locks, idempotent client message IDs, and stale-edit
version checks. Read-only requests do not create anonymous sessions. Creation is
limited to 20 per address and 300 total per minute per worker. Production needs
HTTPS and a shared upstream rate limit when using multiple workers.

Migration `20261207_0002` adds JSON conversation context to incidents and nullable
turn-result snapshots to messages. No existing tables are dropped. Applied to
the isolated PostgreSQL test database and the local Compose application database.

Modules: `agent/detector.py` implements provisional rules behind CategoryDetector;
`extraction.py` extracts conservative facts; `questions.py` selects missing fields;
`engine.py` composes responses and transitions; `privacy.py` redacts secrets;
`services/ownership.py` authorizes sessions; `services/conversations.py` maps
domain context to the frontend; `api/v1/conversations.py` owns transactions.

Routes: POST/GET /api/v1/incidents; GET/PATCH/DELETE /api/v1/incidents/{id};
GET/POST/DELETE /api/v1/incidents/{id}/messages;
POST /api/v1/incidents/{id}/classification/confirm; GET /api/v1/incidents/{id}/progress.
DELETE messages retains incident facts; DELETE incident cascades private records.
PATCH accepts expectedVersion; clients should send it to detect stale editing.
No PDF or upload processing is implemented. UI controls for these are disabled
where capability flags are available. No automatic submission occurs.

Runtime browser verification: created a synthetic UPI incident through the real
Compose frontend, confirmed category, corrected loss from 5000 to 4500, and
reloaded the conversation. A synthetic example remains in that browser session.
Isolated PostgreSQL tests verify retries, concurrent duplicate sends, restoration
after application recreation, rollback and cascading deletion.

Retention: expired cookies lose access immediately. `python -m app.services.retention`
is an explicit maintenance command to remove expired sessions and associated data;
it has NOT been run on the application database. Schedule only under the adopted
retention policy. Local downloaded files are unaffected.

Limitations: English rules cover common patterns, not general language reasoning.
Regex filtering cannot detect all secrets. Unknown/skipped values remain null.
Category ambiguity requests clarification. Classification confidence is null;
Phase 4 can replace CategoryDetector without changing ownership or persistence.
No trained ML, external LLM, RAG, PDF generation, or deployment is included.

## Historical implementation status

The React 19 + Vite frontend defaults to API mode. FastAPI serves the incident
and conversation routes, SQLAlchemy persists their state in PostgreSQL, and
Alembic manages the schema. Set `VITE_DATA_SOURCE=mock` explicitly for demo use.

## Environment configuration

As of 2026-12-06, configuration is centralized in the root `.env` file.

- `.env.example` is the safe, trackable template.
- `backend/app/core/config.py` resolves the root `.env` via an absolute path, independently of the process working directory.
- `frontend/vite.config.ts` uses the repository root as Vite's `envDir`.
- Docker Compose automatically reads the root `.env`.
- Only `VITE_` variables are made available to the frontend build.
- The old backend `.env` and folder-level `.env.example` templates were removed after migration.

## Security notes

- Root `.env` is ignored by Git.
- Database and backend configuration must never use the `VITE_` prefix.
- Docker Compose requires PostgreSQL credentials from root `.env`; it does not contain fallback passwords.

## Verification

- Backend root-environment load: passed.
- Docker Compose configuration interpolation: passed.
- Backend test suite: 28 passed, 4 live-PostgreSQL tests skipped because no `TEST_DATABASE_URL` was supplied.
- Frontend build and tests: passed (22 tests).
- Frontend build check found no database/credential/secret identifiers.
