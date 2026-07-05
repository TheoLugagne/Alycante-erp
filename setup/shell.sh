#!/usr/bin/env bash
# Enter an interactive Alycante ORM shell (bootstrapped env).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_common.sh
source "$SCRIPT_DIR/_common.sh"

setup_root
ensure_venv

if [[ ! -f "$ROOT/.env" ]]; then
  echo "Error: .env not found. Run ./setup/install.sh first or copy .env.example to .env" >&2
  exit 1
fi

cd "$ROOT"
exec "$VENV_PYTHON" "$SCRIPT_DIR/shell.py"
