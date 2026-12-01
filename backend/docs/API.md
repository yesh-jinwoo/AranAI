# API usage — Phase 2

Base URL: `http://localhost:8000`.

## Health checks

```bash
curl http://localhost:8000/health
curl http://localhost:8000/api/v1/health
```

Successful response:

```json
{"status":"ok","database":"available","version":"0.1.0"}
```

If PostgreSQL is unavailable, the API returns HTTP `503` with a safe `database_unavailable` error; it does not disclose a connection string or driver error.

## Prepared contracts

Pydantic contracts mirror the existing frontend for incident creation/editing, message submission, category confirmation, and report creation. Those workflow routes are intentionally not exposed until approved later phases, so they cannot create incomplete records.

All errors use:

```json
{"error":{"code":"request_validation","message":"Request validation failed.","details":[{"field":"body.content","message":"Field required."}]}}
```
