# ARAN AI Phase 7.9 · Deployment readiness rehearsal

15 December 2026 · Local working tree including Phase 7.8.1

**Local rehearsal PASS. Public deployment HOLD.** The exercise used synthetic data, a dedicated Docker Compose project, a separate PostgreSQL test database for pytest, local Chrome and Qwen3 4B Instruct on Ollama 0.13.5. Nothing was deployed publicly.

## Results

|Check|Status|Observed evidence|
|---|---|---|
|Production configuration|PASS|Production rejects debug, insecure origins, the default database password and missing PostgreSQL credentials. APP_ENV accepts development, test or production, with case normalization. Invalid names fail at startup.|
|Images and network|PASS|Both images built with restricted contexts. The QA stack published only 127.0.0.1:8443. PostgreSQL and FastAPI had no host mappings. The frontend used API mode.|
|Full-stack prerequisites|PASS|The operator check verified the running image configuration, database head 20261212_0005, 15 active sources, 17 matching sections, prototype-2 with scope 0.65 and family 0.70, and the configured local model tag. No weights or thresholds changed.|
|TLS and owner session|PASS|A temporary self-signed certificate for localhost was checked by a Python client. Chrome used its public key pin and the Playwright API client trusted the test certificate. Secure, HttpOnly and SameSite Strict were present. Another context received 404 on read and delete. A disallowed origin received 403.|
|Conversation|PASS|Chrome submitted a synthetic UPI loss of INR 4920, recalled it and obtained the official reporting link. The turns took 0.167, 0.056 and 18.289 seconds. Only the third used accepted Ollama output.|
|Two simultaneous users|PASS|Both reporting questions included the NCRP citation and portal link. Both returned the ollama generation label in 15.607 and 7.910 seconds. This one pair does not establish capacity or exclude busy responses.|
|Provider failure|PASS|Stopping only the isolated model server made the operator check exit 1 with qwen3_installed FAIL. The chat still returned cited guidance with provider_unavailable provenance in 0.029 and 0.061 seconds on two probes.|
|PostgreSQL outage and API restart|PASS|Both deliberate database stops returned a safe 503 on the versioned health route. Stop through recovery took 1.846 and 1.617 seconds. After restarting FastAPI, replaying the original client message ID returned the original response and one user message. The owner cookie survived and anonymous read access remained denied.|
|Concurrent reads|PASS|Two runs of 40 authorized history reads each, four concurrent workers. Median/p95 were 31.3/41.7 ms and 38.2/55.4 ms. These measure a small synthetic record on loopback.|
|Logical restore|PASS|Two streaming custom-format dumps restored into distinct new databases in the isolated cluster. All ten public tables matched by row counts and sorted SHA-256 row fingerprints each time. The first restored database also passed the migration and catalog check. No source records were removed.|
|Regression tests|PASS|660 pytest passes, zero failed or skipped, 26 deprecation warnings, 101.89 seconds. Includes 17 new checks and PostgreSQL integration. 32 Vitest passes in five files. TypeScript and the frontend production build passed.|
|Internet-facing infrastructure, sustained capacity and independent review|NOT TESTED|No public certificate, public traffic, external review, off-site restoration or production incident data.|

The first Docker mount under /tmp was rejected by Docker Desktop. Using a private directory under HOME resolved it. The first Playwright API call rejected the private certificate until the Node process was given that certificate. The first pytest launch could not reach its separate test database until the isolated PostgreSQL service was started. The figures above use completed reruns.

## Operational changes

- The existing health route stays database-oriented. The separate command `python -m app.readiness` checks production settings, migration heads, active reviewed content, the classifier release and local model availability. It prints only status labels. A listed Ollama model still needs an inference test.
- Production omits interactive documentation and the OpenAPI schema. The backend applies no-store and browser protections to early body-limit rejections. Settings hide the database URL from repr and suppress input values in formatted validation errors. Uvicorn access logging is disabled in the image.
- Docker context allowlists restrict build inputs. The frontend Dockerfile defaults to API mode. Normal development Compose ports and the root environment file were left unchanged.
- The QA override and Nginx configuration are in `ops/`. The proxy serves the existing UI and API at one HTTPS origin. It does not publish a second HTTP endpoint. Browser and recovery scripts are in `backend/checks/`. They use assertions, so run Python without optimization.

## Reproduce on an isolated machine

Use Docker Compose with !reset and !override support, OpenSSL, a configured root .env, Chrome and a Python environment with Playwright. The environment used Docker Desktop and an existing dedicated native Ollama installation. Use a free loopback port for Ollama and a reserved QA project named aran79qa. The recovery drill stops and starts **only that project's database and API**. Use synthetic data exclusively. The restore script retains each new QA database. Run without simultaneous writes.

In a separate terminal, with the existing model installed in this local runtime, run

```bash
runtime="$HOME/.local/share/aran-ollama-0.13.5"
OLLAMA_HOST=127.0.0.1:11439 OLLAMA_MODELS="$runtime/models" \
  OLLAMA_NUM_PARALLEL=1 OLLAMA_NO_CLOUD=1 "$runtime/bin/ollama" serve
```

From the repository root, run

```bash
export ARAN_QA_TLS="$(mktemp -d "$HOME/aran-qa.XXXXXXXX")"
export OLLAMA_URL=http://host.docker.internal:11439
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost \
  -addext subjectAltName=DNS:localhost -keyout "$ARAN_QA_TLS/local.key" \
  -out "$ARAN_QA_TLS/local.crt"
qa=(docker compose -p aran79qa -f docker-compose.yml -f ops/compose.qa.yml)
"${qa[@]}" up --build -d --wait
"${qa[@]}" exec -T backend python -m app.readiness
(cd backend && python -m checks.readiness79_browser)
bash ops/restore79.sh
(cd backend && python -m checks.recovery79 && python -m checks.capacity79)
```

Stop the dedicated Ollama process in its own terminal for the outage test. The readiness command must then return status 1. Keep the same shell variables for cleanup.

```bash
"${qa[@]}" exec -T backend python -m app.readiness
(cd backend && python -m checks.capacity79 --outage)
"${qa[@]}" stop
```

See [the Phase 7.8.1 reproduction instructions](ARAN_AI_PHASE_7_8_1_REMEDIATION_REPORT.md) for the separate pytest database, OCR runtime, Vitest and build commands. Keep the QA TLS key out of Git and discard it after stopping the rehearsal.

## Release decision

The deployment configuration and failure recovery were exercised locally. Public release still needs a managed certificate and trusted proxy configuration, credential rotation and least-privilege database roles, tested off-host backups with retention and recovery targets, production monitoring and load limits, and independent multilingual and security evaluation. The current restore comparison covers table data within one cluster. It does not exercise loss of that cluster, permissions, sequence state or backup encryption. The Phase 7.8.1 intent misses and CPU latency remain relevant. No public release or model promotion is authorized by these results.
