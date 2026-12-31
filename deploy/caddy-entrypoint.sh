#!/bin/sh
# Refuse to start without login details, hash the password for basic auth, then run Caddy.
# The plain password is never written to disk or printed.
set -eu

if [ -z "${BASIC_AUTH_USER:-}" ] || [ -z "${BASIC_AUTH_PASSWORD:-}" ]; then
  echo "BASIC_AUTH_USER and BASIC_AUTH_PASSWORD must be set; refusing to start without a login." >&2
  exit 1
fi

BASIC_AUTH_HASH="$(printf '%s\n' "$BASIC_AUTH_PASSWORD" | caddy hash-password)"
export BASIC_AUTH_HASH
unset BASIC_AUTH_PASSWORD

exec caddy run --config /etc/caddy/Caddyfile --adapter caddyfile
