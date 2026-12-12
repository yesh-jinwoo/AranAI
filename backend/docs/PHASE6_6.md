# ARAN AI — Phase 6.6: Professional PDF Report Generation

**Implementation Date:** 10 December 2026  
**Scope:** In-memory A4 PDF generation (`app/schemas/pdf_export.py`, `app/services/pdf_export.py`) using WeasyPrint + Pango/HarfBuzz, authorized download endpoint (`GET /api/v1/incidents/{incident_id}/reports/{report_id}/pdf`), natural-language PDF download triggers (`intent.py`, `routing.py`, `conversations.py`), Docker runtime support (`backend/Dockerfile`), and frontend PDF download integration (`ReportReviewDialog.tsx`, `ChatConversationPage.tsx`, `reportService.ts`).

---

## 1. Implementation Status & Strict 6.7–6.9 Boundaries

Phase 6.6 is implemented and verified on PostgreSQL 16, WeasyPrint `70.0`, non-root Docker (`python:3.12-slim`), and React/Vite.

### Implemented in Phase 6.6
- `render_approved_report_pdf(review, *, incident_reference="", at=None) -> PdfDocumentResult` rendering A4 portrait PDFs in memory (`write_pdf()`).
- Strict eligibility & privacy revalidation (`PdfEligibilityError` -> `409` on unapproved/stale, `PdfValidationError` -> `422` on prohibited sensitive information, unsafe markup, or resource limit exceedance).
- `GET /api/v1/incidents/{incident_id}/reports/{report_id}/pdf` using `starlette.concurrency.run_in_threadpool` + `asyncio.Semaphore(2)`, releasing DB locks before rendering and re-verifying approval/revision before returning `application/pdf`.
- English, Tamil, and Tanglish NL download triggers guiding users to download via the authorized button when approved, or to review/approve first when unapproved/stale.
- Frontend `"Download PDF"` buttons in `ReportReviewDialog.tsx` and inline chat banners in `ChatConversationPage.tsx` using `fetch(..., { credentials: "include" })` + `URL.createObjectURL` / `URL.revokeObjectURL`.

### Strict Boundaries & 6.7–6.9 Deferrals
- **No Permanent Server-Side PDF Storage:** PDFs are generated on demand in memory and streamed with `Cache-Control: private, no-store`; zero PDF bytes are persisted on disk or in `localStorage`/`sessionStorage`.
- **No Official Complaint Submission:** Exporting a PDF provides a personal, AI-assisted incident record for user review/filing; ARAN has **not** submitted any complaint to NCRP, police, or financial institutions.
- **Deferred to Phases 6.7–6.9:** Official portal submission automation, additional export formats (DOCX/JSON bundle), and multi-pass agentic verification.

---

## 2. PDF Export Workflow

```mermaid
flowchart LR
    Req["GET /reports/{report_id}/pdf\n(or NL 'Download my report')"] --> Auth["Session Auth & Eligibility\n(approved, !stale, PdfValidationError)"]
    Auth --> Release["Capture incident.reference\nRelease DB Locks (db.rollback)"]
    Release --> Pool["run_in_threadpool +\nasyncio.Semaphore(2)"]
    Pool --> Reval["_revalidate_approved_content\n(secrets, XSS, max chars/events/items)"]
    Reval --> Render["WeasyPrint HTML -> A4 PDF\n(_blocked_url_fetcher blocks http/file/data)"]
    Render --> San["pypdf Validation & Metadata Strip\n(/Title, /Author, /Subject, /Producer='ARAN AI')"]
    San --> Rechk["Re-verify Ownership, Approved State\n& Unchanged reportRevision (else 409)"]
    Rechk --> Stream["200 application/pdf\nContent-Disposition + no-store + nosniff"]
```

---

## 3. Engine Selection, Fonts & Docker Configuration

### Engine Selection: WeasyPrint vs. ReportLab (`#111`)
- **Selected Engine: WeasyPrint (`weasyprint>=63,<71`, installed `70.0`):** Uses Pango + HarfBuzz for true OpenType GSUB/GPOS Tamil script shaping (`உறுதிப்படுத்திய வகை`, `₹4,200.00`) and automatic font fallback.
- **Why ReportLab Was Rejected:** ReportLab `TTFont` lacks native HarfBuzz GSUB/GPOS shaping, causing Tamil vowel signs and conjuncts to render visually unshaped even when logical Unicode extracts.

### Fonts & `backend/Dockerfile`
- **Font Stack:** `"Noto Sans", "Noto Sans Tamil", "DejaVu Sans", sans-serif` (and monospace `7.5pt` for SHA-256 digests). `Noto Sans` / `Noto Sans Tamil` (SIL OFL) and `DejaVu Sans Mono` (Bitstream Vera) are embedded and subsetted cleanly (`emb=yes sub=yes uni=yes`).
- **`backend/Dockerfile` (`python:3.12-slim`, non-root `USER aran`):** Added `libpango-1.0-0`, `libpangoft2-1.0-0`, `libharfbuzz0b`, `libgobject-2.0-0`, `libffi8`, `shared-mime-info`, and `fonts-noto-core` alongside `tesseract-ocr`, `tesseract-ocr-eng`, `tesseract-ocr-tam`, and `libseccomp2`.

---

## 4. Layout, Security, API & Frontend Integration

### A4 Layout & Sections 1–12 (`app/services/pdf_export.py`)
- **`@page` Rules:** `size: A4 portrait; margin: 18mm 16mm 20mm 16mm;` with `@bottom-left` (`ARAN AI · Local Ref: ... · AI-assisted report`) and `@bottom-right` (`Page X of Y`).
- **Print Styling & Pagination:** Neutral black-and-white / grey palette without government seals; `thead { display: table-header-group; }` and `tr { break-inside: avoid; page-break-inside: avoid; }` prevent table rows from splitting across pages; `code` uses `font-size: 7.5pt; word-break: break-all; overflow-wrap: anywhere;` so full 64-character SHA-256 hashes wrap without `...` truncation.
- **Sections 1–12:** (1) Classification, (2) Executive Summary, (3) Detailed Narrative (with `[EVID-xxx]` internal `#evid-xxx` anchor links), (4) Structured Incident Details, (5) Financial Information (omitted when category is non-financial and no financial data exists), (6) Incident Timeline (with `Undated Events`), (7) Evidence Summary (with full 64-char SHA-256 & `limitationsStatement`), (8) Actions Already Taken, (9) Recommended Next Actions, (10) Official References, (11) Missing Information & Discrepancies, (12) User Review, Approval & Disclaimer (with `approvedAt`, `contentFingerprint`, and `fingerprintNote`).

### Security & Resource Controls
- **HTML & URL Safety:** `html.escape(..., quote=True)` on all dynamic text; `_validate_official_url` allows only `http`/`https` URLs; `_blocked_url_fetcher` raises `ValueError` on any external network or filesystem fetch (`http://`, `https://`, `file://`, `data:`).
- **Resource Limits:** `MAX_TOTAL_TEXT_CHARS=50_000`, `MAX_TIMELINE_EVENTS=200`, `MAX_EVIDENCE_ITEMS=50`, `MAX_PDF_BYTES=10 MB`.
- **Metadata & Filename:** `pypdf.PdfWriter` strips generator/machine metadata, setting `/Title="ARAN AI Cybercrime Incident Report"`, `/Author="ARAN AI"`, `/Subject="AI-assisted incident report"`, `/Producer="ARAN AI"`, `/Creator="ARAN AI"`. `safe_pdf_filename` produces `ARAN_AI_Incident_Report_YYYYMMDD_XXXX.pdf`.

### API, NL Chat & Frontend
- **`GET /api/v1/incidents/{incident_id}/reports/{report_id}/pdf`:** Enforces anonymous-session ownership (`404`), rate limit (`lookup_limit` `report_pdf:{session}`), eligibility (`409` if unapproved or stale, `422` on `PdfValidationError`), and returns `Content-Disposition: attachment; filename="..."`, `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`.
- **NL Triggers & Frontend:** `intent.py`/`routing.py`/`conversations.py` detect EN/TA/Tanglish PDF download requests without bypassing approval; `ReportReviewDialog.tsx` and `ChatConversationPage.tsx` enable `"Download PDF"` only when `lifecycleState === "approved" && !stale && !editing`.

---

## 5. Verification, Fidelity, Docker & Performance (10 December 2026)

### Automated Test Suites & Docker
- **Unit Tests (`backend/tests/test_phase6_6_unit.py`):** **7 passed** in `3.56s`.
- **API & Draft Regression (`test_phase6_6_unit.py`, `test_phase6_5_integration.py`, `test_reports.py`, `test_reports_draft_api.py`):** **78 passed, 0 failed** in `16s`.
- **PostgreSQL 16 Integration (`backend/tests/test_phase6_6_integration.py` on `aran_test`):** **3 passed, 0 failed** in `10.90s` (`200` headers/bytes/read-only, `404`/`409`/`422`, Scenarios A–N, concurrent async exports, NL `"Download my report"`).
- **Docker Verification (`aran-backend-p66-check`, `#127`):** `docker build` succeeded (`165.6s`); non-root `USER aran` container verified `Noto Sans Tamil` via `fc-list` and rendered a valid mixed EN/TA PDF (`%PDF-`, `1` page, `9,644 B`) with clean text extraction.
- **Frontend (`frontend/`):** **25 passed** across 4 test files (`npm test -- --run`), **0** TypeScript errors (`npm run typecheck`), production `npm run build` succeeded.

### Visual Inspection, Fidelity & Rendering Performance (`#124`)
Across 6 synthetic approved reports (12 `render_approved_report_pdf` runs excluding Ollama, inspected via `pypdf`, `pdfinfo`, `pdffonts`, `pdftotext`, and 150 DPI `pdftoppm` PNGs):
- **A4 Dimensions & Metadata:** `6/6` exact `[595.28, 841.89]` pts (`210 x 297 mm`); `6/6` clean metadata with zero local paths or usernames.
- **Embedded Fonts (`pdffonts`):** `Noto-Sans`, `Noto-Sans-Bold`, `DejaVu-Sans-Mono`, plus `Noto-Sans-Tamil` on `ta_upi_fraud.pdf` (`emb=yes sub=yes uni=yes`).
- **Fidelity:** `6/6` correctly included/omitted Section 5; `pdftotext` confirmed full 64-character SHA-256 digests without truncation (`tr { break-inside: avoid }` prevented row splits).
- **Rendering Latency & Size (12 runs):** median **`337.96 ms`**, p95 **`715.61 ms`** (min `152.10 ms`, max `777.36 ms`); file size median **`33,357.5 B`**, max `43,142 B` (`ta_upi_fraud.pdf`); `2–4` pages.

---

## 6. Phase 6.7 Integration Contract

1. **Bundle / Export Extensions:** Phase 6.7+ workflows (such as signed export bundles or portal-assistance checklists) should consume `ApprovedReportSnapshot` and `render_approved_report_pdf()` as the canonical PDF artifact generator, matching `PdfDocumentResult.sha256` with `approvedSnapshot.contentFingerprint`.
2. **Approval Invariant:** Any post-approval edit or evidence change must continue to invalidate export eligibility (`409`) until the user explicitly re-approves.
