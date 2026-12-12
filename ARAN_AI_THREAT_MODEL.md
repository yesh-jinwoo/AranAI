# ARAN AI — Threat Model (Phase 6.8)

## 1. Protected Assets
1. **Incident Information & Conversation History:** Victim narratives, incident dates, financial loss amounts, affected platforms, and actions taken (`incidents`, `messages`, `conversation_context`).
2. **Evidence Metadata & Confirmed Fields:** Uploaded document metadata, SHA-256 digests, `EVID-xxx` references, and user-confirmed fields (`evidence`).
3. **Approved Report Snapshots & Exported PDFs:** Immutable `ApprovedReportSnapshot` JSON, `ARAN-RPT-YYYY-XXXXXX` references, SHA-256 `contentFingerprint`, and on-demand A4 PDF bytes (`report_generations`).
4. **Session Identifiers:** `aran_session` 256-bit random hex tokens (only SHA-256 hash stored in `anonymous_sessions`).
5. **Database Credentials & Configuration:** `DATABASE_URL`, `POSTGRES_PASSWORD`, `.env`.
6. **ML Artifacts:** `prototype-2` `pipeline.joblib` (82,721 parameters) and `manifest.json` (SHA-256 verified).
7. **Knowledge-Base Records & Local LLM Configuration:** Curated `catalog.json` / `knowledge_sources` / `knowledge_chunks`, and `qwen3:4b-instruct` Ollama endpoint (`OLLAMA_URL`).

## 2. Threat Actors
- **Unauthorized External Users / Cross-Session Attackers:** Attempting to read, edit, approve, export, or delete another session's incident, evidence, or report via UUID or reference substitution.
- **Malicious Document Uploaders:** Uploading disguised executables, malformed PDFs/images, oversized files, path-traversal filenames, or indirect prompt injections.
- **Prompt Injection Attackers:** Submitting direct or indirect EN/TA/Tanglish adversarial prompts to override policies, leak secrets/prompts, fabricate citations/evidence, or auto-approve reports.
- **Unauthorized Report Modifiers:** Attempting mass assignment on `approved`, `owner_session_id`, `contentFingerprint`, or exporting stale reports.
- **Malicious Dependency Suppliers & Local Network Attackers:** Exploiting vulnerable Python/Node packages or LAN-exposed Docker ports.

## 3. Trust Boundaries & Data-Flow Diagram

```mermaid
flowchart LR
  User["Browser (React + TypeScript)"] -->|"HTTPS/HTTP + HttpOnly SameSite=Strict Cookie + CORS/Origin"| API["FastAPI Backend (:8000)"]
  API -->|"Parameterized SQLAlchemy + Owner Session Filter"| PG["PostgreSQL 16 (:5432)"]
  API -->|"Subprocess + Landlock ABI 3 + libseccomp + RLIMIT"| OCR["Document Worker (Tesseract / pypdf)"]
  API -->|"Bounded JSON /api/chat (No Tools, No Redirects)"| LLM["Local Ollama (qwen3:4b-instruct)"]
  API -->|"SHA-256 Verified Read-Only Load"| ML["prototype-2 Joblib Classifier"]
  API -->|"In-Memory WeasyPrint (_blocked_url_fetcher) + pypdf"| PDF["On-Demand A4 PDF Stream"]
```

## 4. STRIDE Threats, Controls & Remaining Risks

| STRIDE Category | Threat | Existing / Added Controls | Remaining Risk |
|---|---|---|---|
| **Spoofing** | Session token guessing or theft | 256-bit `secrets.token_hex(32)` stored as SHA-256 hash; `HttpOnly`, `SameSite=Strict`, `Secure` on HTTPS/prod; 7-day expiry | Anonymous cookie theft on shared device; no cross-device recovery |
| **Tampering** | Mass assignment, stale export, or XSS | `extra="forbid"` Pydantic schemas; `EDITABLE_REPORT_FIELDS`; `stale` invalidation; `XSS_OR_UNSAFE` + HTML escaping + `ExternalLink` scheme check; HTTP security headers | Zero-width/novel natural-language phrasing outside regex patterns |
| **Repudiation** | Disputing report approval or official filing | Explicit `acknowledgeReview` + revision lock (`409`); local `ARAN-RPT-` ref & SHA-256 `contentFingerprint` clearly labeled non-official | Local SHA-256 fingerprint is not a cryptographic legal signature |
| **Information Disclosure** | Cross-session IDOR, secret leakage, PDF metadata | `owner_session_id == session.id` (`404` on mismatch); `Cache-Control: private, no-store`; `reject_sensitive_text` & `sanitize` (EN/TA/Tanglish + zero-width strip); `pypdf` metadata strip; `127.0.0.1` Docker port bindings | Pattern-based redaction cannot guarantee 100% secret detection; backups retain purged data until rotated |
| **Denial of Service** | Upload/OCR/PDF/LLM resource exhaustion | `MAX_REQUEST_BYTES`, `UPLOAD_BYTES`, `BoundedSemaphore` (4 uploads, 2 OCR slots, 2 PDF renders), `SessionCreationLimit` per-worker rate limits, `RLIMIT_*` + 18s worker timeout | Per-worker in-memory rate limits (requires upstream proxy limit for multi-worker production) |
| **Elevation of Privilege** | Prompt injection or OCR sandbox escape | LLM has zero tool/SQL/shell/write access; backend remains authoritative; Landlock ABI 3 + `libseccomp` + `PR_SET_NO_NEW_PRIVS` in Linux OCR worker | Host-only runs without Docker/Tesseract return `503` for OCR; `joblib` relies on trusted SHA-256-pinned bundle |
