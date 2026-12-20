# ARAN AI release rehearsal

This is an isolated, synthetic, loopback-only release candidate. It uses its own database volume, TLS, production FastAPI settings and a same-origin API. The existing demo at port 5173 is separate. No DNS, public listeners, third-party services or model changes are involved.

## First launch on a new rehearsal host

Use Docker Desktop with Compose v2 or newer, the existing Python 3.12 test environment in backend/.venv, openssl, npm and Chrome. Install the test-only Playwright package in a separate environment for browser checks. The tested host uses a local Ollama service at 127.0.0.1 port 11439 with qwen3:4b-instruct. Docker Desktop must route host.docker.internal to that service. Do not bind Ollama to a public interface. The runtime user in the backend image needs read-only access to the runtime secret. The tested Linux host and container use UID 1000.

From the project root, provision the demo assets and Ollama if needed using the [local setup](../ARAN_AI_VOICE_DEMO.md). For a **new** aranrc database only, create a private rehearsal directory once. Save its location privately. Never initialize it again against an existing cluster. PostgreSQL sets the owner password only when it initializes the volume.

```bash
npm --prefix frontend run voice:check
export ARAN_RELEASE_DIR="$(bash ops/init-rehearsal.sh)"
printf 'Private directory %s\n' "$ARAN_RELEASE_DIR"
```

For existing rehearsals reuse the original directory. If necessary, recover its location without printing a secret.

```bash
export ARAN_RELEASE_DIR="$(dirname "$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/run/secrets/db_owner"}}{{.Source}}{{end}}{{end}}' aranrc-postgres-1)")"
test -s "$ARAN_RELEASE_DIR/db_runtime" && test -s "$ARAN_RELEASE_DIR/db_owner"
```

Keep the credentials outside Git. A temporary self-signed localhost certificate expires in two days. Replace only the TLS files for another rehearsal. The certificate is trusted solely by the checks. Do not bypass browser certificate warnings. Use the demo for normal interactive work.

```bash
rc=(docker compose --env-file /dev/null -p aranrc -f ops/compose.release.yml)
"${rc[@]}" config --quiet
"${rc[@]}" build backend frontend
"${rc[@]}" up -d --no-build --wait
uv run --no-project --with playwright==1.66.0 bash ops/check-release.sh
"${rc[@]}" ps
```

The release check writes synthetic records and must run without concurrent writers during the restore comparison. It checks ports, running images, secret separation, permissions, model and knowledge availability, HTTPS, OCR, draft safety, Chrome, accepted local generation and a separate PostgreSQL restore. A timeout or fallback fails the mandatory inference check even if the user receives safe guidance. Run during quiet conditions and report any competing workloads separately.

## Recovery and operation

The recovery drill deliberately interrupts **only** the isolated aranrc database and backend. Never run it on a live customer system. The capacity test uses two synthetic clients. It reports real generation labels and does not prove sustained capacity.

```bash
export ARAN_QA_TLS="$ARAN_RELEASE_DIR/tls"
(cd backend && ARAN_DRILL_PROJECT=aranrc .venv/bin/python -m checks.recovery79)
# Let the shared limit recover between independent workloads.
sleep 5
(cd backend && .venv/bin/python -m checks.release_limits)
(cd backend && .venv/bin/python -m checks.capacity79)
"${rc[@]}" exec -T backend python release_db.py check
"${rc[@]}" stop
```

The restore script reads a live logical dump, streams it to an isolated in-memory PostgreSQL container and compares user tables and any public sequences. The temporary cluster is removed on exit. Source data stays intact. Roles and ownership are excluded. This is a rehearsal, not a retained backup.

Before an upgrade, retain tested backup media and immutable image IDs. Restore into a separate cluster before switching traffic. Recreate role grants using the matching release migration job. Never blindly downgrade schema or delete volumes. This stack intentionally leaves the database in place on stop.

## Boundaries before public launch

- Supply the real target host, trusted certificate, DNS, firewall and trusted ingress configuration. Only nginx publishes a port on loopback. Uvicorn trusts forwarded headers inside the dedicated networks. Keep untrusted containers off both networks. The proxy replaces forwarding headers. Configure actual client address handling before adding any outer proxy.
- Use managed database secrets, rotation, verified retention and scheduled encrypted off-host backups. Define recovery targets and run a restore from that storage. The staging operator owns the migration database. The runtime role only has application DML and read access to catalog and migration metadata.
- Set operational alerts for health, saturation, rate limits and model fallback without collecting private messages. Test sustained load and failure recovery on the intended hardware. Review dependency versions, pin deployment image digests and perform external security, accessibility and language review before taking real reports.
- Never publish the self-signed rehearsal, the developer frontend or the unauthenticated Ollama API.
