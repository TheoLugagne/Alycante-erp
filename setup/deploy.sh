#!/usr/bin/env bash
# Deploy or update an Alycante instance (production or staging).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_common.sh
source "$SCRIPT_DIR/_common.sh"

SKIP_FRONTEND=0
SKIP_MIGRATE=0
MODULES="${ALYCANTE_MODULES_TO_INSTALL:-}"
GIT_PULL=0

usage() {
  cat <<'EOF'
Usage: setup/deploy.sh [options]

Update dependencies, run migrations, sync modules, and build the frontend.

Options:
  --modules SLUGS     Comma-separated module slugs to install (overrides env)
  --skip-frontend     Skip npm install and frontend build
  --skip-migrate      Skip Django migrate
  --pull              Run git pull before deploy (when deploying from a git checkout)
  -h, --help          Show this help

Environment:
  ALYCANTE_MODULES_TO_INSTALL   Comma-separated slugs to install after sync
  Requires .env at the project root (see .env.example).
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --modules)
      MODULES="${2:-}"
      shift 2
      ;;
    --skip-frontend)
      SKIP_FRONTEND=1
      shift
      ;;
    --skip-migrate)
      SKIP_MIGRATE=1
      shift
      ;;
    --pull)
      GIT_PULL=1
      shift
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

setup_root
echo "=== Alycante deploy ==="
echo "Project root: $ROOT"
echo ""

if [[ "$GIT_PULL" -eq 1 ]]; then
  if [[ -d "$ROOT/.git" ]]; then
    echo "Pulling latest changes..."
    git -C "$ROOT" pull --ff-only
  else
    echo "Warning: not a git repository — skipping pull." >&2
  fi
fi

ensure_env_file
install_python_deps

if [[ "$SKIP_FRONTEND" -eq 0 ]]; then
  install_frontend_deps
  build_frontend
fi

check_db_connection

if [[ "$SKIP_MIGRATE" -eq 0 ]]; then
  run_django_migrate
fi

run_module_sync
install_modules "$MODULES"

echo ""
echo "=== Deploy complete ==="
echo ""
echo "Restart your WSGI/ASGI process to pick up code changes."
echo "Example: python manage.py runserver   (development)"
echo "         gunicorn config.wsgi:application   (production — install gunicorn separately)"
echo ""
