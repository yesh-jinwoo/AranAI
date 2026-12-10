# ARAN AI — Phase 6.4: Intelligent Evidence Summary and Reference Management

**Implementation Date:** 10 December 2026  
**Scope:** Stable monotonic `EVID-xxx` reference allocation (`20261210_0004_evidence_references.py`), read-only `build_evidence_summary` service (`app/schemas/evidence_summary.py`, `app/services/evidence_summary.py`), `GET /api/v1/incidents/{incident_id}/evidence-summary`, natural-language evidence triggers, programmatic `[EVID-xxx]` integration into `TimelineEvent` and `ReportDraft`, and `EvidenceSummaryPanel.tsx`.

---

## 1. Implementation Status & Strict 6.5–6.9 Boundaries

Phase 6.4 is implemented and verified on PostgreSQL 16 (Alembic `20261210_0004`), local Ollama (`qwen3:4b-instruct`), and React/Vite.

### Implemented in Phase 6.4
- **Monotonic `EVID-xxx` Reference Allocation:** `Incident.next_evidence_seq` and `Evidence.reference_code` (`uq_evidence_incident_reference`) via additive migration `20261210_0004_evidence_references.py`; `POST /evidence` allocates `EVID-{seq:03d}` under `FOR UPDATE` lock while `DELETE /evidence/{id}` never decrements `next_evidence_seq` (deleted codes are never reused).
- **Evidence Summary Service & API:** Read-only `build_evidence_summary(db, incident, ...)` and `GET /api/v1/incidents/{incident_id}/evidence-summary?lang=en|ta|ta-Latn`.
- **NL Evidence Triggers:** English, Tamil, and Tanglish queries (`summary`, `missing`, `conflicts`, `confirm_status`, `support`, `references`) in `intent.py`, `routing.py`, and `conversations.py` without breaking Phase 6.1 recall (`"What evidence have I confirmed?"`) or general guidance (`"what evidence do I need?"`).
- **Cross-Phase Integration:** `TimelineEvent.evidenceReferences` (`list[str]`) and `ReportDraft.evidenceSummary` + programmatic inline `[EVID-xxx]` references in `detailedNarrative`.
- **Minimal Frontend:** `EvidenceSummaryPanel.tsx`, clickable `EVID-xxx` chips in `TimelineList.tsx`, `referenceCode` badges in `EvidencePanel.tsx`, and inline rendering in `ReportDraftDialog.tsx` and `ChatConversationPage.tsx`.

### Forensic & Legal Boundaries (Evidence Management vs. Authentication)
Phase 6.4 provides **user-facing evidence inventory and reference management**, NOT forensic authentication or legal admissibility:
- All attachments are **user-provided**; `SHA-256` hashes verify **byte-level file identity only** and do not prove authenticity, origin, chain-of-custody, or legal admissibility.
- Automated OCR/text extraction can contain errors; unconfirmed extracted fields are excluded from confirmed facts and marked `reviewRequired=True`.
- **Deferred to Phases 6.5–6.9:** Interactive report/timeline editors and sign-off (6.5), export rendering (PDF/DOCX) and public download links (6.6+), official portal submission automation, and forensic verification.

---

## 2. Evidence Summary & Reference Workflow

```mermaid
flowchart LR
    Upload["POST /evidence\n(FOR UPDATE on Incident)"] --> Alloc["Allocate EVID-{seq:03d}\nIncrement next_evidence_seq"]
    Alloc --> Service["build_evidence_summary\n(read-only, consolidate + build_timeline)"]
    Service --> Dedup["Exact SHA-256 duplicateOf\n& Potential Duplicates\n(amount + currency + date/platform)"]
    Dedup --> Map["Map FactLinks, TimelineLinks,\nEvidenceConflicts & Completeness"]
    Map --> Desc["EN / TA / Tanglish Description\n(Deterministic + Optional Qwen3\nwith validation fallback)"]
    Desc --> Resp["EvidenceSummaryResponse\n(schemaVersion='1',\nlimitationsStatement)"]
    Resp --> API["GET /evidence-summary"]
    Resp --> NL["NL Chat Turn\n(turn.evidenceSummary)"]
    Resp --> Draft["ReportDraft.evidenceSummary\n& [EVID-xxx] narrative refs"]
    Resp --> UI["EvidenceSummaryPanel.tsx\n& TimelineList.tsx chips"]
```

---

## 3. Canonical Schemas & Reference Allocation

### `EvidenceSummaryResponse` (`app/schemas/evidence_summary.py`, `extra="forbid"`)
- `schemaVersion="1"`, `incidentId`, `sourceRevision`, `generatedAt`, `language` (`"en" | "ta" | "ta-Latn"`), `generationMethod`.
- `inventory` (`list[EvidenceItemSummary]`):
  - `evidenceId`, `referenceCode` (`^EVID-\d{3,}$`), `incidentId`, `category` (`EvidenceCategory`), `categoryConfidence`, `displayName`, `mimeType`, `sizeBytes`, `uploadedAt`, `methods`, `lifecycleState` (`EvidenceLifecycleState`), `confirmedFields`, `pendingCount`, `confirmationStatus`, `revision`.
  - `integrity` (`EvidenceIntegrity`): `algorithm="SHA-256"`, `sha256`, `sizeBytes`, `note` (`"SHA-256 verifies byte-level file identity only; it does not prove authenticity, origin, or legal admissibility."`).
  - `factLinks` (`FactLink[]`: `supports`, `corroborates`, `provides_context`, `potentially_relates_to`, `conflicts_with`, `requires_clarification`).
  - `timelineLinks` (`TimelineLink[]`: `eventId`, `relationship`, `uncertain`).
  - `duplicateOf` (exact SHA-256) and `potentialDuplicates` (same `amount + currency + (date or platform)` with different SHA-256).
  - `conflicts`, `limitations`, `reviewRequired`, `description`, `descriptionMethod`.
- `conflicts` (`list[EvidenceConflict]`), `completeness` (`EvidenceCompleteness`: `providedCount`, `confirmedCount`, `unresolvedCount`, `potentiallyUseful`, `missingNote`), `limitationsStatement`.

### Controlled Taxonomies
- **15-Value `EvidenceCategory`:** `transaction_receipt`, `payment_confirmation`, `bank_statement_excerpt`, `suspicious_message`, `email_screenshot`, `chat_screenshot`, `account_security_notification`, `suspicious_website_screenshot`, `order_confirmation`, `harassment_message`, `identity_misuse_document`, `device_security_notification`, `complaint_acknowledgement`, `other_supporting_document`, `unknown`.
- **9-Value `EvidenceLifecycleState`:** `uploaded`, `processing`, `processed`, `awaiting_confirmation`, `partially_confirmed`, `confirmed`, `rejected`, `unreadable`, `processing_failed`.

### Monotonic `EVID-xxx` Allocation & Privacy Controls
- `20261210_0004_evidence_references.py` backfills existing `evidence` rows deterministically by `(created_at, id)` and initializes `incidents.next_evidence_seq`. Legacy/test fixtures without `reference_code` receive deterministic fallback codes in `assign_reference_codes()` without mutating the DB.
- `_safe_display_name()` strips directory paths, HTML tags (`<script>`), control/unsafe filename characters, and applies `sanitize()` + `PRIVATE` redaction (`[redacted]`), capping at 120 chars. Raw OCR text and `storage_key` are never exposed.
- Optional Qwen3 descriptions (`_enhance_description_with_ollama`) are bounded to `confirmedFields`, capped at 128 tokens, and validated against `sanitize()`, `INJECTION`, `LINK`/`URL`, and target-language script rules (`TAMIL_CHAR`), falling back deterministically on violation or unavailability.

---

## 4. Verification, Evaluation & Performance (10 December 2026)

### Automated Test Suites
- **Unit Tests (`test_phase6_4_unit.py` + `test_phase6_3_unit.py` + `test_phase6_2_unit.py`):** **31 passed** in `2.07s` (`5` Phase 6.4 + `10` Phase 6.3 + `16` Phase 6.2).
- **API & Routing Regression (`test_phase6_4_unit.py`, `test_reports_draft_api.py`, `test_routing_repair.py`, `test_conversations.py`):** **102 passed, 0 failed** in `15s`.
- **PostgreSQL 16 Integration (`test_phase6_4_integration.py` on `aran_test`):** **4 passed, 0 failed** in `15.28s` (auth/`404`/`422`, read-only `GET`, concurrent `EVID-005..008` allocation, deletion stability, Scenarios A–Q).
- **Full Backend Regression (`pytest -q` on PostgreSQL 16):** **321 passed, 0 failed, 0 skipped** in `57s` (prior to `test_phase6_4_integration.py` addition).
- **Frontend (`frontend/`):** **24 passed** across 4 test files (`npm test -- --run`), **0** TypeScript errors (`npm run typecheck`), production `npm run build` succeeded.

### Synthetic 10-Case Evaluation & PostgreSQL 16 + Qwen3 Benchmark (`#73`)
Evaluated across 10 cases (21 evidence items spanning `image/png`, `image/jpeg`, `application/pdf`, `text/plain` and all 8 cybercrime families in `en` + `ta`):
- **`EVID-xxx` Reference Correctness:** `21/21` (`100%`).
- **Confirmed Field Preservation:** `37/40` (`0` unconfirmed OCR leaks, `0` unsupported claims; `3` fields skipped by `consolidation.PATTERNS`).
- **Evidence Category Accuracy:** `18/21`; **Duplicate Detection:** exact SHA-256 `1/1` (`100%`), potential duplicate `1/1` (`100%`); **Conflict Detection:** `2/2` (`100%`); **Correction & Deletion Consistency:** `True`.
- **Evidence-to-Fact:** `TP=37, FP=0, FN=3` -> **Precision = `1.0000`, Recall = `0.9250`**.
- **Evidence-to-Timeline:** `TP=19, FP=0, FN=0` -> **Precision = `1.0000`, Recall = `1.0000`**.
- **Optional `OllamaProvider` (`qwen3:4b-instruct`, `llm_timeout=60`):** `upi_fraud_en_dups` (`ollama`, `26,345.3 ms`) and `phishing_en_domain` (`ollama`, `6,769.8 ms`) produced grounded English sentences; `upi_fraud_ta` (`fallback_language`, `9,598.4 ms`) caught English output on a Tamil request and served the Tamil deterministic description.
- **PostgreSQL 16 Performance (without OCR rerun):**
  - `consolidate`: median `8.16 ms`, p95 `16.04 ms`
  - `build_timeline`: median `5.35 ms`, p95 `8.07 ms`
  - `build_evidence_summary`: median **`2.77 ms`**, p95 **`3.52 ms`**
  - Total (`consolidate + timeline + evidence_summary`): median **`16.07 ms`**, p95 **`27.59 ms`**
  - SQL query count: median **`6`**, max **`6`**; payload median **`2,445.5 B`**, max **`20,012 B`** (10-evidence scale case: `18.34 ms` total, `6` queries).

---

## 5. Phase 6.5 Integration Contract

1. **Report & Timeline Editing:** Phase 6.5 editors must preserve immutable `EVID-xxx` `referenceCode` assignments, `integrity.sha256` boundaries, and `limitationsStatement` disclaimers; user edits must never alter `confirmedFields` provenance or fabricate unconfirmed OCR values.
2. **Stale Reconciliation:** When evidence is confirmed, corrected, or deleted, Phase 6.5 persisted drafts/timelines must re-check `sourceRevision` against `incidents.version` and refresh `[EVID-xxx]` references from `build_evidence_summary`.
