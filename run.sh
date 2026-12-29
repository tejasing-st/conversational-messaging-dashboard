#!/usr/bin/env bash
# run.sh - Install dependencies, then start every part of the call dashboard locally.
#
# Starts (default ports, each overridable by environment variable):
#   ingestion  INGESTION_PORT=8001  stores uploaded CSV data (SQLite)
#   analytics  ANALYTICS_PORT=8002  computes dashboard metrics
#   gateway    GATEWAY_PORT=8000    the only API the UI calls
#   UI         UI_PORT=5173         React dashboard
#
# Press Ctrl+C to stop everything, or run ./stop.sh from another terminal.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

INGESTION_PORT="${INGESTION_PORT:-8001}"
ANALYTICS_PORT="${ANALYTICS_PORT:-8002}"
GATEWAY_PORT="${GATEWAY_PORT:-8000}"
UI_PORT="${UI_PORT:-5173}"

export INGESTION_URL="${INGESTION_URL:-http://localhost:${INGESTION_PORT}}"
export ANALYTICS_URL="${ANALYTICS_URL:-http://localhost:${ANALYTICS_PORT}}"
export VITE_GATEWAY_URL="${VITE_GATEWAY_URL:-http://localhost:${GATEWAY_PORT}}"
export INGESTION_DB_PATH="${INGESTION_DB_PATH:-${ROOT}/services/ingestion/data/ingestion.db}"
export UI_PORT

# Check required tools are installed before doing anything else.
for tool in uv npm; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Error: '$tool' is not installed. See README.md for setup steps." >&2
    exit 1
  fi
done

echo "Installing dependencies..."
for svc in ingestion analytics gateway; do
  (cd "${ROOT}/services/${svc}" && uv sync --quiet)
done
(cd "${ROOT}/frontend" && npm install --silent)
mkdir -p "$(dirname "${INGESTION_DB_PATH}")"

PIDS=()

# Stop every started process when the script exits (Ctrl+C or error).
cleanup() {
  echo
  echo "Stopping all services..."
  for pid in "${PIDS[@]:-}"; do
    [ -n "$pid" ] && kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# start_service <name> <port>: run one FastAPI service with uvicorn in the background.
start_service() {
  local name="$1" port="$2"
  (cd "${ROOT}/services/${name}" && exec uv run uvicorn "${name}.main:app" --port "${port}") &
  PIDS+=("$!")
  echo "Started ${name} on http://localhost:${port}"
}

start_service ingestion "${INGESTION_PORT}"
start_service analytics "${ANALYTICS_PORT}"
start_service gateway "${GATEWAY_PORT}"

(cd "${ROOT}/frontend" && exec npm run dev) &
PIDS+=("$!")

echo
echo "Dashboard: http://localhost:${UI_PORT}  (press Ctrl+C to stop)"
wait
