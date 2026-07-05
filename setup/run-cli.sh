#!/usr/bin/env bash
# Activate the venv and run alycante-modules (or an interactive CLI shell).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_common.sh
source "$SCRIPT_DIR/_common.sh"

usage() {
  cat <<'EOF'
Usage: setup/run-cli.sh [COMMAND [args…]]

Run alycante-modules with the project venv activated.

With no arguments, starts an interactive shell with the venv active
(alycante-modules, python, manage.py, …).

Examples:
  ./setup/run-cli.sh
  ./setup/run-cli.sh list
  ./setup/run-cli.sh -i demo
  ./setup/run-cli.sh help install
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

setup_root
ensure_venv

if [[ ! -f "$ROOT/.env" ]]; then
  echo "Error: .env not found. Run ./setup/install.sh first or copy .env.example to .env" >&2
  exit 1
fi

cd "$ROOT"
# shellcheck disable=SC1091
source "$VENV/bin/activate"

if [[ $# -gt 0 ]]; then
  exec alycante-modules "$@"
fi

echo "Alycante CLI shell — venv active."
echo "  alycante-modules list"
echo "  alycante-modules -i demo"
echo "  python manage.py runserver"
echo ""
exec "${SHELL:-/bin/bash}"
