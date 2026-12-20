#!/usr/bin/env bash
# Synthetic rehearsal only. The source is read via pg_dump and SELECT.
set -euo pipefail
db=aran79qa-postgres-1
test "$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$db")" = aran79qa
test "$(docker inspect -f '{{index .Config.Labels "com.docker.compose.service"}}' "$db")" = postgres
test -z "$(docker port "$db")"
target="restore79_$(date +%s)_$$"
docker exec "$db" sh -ec 'createdb -U "$POSTGRES_USER" -T template0 "$1"' sh "$target"
docker exec "$db" sh -ec 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' |
    docker exec -i "$db" sh -ec 'pg_restore -U "$POSTGRES_USER" --exit-on-error --single-transaction --no-owner --no-privileges -d "$1"' sh "$target"

fingerprint() {
    docker exec -i "$db" sh -ec 'psql -X -qAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "${1:-$POSTGRES_DB}"' sh "$1" <<'SQL'
BEGIN READ ONLY;
SET LOCAL TIME ZONE 'UTC';
SELECT format(
  'SELECT %L, count(*), encode(sha256(convert_to(coalesce(string_agg(h, '''' ORDER BY h), ''''), ''UTF8'')), ''hex'')
   FROM (SELECT encode(sha256(convert_to(row_to_json(t)::text, ''UTF8'')), ''hex'') h FROM public.%I t) rows',
   tablename, tablename)
FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename
\gexec
COMMIT;
SQL
}
original=$(fingerprint "")
restored=$(fingerprint "$target")
test "$original" = "$restored"
grep -Eq '^messages\|[1-9]' <<<"$original"
grep -Eq '^alembic_version\|1\|' <<<"$original"
printf 'Matched %s tables. Retained isolated database %s\n' "$(wc -l <<<"$original")" "$target"
