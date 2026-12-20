#!/usr/bin/env bash
# Local desktop launch. Uses a dedicated PostgreSQL volume for synthetic demos.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
demo=(docker compose -p aran-demo -f docker-compose.yml -f ops/compose.demo.yml)
if [[ ${1:-} == stop ]]; then
    "${demo[@]}" stop
    exit
fi
if [[ $# -gt 1 || ( $# == 1 && "$1" != --build ) ]]; then
    echo 'Usage: bash ops/start-demo.sh [--build|stop]' >&2
    exit 2
fi
test -f .env || { echo 'Configure the root .env from .env.example first.' >&2; exit 1; }
docker info >/dev/null
runtime="$HOME/.local/share/aran-ollama-0.13.5"
model_ready() {
    curl -qfsS --noproxy '*' --max-time 3 http://127.0.0.1:11439/api/tags 2>/dev/null |
        python3 -c 'import sys,json; data=sys.stdin.read(); sys.exit(0 if data and any(m.get("name")=="qwen3:4b-instruct" for m in json.loads(data)["models"]) else 1)'
}
if ! model_ready; then
    if curl -qfsS --noproxy '*' --max-time 3 http://127.0.0.1:11439/api/version >/dev/null 2>&1; then
        echo 'Local Ollama is running but qwen3:4b-instruct is unavailable.' >&2
        exit 1
    fi
    if [[ ! -x $runtime/bin/ollama ]]; then
        echo 'Start local Ollama with qwen3:4b-instruct at 127.0.0.1:11439.' >&2
        exit 1
    fi
    OLLAMA_HOST=127.0.0.1:11439 OLLAMA_MODELS="$runtime/models" OLLAMA_NUM_PARALLEL=1 \
        OLLAMA_NO_CLOUD=1 nohup "$runtime/bin/ollama" serve </dev/null >/dev/null 2>&1 &
    pid=$!
    for _ in {1..20}; do
        if model_ready; then break; fi
        sleep 1
    done
    model_ready || { echo 'Local Ollama model did not become ready.' >&2; exit 1; }
    echo "Started local Ollama (PID $pid). The stop command leaves Ollama running."
fi
export OLLAMA_URL=http://host.docker.internal:11439 LLM_ENABLED=true OLLAMA_MODEL=qwen3:4b-instruct
if [[ ${1:-} == --build ]] || ! docker image inspect aran-demo-frontend aran-demo-backend >/dev/null 2>&1; then
    npm --prefix frontend run voice:setup
    "${demo[@]}" up --build -d --wait
else
    "${demo[@]}" up --no-build -d --wait
fi
curl -qfsS --noproxy '*' --retry 4 --retry-connrefused http://127.0.0.1:18000/health >/dev/null
curl -qfsS --noproxy '*' --retry 4 --retry-connrefused http://127.0.0.1:5173/voice-worker.js >/dev/null
echo 'Open http://localhost:5173 in Chrome. Use synthetic incidents only.'
