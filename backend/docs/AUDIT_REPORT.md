# ARAN AI — Complete Application & ML Audit Report

**Date**: 2026-12-08  
**Scope**: Full-stack application audit (Frontend, FastAPI Backend, PostgreSQL 16, Security) and Phase 4 / 4.1 / 4.2 ML Optimization.

---

## 1. Environment & Baseline Verification

- **Python**: `3.12.14` (`backend/.venv`)
- **Node.js / Frontend**: React 19, TypeScript, Vite 8, Tailwind CSS 4
- **Database**: PostgreSQL 16 (`alembic` migrations `20261130_0001` and `20261207_0002`)
- **Baseline Tests**:
  - Frontend: `23 passed` (Vitest), `tsc --noEmit` passed, `vite build` passed.
  - Backend (isolated PostgreSQL 16): `121 passed, 0 failed, 0 skipped`.

---

## 2. Application & Security Audit Summary

- **Frontend (`frontend/src/`)**:
  - `VITE_DATA_SOURCE` defaults to `api` in `src/lib/env.ts` (no silent fallback to mock).
  - `capabilities` (`pdf: false, uploads: false`) returned by backend are respected in `ChatConversationPage.tsx`, `IncidentSummaryCard.tsx`, and `ProgressRail.tsx`.
  - Sensitive input warnings (`sensitiveInput.ts`) and error handling (`apiClient.ts`) verified.
- **Backend (`backend/app/`)**:
  - Anonymous-session cookie (`aran_session`, `HttpOnly`, `SameSite=Strict`, `Secure` under HTTPS/prod, SHA-256 hashed in `anonymous_sessions`) enforces per-incident ownership (`404` on cross-session access).
  - Origin / `Sec-Fetch-Site: cross-site` CSRF checks enforced on non-GET/HEAD requests (`403`).
  - `body_limit` middleware enforces `max_request_bytes` (`1 MiB`) for both `Content-Length` and chunked streams (`413`).
  - `sanitize()` / `sanitize_tree()` redact secrets before persistence, inference, and API serialization.
  - `SQLAlchemyError` handler returns safe `503 database_unavailable` without leaking credentials.
  - `load_detector()` verifies `manifest.json` package versions and SHA-256 before `joblib.load()`, falling back safely to `RuleDetector` on missing/corrupted artifacts.

---

## 3. Phase 4.1 Failure Root Cause & Phase 4.2 Resolution

### Why Phase 4.1 Failed
1. **Previous Linear SVM (`0.55` calibrated family threshold, `0.50` scope gate)**: Improved local macro-F1 (`0.876`) but accepted `1/8` local probes and `11/50` routine `BANKING77` queries (`no_additional_accepted_errors: False`, `external_no_regression: False`).
2. **Phase 4.1 Optimization NB (`0.60` family, `0.70` scope)**: Fixed local errors (`0/12`) and external false accepts (`0/160`), but accepted only `1/96` `BANKING77` disputed-payment queries (vs. `5/96` for `prototype-1`) because `train` had `172` short `clinc-finance` negatives and zero short incident positives.
3. **Language-Scope Confound**: In `train`, Tamil (`36` incidents vs. `6` `clarify`) and Tanglish (`40` vs. `6`) were heavily skewed toward incidents, causing the char-n-gram gate to over-accept Tamil general questions (`fresh-55`).

### Phase 4.2 Improvements (`backend/ml/phase42/`)
- Kept `test` (60 rows) and `external` (256 rows) **100% frozen**.
- Added 62 curated, `Overlap`-screened (`>= 0.85` blocked) short English, Tamil, and Tanglish incident & `clarify` examples to `train` and `validation` (`925` total rows).
- Tuned the 8-class family estimator and binary scope gate (`word+char`, `C=2.0`, `class_weight=None`) on `validation` only.

### Final Comparison (`backend/ml/phase42/results/final.json`)

| Metric | `prototype-1` (Previous) | `prototype-2` (Phase 4.2) |
|---|---:|---:|
| Forced-choice Accuracy (48 local) | `0.6042` | **`0.8958`** |
| Forced-choice Macro-F1 (48 local) | `0.6542` | **`0.8968`** (+0.2426) |
| Log loss / Brier | `1.1688` / `0.4990` | **`0.5636`** / **`0.2197`** |
| Median / p95 Latency (ms) | `1.35` / `1.45` | **`1.31`** / **`1.48`** |
| Local Decisions (48 inc / 12 probes) | `8` correct, `0` wrong, `0` false accept | **`22`** correct, **`0`** wrong, **`0`** false accept |
| External BANKING77 (96 fin / 160 benign) | `5` correct, `0` wrong, `0` false accept | **`7`** correct, **`0`** wrong, **`0`** false accept |

All 5 acceptance criteria passed (`eligible: true`).

---

## 4. Active Release & Rollback

- **Active Artifact**: `backend/app/ml/artifacts/pipeline.joblib`
- **SHA-256**: `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9`
- **Manifest**: `backend/app/ml/artifacts/manifest.json` (`model_version: "prototype-2"`, `threshold: 0.7`, `scope_threshold: 0.65`)
- **Rollback to `prototype-1`**:
  ```bash
  cd backend
  cp ml/phase41/rollback/prototype-1/{manifest.json,pipeline.joblib} app/ml/artifacts/
  ```

---

## 5. Verification Commands & Results

- **Backend (isolated PostgreSQL 16)**: `123 passed, 0 failed, 0 skipped` (`pytest -v` with `TEST_DATABASE_URL`)
- **Frontend**: `23 passed` (`npm test`), `tsc --noEmit` passed, `vite build` passed
- **Live Browser E2E (Chrome + Vite API mode + FastAPI + PostgreSQL 16)**: `PASS: Chrome rendered the live ML proposal and PostgreSQL stored its score. 0.7770269784178127`
