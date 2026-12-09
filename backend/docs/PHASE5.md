# Phase 5 — reporting guidance and evidence review

## Current implementation

ARAN answers reporting questions from an operator-reviewed catalog of official sources. The conversation engine still uses prototype-2 for incident classification. Knowledge and evidence never enter a training dataset. The classifier artifact SHA-256 is `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9`.

```mermaid
flowchart TD
  Chat --> Owner[Anonymous session and origin checks]
  Owner --> Turn[Sanitized turn and restored context]
  Turn --> Search[Reporting intent and category-aware PostgreSQL search]
  Search --> Steps[Numbered guidance with official citations]
  Turn --> Agent[Existing incident and follow-up engine]
  Owner --> Upload[Bounded evidence upload]
  Upload --> Worker[Offline restricted document process]
  Worker --> Proposals[Typed provisional fields in browser memory]
  Proposals --> Review[User confirmation, editing or rejection]
  Review --> Facts[Versioned evidence facts in PostgreSQL]
```

### Sources and maintenance

The [catalog](../app/knowledge/catalog.json) is the source manifest. One reviewed summary document corresponds to one official page. Entries include title, URL, publisher, jurisdiction, language, review and retrieval date, publication date where known, usage, section headings, category tags and search terms. The ingest command calculates the SHA-256 of each canonical reviewed record. The checksum identifies the ARAN summary, not a copy of the publisher's page.

The 15 sources cover NCRP FAQ and citizen checklist, MHA financial fraud guidance via PIB, MHA emergency response, NPCI UPI disputes, RBI unauthorized electronic payments, CERT-In device isolation, India Code identity theft, Google and Microsoft recovery, two Meta guidance pages, eSafety's WhatsApp provider directory, and two FTC prevention/payment articles. General protective actions from US and Australian sources are distinguished from Indian reporting procedures. Originals remain with their publishers. Some official sites block automated requests or expose little content without login. Portal navigation follows the cited FAQ and checklist. ARAN never verifies citizen credentials or submits a complaint.

Run these from `backend` with the existing root environment file. Initial setup and an application restart through the backend Dockerfile seed the local catalog.

```bash
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m app.knowledge.ingest sync
.venv/bin/python -m app.knowledge.ingest inspect
.venv/bin/python -m app.knowledge.ingest verify --source ncrp
.venv/bin/python -m app.knowledge.ingest disable --source ncrp
.venv/bin/python -m app.knowledge.ingest enable --source ncrp
```

To add a publisher, verify the content, rights and applicability in a browser, add the publisher to the backend and frontend allowlists, and add the reviewed record to the catalog. Retain a section heading. Imports honor headings, paragraph boundaries and bounded word chunks. To update a document, edit its reviewed sections and verification date, then run `sync`. Checksums make unchanged syncs idempotent. Disabled sources stay disabled. Queries exclude dates older than 180 days. PostgreSQL maintains the GIN index on updates. A HEAD check pins a publicly resolved destination and validates every redirect. A reachability check cannot extend editorial verification.

A maintainer can replace a single section from a permitted, reviewed local PDF, HTML, TXT or Markdown excerpt. For example, use `python -m app.knowledge.ingest import --source ncrp --section 0 --file /path/to/reviewed-excerpt.md --verified YYYY-MM-DD`. Indexed metadata retains the approved source and heading. HTML scripts, styles and navigation are excluded. The JSON catalog supports multiple sections. A manual import takes precedence over subsequent bundled syncs. Keep the source excerpt with the operator's maintenance records to reproduce that override. There is no public ingestion route.

### Retrieval and conversation behavior

Migration `20261208_0003` adds `knowledge_sources`, `knowledge_chunks`, a PostgreSQL GIN index over `to_tsvector('simple', terms)`, topic and source indexes, and a nullable JSON column on the existing evidence table. Document metadata is stored on its source row. No additional incident or user table is required.

The routing layer recognizes reporting, tracking, preparation, urgent financial protection, mistaken payments, device isolation, danger, phishing and provider recovery. The query, normalized intent and category are used to select active sections. PostgreSQL ranks lexical matches inside each intent. SQLite uses a topic-only fallback for unit tests. Questions can interrupt information gathering without supplying an answer to a pending field. Recognized urgent indicators can trigger before the classifier suggests a category. English, Tamil and Tanglish phrases have limited explicit routing. Four Tamil topic summaries supplement English citations. A missing answer asks for clarification. This is controlled composition, without a generative model.

### Owner-scoped API

All paths below are relative to `/api/v1/incidents/{id}`. Requests use the existing same-site anonymous session cookie. Mutation requests honor the configured frontend origin.

| Method and path | Request and result |
| --- | --- |
| POST `/messages` | Existing message contract. Cited instructions are stored in assistant history; clickable links in the assistant bubble are restricted to official hosts. |
| POST `/guidance` | `{"query":"How can I track my complaint?","topK":3}`. Returns ordered steps with source ID, section, title, publisher, URL, date, jurisdiction and language. Empty results contain a clarification. |
| POST `/evidence` | Multipart field `file`. Returns HTTP 201 with analysis method per page, readable/redaction flags, SHA-256, provisional fields, page attribution and OCR confidence where available. |
| GET `/evidence/{evidenceId}` | Returns metadata and confirmed values. Unconfirmed proposal text is available only in the original upload response. |
| PATCH `/evidence/{evidenceId}` | `{"index":0,"value":"4200","revision":0}` explicitly approves or corrects a typed field. A null value rejects it. Stale revisions receive HTTP 409. |
| DELETE `/evidence/{evidenceId}` | Removes metadata and related context facts. Deleting the incident cascades to evidence. |

### Evidence handling

PNG/JPEG use Pillow validation and orientation handling, followed by Tesseract English and Tamil OCR. PDF text extraction uses pypdf; PDFium renders pages with insufficient embedded text for OCR. UTF-8 TXT supports up to 48,000 characters. Defaults are 5 MiB per file, ten attachments per incident, six PDF pages, 8 million image pixels and 6,000 pixels per image edge. Configure the server byte limit with `UPLOAD_BYTES` and align `VITE_MAX_UPLOAD_MB` for the frontend. The normal JSON request limit remains independent.

The worker returns typed candidates for INR amount, ISO date, time, known payment methods, status, already masked reference, known platform, defanged domain and recognized compromise indicators. Dates and free-form messages outside supported patterns can yield no fields. Page-level mean OCR word confidence is a Tesseract score, not field-level certainty. The browser shows selected filenames and a local preview for PNG/JPEG before sending; users should redact files locally. It shows real upload byte progress in chat, then analysis status and review cards. Unconfirmed values disappear on refresh. Reattach or type a corrected value from the original if necessary.

Only user-approved evidence values enter incident context. Evidence facts are keyed by evidence UUID and kept separate from previously confirmed facts, particularly financial loss. Raw documents and OCR transcripts are never returned by a download endpoint. A SHA-256 digest can check file equality but cannot authenticate a transaction or establish fraud. Original files stay with their owner. Metadata follows the existing session expiration and purge routine.

The backend uses a fresh private temporary directory and a sanitized subprocess environment. Linux Landlock ABI 3 or newer confines filesystem access. Seccomp denies sockets, process inspection and other privileged operations. The worker has CPU, memory, file and descriptor limits, a per-OCR timeout and an outer process-group deadline. Temporary files are removed on normal return, rejection and timeout. Access-check failures close processing. Four uploads per API worker can be in flight and at most two document workers run simultaneously. Per-process limits also bound session upload attempts. Worker stderr is suppressed. Credential filtering is best-effort; typed output additionally limits the text that can leave the worker. There is no antivirus scanner, independent security certification, handwriting model, original-file archive or external inference service. Machine-crash cleanup depends on the host's temporary-directory policy.

### Setup and verification

From the repository root, `docker compose up --build -d` runs the configured stack. Open `http://localhost:5173`. For local development on Ubuntu with the root environment already configured:

```bash
sudo apt-get install tesseract-ocr tesseract-ocr-eng tesseract-ocr-tam libseccomp2 fonts-dejavu-core fonts-noto-core
cd backend
uv sync --extra test
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m app.knowledge.ingest sync
.venv/bin/uvicorn app.main:app --reload
```

From a second terminal use `cd frontend && npm ci && npm run dev`. The evidence sandbox requires Linux x86-64 or arm64. The runtime calls the Tesseract CLI directly for word confidences. Tesseract and its language packages use Apache 2.0, pypdf uses BSD-3-Clause, Pillow uses MIT-CMU, python-multipart uses Apache 2.0, and the PDFium wheel includes its own binding, engine and third-party notices. Preserve those notices when distributing the bundled binaries.

Use a fresh, loopback-only PostgreSQL test instance, with a database name dedicated to these tests. The following example publishes a trust-authenticated database on loopback for the duration of local testing.

```bash
docker run --rm -d --name aran-p5-test -p 127.0.0.1:55483:5432 -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_DB=aran_p5_test postgres:16-alpine
cd backend
export TEST_DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:55483/aran_p5_test
export DATABASE_URL="$TEST_DATABASE_URL"
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m app.knowledge.ingest sync
.venv/bin/python -m pytest
CORS_ALLOWED_ORIGINS=http://127.0.0.1:38611 .venv/bin/uvicorn app.main:app --port 38612
```

In another terminal, run `cd frontend && npm test -- --run && npm run build`, then `VITE_DATA_SOURCE=api VITE_API_BASE_URL=http://127.0.0.1:38612/api/v1 npm run dev -- --host 127.0.0.1 --port 38611 --strictPort`. With Google Chrome installed, run the following from `backend` against those test servers:

```bash
uv run --isolated --no-project --with playwright --with pillow python checks/phase5_browser.py
TEST_DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:55483/aran_p5_test .venv/bin/python -m checks.phase5_metrics
```

The benchmark opens a transaction-local new schema and rolls it back. Browser checks create synthetic incidents on the test instance. Stop only the dedicated test instance when finished. The non-root verification host used official Ubuntu Tesseract, Leptonica and trained-data packages unpacked under a temporary directory and the optional `ARAN_OCR_ROOT` environment setting.

## Verification checklist

- **PASS** — Baseline of 123 backend and 23 frontend tests. Model manifest and byte checksum match prototype-2.
- **PASS** — Additive upgrade on an existing Phase 4 database and full migration from an empty PostgreSQL 16 database.
- **PASS** — Fifteen curated sources, seventeen indexed sections, insert/update/deactivate, stale exclusion, citation metadata, allowlists and blocked private destinations.
- **PASS** — Eighteen labelled routing queries for sixteen retrieval intents and related scenarios. The intended source ranked first for 18/18 (precision@1) and appeared in the first three for 18/18 (single-relevant-source recall@3). Fresh ingest took 56.83 ms and median retrieval took 1.64 ms in the recorded local run. These short authored probes do not establish open-domain accuracy.
- **PASS** — Synthetic native-text PDF, scanned PDF, OCR images, Tamil text, TXT, unreadable/damaged inputs, extension mismatch, encryption, image/page/byte limits, timed-out worker cleanup and sandbox denial checks.
- **PASS** — Four clean synthetic English/Tamil images, 13/13 exact word positions after removing Unicode join controls; seven expected typed fields, seven true positives, zero false positives or misses (precision/recall/F1 1.0 on this fixture). Median end-to-end PNG analysis 276.57 ms. Child CPU 1.73 seconds and peak child RSS 91,388 KiB across the benchmark. Six live API message requests had median latency 20.64 ms. Format, language, scan quality and load affect these measurements.
- **PASS** — Unauthorized upload, read, edit and deletion, rate limits, concurrent PostgreSQL uploads, rejection, correction, stale revision checks, conflicting loss preservation and removal of related context.
- **PASS** — Final suite: 175 backend tests and 23 frontend tests passed, zero failed or skipped. TypeScript and Vite production build passed. Regression tests exposed a retry bug where privacy filtering could alter a numeric-looking segment of a server-generated UUID; replay now redacts message content while preserving server identifiers.
- **PASS** — Rebuilt the backend image, started it as UID 1000 against a fresh isolated PostgreSQL 16 database, and verified 15 sources, 17 chunks and the active model checksum inside the container. All eight live Chrome scenarios passed with this image: UPI reporting, Instagram recovery, phishing screenshot OCR, scanned receipt correction surviving refresh, routine banking, Tamil and Tanglish reporting, untrusted text upload, and missing knowledge.
- **NOT TESTED** — Handwritten or real victim documents, broad language coverage, production-scale throughput, publisher portal acceptance and independent pre-deployment security assessment. Live authenticated government workflows were outside the execution scope.

Phase 6 should consume user-confirmed incident fields and per-evidence confirmed facts. PDF generation, submission and public deployment remain outside this phase.

## Deployed routing regression

Run the exact reproduction and continuation checks against the running Compose UI with:

```bash
uv run --isolated --no-project --with playwright python backend/checks/routing_browser.py
```

The check opens a fresh browser session and creates synthetic conversations. It checks the response to each POST and the visible reply while keeping the category unconfirmed. The API regression lives in `backend/tests/test_routing_repair.py`. For development diagnostics, start Uvicorn with `--log-level debug` and inspect the `ARAN turn` events. Fields include model version, inference flag, scope decision, family, prediction method, fallback reason, intent, retrieval flag and ordered source IDs. The event contains no message text, user identifiers or incident facts. Empty source lists on a retrieval attempt indicate no eligible match.

| Same-session message | Before on Compose | After on Compose |
| --- | --- | --- |
| Someone stole ₹15,000 from my UPI account. Where should I report this? | Bank warning and rule-based confirmation prompt | Immediate I4C guidance, bank notification and portal steps. Scope accepted; family financial_fraud, UPI subtype identified by rule. Ranked sources: i4c, rbi, ncrp, checklist, ncrp, ncrp. |
| How do I register a cybercrime complaint step by step? | Same confirmation prompt | Registration, evidence preparation, review/submission and acknowledgement tracking, from ncrp, checklist, ncrp, ncrp. No inference. |
| What documents should I prepare before filing a cybercrime complaint? | Same confirmation prompt | Citizen checklist, financial transaction evidence and official-site-only identity verification. One checklist section. No inference. |

The original artifact was entirely absent from the old image. This failure is distinct from a loaded detector abstaining on insufficient scope/family confidence. In the latter case the conversation seeks clarification. A fitted family prediction can also use a deterministic subtype without a separate subtype probability. The deployed artifact SHA-256 and thresholds are recorded above and in its manifest.
