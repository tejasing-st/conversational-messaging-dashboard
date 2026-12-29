#!/usr/bin/env bash
# stop.sh - Stop the call dashboard and free its ports.
#
# Frees the same ports run.sh uses (each overridable by environment variable):
#   ingestion  INGESTION_PORT=8001
#   analytics  ANALYTICS_PORT=8002
#   gateway    GATEWAY_PORT=8000
#   ai         AI_PORT=8003
#   UI         UI_PORT=5173
#
# By default only this app's own processes are stopped (anything started from this folder,
# such as the uvicorn services and the Vite dev server). If another program holds one of the
# ports, it is named and left running.
#
# Usage:
#   ./stop.sh           stop this app's processes
#   ./stop.sh --force   stop whatever is listening on the ports, even other programs
#
# Each process first gets a normal stop request (SIGTERM). Anything still holding a port after
# 5 seconds is force-stopped (SIGKILL).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GRACE_SECONDS=5

FORCE=false
case "${1:-}" in
  "") ;;
  --force) FORCE=true ;;
  -h|--help)
    sed -n '2,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    exit 0
    ;;
  *)
    echo "Unknown option: $1 (use --force or --help)" >&2
    exit 2
    ;;
esac

if ! command -v lsof >/dev/null 2>&1; then
  echo "Error: 'lsof' is needed to find what is using the ports." >&2
  exit 1
fi

PORTS="${INGESTION_PORT:-8001} ${ANALYTICS_PORT:-8002} ${GATEWAY_PORT:-8000} ${AI_PORT:-8003} ${UI_PORT:-5173}"

# listeners <port>: print the IDs of processes listening on a TCP port (one per line).
listeners() {
  lsof -nP -t -iTCP:"$1" -sTCP:LISTEN 2>/dev/null || true
}

# describe <pid>: print the process's command line, shortened for display (this project's
# folder is shown as ".").
describe() {
  ps -o command= -p "$1" 2>/dev/null | sed "s|${ROOT}|.|g" | cut -c1-100
}

# belongs_to_app <pid>: succeed if the process was started from this project folder,
# judged by its command line or its working directory.
belongs_to_app() {
  local pid="$1" cwd
  if ps -o command= -p "$pid" 2>/dev/null | grep -qF "$ROOT"; then
    return 0
  fi
  cwd="$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -1)"
  case "$cwd" in
    "$ROOT"|"$ROOT"/*) return 0 ;;
  esac
  return 1
}

TARGETS=""
SKIPPED=0
for port in $PORTS; do
  for pid in $(listeners "$port"); do
    if $FORCE || belongs_to_app "$pid"; then
      echo "Stopping port ${port}: PID ${pid}  $(describe "$pid")"
      TARGETS="${TARGETS} ${pid}"
    else
      echo "Leaving port ${port}: PID ${pid} is not part of this app  $(describe "$pid")"
      echo "  (run ./stop.sh --force to stop it anyway)"
      SKIPPED=$((SKIPPED + 1))
    fi
  done
done

if [ -z "${TARGETS// /}" ]; then
  if [ "$SKIPPED" -eq 0 ]; then
    echo "Nothing to stop: ports ${PORTS// /, } are already free."
  else
    echo "None of this app's processes are running."
  fi
  exit 0
fi

# Remove duplicates (one process can listen on several ports).
TARGETS="$(printf '%s\n' $TARGETS | sort -u | tr '\n' ' ')"

kill -TERM $TARGETS 2>/dev/null || true

# Wait for the processes to exit, up to the grace period.
for _ in $(seq 1 $((GRACE_SECONDS * 4))); do
  alive=""
  for pid in $TARGETS; do
    kill -0 "$pid" 2>/dev/null && alive="${alive} ${pid}"
  done
  [ -z "$alive" ] && break
  sleep 0.25
done

for pid in $TARGETS; do
  if kill -0 "$pid" 2>/dev/null; then
    echo "PID ${pid} did not stop within ${GRACE_SECONDS} seconds; forcing it."
    kill -KILL "$pid" 2>/dev/null || true
  fi
done

# Report which ports are now free.
STILL_BUSY=""
for port in $PORTS; do
  [ -n "$(listeners "$port")" ] && STILL_BUSY="${STILL_BUSY} ${port}"
done

if [ -z "$STILL_BUSY" ]; then
  echo "Stopped. Ports ${PORTS// /, } are free."
else
  echo "Still in use:${STILL_BUSY}" >&2
  [ "$SKIPPED" -gt 0 ] && exit 0
  exit 1
fi
