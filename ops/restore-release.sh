#!/usr/bin/env bash
# Non-destructive synthetic rehearsal. Stream into a temporary secondary cluster.
set -euo pipefail
source_db=aranrc-postgres-1
test "$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$source_db")" = aranrc
test "$(docker inspect -f '{{index .Config.Labels "com.docker.compose.service"}}' "$source_db")" = postgres
test -z "$(docker port "$source_db")"
image=$(docker inspect -f '{{.Image}}' "$source_db")
# No TCP listener, published ports, shared network, persistent backup or host file.
target=$(docker run --rm -d --network none --tmpfs /var/lib/postgresql/data:size=512m \
  -e POSTGRES_DB=aran -e POSTGRES_USER=aran_owner \
  "$image" sh -ec 'export POSTGRES_PASSWORD="$(head -c 32 /dev/urandom | base64)"; exec docker-entrypoint.sh postgres -c listen_addresses=')
trap 'docker stop "$target" >/dev/null' EXIT
for _ in {1..40}; do
    if docker exec "$target" sh -c 'test "$(cat /proc/1/comm)" = postgres && pg_isready -q -U aran_owner -d aran'; then break; fi
    sleep 1
done
docker exec "$source_db" pg_dump -U aran_owner -Fc aran |
  docker exec -i "$target" pg_restore -U aran_owner --exit-on-error --single-transaction --no-owner --no-privileges -d aran
fingerprint() {
    docker exec -i "$1" psql -X -qAt -v ON_ERROR_STOP=1 -U aran_owner -d aran <<'SQL'
BEGIN READ ONLY;
SET LOCAL TIME ZONE 'UTC';
SELECT format(
  'SELECT %L, count(*), encode(sha256(convert_to(coalesce(string_agg(h, '''' ORDER BY h), ''''), ''UTF8'')), ''hex'')
   FROM (SELECT encode(sha256(convert_to(row_to_json(t)::text, ''UTF8'')), ''hex'') h FROM public.%I t) rows',
   tablename, tablename)
FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename
\gexec
SELECT format('SELECT %L,last_value,is_called FROM public.%I',sequencename,sequencename)
FROM pg_sequences WHERE schemaname = 'public' ORDER BY sequencename
\gexec
COMMIT;
SQL
}
original=$(fingerprint "$source_db")
restored=$(fingerprint "$target")
test "$original" = "$restored"
grep -Eq '^messages\|[1-9]' <<<"$original"
grep -Eq '^alembic_version\|1\|' <<<"$original"
echo "PASS independent cluster restore and table/sequence comparison"
