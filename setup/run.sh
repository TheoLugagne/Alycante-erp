#!/usr/bin/env bash
# Start Django backend and Vite frontend dev servers together.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_common.sh
source "$SCRIPT_DIR/_common.sh"

usage() {
  cat <<'EOF'
Usage: setup/run.sh

Start the Django API (port 8000) and Vite frontend (port 5173) for local development.

Press Ctrl-C to stop both servers.
Requires .env and a working PostgreSQL connection.
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if [[ $# -gt 0 ]]; then
  echo "Unknown option: $1" >&2
  usage >&2
  exit 2
fi

setup_root
ensure_venv

if [[ ! -f "$ROOT/.env" ]]; then
  echo "Error: .env not found. Run ./setup/install.sh first or copy .env.example to .env" >&2
  exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "Error: npm is required to run the frontend dev server." >&2
  exit 1
fi

BACKEND_PID=""
FRONTEND_PID=""

stop_servers() {
  local pid
  for pid in "$BACKEND_PID" "$FRONTEND_PID"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
}

trap stop_servers EXIT INT TERM

echo "=== Starting Alycante dev servers ==="
echo "  Backend:  http://127.0.0.1:8000"
echo "  Frontend: http://localhost:5173"
echo ""

cd "$ROOT"
# shellcheck disable=SC1091
source "$VENV/bin/activate"
run_django_migrate
python manage.py runserver &
BACKEND_PID=$!

cd "$ROOT/frontend"
npm run dev &
FRONTEND_PID=$!

wait -n "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || wait "$BACKEND_PID" "$FRONTEND_PID"
