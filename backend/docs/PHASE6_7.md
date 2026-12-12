# ARAN AI — Phase 6.7: Secure Report Persistence and Download Management

**Implementation Date:** 12 December 2026  
**Scope:** PostgreSQL persistence for reviewed and approved reports (`report_generations`), stable `ARAN-RPT-YYYY-XXXXXX` references, bounded version retention, listing/retrieval/deletion APIs, browser refresh & restart recovery, and frontend report management.

---

## 1. Architecture & Workflow

```mermaid
flowchart LR
    Approve["POST /reports/{id}/approve"] --> Persist["PostgreSQL report_generations\n(report_reference, report_revision,\nlifecycle_status, approved_at, JSON snapshot)"]
    Persist --> Reopen["Browser Refresh / Restart\nGET /incidents/{id} (latestReport)\nGET /incidents/{id}/reports"]
    Reopen --> Retrieve["GET /reports/{id}\n(Read-only, live staleness)"]
    Retrieve --> Download["GET /reports/{id}/pdf\n(On-demand WeasyPrint, no PDF blob stored)"]
    Persist --> Delete["DELETE /reports/{id}\n(Removes report only; incident & evidence kept)"]
    Expire["AnonymousSession Expiry / purge_expired"] --> Cascade["CASCADE Delete report_generations"]
```

- **Storage Strategy:** Approved structured snapshots and metadata are persisted in PostgreSQL (`report_generations`), while PDF bytes are generated on demand from the persisted `ApprovedReportSnapshot` without permanent server-side PDF binary storage.
- **Stable Report Reference:** `ARAN-RPT-YYYY-XXXXXX` (`report_generations.report_reference`, unique constraint `uq_report_generations_reference`). Local reference only — distinct from police FIR or NCRP acknowledgement numbers.
- **Retention Policy:** Up to `MAX_RETAINED_REPORTS_PER_INCIDENT = 5` `phase6-review-v1` records per incident; creating a new report (`forceNew=True`) marks prior records `superseded` and prunes records beyond 5. Session expiration (`purge_expired`) and incident deletion cascade to `report_generations`.

---

## 2. Database Migration (`20261212_0005_report_persistence.py`)

- Added columns to `report_generations`: `report_reference` (`String(32)`, unique `uq_report_generations_reference`), `report_revision` (`Integer`), `lifecycle_status` (`String(32)`), `approved_at` (`DateTime(timezone=True)`), and composite index `ix_report_generations_incident_version` on `(incident_id, generator_version)`.
- Backfills existing `phase6-review-v1` rows without inventing approval timestamps or marking unapproved drafts as approved.

---

## 3. API & Frontend Integration

- `GET /api/v1/incidents/{incident_id}/reports`: read-only compact metadata listing (`ReportListResponse`, `Cache-Control: private, no-store`).
- `GET /api/v1/incidents/{incident_id}/reports/{report_id}`: read-only individual retrieval (`ReportReviewResponse` with `reportReference`, `exportEligible`, `createdAt`, `Cache-Control: private, no-store`).
- `DELETE /api/v1/incidents/{incident_id}/reports/{report_id}`: `204 No Content`, deletes only that report record while preserving the incident, messages, and evidence.
- `GET /api/v1/incidents/{incident_id}`: includes `latestReport` summary so reopening or refreshing the conversation restores report status without regenerating.
- **Frontend:** [ReportReviewDialog.tsx](file:///home/jinwoo/Desktop/cyber_ai_project/frontend/src/features/report/ReportReviewDialog.tsx) displays `reportReference` and provides `"Delete report"` with explicit confirmation; [ChatConversationPage.tsx](file:///home/jinwoo/Desktop/cyber_ai_project/frontend/src/pages/ChatConversationPage.tsx) renders the persisted-report banner (`Open report` / `Download PDF`) across browser refreshes.

---

## 4. Verification & Performance (12 December 2026)

- **Phase 6.7 PostgreSQL Tests (`tests/test_phase6_7_persistence.py`):** `2 passed` (`4.48s`) covering persistence, `ARAN-RPT-...` uniqueness, repeated PDF downloads (`1` DB row), cross-session `404`, restart recovery, NL triggers (never auto-deleting), incident correction `stale` `409`, report deletion preserving incident/evidence, retention cap (`5`), incident cascade deletion, expired session `purge_expired`, and latencies:
  - `GET /reports` (list): median **`7.39 ms`**
  - `GET /reports/{report_id}` (detail): median **`8.76 ms`**
  - `GET /reports/{report_id}/pdf` (persisted snapshot): median **`170.99 ms`**
- **Frontend:** `25/25` Vitest passed (`3.06s`), `tsc --noEmit` passed, `vite build` passed (`378ms`).

---

## 5. Phase 6.8 Integration Requirements

- Phase 6.8 (comprehensive privacy & security audit) should audit all Phase 6.1–6.7 endpoints, `Cache-Control: private, no-store` headers, `purge_expired` retention cleanup, and cross-session isolation.
