# ARAN AI — Phase 6.5: Interactive Report Preview, Editing, and User Approval

**Implementation Date:** 10 December 2026  
**Scope:** Persistent report review lifecycle (`app/schemas/report_review.py`, `app/services/report_review.py`), review/edit/validate/regenerate/approve API routes (`app/api/v1/reports.py`), natural-language review/correction triggers (`intent.py`, `routing.py`, `conversations.py`), and interactive frontend review dialog (`ReportReviewDialog.tsx`).

---

## 1. Implementation Status & Strict 6.6–6.9 Boundaries

Phase 6.5 is implemented and verified on PostgreSQL 16, local Ollama (`qwen3:4b-instruct`), and React/Vite.

### Implemented in Phase 6.5
- Persistent `ReportReviewResponse` stored in `ReportGeneration` (`generator_version="phase6-review-v1"`, preserving existing `"phase6-v1"` rows in `/report`).
- Allowlisted structured fact editing (`StructuredFactPatch`) and narrative prose editing (`EditableNarrativePatch`) with XSS/secret validation and deterministic narrative-consistency checks (`validate_review`).
- Selective section regeneration (`summary`, `narrative`, `timeline`, `evidence`, `all`) protecting `manualEdits` unless `overwriteManualEdits=True`.
- Explicit atomic user approval (`approve_review`) producing an immutable `ApprovedReportSnapshot` with a local SHA-256 `contentFingerprint`, plus live staleness detection (`invalidate_if_stale`).
- Interactive `ReportReviewDialog.tsx` with section navigation, inline editing, selective regeneration, conflict/review acknowledgement checkboxes, and `approvedSnapshot` display.

### Strict Boundaries & 6.6–6.9 Deferrals
- **Local Approval != Official Submission:** User approval records personal review and freezes a local `ApprovedReportSnapshot` for export; ARAN has **not** submitted any complaint to NCRP, police, or any bank/portal, and `contentFingerprint` is a local SHA-256 integrity fingerprint of canonical JSON, **not** a legal or digital signature.
- **No Auto-Approval from Chat:** Natural-language chat turns (`"okay"`, `"approve"`) never auto-approve a report; explicit UI/API `acknowledgeReview=True` is required.
- **Deferred to Phases 6.6–6.9:** PDF/DOCX/JSON export rendering (6.6), official portal submission automation, and multi-pass agentic verification.

---

## 2. Report Review & Approval Lifecycle

```mermaid
stateDiagram-v2
    [*] --> not_generated
    not_generated --> draft: POST /reports/review (no conflicts)
    not_generated --> review_required: POST /reports/review (conflicts present)
    draft --> editing: PATCH /reports/{id}
    review_required --> editing: PATCH /reports/{id}
    editing --> validation_failed: validate_review fails (contradiction / XSS / secret / unknown EVID)
    editing --> review_required: valid, conflicts unacknowledged
    editing --> approved: POST /approve (valid, not stale, acknowledged)
    draft --> approved: POST /approve
    review_required --> approved: POST /approve (acknowledgeConflicts=true)
    approved --> stale: Incident or Evidence revision changes
    stale --> draft: POST /regenerate (regenerated, conflicts resolved)
    stale --> review_required: POST /regenerate (regenerated, conflicts remain)
    validation_failed --> editing: PATCH /reports/{id} fixes issue
```

---

## 3. Schemas, Editing Controls, Validation & Persistence

### `ReportReviewResponse` & `ApprovedReportSnapshot` (`app/schemas/report_review.py`, `extra="forbid"`)
- **`ReportReviewResponse`:** `reportId`, `incidentId`, `schemaVersion="1"`, `reportRevision`, `sourceIncidentRevision`, `evidenceRevisions` (`dict[str, int]`), `language`, `lifecycleState` (`not_generated | draft | review_required | editing | validation_failed | stale | approved`), `stale`, `stalenessReasons`, `manualEdits`, `validation` (`ReportValidationResult`), `content` (`ReportDraft`), `approvedSnapshot`, `editableFields`, `protectedFields`, `updatedAt`, `approvedAt`.
- **`ApprovedReportSnapshot`:** `approvedReportId`, `incidentId`, `reportRevision`, `sourceIncidentRevision`, `evidenceRevisions`, `language`, `content` (`ReportDraft`), `approvedAt`, `status="approved"`, `contentFingerprint` (64-char SHA-256 of canonical JSON via `json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=False)`), `fingerprintNote`, `validation`.

### Editable vs. Protected Fields
- **`EDITABLE_REPORT_FIELDS`:** Narrative (`title`, `executiveSummary`, `detailedNarrative`, `uncertaintyNotes`, `language`) and structured facts (`description`, `occurredAt`, `timeApprox`, `platform`, `financialLoss`, `transactionAuthorized`, `accountAccessible`, `actionsTaken`, `category`).
- **`PROTECTED_REPORT_FIELDS`:** `owner_id`, `session_id`, `incident_id`, `approved`, `approval_timestamp`, `internal_evidence_id`, `sha256`, `source_revision`, `classification_confidence`, `referenceCode`. Any attempt to submit protected or unknown fields returns `422` (`extra="forbid"`).

### Validation, Concurrency, Selective Regeneration & Persistence
- **XSS, Privacy & Consistency (`validate_review`):**
  - `EditableNarrativePatch` and `validate_review` reject `XSS_OR_UNSAFE` (`<script`, `javascript:`, `on*=`), `INJECTION`, and `sanitize()[1]` secrets/tokens (`422` on patch; `validation_failed` if present in snapshot).
  - Checks every `[EVID-xxx]` reference in prose against `assign_reference_codes()`.
  - Detects contradictory monetary amounts (`MONEY_MENTION_RE`) and ISO dates (`ISO_DATE_RE`) in `executiveSummary` / `detailedNarrative` against authoritative `financialInformation`, `structuredDetails`, `timeline`, and confirmed evidence dates, blocking approval (`approvalEligible=False`).
- **Optimistic Concurrency:** `PATCH`, `POST /regenerate`, and `POST /approve` require `expectedReportRevision` (and `expectedIncidentRevision` for `PATCH`/`approve`), raising `ReviewConflictError` (`409`) on mismatch.
- **Selective Regeneration (`regenerate_review`):** Targets `summary`, `narrative`, `timeline`, `evidence`, or `all`. Refuses with `409` if `manualEdits` exist on targeted sections unless `overwriteManualEdits=True`. Releases DB lock before Ollama inference when `summary`/`narrative`/`all` is regenerated, falling back deterministically if Ollama is unavailable.
- **Approval & Invalidation:** `approve_review` requires `acknowledgeReview=True`, `not stale`, `validation.valid`, and `acknowledgeConflicts=True` if conflicts remain. Subsequent `PATCH`, `regenerate`, or incident/evidence revision changes (`invalidate_if_stale`) transition `approved` -> `stale` and clear `approvedSnapshot` on mutation (while read-only `get_review` computes live `stale=True` without mutating stored `approvedSnapshot`).
- **Persistence:** Stored in `ReportGeneration` with `generator_version="phase6-review-v1"`, inheriting `Incident` cascade deletion and anonymous-session ownership.

---

## 4. API Routes, NL Chat & Frontend Integration

### Backend API (`backend/app/api/v1/reports.py`)
All routes enforce anonymous-session ownership (`404` on unauthorized/cross-session/expired/missing), `Cache-Control: no-store`, and mutation rate limiting:
- `POST /api/v1/incidents/{incident_id}/reports/review` -> `create_or_get_review` (`200`, `ReportReviewResponse`).
- `GET /api/v1/incidents/{incident_id}/reports/{report_id}` -> read-only `get_review` (`200`).
- `PATCH /api/v1/incidents/{incident_id}/reports/{report_id}` -> `update_review` (`200`, `409` revision mismatch, `422` protected/invalid).
- `POST /api/v1/incidents/{incident_id}/reports/{report_id}/validate` -> read-only `validate_review` (`200`, `ReportValidationResult`).
- `POST /api/v1/incidents/{incident_id}/reports/{report_id}/regenerate` -> `regenerate_review` (`200`, `409` revision/manual-edit conflict).
- `POST /api/v1/incidents/{incident_id}/reports/{report_id}/approve` -> `approve_review` (`200`, `409` stale/revision, `422` validation/unacknowledged).

### NL Chat & Frontend (`ReportReviewDialog.tsx`)
- **NL Chat (`intent.py`, `routing.py`, `conversations.py`):** Detects English, Tamil, and Tanglish review/edit/regenerate/approval-readiness queries and factual amount corrections (`"Amount 5000 illa, 4200"`, `"Change the financial loss to Rs. 4,200"`) via validated `Fact` + `persist_context`, attaching `reportReview` on chat turns without restarting the questionnaire or auto-approving.
- **Frontend (`frontend/src/features/report/ReportReviewDialog.tsx`):** Displays lifecycle badges, section navigation (`Summary`, `Details`, `Financial`, `Timeline`, `Evidence`, `Actions`, `Guidance`, `Review & Approval`), inline fact/narrative editing (`Save changes`/`Cancel changes`), selective `Regenerate` (with `409` overwrite confirmation), un-preselected `acknowledgeReview` & `acknowledgeConflicts` checkboxes, `approvedSnapshot` fingerprint + Phase 6.6 notice, and error states preserving unsaved edits.

---

## 5. Verification, Evaluation & Performance (10 December 2026)

### Automated Test Suites
- **Unit Tests (`backend/tests/test_phase6_5_unit.py`):** **13 passed** in `0.52s`.
- **API & Routing Regression (`test_phase6_5_unit.py`, `test_reports.py`, `test_reports_draft_api.py`, `test_routing_repair.py`, `test_conversations.py`):** **120 passed, 0 failed** in `16s`.
- **PostgreSQL 16 Integration (`backend/tests/test_phase6_5_integration.py` on `aran_test`):** **3 passed, 0 failed** in `5.39s` (all 6 endpoints, `404`/`409`/`422`, mass-assignment/XSS rejection, Scenarios A–J & H, concurrency, Tamil review, restart persistence, NL chat).
- **Frontend (`frontend/`):** **25 passed** across 4 test files (`npm test -- --run`), **0** TypeScript errors (`npm run typecheck`), production `npm run build` succeeded.

### 8-Category + Tamil Evaluation & PostgreSQL 16 Benchmark (`#100`)
Evaluated across all 8 cybercrime categories (`en`) + 1 `ta` case (9 cases total, read-only):
- **Quality & Safety:** Fact correction accuracy `9/9` (`100%`), narrative edit preservation `9/9` (`100%`), contradictory narrative detection `9/9` (`100%`), stale detection after approval `9/9` (`100%`), approval & 64-char SHA-256 fingerprint `9/9` (`100%`), XSS/privacy rejection `9/9` (`100%`).
- **Deterministic PostgreSQL 16 Latency:**
  - `get_review` (preview): median **`5.89 ms`**, p95 `6.92 ms` (`2` SQL queries)
  - `validate_review`: median **`2.76 ms`**, p95 `2.95 ms` (`1` SQL query)
  - `update_review` (fact + narrative edit + deterministic refresh): median **`63.54 ms`**, p95 `69.32 ms` (`18–20` SQL queries)
  - `approve_review`: median **`31.59 ms`**, p95 `34.11 ms` (`7` SQL queries)
  - Payload (`ReportReviewResponse` JSON): median `10,503 B`, p95 `12,153.2 B`, max `13,070 B`
- **Optional `qwen3:4b-instruct` Selective Regeneration (`sections=["summary"]`, `overwriteManualEdits=True`):**
  - `upi_fraud_en`: `generationMethod="ollama"`, **`75,203.08 ms` (`75.20 s`)** — preserved `INR 4200`, `PhonePe`, `2026-12-08`.
  - `upi_fraud_ta`: `generationMethod="fallback_timeout"` (`llm_timeout`), **`90,101.80 ms`** — cleanly fell back to Tamil deterministic summary preserving `Google Pay`, `2026-12-08`, `INR 5500.00`.

---

## 6. Phase 6.6 PDF Generation Integration Contract

1. **Authoritative Source:** Phase 6.6 PDF/export generation must render from `ApprovedReportSnapshot` (`approvedSnapshot.content`, `approvedSnapshot.approvedAt`, `approvedSnapshot.contentFingerprint`) when approved, or clearly watermark unapproved drafts (`lifecycleState != "approved"` / `stale=True`).
2. **Integrity & Disclaimers:** PDF footers/metadata should display `approvedSnapshot.contentFingerprint` alongside `fingerprintNote` ("local SHA-256 integrity fingerprint; not a legal or digital signature") and `content.disclaimer`, never presenting the export as an officially submitted complaint.
