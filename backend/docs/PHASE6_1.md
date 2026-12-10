# ARAN AI — Phase 6.1: Incident Information Consolidation Engine

**Implementation Date:** 9 December 2026  
**Scope:** Deterministic, owner-authorized Incident Information Consolidation Engine (`GET /api/v1/incidents/{incident_id}/consolidated`) and conversation recall integration.

---

## 1. Consolidation Architecture

```mermaid
flowchart LR
    API["GET /api/v1/incidents/{id}/consolidated"] --> Auth["Anonymous-Session Ownership & Row Lock (access)"]
    Auth --> Service["consolidate(db, incident)"]
    Service --> A["Source A: Incident & Legacy IncidentField"]
    Service --> B["Source B: Restored Conversation Context"]
    Service --> C["Source C: ML/Rule Classification & last_suggestion"]
    Service --> D["Source D: Confirmed Evidence (Evidence.analysis)"]
    Service --> E["Source E: Verified Guidance Sections (Message.turn_result)"]
    A & B --> Norm["Date/Money Normalization & Privacy Redaction"]
    Norm & C & D & E --> Recon["Reconciliation, Conflict & Duplicate Detection"]
    Recon --> Assess["Category-Aware Completeness Assessment"]
    Assess --> Out["ConsolidatedIncident (schemaVersion='1')"]
    Out --> Recall["Conversation Recall (incident_recall.py)"]
    Out --> UI["IncidentDetailsDialog (Incident review)"]
```

- **Read-only & Deterministic:** `consolidate(db, incident, *, at=None)` performs only `SELECT` queries, never mutates `incidents.version` or `updated_at`, and produces identical output for identical underlying data (with `consolidatedAt` injectable for deterministic testing).
- **LLM-Independent:** Consolidation and conversation recall (`record_answer`) execute deterministically without requiring Ollama.
- **No Redundant Persistence:** The canonical representation is derived on demand from authoritative existing tables (`incidents`, `incident_fields`, `messages`, `evidence`, `knowledge_sources`, `knowledge_chunks`), requiring zero Alembic schema changes.

---

## 2. Canonical Incident Schema (`app/schemas/consolidated.py`)

`ConsolidatedIncident` (`extra="forbid"`, `schemaVersion="1"`):
- **Metadata:** `incidentId`, `revision`, `createdAt`, `updatedAt`, `status`, `consolidatedAt`, `state`, `preferredLanguage` (`"en" | "ta" | "ta-Latn" | None`).
- **Classification (`Assessment`):** `suggestedFamily`, `suggested`, `confirmed`, `confirmationStatus` (`"confirmed" | "suggested" | "unclassified"`), `method` (`"prototype_ml" | "ml_family_rule_subtype" | "deterministic_rules" | "user"`), `modelVersion` (`"prototype-1" | "prototype-2"`), `confidence`.
- **Facts (`dict[str, IncidentFact]`):** `value` (`Money | str | bool | list[str] | None`), `origin` (`"user" | "user_corrected" | "user_confirmed" | "inference" | "unknown"`), `status` (`"provided" | "inferred" | "unknown" | "skipped"`), `sourceMessageId` (`UUID | None`), `precision` (`"date" | "approximate" | "unspecified" | None`).
- **Evidence (`list[AttachmentFacts]`):** `id`, `mimeType`, `sha256`, `confirmed` (`list[ReviewedValue]` with `key`, `value`, `page`, `method`, `origin="confirmed_evidence"`), `pendingCount`, `confirmationStatus` (`"confirmed" | "partial" | "unconfirmed" | "none"`), `duplicateOf` (`UUID | None`).
- **Conflicts (`list[Discrepancy]`):** `field`, `evidenceId`, `evidenceField`, `reason`.
- **Guidance Context:** `verifiedGuidanceSections` (active, in-date section IDs), `guidanceGiven` (`"financial" | "account" | "danger"`).
- **Completeness (`Completeness`):** `available`, `essentialMissing`, `optionalMissing`, `unknown`, `skipped`, `unconfirmed`, `notApplicable`, `followUpQuestions`, `draftReady`, `reasons`.

---

## 3. Provenance, Reconciliation & Completeness Rules

- **User Corrections:** `persist_context` tracks modified keys in `ctx.corrected_fields`, giving superseded facts `origin="user_corrected"`. `money()` normalizes `Decimal` INR amounts to 2 decimal places (`"4200.00"`), defaulting omitted currency from `PATCH` payloads to `"INR"`.
- **Relative & Approximate Dates:** `date_value` recovers relative expressions (e.g. `"yesterday"`, `"last week"`) from the source user message when an explicit ISO date was not provided, marking `precision="approximate"`.
- **Confirmed vs Unconfirmed Evidence:** Only `confirmed=True` fields normalized by `app.documents.fields.normalized` enter `AttachmentFacts.confirmed`. Unconfirmed OCR proposals remain excluded and increment `pendingCount` (adding `"evidence"` to `completeness.unconfirmed`).
- **Duplicate & Conflicting Evidence:** Duplicate `sha256` attachments are linked via `duplicateOf` and skipped during conflict comparison to prevent double-counting. Confirmed receipt amounts differing from reported `financialLoss` are preserved separately and flagged in `conflicts` (`Discrepancy`). `platform` comparisons are case-insensitive.
- **Category-Aware Completeness:** Reuses `app.agent.questions.required(category)` across all 8 cybercrime families (`upi_fraud`/`financial_fraud`, `phishing`, `social_media_hacking`, `email_hacking`, `identity_theft`, `online_harassment`, `cyberstalking`, `fake_website`, `other`). `draftReady` requires only `"description"` in `available`; optional or explicitly `unknown`/`skipped` fields do not block draft preparation.

---

## 4. Privacy & Security Controls

- `safe_text()` applies `filing_value("text", ...)` (which runs `app.agent.privacy.sanitize` + URL/email/phone/Tamil secret stripping) followed by `PRIVATE` regex redaction for PAN, Aadhaar, 8+ digit account/reference numbers, 32+ char hex strings, and `session`/`secret`/`token`/`recovery code` assignments.
- `AttachmentFacts` omits `storage_key`, `file_name`, and raw document text.
- `GET /api/v1/incidents/{incident_id}/consolidated` enforces anonymous-session ownership via `access(db, request, res, incident_id)` with `FOR UPDATE` row locking and returns `404` for unauthorized, cross-session, expired, or missing incidents.

---

## 5. Verification & Performance (9 December 2026)

- **Backend Pytest (Isolated PostgreSQL 16 + `ARAN_OCR_ROOT`):** **250 passed, 0 failed, 0 skipped** (including 10 new tests in `backend/tests/test_phase6_1_consolidation.py` covering schema, provenance, corrections, OCR exclusion, dedup, conflicts, recall, privacy, authorization, evidence deletion, restart persistence, and performance).
- **Frontend:** **23/23** Vitest passed, `tsc --noEmit` passed, `vite build` passed.
- **Live Browser E2E (`http://localhost:5174` -> `http://localhost:8011`):** Verified UPI Rs. 5,000 -> Rs. 4,200 correction, conversation recall (`Platform: PhonePe`, `Incident date: yesterday`, `Reported loss: INR 4200.00`), and `IncidentDetailsDialog` review section (`"A draft can be prepared."`, `"Some essential details remain open."`, `₹4,200`) with 0 console/network errors.
- **Measured Performance (PostgreSQL 16, 5 evidence records, 20 messages, 30 reads):** `5.00` SQL queries/read, **16.15 ms** median latency, **19.58 ms** p95 latency, **4,673 bytes** payload size.

---

## 6. Phase 6.2 Integration Contract & Known Limitations

- **Phase 6.2 Contract:** Phase 6.2 report narrative/composition should consume `ConsolidatedIncident` from `app.services.consolidation.consolidate(db, incident)` as its sole authoritative input, preserving the distinction between `facts`, `classification.suggested` vs `classification.confirmed`, `evidence[].confirmed`, `conflicts`, `guidanceGiven`, and `completeness`.
- **Known Limitations:** `suspects` identifiers are intentionally omitted from `ConsolidatedIncident.facts` (tracked only for completeness). `DD-MM-YYYY` dates in OCR documents are not yet extracted by `app/documents/fields.py`.
