# Setup & Operational Scripts (`setup/`)

## Purpose & Scope

The `setup/` directory provides Bash and Python scripts for first-time local installation (`install.sh`), production/staging deployment updates (`deploy.sh`), starting the two-process dev environment (`run.sh`), executing `alycante-modules` CLI commands inside `.venv` (`run-cli.sh`), and opening an interactive Python REPL with a bootstrapped ORM `Environment` (`shell.sh` / `shell.py`).

## Key Files & Symbols

- `setup/_common.sh` — Sourced helper library (`set -euo pipefail`) defining:
  - `setup_root()`: Sets `SETUP_DIR`, `ROOT`, `VENV` (`$ROOT/.venv`), `VENV_PYTHON`, `VENV_PIP`, and `MODULES_CLI` (`$VENV/bin/alycante-modules`).
  - `require_python()`: Verifies `python3` is installed and is Python `>= 3.12`.
  - `ensure_venv()`: Creates `$ROOT/.venv` via `python3 -m venv "$VENV"` if missing.
  - `install_python_deps()`: Upgrades `pip`, installs `$ROOT/requirements.txt`, and installs Alycante in editable mode (`pip install -e "$ROOT"`).
  - `ensure_env_file()`: If `$ROOT/.env` does not exist, copies `$ROOT/.env.example` to `$ROOT/.env` and **exits with code `1`** prompting the user to configure `.env`.
  - `check_db_connection()`: Runs a snippet with `$VENV_PYTHON` calling `alycante.sql_db.db_connect()` and `cr.close()`; exits `1` on failure.
  - `run_django_migrate()`: Runs `"$VENV_PYTHON" manage.py migrate --noinput` (creates Django internal session/contenttype tables only).
  - `run_module_sync()`: Runs `"$MODULES_CLI" sync`.
  - `install_modules(modules_csv)`: Splits comma-separated slugs and runs `"$MODULES_CLI" install "$slug"` for each.
  - `install_frontend_deps()`: Checks for `npm` (warns and returns `0` if missing), runs `npm install` in `$ROOT/frontend`, and calls `generate_addon_modules`.
  - `generate_addon_modules()`: Runs `npm run generate:addons` in `$ROOT/frontend`.
  - `build_frontend()`: Runs `npm run build` in `$ROOT/frontend`.
- `setup/install.sh` — First-time local development installer.
- `setup/deploy.sh` — Staging/production deployment updater.
- `setup/run.sh` — Concurrent launcher for Django (`127.0.0.1:8000`) and Vite (`localhost:5173`).
- `setup/run-cli.sh` — Venv wrapper for `alycante-modules` or an interactive subshell.
- `setup/shell.sh` & `setup/shell.py` — Interactive Python REPL with pre-bootstrapped `env`, `bootstrap`, `models`, and `ROOT`.

## Architecture & Data Flow

### Script Comparison & Execution Steps

| Script | CLI Flags | Execution Flow |
|--------|-----------|----------------|
| `./setup/install.sh` | `--with-demo`, `--modules SLUGS`, `--skip-frontend`, `-h`/`--help` | `ensure_env_file` -> `install_python_deps` -> `install_frontend_deps` (unless `--skip-frontend`) -> `check_db_connection` -> `run_django_migrate` -> `run_module_sync` -> `install_modules` (`--modules` takes precedence over `--with-demo`). |
| `./setup/deploy.sh` | `--pull`, `--modules SLUGS`, `--skip-frontend`, `--skip-migrate`, `-h`/`--help` | Optional `git pull --ff-only` (`--pull`) -> `ensure_env_file` -> `install_python_deps` -> `install_frontend_deps` + `build_frontend` (unless `--skip-frontend`) -> `check_db_connection` -> `run_django_migrate` (unless `--skip-migrate`) -> `run_module_sync` -> `install_modules` (uses `--modules` or `$ALYCANTE_MODULES_TO_INSTALL`). |
| `./setup/run.sh` | `-h`/`--help` | Checks `.env` and `npm` -> activates `.venv` -> `run_django_migrate` -> starts `python manage.py runserver 127.0.0.1:8000` in background -> polls `127.0.0.1:8000` via TCP socket up to 150 times (30s timeout) -> starts `npm run dev` in `frontend/` -> waits and traps `EXIT INT TERM` to kill both processes. |
| `./setup/run-cli.sh` | `[COMMAND [args...]]`, `-h`/`--help` | Checks `.env` -> activates `.venv` -> if args given, runs `exec alycante-modules "$@"`; if no args, spawns interactive `${SHELL:-/bin/bash}` with `.venv` active. |
| `./setup/shell.sh` | None | Checks `.env` -> `ensure_venv` -> executes `"$VENV_PYTHON" setup/shell.py`. |

### Interactive ORM Shell (`setup/shell.py`)

`setup/shell.py` inserts `ROOT` onto `sys.path`, loads `ROOT / ".env"`, calls `env = bootstrap()`, and launches `code.interact(local=namespace)` with four pre-bound variables:
- `env`: The superuser `Environment` (`uid=1, su=True`) with `core` and all installed addons loaded.
- `bootstrap`: `alycante.bootstrap` function (can be called again, e.g. `env = bootstrap(addons=["core", "demo"])`).
- `models`: Sorted `list[str]` of registered model names in `env.registry`.
- `ROOT`: `Path` to the repository root.

### Exit Codes

All `setup/*.sh` scripts use common exit conventions:
- `0`: Success (or `-h` / `--help`).
- `1`: Missing `.env` (after copying `.env.example`), Python `< 3.12`, PostgreSQL connection error, or Django failing to bind port `8000` within 30 seconds.
- `2`: Unknown command-line option.

## Invariants & Gotchas

- **`ensure_env_file` exits `1` on first run if `.env` was missing**: When `.env` does not exist, `install.sh` and `deploy.sh` copy `.env.example` to `.env` and immediately exit `1` so the operator can set `DB_*` credentials before running migrations. Copy and configure `.env` beforehand for unattended runs.
- **`deploy.sh` runs `install`, not `upgrade`**: Passing `--modules SLUGS` (or `ALYCANTE_MODULES_TO_INSTALL`) to `deploy.sh` calls `alycante-modules install <slug>`. To upgrade an already-installed module after pulling code changes, run `./setup/run-cli.sh upgrade <slug>`.
- **`run.sh` waits for port `8000` before starting Vite**: Because `ApiConfig.ready()` defers `bootstrap()` until the first HTTP request, `runserver` binds port `8000` quickly, and the first `/api/*` call from Vite triggers `get_base_env()` -> `bootstrap()`.

## How to Extend or Modify

- **Add a shared setup step**:
  Add a shell function in `setup/_common.sh` (using `$ROOT`, `$VENV_PYTHON`, `$MODULES_CLI` initialized by `setup_root`) and invoke it from `setup/install.sh` and/or `setup/deploy.sh`.
