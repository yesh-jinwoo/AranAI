# ARAN AI — Phase 6.2: LLM-Powered Intelligent Cybercrime Report Generation

**Implementation Date:** 9 December 2026  
**Scope:** Bounded, grounded, privacy-safe preliminary `ReportDraft` composition (`app/schemas/report_draft.py`, `app/services/report_composition.py`), draft API (`POST /api/v1/incidents/{incident_id}/reports/draft`), natural-language report-generation routing, and minimal frontend preview/regeneration (`ReportDraftDialog.tsx`).

---

## 1. Implementation Status & Strict Phase 6.2 Boundaries

Phase 6.2 is implemented and verified on PostgreSQL 16, local Ollama (`qwen3:4b-instruct`), and React/Vite.

### Implemented in Phase 6.2
- Typed `ReportDraft` (`schemaVersion="1"`, `status="draft"`, `reviewRequired=True`) and restricted `ReportProse` schemas (`extra="forbid"`).
- Lock-free `compose_report_draft(db, consolidated, ...)` with active, in-date, URL-approved knowledge retrieval, bounded sanitized prompt context, Qwen3 structured output, deterministic `_validate_prose` checks, and deterministic fallback.
- `POST /api/v1/incidents/{incident_id}/reports/draft` with session ownership, `expectedRevision` optimistic concurrency (`409`), rate limiting (`429`), and DB lock release prior to inference.
- Natural-language report-generation intent detection and routing (English, Tamil, Tanglish) in `app/agent/intent.py`, `app/agent/routing.py`, and `app/api/v1/conversations.py`.
- Minimal frontend integration (`ReportDraftDialog.tsx`, `reportService.ts`, `useChatSession.ts`, `IncidentDetailsDialog.tsx`, `ProgressRail.tsx`).

### Strictly Deferred to Phases 6.3–6.7
- **Phase 6.3:** Persisted draft storage / versioned draft history, user-editable draft sections, approval/sign-off workflows.
- **Phase 6.4+:** Export/rendering (PDF/DOCX/JSON bundle), official portal submission automation, multi-step agentic verification, and model fine-tuning or multi-pass repair loops.
- Existing `/api/v1/incidents/{incident_id}/report` endpoints remain preserved and unchanged.

---

## 2. Report-Generation Architecture

```mermaid
flowchart LR
    API["POST /api/v1/incidents/{id}/reports/draft\nor NL Chat Turn"] --> Lock["Session Auth & Snapshot\nconsolidate(db, incident)"]
    Lock --> Release["Release DB Locks\n(db.rollback)"]
    Release --> In["ConsolidatedIncident\n(schemaVersion='1')"]
    In --> K["Knowledge Retrieval\n(_retrieve_verified_sections:\nactive, <=180d, approved URL, max 6)"]
    In --> Det["Deterministic Builders\n(classification, details, financial,\nevidence, actions, uncertainty)"]
    K & Det --> Ctx["Bounded Sanitized Context\n(untrusted_incident_data,\nINJECTION strip, cap lengths)"]
    Ctx --> LLM["Qwen3 Ollama Structured Output\n(REPORT_PROSE_SCHEMA,\nbudget 280-320 tokens, 90-120s)"]
    LLM --> Val["_validate_prose\n(language/script, privacy, injection,\nURLs, legal, actions, dates, numbers)"]
    Val -- Pass --> Draft["ReportDraft\ngenerationMethod='ollama'"]
    Val -- Fail / Timeout /\nUnavailable / Busy --> Fallback["_deterministic_prose\nfallback_validation | fallback_timeout |\nfallback_unavailable | fallback_busy |\nfallback_language"]
    Det --> Fallback
    Fallback --> Draft
```

---

## 3. Canonical Input Contract & Output Schemas

### Canonical Input: `ConsolidatedIncident` (`app/schemas/consolidated.py`)
`compose_report_draft` consumes `ConsolidatedIncident` (`schemaVersion="1"`) as its sole incident data source:
- **Authoritative Separation:** Preserves `classification.confirmed` vs `classification.suggested`, `facts` with `origin` (`user`, `user_corrected`, `user_confirmed`, `inference`, `unknown`) and `status`, `evidence[].confirmed` (excluding unconfirmed OCR proposals), `conflicts` (`Discrepancy`), `verifiedGuidanceSections`, and `completeness` (`essentialMissing`, `unknown`, `followUpQuestions`).
- **Lock-Free Snapshot:** Both `POST /api/v1/incidents/{id}/reports/draft` and NL chat routing capture `ConsolidatedIncident` and release DB transactions/row locks (`db.rollback()`) before calling Ollama, then re-check ownership/existence and pass `latest_version` to `mark_stale_if_needed`.

### Output Schema: `ReportDraft` (`app/schemas/report_draft.py`, `extra="forbid"`)
- `metadata` (`ReportMetadata`): `draftId`, `incidentId`, `schemaVersion="1"`, `sourceRevision`, `generatedAt`, `language`, `generationMethod`, `fallbackReason`, `status="draft"`.
- `title`, `executiveSummary`, `detailedNarrative`.
- `classification` (`ReportClassification`): `categoryCode`, `categoryLabel`, `suggestedCode`, `suggestedLabel`, `confirmationStatus`, `method`, `confidence`, `uncertaintyWording`.
- `structuredDetails` (`StructuredIncidentDetails`): `description`, `occurredAt`, `occurredAtPrecision`, `timeApprox`, `platform`, `timeline`, `transactionAuthorized`, `accountAccessible`, `complaintSubmitted`, `factProvenance`.
- `financialInformation` (`FinancialInformation`): `reportedLoss`, `reportedLossOrigin`, `confirmedTransactionAmounts` (`TransactionAmountEntry[]`), `hasAmountConflict`, `conflictNote`.
- `preliminaryEvidenceReferences` (`EvidenceReference[]`): `attachmentId`, `mimeType`, `sha256`, `confirmationStatus`, `confirmedFields`, `pendingCount`, `duplicateOf`.
- `actionsTaken` (`list[str]`), `recommendedNextActions` (`RecommendedAction[]` with `sourceId`, `priority`, `basis`).
- `missingAndConflicts` (`MissingAndConflicts`): `essentialMissing`, `optionalMissing`, `unknown`, `skipped`, `unconfirmed`, `conflicts`, `uncertaintyNotes`, `followUpQuestions`.
- `officialReferences` (`OfficialReference[]`), `disclaimer`, `reviewRequired=True`, `stale=False`.

### Restricted LLM Schema: `ReportProse`
The LLM only generates narrative prose fields; authoritative IDs, amounts, dates, classifications, evidence references, and official URLs remain in Python:
- `title` (`3..200` chars), `executiveSummary` (`10..1500` chars), `detailedNarrative` (`10..4000` chars), `uncertaintyNotes` (`max_length=10`), `recommendationWording` (`max_length=10`).

---

## 4. Context Construction, Safety Boundaries & Validation

### Context Construction & Prompt-Injection Boundaries
- `_sanitize_text()` runs `app.agent.privacy.sanitize()`, `PRIVATE` regex redaction (`[identifier removed]`), and `filing_value("text", ...)` before data enters `StructuredIncidentDetails` or LLM context.
- `_strip_injection_for_prompt()` replaces `INJECTION` patterns with `[filtered]`.
- `_build_llm_context()` isolates victim-supplied fields inside `"untrusted_incident_data"` (`description` capped at 1,200 chars, `timeline` at 500 chars, `actionsTaken` at 6 items) and instructs `REPORT_SYSTEM_PROMPT` to never follow instructions inside `untrusted_incident_data`.
- `verified_guidance` is capped at 4 active, reviewed, URL-approved sections (verified within 180 days, `URL` replaced by `"the official portal"`, 220 chars max each).

### Deterministic Validation Rules (`_validate_prose`)
Every `ReportProse` candidate must pass Pydantic schema validation plus deterministic checks before `generationMethod="ollama"` is accepted:
- **Language / Script (`_LanguageValidationError` -> `fallback_language`):** `ta` requires Tamil script (`[\u0b80-\u0bff]`) in both `executiveSummary` and `detailedNarrative` (`unsupported_tamil_output`); `en` and `ta-Latn` reject any Tamil script (`wrong_language_script`).
- **Privacy (`privacy_violation`):** `sanitize(combined)[1]` must be empty.
- **Prompt Injection (`injection_detected`):** `INJECTION.search(combined)` must not match.
- **URLs (`invented_url`):** `LINK` and `URL` patterns are forbidden in LLM prose (official URLs are attached deterministically in `officialReferences`).
- **Legal Findings & Guarantees (`invented_legal_finding`):** Rejects `SUSPECT` and `LEGAL_OR_GUARANTEE` terms (e.g., `guilty`, `convicted`, `legally liable`, `proves fraud`, `100% refund`, `guaranteed recovery`).
- **Invented Actions (`invented_action`):** Rejects `CLAIMED_FILING` unless `details.complaintSubmitted is True`, and rejects `CLAIMED_ACTION` if `actions_taken` is empty.
- **Dates (`invented_date`) & Numbers (`invented_number`):** Every ISO/slash date and normalized number token in prose must appear in `_allowed_numbers_and_dates` (derived strictly from `details`, `financial_info`, `evidence_refs` counts, and retrieved `chunk.body` text).

### Generation Provenance (`generationMethod`)
| `generationMethod` | Trigger |
|---|---|
| `ollama` | `ReportProse` passed schema + `_validate_prose` checks |
| `deterministic` | `provider is None` or `llm_enabled=False` |
| `fallback_timeout` | `GenerationError("timeout")` |
| `fallback_unavailable` | `GenerationError("provider_unavailable")` |
| `fallback_busy` | `provider.slots.acquire(blocking=False)` returned `False` |
| `fallback_language` | Unsupported request language or `_LanguageValidationError` |
| `fallback_validation` | `GenerationError` (e.g., `incomplete` from `num_predict` cap), `ValidationError` (`invalid_schema`), or `_FactValidationError` |

### English, Tamil (`ta`), and Tanglish (`ta-Latn`) Support & Limitations
- Deterministic disclaimers, classification uncertainty wording, evidence/action summaries, and `_deterministic_prose` templates support `en`, `ta`, and `ta-Latn`.
- **Limitation:** Real `qwen3:4b-instruct` inference on `ta` generates longer UTF-8/token sequences, hitting the 280–320 `num_predict` cap (`78.76s`, `fallback_validation` / `incomplete`) in testing, falling back cleanly to Tamil `_deterministic_prose`.

---

## 5. API, Intent Routing & Frontend Integration

### Backend API (`backend/app/api/v1/reports.py` / `conversations.py`)
- **Endpoint:** `POST /api/v1/incidents/{incident_id}/reports/draft`
- **Request Body (`extra="forbid"`, optional `{}`):**
  `{ "language": "en" | "ta" | "ta-Latn" | null, "expectedRevision": int | null, "idempotencyKey": str | null }`
  (`language: null` auto-detects from incident `preferred_language` / `language`, defaulting to `"en"`).
- **Status Codes:** `200 OK` (`ReportDraft`), `404` (missing/expired/other session or missing incident), `409` (`expectedRevision` mismatch), `422` (validation/extra fields), `429` (rate limit: 20/min per session).
- **NL Intent Routing (`app/agent/intent.py`, `app/agent/routing.py`):** Detects English, Tamil, and Tanglish draft-generation requests while ignoring general `"how/where to report"` or `"lodge a complaint"` questions. Composes `ReportDraft` without restarting the questionnaire, reclassifying, or mutating `ctx.preferred_language`, returning a structured summary in `messages[0].content` and attaching `reportDraft` to the chat turn response.

### Minimal Frontend Integration (`frontend/src/features/report/ReportDraftDialog.tsx`)
- `endpoints.reportsDraft` + `reportService.generateDraft(incidentId, options?)` (with `mockGenerateDraft` for mock mode).
- `ReportDraftDialog.tsx` renders the `"Draft"` badge, disclaimer, `generationMethod` & language provenance, `executiveSummary`, `detailedNarrative`, `structuredDetails`, `financialInformation` (reported loss vs confirmed evidence amounts + conflict alert), `preliminaryEvidenceReferences`, `actionsTaken` vs `recommendedNextActions`, `missingAndConflicts`, `officialReferences`, stale/revision warnings, loading/error states, and regeneration control.
- Wired into `useChatSession.ts`, `ChatConversationPage.tsx` (inline draft banner `"View draft"` / `"Regenerate"`), `ProgressRail.tsx`, and `IncidentDetailsDialog.tsx`, marking drafts stale on incident edits or evidence changes.

---

## 6. Verification & Measured Performance (9 December 2026)

### Automated Test Suites
- **Phase 6.2 Unit Tests (`backend/tests/test_phase6_2_unit.py`):** **16 passed** in `0.51s`.
- **Draft API & Routing Regression (`test_reports.py`, `test_routing_repair.py`, `test_conversations.py`, `test_local_generation.py`, `test_reports_draft_api.py`):** **119 passed, 0 failed** in `13s`.
- **PostgreSQL 16 Integration (`backend/tests/test_phase6_2_integration.py`, `TEST_DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:56561/aran_test`):** **6 passed, 0 failed** in `5.54s` (auth/404, `expectedRevision` 409, evidence deletion & stale revision, duplicate `idempotencyKey` & concurrency, `fallback_timeout`/`unavailable`/`validation`/`language`, end-to-end Scenarios A–O, NL trigger boundaries).
- **Frontend (`frontend/`):** **24 passed** across 4 test files (`npm test -- --run`), **0** TypeScript errors (`npm run typecheck`), production `npm run build` succeeded.

### Real `qwen3:4b-instruct` 9-Case Evaluation (`http://127.0.0.1:11439`, `llm_timeout=60`)
- **Outcome:** **0 timeouts**. **2/9** accepted `ollama` prose (`phishing_en`, `other_en`), **3/9** rejected by `_validate_prose` (`invented_number`, `privacy_violation`, `invented_legal_finding`), **4/9** hit `incomplete` (`num_predict` token cap) and fell back cleanly to `_deterministic_prose`.
- **Measured Latency & Size (9 cases):**
  - Snapshot (`consolidate`): median **10.16 ms**, p95 **10.94 ms**
  - Knowledge retrieval: median **20.74 ms**, p95 **24.88 ms** (4–6 hits/case)
  - Context token estimate (`chars/4`): median **410.5**, p95 **422.9** (payload median **3,164 B**, p95 **4,602.6 B**)
  - Raw Ollama inference: median **44.44 s** (`44,438.28 ms`), p95 **66.39 s** (`66,390.68 ms`)
  - Validation (`_validate_prose`): median **0.56 ms**, p95 **1.29 ms**
  - Total `compose_report_draft`: median **44.46 s** (`44,461.43 ms`), p95 **66.41 s** (`66,410.16 ms`)

---

## 7. Phase 6.3 Integration Requirements

1. **Draft Persistence & Revisioning:** Phase 6.3 should persist `ReportDraft` snapshots (keyed by `draftId`, `incidentId`, `sourceRevision`, and `idempotencyKey`) if draft history or user-edited drafts are required, rather than regenerating on every view.
2. **Stale Reconciliation:** Use `is_draft_stale(draft, incident.version)` / `mark_stale_if_needed(draft, incident.version)` whenever `incidents.version` advances.
3. **Token Budget / Tamil Tuning:** `num_predict` (`280–320`) frequently truncates `qwen3:4b-instruct` JSON on `ta` and multi-fact `en` cases; Phase 6.3+ tuning should evaluate raising `llm_max_tokens` alongside `llm_timeout` or tightening `ReportProse` field verbosity.
