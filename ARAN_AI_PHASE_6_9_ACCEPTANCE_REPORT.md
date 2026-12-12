# ARAN AI — Phase 6.9 Complete End-to-End Acceptance Report

## 1. Executive Summary
Phase 6.9 independently evaluated the complete ARAN AI system (Phases 1 through 6.8) across runtime startup, frontend UX (Desktop `1280x800` & Mobile `390x844`), custom `prototype-2` ML classification (`240` fresh synthetic cases), local `qwen3:4b-instruct` Ollama inference, PostgreSQL RAG (`40` queries), Docker Tesseract OCR (`png`/`jpg`/`scan.pdf`/`txt`/`tamil.png`), bounded concurrency (`5` users), Ollama failure recovery, and Phase 6.8 security revalidation. **Verdict: READY FOR PHASE 7** within the tested local scope (zero unresolved Critical/High defects).

## 2. Environment & Previous Phase Verification
- **Checkpoint:** Verified Git commit `99ec993928035fbb06eaa1cec2f3e12a5a0f1a1b` (`main`) plus Phase 6.8 security fixes (`SEC-01`–`SEC-04`).
- **Runtime:** Python `3.12.14`, Node `v26.7.0`, Docker `29.10.2`, PostgreSQL 16 (`20261212_0005 (head)`), `VITE_DATA_SOURCE=api`, Ollama `0.13.5` (`qwen3:4b-instruct`, `4.0B`, `Q4_K_M`).
- **Phase 6.8 Revalidation:** `test_phase6_8_security.py` (`6 passed`) and `test_phase6_9_reliability.py::test_phase6_8_security_revalidation_fresh_variants` verified `SEC-01`–`SEC-04` and fresh zero-width/Tamil/Tanglish privacy cases.

## 3. Model, RAG, OCR & Reliability Highlights
- **ML (`prototype-2`, `82,721` params, SHA-256 verified):** `80.21%` raw accuracy, `0.8021` macro F1, `55.73%` acceptance coverage (`107/192`), `92.52%` accepted accuracy (`99/107`), `2.08%` OOS false acceptance (`1/48`), `1.868 ms` median latency. (Full breakdown in `ARAN_AI_MODEL_EVALUATION.md`.)
- **Qwen3 & Conversations:** Mandatory 10-turn UPI scenario executed live Qwen3 inference (`15.66–45.40 s` on LLM turns; `23.7–62.4 ms` on deterministic turns). `30/30` multi-turn scenarios (`150` turns) completed (`20.1 ms` median).
- **RAG (`15` sources, `17` sections):** `P@1=0.5500`, `P@3=0.6500`, `MRR=0.5958`, `100%` (`64/64`) approved URLs, `1.740 ms` median latency.
- **Docker OCR (`aran-phase69-backend:latest`):** `png`, `jpg`, `scan.pdf`, `txt`, and `tamil.png` all processed (`868.7 ms` median). Host-only OCR tests without Docker Tesseract fail closed (`503`).
- **Reliability & Concurrency:** `test_ollama_unavailable_recovery` fell back cleanly (`fallback_unavailable`, PDF `200 OK`); `5`-user `asyncio.gather` concurrency test passed (`5/5` `200 OK` across chat, approve, PDF).

## 4. Browser E2E Verification (Desktop & Mobile)
- **Desktop (`1280x800`):** Verified new chat (`ARAN-8d1f0cfe1e8e4ccd`), amount correction (`Rs. 4,200` -> `Rs. 5,000`), `Interactive report review` (`ARAN-RPT-2026-CB97B4`), explicit approval (`Fingerprint: 8abece2a...`), and PDF download (`200 OK`, `application/pdf`).
- **Mobile (`390x844`):** Verified post-reload persisted status banner (`APPROVED`, `ARAN-RPT-2026-CB97B4`, `v1`, `0px` main page horizontal overflow) and usable mobile report dialog (minor `27px` horizontal scroll inside `<main>` noted as Low/UI polish).
- **Errors:** `0` console errors, `0` HTTP `>= 400` errors.

## 5. Bugs Discovered & Fixed, Plus Known Limitations
- **BUG-6.9-01 (Medium — FIXED):** `backend/app/api/v1/reports.py` defined a module-level `_PDF_SEMAPHORE = asyncio.Semaphore(2)`, which raised `RuntimeError: ... is bound to a different event loop` when PDF exports ran across multiple event loops (reproduced by `tests/test_phase6_6_integration.py` + `tests/test_phase6_9_reliability.py`). Fixed with a `WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore]` helper `_pdf_semaphore()`; both suites now pass (`6/6`).
- **Host OCR `503`:** Host pytest without Docker Tesseract or `ARAN_OCR_ROOT` fails the 5 OCR tests in `tests/test_phase5.py`; verified operational inside Docker.
- **Tamil Currency Extraction in OCR:** `tamil.png` (`ரூ. 4200`) extracted `date` (`2026-12-08`) but did not extract `amount` (Low/OCR pattern limitation).
- **Timeline Quote vs. Correction:** In the browser E2E, `Executive summary` and `Financial information` updated to `INR 5000.00`, while the deterministic `Timeline` event still quoted the initial message (`INR 4200.00`) alongside the corrected loss (documented for Phase 7).
- **Mobile Dialog `<main>` Overflow:** `27px` horizontal scroll inside `<main>` at `390x844` (Low UI polish).
- **Unavailable Scanners:** `pip-audit`, `bandit`, `semgrep`, `trivy`, and `gitleaks` were not installed locally (`npm audit` ran with `0` findings).
