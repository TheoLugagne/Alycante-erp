#!/usr/bin/env bash
# First-time local setup: venv, dependencies, .env, DB check, migrations, module sync.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_common.sh
source "$SCRIPT_DIR/_common.sh"

WITH_DEMO=0
SKIP_FRONTEND=0
MODULES=""

usage() {
  cat <<'EOF'
Usage: setup/install.sh [options]

First-time Alycante installation (development).

Options:
  --with-demo       Install the demo module after sync
  --modules SLUGS   Comma-separated module slugs to install (e.g. demo,myapp)
  --skip-frontend   Skip npm install in frontend/
  -h, --help        Show this help

Environment:
  Reads/writes .env at the project root. Creates it from .env.example if missing.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-demo)
      WITH_DEMO=1
      shift
      ;;
    --modules)
      MODULES="${2:-}"
      shift 2
      ;;
    --skip-frontend)
      SKIP_FRONTEND=1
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
echo "=== Alycante installation ==="
echo "Project root: $ROOT"
echo ""

ensure_env_file
install_python_deps

if [[ "$SKIP_FRONTEND" -eq 0 ]]; then
  install_frontend_deps
fi

check_db_connection
run_django_migrate
run_module_sync

if [[ "$WITH_DEMO" -eq 1 && -z "$MODULES" ]]; then
  MODULES="demo"
fi
install_modules "$MODULES"

echo ""
echo "=== Installation complete ==="
echo ""
echo "Next steps:"
echo "  1. Dev:      ./setup/run.sh"
echo "  2. CLI:      ./setup/run-cli.sh list"
echo "  3. Shell:    ./setup/shell.sh"
echo ""
echo "If you change ALYCANTE_ADDONS_PATH or CUSTOM_ADDONS_PATH in .env,"
echo "run: cd frontend && npm run generate:addons"
echo ""
