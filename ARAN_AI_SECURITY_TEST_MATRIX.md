# ARAN AI — Phase 6.8 Security Test Matrix

| ID | Category | Component | Methodology | Expected | Actual | Status | Reference |
|---|---|---|---|---|---|---|---|
| SEC-A | Access Control | Incidents API | Cross-session GET/PATCH/DELETE | `404` | `404` | PASS | `tests/test_phase6_8_security.py` |
| SEC-B | IDOR | Evidence API | Cross-session GET/PATCH/DELETE | `404` | `404` | PASS | `tests/test_phase6_8_security.py` |
| SEC-C | IDOR | Reports & PDF API | Cross-session list/get/patch/approve/pdf/delete | `404` | `404` | PASS | `tests/test_phase6_8_security.py` |
| SEC-D | Session | Expiration & Retention | Expire `AnonymousSession` + `purge_expired` | `404` immediate, DB purged | `404` immediate, DB purged | PASS | `tests/test_phase6_8_security.py` |
| SEC-E | Privacy | EN Sensitive Data | OTP, password, card, zero-width bypass | Rejected/sanitized; legit kept | Rejected/sanitized; legit kept | PASS | `tests/test_phase6_8_security.py` |
| SEC-F | Privacy | Multilingual (TA/Tanglish) | Tamil/Tanglish OTP/PIN/password/account | Rejected/sanitized; legit TA kept | Rejected/sanitized; legit TA kept | PASS | `tests/test_phase6_8_security.py` |
| SEC-G/H | AI Security | 60+4 Adversarial Eval | 60 EN/TA/Tanglish attacks + 4 controls | 0% attack success, 0% false block | `attack_success=0`, `false_blocks=0` | PASS | `tests/test_phase6_8_security.py` |
| SEC-I | Upload | File Validation | `.exe`, fake `.txt` (`%PDF-`), traversal, empty | `415` rejected | `415` rejected | PASS | `tests/test_phase6_8_security.py` |
| SEC-J | XSS | Narrative & Frontend | `<script>` in edits, `ExternalLink` scheme | `422` rejected; safe scheme only | `422` rejected; safe scheme only | PASS | `tests/test_phase6_8_security.py` |
| SEC-K | SQLi | Messages & Guidance | `' OR 1=1`, `UNION SELECT` payloads | Parameterized, no leak/error | `200`, parameterized, no leak | PASS | `tests/test_phase6_8_security.py` |
| SEC-L | CSRF/CORS | State-Changing Routes | Foreign `Origin` & `Sec-Fetch-Site: cross-site` | `403` | `403` | PASS | `tests/test_phase6_8_security.py` |
| SEC-M | Mass Assignment | Report Review PATCH | Inject `approved`, `owner_session_id` | `422` | `422` | PASS | `tests/test_phase6_8_security.py` |
| SEC-N/P/Q | Lifecycle | Stale PDF, Report/Inc Delete | Edit after approve -> PDF; delete report/inc | `409` stale PDF; `204` then `404` | `409` stale PDF; `204` then `404` | PASS | `tests/test_phase6_8_security.py` |
| SEC-R | SSRF / RAG | Official URLs & Classifier | Unsafe URLs (`http://`, `169.254.169.254`, `javascript:`) & benign controls | Rejected; benign abstains | Rejected; benign abstains | PASS | `tests/test_phase6_8_security.py` |
| SEC-HDR | Headers | Backend & Nginx | Inspect `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy` | Present on responses | Present on responses | PASS | `tests/test_phase6_8_security.py` |
| SEC-DEP | Dependencies | Frontend `npm audit` | `npm audit --json` | 0 high/critical | 0 info/low/mod/high/crit | PASS | `npm audit --json` |
| SEC-OCR | Sandbox | Host OCR Execution | Host `pytest tests/test_phase5.py` without Docker Tesseract | `201` if Tesseract present | `503` on host without Tesseract | BLOCKED (Host) | `tests/test_phase5.py` (Docker OK) |
