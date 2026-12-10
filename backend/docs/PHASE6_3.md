# ARAN AI — Phase 6.3: Intelligent Incident Timeline Generation Engine

**Implementation Date:** 9 December 2026  
**Scope:** Deterministic, privacy-safe chronological `IncidentTimeline` generation (`app/schemas/timeline.py`, `app/services/timeline.py`), read-only timeline API (`GET /api/v1/incidents/{incident_id}/timeline`), natural-language timeline routing, `ReportDraft.timeline` integration, and minimal frontend visualization (`TimelineList.tsx`).

---

## 1. Implementation Status & Strict 6.4–6.9 Boundaries

Phase 6.3 is implemented and verified against PostgreSQL 16, backend unit/integration tests, synthetic 12-case evaluation, and React/Vite frontend checks.

### Implemented in Phase 6.3
- Typed `IncidentTimeline` (`schemaVersion="1"`) and `TimelineEvent` schemas (`extra="forbid"`) with a 23-value `EventType` taxonomy, 7-level `TemporalPrecision`, and 5-value `EventRelation`.
- `build_timeline(db, incident, *, timezone_name=None, provider=None, at=None, consolidated=None)` extracting events from `ConsolidatedIncident`, sanitized user `Message` rows, and confirmed `Evidence` fields.
- Integration into `ReportDraft.timeline` (`compose_report_draft` in `app/services/report_composition.py`).
- Read-only `GET /api/v1/incidents/{incident_id}/timeline?tz=<IANA>` endpoint (`422` on invalid `ZoneInfo(tz)`, `404` on unauthorized/expired/missing).
- Natural-language timeline triggers (`full`, `first`, `after`, `when_event`, `missing_dates`) in `app/agent/intent.py`, `app/agent/routing.py`, and `app/api/v1/conversations.py`.
- Minimal frontend `TimelineList.tsx` rendered inside `ReportDraftDialog.tsx` and inline in `ChatConversationPage.tsx`.

### Strictly Deferred to Phases 6.4–6.9
- **Phase 6.4:** Export/rendering (PDF/DOCX/JSON) and persistent draft/timeline storage.
- **Phase 6.5:** Interactive timeline/report editors and user sign-off workflows.
- **Phases 6.6–6.9:** Official portal submission automation, multi-pass agentic verification, and model fine-tuning.

---

## 2. Timeline Generation Architecture

```mermaid
flowchart LR
    In["ConsolidatedIncident\n+ Sanitized User Messages\n+ Confirmed Evidence"] --> Extract["Clause Splitting &\nEvent Classification\n(23 EventType values)"]
    Extract --> Temp["Temporal Extraction & Normalization\n(ISO, Named, Slash, 12h/24h,\nEN/TA/Tanglish Relative + ZoneInfo)"]
    Temp --> Dedup["Deduplication,\nUser Corrections &\nEvidence Date Conflicts"]
    Dedup --> Part{"Partition by\nTemporal Certainty"}
    Part -- "occurredDate / earliestAt /\nrelationships" --> Sort["Chronological Sort\n(occurredDate, occurredTime,\nearliestAt, extraction seq)"]
    Part -- "Ambiguous slash date or\nunanchored relative_sequence" --> Unc["uncertainOrderEvents\n+ missingTemporalInfo"]
    Part -- "No date/time/order" --> Und["undatedEvents"]
    Sort & Unc & Und --> Out["IncidentTimeline\n(schemaVersion='1',\nmetadataTimestamps)"]
    Out --> API["GET /incidents/{id}/timeline"]
    Out --> NL["NL Chat Turn\n(turn.timeline)"]
    Out --> Draft["ReportDraft.timeline\n(POST /reports/draft)"]
```

---

## 3. Canonical Schemas & Controlled Taxonomy (`app/schemas/timeline.py`)

### `IncidentTimeline` (`extra="forbid"`, `schemaVersion="1"`)
- `incidentId`, `sourceRevision`, `generatedAt`, `extractionMethod` (`"deterministic" | "ollama_assisted"`).
- `events`: chronologically ordered `list[TimelineEvent]`.
- `undatedEvents`: `list[TimelineEvent]` lacking date, range, or relative order (never sorted as occurring last).
- `uncertainOrderEvents`: `list[TimelineEvent]` with ambiguous dates (e.g., `04/12/2026` where both day/month `<= 12`) or unanchored `relative_sequence` expressions.
- `conflicts` (`list[TimelineConflict]`): `eventId`, `field`, `evidenceId`, `reason`, `values`.
- `missingTemporalInfo` (`list[str]`): deduplicated prompts for ambiguous or unanchored relative expressions.
- `metadataTimestamps` (`MetadataTimestamps`): `incidentCreatedAt`, `incidentUpdatedAt`, `evidenceUploadedAt`, `reportGeneratedAt` — kept strictly separate from event occurrence timestamps.

### `TimelineEvent` (`extra="forbid"`)
- **Identity & Semantics:** `eventId`, `incidentId`, `eventType`, `title`, `description`, `amount` (`Money | None`), `platform`.
- **Temporal Fields:** `occurredDate` (`YYYY-MM-DD`), `occurredTime` (`HH:MM[:SS]`), `timezone`, `earliestAt`, `latestAt`, `originalExpression`, `timeDescription`, `precision` (`TemporalPrecision`), `relationships` (`list[TimelineRelationship]`).
- **Provenance & Review:** `sourceType` (`"consolidated_fact" | "user_message" | "confirmed_evidence" | "llm_extracted"`), `sourceId`, `evidenceId`, `confirmationStatus` (`"confirmed" | "user_reported" | "unconfirmed" | "conflicting"`), `uncertain`, `conflictReason`, `reviewRequired`.

### 23-Value `EventType` Taxonomy
`suspicious_message_received`, `suspicious_link_interaction`, `information_disclosed`, `unauthorized_login_detected`, `account_access_lost`, `unauthorized_account_change`, `transaction_initiated`, `transaction_detected`, `financial_loss_discovered`, `identity_misuse_detected`, `harassment_received`, `suspicious_purchase`, `delivery_issue_discovered`, `device_compromise_detected`, `evidence_collected`, `bank_contacted`, `payment_provider_contacted`, `password_changed`, `account_recovery_attempted`, `platform_support_contacted`, `complaint_submitted`, `complaint_acknowledgement_received`, `other_user_reported_event`.

### `TemporalPrecision` & `EventRelation`
- `TemporalPrecision`: `exact_datetime`, `exact_date`, `approximate_datetime`, `approximate_date`, `date_range`, `relative_sequence`, `unknown`.
- `EventRelation`: `before`, `after`, `approximately_after`, `same_period`, `unknown_order`.

---

## 4. Temporal Rules, Ordering, Corrections & Privacy

### Normalization & EN/TA/Tanglish Relative Date Policy
- **Exact & Named Dates:** Supports `YYYY-MM-DD`, `DD Month YYYY`, `Month DD, YYYY`, and `DD/MM/YYYY` / `MM/DD/YYYY`. Validates calendar dates and `HH:MM` clock times (invalid dates/times like `25:99` set `uncertain=True` with `timeDescription`). Ambiguous slash dates (`a <= 12 and b <= 12 and a != b`) are flagged `reviewRequired=True` and routed to `uncertainOrderEvents`.
- **Clock Times:** Parses 12-hour (`am`/`pm`/`mani`) and 24-hour times, marking `around`/`about`/`approximately`/`சுமார்`/`sumaar` as `approximate_datetime`. Never fabricates `18:00` for `"evening"`.
- **Relative Expressions:** Supports English (`yesterday`, `last night`, `two days ago`, `last week`, `this morning`, `earlier today`, `around midnight`, `a few hours ago`), Tamil (`நேற்று`, `நேற்று இரவு`, `இன்று காலை`, `இரண்டு நாட்களுக்கு முன்பு`, `கடந்த வாரம்`), and Tanglish (`nethu`, `nethu night`, `innaiku morning`, `rendu naal munnadi`, `last week`, `nethu evening around 7 mani`).
- **Timezone Anchoring:** Resolves relative dates against `Message.created_at` (or `consolidated.createdAt`) **only** when a valid `ZoneInfo(timezone_name)` is supplied. Without `timezone_name`, `relative_sequence` is preserved in `uncertainOrderEvents` without fabricating an exact date.
- **Explicit Relationships:** `CLAUSE_SPLIT_RE` splits compound clauses (`and then`, `after that`, `the next morning`, `பிறகு`, `அப்புறம்`, `apram`), and `_apply_relative_anchor` links `before` / `after` / `approximately_after` (e.g., `10 minutes later` when anchor has `occurredDate` and `occurredTime`).

### Ordering, Deduplication, Corrections & Conflicts
- **Chronological Sorting:** Sorts `events` by `(occurredDate or "9999-12-31", occurredTime or "99:99", earliestAt, extraction_seq)` — never by message order. Generic `user_message` filler turns classified as `other_user_reported_event` with no temporal cue are skipped.
- **Duplicate Detection:** `_is_duplicate_event` merges repeated descriptions of the same event (preferring `confirmed` or `user_corrected` entries) while keeping distinct `transaction_initiated` / `transaction_detected` events with identical amounts separate unless source/date/time/description match.
- **User Corrections:** When `occurredAt` or `financialLoss` has `origin == "user_corrected"`, earlier `user_message` events with superseded dates/amounts are updated to the corrected values and merged.
- **Evidence Date Conflicts:** Only `confirmed` evidence fields (`item.confirmed`, excluding `duplicateOf` and unconfirmed OCR) enter the timeline. If a confirmed evidence `date` differs from `occurredAt`, the event is marked `confirmationStatus="conflicting"`, `reviewRequired=True`, and a `TimelineConflict` is recorded.

### Privacy, Grounding & Deterministic Fallback
- `_sanitize_text()` applies `app.agent.privacy.sanitize()`, `PRIVATE` regex redaction (`[identifier removed]`), and `filing_value("text", ...)` to all text before extraction.
- Only `MessageRole.user` messages are scanned (assistant/system messages and recommended actions are excluded; category alone never invents events).
- `build_timeline` executes deterministically (`extractionMethod="deterministic"`) without requiring Ollama; `provider` is reserved for optional LLM-assisted candidate extraction with deterministic fallback.

---

## 5. Verification & Performance (9 December 2026)

### Automated Test Suites
- **Unit Tests (`test_phase6_3_unit.py` + `test_phase6_2_unit.py`):** **25 passed** in `0.62s` (`9` Phase 6.3 + `16` Phase 6.2).
- **API & Routing Regression (`test_reports_draft_api.py`, `test_routing_repair.py`, `test_conversations.py`):** **79 passed, 0 failed**.
- **PostgreSQL 16 Integration (`test_phase6_3_integration.py` on `aran_test`):** **4 passed, 0 failed** in `2.03s` (read-only `GET /timeline`, `tz=Asia/Kolkata`, `422` invalid `tz`, `404` cross-session/expired/deleted, evidence deletion, restart simulation, and Scenarios A–L).
- **Frontend (`frontend/`):** **24 passed** across 4 test files (`npm test -- --run`), **0** TypeScript errors (`npm run typecheck`), production `npm run build` succeeded.

### Synthetic 12-Case Evaluation & PostgreSQL 16 Benchmark (`#49`)
Across 12 multi-event synthetic cases covering all 8 cybercrime categories (`en`, `ta`, `ta-Latn`):
- **Event Extraction (1-to-1 match on `(eventType, occurredDate?, amount?)`):** `TP=29, FP=13, FN=3` across `32` gold / `42` predicted events -> **Precision = `0.6905`**, **Recall = `0.9062`**, **F1 = `0.7838`**.
- **Accuracy:** Exact date normalization `2/2` (`100%`), relative date resolution `4/4` (`100%`), temporal precision preservation `2/2` (`100%`), chronological ordering `21/21` (`100%`), explicit relationships `1/1` (`100%`), duplicate & distinct same-amount `1/2`, correction handling `1/1` (`100%`), conflict detection `1/1` (`100%`), provenance `42/42` (`100%`), **0** unconfirmed OCR or recommended-action leaks.
- **PostgreSQL 16 Performance (12 cases):**
  - Snapshot (`consolidate`): median `3.14 ms`, p95 `7.06 ms`
  - Timeline (`build_timeline`): median `1.60 ms`, p95 `3.45 ms`
  - Total (`snapshot + timeline`): median **`4.76 ms`**, p95 **`9.88 ms`**
  - SQL query count: median **`4`**, max **`4`**
  - Payload size (`IncidentTimeline` JSON): median **`2,609 B`**, max **`5,207 B`**
  - 20-turn + 3-evidence scale case: `total=6.97 ms`, `sql_queries=4`, `undated=2`, `payload=5,207 B`.

---

## 6. Phase 6.4 Integration Requirements

1. **Export & Snapshot Consistency:** Phase 6.4 export/rendering (PDF/DOCX/JSON) should consume `ReportDraft.timeline` (or `IncidentTimeline` at matching `sourceRevision`) and preserve `undatedEvents`, `uncertainOrderEvents`, `conflicts`, and `metadataTimestamps` separation.
2. **Timezone Propagation:** Export and persisted draft workflows should pass the user's explicit IANA `tz` when resolving relative dates so `occurredDate` remains reproducible.
