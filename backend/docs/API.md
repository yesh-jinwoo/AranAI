# API usage — Phase 3

Create with POST /api/v1/incidents and `{ "source": "web" }`; retain the HttpOnly
session cookie. Submit POST /api/v1/incidents/{id}/messages with
`{ "clientMessageId": "unique-retry-id", "content": "UPI fraud yesterday", "pendingField": null }`.
The server decides the next field; pendingField is only a compatibility field.
Reuse clientMessageId on retry; changing its content returns 409.

GET /api/v1/incidents lists owned incidents; GET /{id} and /{id}/progress return
server state and progress; GET /{id}/messages returns stored sanitized messages.
POST /{id}/classification/confirm accepts `{ "category": "upi_fraud", "confirmedByUser": true }`.
PATCH /{id} accepts editable fields plus expectedVersion to reject stale updates.
DELETE /{id} removes the incident and associated records; DELETE /{id}/messages
removes transcripts only. Paths in this paragraph are relative to /api/v1/incidents.

Sessions expire after seven days. Missing ownership returns 404. Requests from
unapproved browser origins return 403. Turn limits return 429. No report endpoints
or upload endpoints are exposed in Phase 3.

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
