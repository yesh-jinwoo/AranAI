#!/usr/bin/env bash
# New private directory only. No key rotation or existing database changes.
set -euo pipefail
umask 077
dir=$(mktemp -d "$HOME/.aran-rehearsal.XXXXXXXX")
mkdir "$dir/tls"
openssl rand -hex 32 >"$dir/db_owner"
openssl rand -hex 32 >"$dir/db_runtime"
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=localhost \
    -addext subjectAltName=DNS:localhost -keyout "$dir/tls/local.key" \
    -out "$dir/tls/local.crt" 2>/dev/null
printf '%s\n' "$dir"
