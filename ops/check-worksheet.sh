#!/usr/bin/env bash
# Creates synthetic incidents only in the local demo. Never run on a public site.
set -euo pipefail
cd "$(dirname "$0")/.."
runner="${ARAN_BROWSER_PYTHON:-python3}"
runner="$(command -v "$runner")"
runner="$(realpath -s "$runner")"
for tool in pdftotext pdffonts; do
    command -v "$tool" >/dev/null || { echo "Missing Poppler tool $tool" >&2; exit 1; }
done
"$runner" -c 'import playwright.sync_api; assert __debug__, "Python assertions must be enabled"'
for pair in frontend:5173 backend:18000; do
    service=${pair%:*}
    port=${pair#*:}
    name="aran-demo-$service-1"
    [[ "$(docker inspect -f '{{.State.Running}}' "$name")" == true ]] &&
        docker port "$name" | grep -Fq "127.0.0.1:$port" ||
        { echo "Start the isolated demo with bash ops/start-demo.sh first." >&2; exit 1; }
done

echo "1/3 · Frontend unit tests and TypeScript"
npm --prefix frontend test
npm --prefix frontend run typecheck
cd backend
echo "2/3 · Chrome revision comparison, conflicts and persistence"
"$runner" -m checks.worksheet_browser
echo "3/3 · Chrome print isolation, English, Tamil and pagination"
"$runner" -m checks.worksheet_print
echo "Worksheet checks passed on the running demo."
