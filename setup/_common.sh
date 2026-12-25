#!/usr/bin/env bash
# Shared helpers for Alycante setup scripts.

set -euo pipefail

setup_root() {
  SETUP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  ROOT="$(cd "$SETUP_DIR/.." && pwd)"
  VENV="$ROOT/.venv"
  VENV_PYTHON="$VENV/bin/python"
  VENV_PIP="$VENV/bin/pip"
  MODULES_CLI="$VENV/bin/alycante-modules"
}

require_python() {
  if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: python3 is required (Python 3.12+)." >&2
    exit 1
  fi

  local version
  version="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
  local major minor
  major="${version%%.*}"
  minor="${version#*.}"
  if (( major < 3 || (major == 3 && minor < 12) )); then
    echo "Error: Python 3.12+ required (found ${version})." >&2
    exit 1
  fi
}

ensure_venv() {
  setup_root
  require_python
  if [[ ! -d "$VENV" ]]; then
    echo "Creating virtual environment at $VENV"
  elif [[ ! -f "$VENV/bin/activate" || ! -x "$VENV_PIP" ]] \
    || ! "$VENV_PYTHON" -m pip --version >/dev/null 2>&1; then
    # An interrupted creation can leave a .venv without pip or activate scripts.
    # Re-running venv adds what is missing and keeps installed packages.
    echo "Repairing incomplete virtual environment at $VENV"
  else
    return 0
  fi

  if ! python3 -m venv "$VENV"; then
    echo "Error: could not set up the virtual environment." >&2
    echo "On Debian/Ubuntu: sudo apt install python3-venv, then re-run this script." >&2
    exit 1
  fi
}

install_python_deps() {
  ensure_venv
  echo "Installing Python dependencies..."
  "$VENV_PIP" install --upgrade pip
  "$VENV_PIP" install -r "$ROOT/requirements.txt"
  "$VENV_PIP" install -e "$ROOT"
}

ensure_env_file() {
  setup_root
  if [[ ! -f "$ROOT/.env" ]]; then
    echo "Creating .env from .env.example"
    cp "$ROOT/.env.example" "$ROOT/.env"
    echo ""
    echo "Edit $ROOT/.env with your PostgreSQL and Django settings, then re-run this script."
    exit 1
  fi
}

run_django_migrate() {
  setup_root
  echo "Running Django migrations (internal tables only)..."
  cd "$ROOT"
  "$VENV_PYTHON" manage.py migrate --noinput
}

run_module_sync() {
  setup_root
  echo "Syncing module catalog from disk..."
  cd "$ROOT"
  "$MODULES_CLI" sync
}

install_modules() {
  setup_root
  local modules_csv="${1:-}"
  if [[ -z "$modules_csv" ]]; then
    return 0
  fi

  local slug
  IFS=',' read -ra module_list <<< "$modules_csv"
  for slug in "${module_list[@]}"; do
    slug="${slug// /}"
    if [[ -z "$slug" ]]; then
      continue
    fi
    echo "Installing module '${slug}'..."
    cd "$ROOT"
    "$MODULES_CLI" install "$slug"
  done
}

install_frontend_deps() {
  setup_root
  if ! command -v npm >/dev/null 2>&1; then
    echo "Warning: npm not found — skipping frontend dependencies." >&2
    return 0
  fi
  echo "Installing frontend dependencies..."
  cd "$ROOT/frontend"
  npm install
  generate_addon_modules
}

generate_addon_modules() {
  setup_root
  if ! command -v npm >/dev/null 2>&1; then
    echo "Warning: npm not found — skipping addon module generation." >&2
    return 0
  fi
  echo "Generating frontend addon module map from .env..."
  cd "$ROOT/frontend"
  npm run generate:addons
}

build_frontend() {
  setup_root
  if ! command -v npm >/dev/null 2>&1; then
    echo "Warning: npm not found — skipping frontend build." >&2
    return 0
  fi
  echo "Building frontend (includes addon module generation)..."
  cd "$ROOT/frontend"
  npm run build
}

check_db_connection() {
  setup_root
  echo "Checking PostgreSQL connection..."
  cd "$ROOT"
  if ! "$VENV_PYTHON" - <<'PY'
from alycante.sql_db import db_connect

cr = db_connect()
cr.close()
print("PostgreSQL connection OK")
PY
  then
    echo ""
    echo "Error: could not connect to PostgreSQL. Check DB_* variables in .env" >&2
    echo "Create the database if needed, e.g.: createdb alycante" >&2
    exit 1
  fi
}
