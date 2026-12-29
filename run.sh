#!/usr/bin/env bash
# run.sh - Install dependencies, then start every part of the call dashboard locally.
#
# Starts (default ports, each overridable by environment variable):
#   ingestion  INGESTION_PORT=8001  stores uploaded CSV data (SQLite)
#   analytics  ANALYTICS_PORT=8002  computes dashboard metrics
#   gateway    GATEWAY_PORT=8000    the only API the UI calls
#   ai         AI_PORT=8003         optional AI judge and AI cost log (needs a Claude key)
#   UI         UI_PORT=5173         React dashboard
#
# Settings in a .env file next to this script (for example ANTHROPIC_API_KEY=...) are loaded
# into the environment first; a variable already set in the environment wins. Values are
# never printed.
#
# Press Ctrl+C to stop everything, or run ./stop.sh from another terminal.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# load_env_file <path>: export KEY=VALUE lines from a .env file without running it as a
# script and without overriding variables that are already set. Comments and blank lines
# are skipped; surrounding quotes on a value are removed.
load_env_file() {
  local file="$1" line key value
  [ -f "$file" ] || return 0
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in ''|'#'*) continue ;; esac
    key="${line%%=*}"
    value="${line#*=}"
    key="${key#export }"
    key="$(printf '%s' "$key" | tr -d '[:space:]')"
    [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
    value="${value%\"}"; value="${value#\"}"; value="${value%\'}"; value="${value#\'}"
    if [ -z "${!key:-}" ]; then
      export "$key=$value"
    fi
  done < "$file"
}
load_env_file "${ROOT}/.env"

INGESTION_PORT="${INGESTION_PORT:-8001}"
ANALYTICS_PORT="${ANALYTICS_PORT:-8002}"
GATEWAY_PORT="${GATEWAY_PORT:-8000}"
AI_PORT="${AI_PORT:-8003}"
UI_PORT="${UI_PORT:-5173}"

export INGESTION_URL="${INGESTION_URL:-http://localhost:${INGESTION_PORT}}"
export ANALYTICS_URL="${ANALYTICS_URL:-http://localhost:${ANALYTICS_PORT}}"
export AI_URL="${AI_URL:-http://localhost:${AI_PORT}}"
export AI_DB_PATH="${AI_DB_PATH:-${ROOT}/services/ai/data/ai.db}"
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
for svc in ingestion analytics gateway ai; do
  (cd "${ROOT}/services/${svc}" && uv sync --quiet)
done
(cd "${ROOT}/frontend" && npm install --silent)
mkdir -p "$(dirname "${INGESTION_DB_PATH}")" "$(dirname "${AI_DB_PATH}")"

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
start_service ai "${AI_PORT}"

(cd "${ROOT}/frontend" && exec npm run dev) &
PIDS+=("$!")

echo
echo "Dashboard: http://localhost:${UI_PORT}  (press Ctrl+C to stop)"
wait
