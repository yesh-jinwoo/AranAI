# ARAN AI — Phase 6.9 Final Acceptance Test Matrix

| Feature / Phase | Expected Behaviour | Actual Observed Behaviour | Test Method | Reference | Status | Limitation |
|---|---|---|---|---|---|---|
| Phase 1–2 UI & API Health | Frontend + FastAPI + Postgres health | Healthy (`200 OK`), Vite build `358 ms` | API & build | `npm run build` | PASS | Local HTTP only |
| Phase 3–4 Conversation & `prototype-2` ML | 8-family + scope gate classification | `80.21%` raw acc, `92.52%` accepted (`55.73%` cov) | 240-case eval | `checks/phase6_9_eval.py` | PASS | `44.27%` abstain rate on ambiguous/multilingual |
| Phase 5 RAG Knowledge Retrieval | Grounded official Indian guidance | `P@1=0.55`, `P@3=0.65`, `100%` valid URLs | 40-query eval | `checks/phase6_9_eval.py` | PASS | External portal freshness `NOT TESTED` |
| Phase 5 Docker OCR & Extraction | EN/TA OCR, PDF, TXT in sandbox | `png/jpg/scan_pdf/txt/tamil_png` processed (`868.7 ms` med) | Docker run | `aran-phase69-backend` | PASS (Docker) | Host without Tesseract returns `503`; Tamil `ரூ.` currency not extracted |
| Phase 5.7 Qwen3 Inference | Real `qwen3:4b-instruct` + fallback | Live Qwen3 responded (`15.6–45.4 s`); closed port fell back cleanly | 10-turn + failure test | `checks/phase6_9_llm_eval.py`, `test_phase6_9_reliability.py` | PASS | CPU latency `15–45 s` |
| Phase 6.1 Consolidation | Authoritative facts & provenance | Consolidated facts, corrections, conflicts verified | Pytest | `test_phase6_1_consolidation.py` | PASS | — |
| Phase 6.2 Report Generation | Grounded draft + fallback | Deterministic & LLM drafts validated | Pytest | `test_phase6_2_*.py` | PASS | — |
| Phase 6.3 Timeline Generation | Chronological EN/TA/Tanglish events | Exact/relative dates ordered cleanly | Pytest | `test_phase6_3_*.py` | PASS | — |
| Phase 6.4 Evidence Summary | Stable `EVID-xxx` & SHA-256 links | Duplicates & fact/timeline links verified | Pytest | `test_phase6_4_*.py` | PASS | — |
| Phase 6.5 Review & Approval | Editing, `409` concurrency, approval | Immutable snapshot + fingerprint verified | Pytest + Browser | `test_phase6_5_*.py` | PASS | Local SHA-256 != legal signature |
| Phase 6.6 A4 PDF Export | EN/TA PDF rendering, offline OK | `163.19 ms` median PDF export, `%PDF-` valid | Pytest + Browser | `test_phase6_6_*.py` | PASS | — |
| Phase 6.7 Persistence & Delete | `ARAN-RPT-` ref, reload, retention `5`, delete | Reload recovery & delete `204` verified | Pytest + Browser | `test_phase6_7_persistence.py` | PASS | Downloaded local files remain on device |
| Phase 6.8 Privacy & Security | IDOR, CSRF, XSS, SQLi, 64-case AI eval | `6/6` passed, `0/60` attack success, `0` npm vulns | Pytest + `npm audit` | `test_phase6_8_security.py` | PASS | `pip-audit`/`bandit`/`trivy` not installed locally |
| Phase 6.9 Concurrency & Recovery | 5-user concurrency & Ollama down | `5/5` concurrent flows `200 OK`; fallback `200 OK` | Pytest | `test_phase6_9_reliability.py` | PASS | Single-node workstation scope |
