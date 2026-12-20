# ARAN AI release candidate · 20 December 2026

**Local rehearsal passed. Public launch remains on hold.** The new [runbook](ops/RELEASE.md) is for an isolated synthetic deployment. Nothing was published. No user database, existing worksheet, trained model or classification threshold was changed.

## What was exercised

| Check | Result | Evidence |
|---|---|---|
| Frontend and backend Docker builds | PASS | Both built from the project Dockerfiles. The release script matched running image IDs against the newly built tags. The backend image passed pip check. |
| Database separation | PASS | Five migrations through 20261212_0005 and catalog sync ran in a one-shot job. The web role cannot own tables, create schema objects, truncate tables or modify knowledge and migration records. No owner secret mounted in the API. The initial permissions probe encountered SQLSTATE 42P01. Checking relations by OID fixed it. |
| HTTPS and session protection | PASS | Only nginx published 127.0.0.1:8443. Chrome verified the test certificate using its key pin, secure HttpOnly Strict cookies, denied cross-session reads and deletes, and a 403 response to an unrelated origin. |
| Knowledge, classifier and inference | PASS with latency limitation | 15 sources and 17 sections matched. Prototype-2 loaded with unchanged 0.65 scope and 0.70 family thresholds. The Qwen3 4B Instruct tag was available. Chrome returned urgent guidance in 0.323 s, amount recall in 0.082 s and accepted Ollama reporting guidance in 5.097 s on the rebuilt stack. |
| Load and fallback | Mixed | The preliminary run using a cached backend during builds and tests timed out in 45.343 s and still supplied the reporting link. This is not a controlled benchmark. The strict final check requires actual Ollama output. Two independent pairs returned accepted Ollama labels in 19.698/9.688 s and 20.583/10.799 s. |
| Throttling and retries | PASS after investigation | A pair attempted immediately after the read drill failed an HTTP status assertion. Its exact status was not logged. A separate reproduction served 35 of 45 immediate requests and rejected 10 with JSON 429. Both following messages received 429 and succeeded after five seconds. Replays kept one user message each. The limit was not relaxed. |
| OCR and reports | PASS | HTTPS served voice scripts, extracted a synthetic screenshot amount, accepted a user correction, reopened the saved draft and rejected stale confirmation. The local demo separately passed worksheet conflict handling, draft print isolation, English and Tamil short PDFs and long pagination. Serving scripts does not establish voice recognition quality. |
| Restart and persistence | PASS | Database outage returned safe 503. Recovery took 2.008 s including stop. API restart preserved owner history, rejected anonymous reads and replayed the original response without duplication. Four clients completed 40 reads with six throttled attempts retried. Median 55.1 ms and p95 341.6 ms include retry delays. |
| Independent restore | PASS within scope | A custom-format logical dump restored to a second network-isolated PostgreSQL cluster in memory. All ten public tables matched by counts and sorted row fingerprints. The script also compares public sequences when present. This excludes privilege restoration, remote storage, encryption and disaster recovery after host loss. |
| Automated regression | PASS | Host Python 3.12 suite with isolated PostgreSQL and OCR runtime passed 678 tests in 190.71 s with 26 deprecation warnings. Vitest passed 47 tests. TypeScript and production frontend build passed. No failed or skipped tests in those two suites. Browser and operational drills are additional checks. |

## Release boundaries

The rehearsal uses a two-day self-signed localhost certificate. A real deployment requires a target host, managed certificate, domain, verified proxy trust limits, credential lifecycle, tested encrypted off-site backups, retention controls, monitoring and sustained load testing. The single local CPU and shared rate limits need representative deployment testing. Tamil dictation remains experimental. Public use with sensitive incident data also needs independent security and multilingual review. The app only prepares reports. It does not file complaints.
