#!/usr/bin/env bash
# Run against the isolated, already started release rehearsal. Writes synthetic records.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${ARAN_RELEASE_DIR:?Set ARAN_RELEASE_DIR to the existing rehearsal directory}"
export ARAN_QA_TLS="$ARAN_RELEASE_DIR/tls"
browser_python=$(realpath -s "$(command -v "${ARAN_BROWSER_PYTHON:-python3}")")
rc=(docker compose -p aranrc --env-file /dev/null -f ops/compose.release.yml)
for service in backend frontend postgres; do
    id=$("${rc[@]}" ps -q "$service")
    test -n "$id"
    if [[ $service == frontend ]]; then
        test "$(docker port "$id")" = '443/tcp -> 127.0.0.1:8443'
    else
        test -z "$(docker port "$id")"
    fi
    if [[ $service != postgres ]]; then
        test "$(docker inspect -f '{{.Image}}' "$id")" = "$(docker image inspect -f '{{.Id}}' "aran-candidate-$service")"
    fi
done
openssl x509 -in "$ARAN_QA_TLS/local.crt" -noout -checkend 3600
"${rc[@]}" exec -T backend sh -ec 'test ! -e /run/secrets/db_owner; test ! -w /app; python release_db.py check'
echo "PASS image identity, loopback, private services and owner isolation"
backend/.venv/bin/python backend/checks/release_tls.py
(
    cd backend
    "$browser_python" -c 'import playwright.sync_api; assert __debug__'
    ARAN_REQUIRE_GENERATION=1 "$browser_python" -m checks.readiness79_browser
)
bash ops/restore-release.sh
echo "Local rehearsal passed. No public deployment performed."
