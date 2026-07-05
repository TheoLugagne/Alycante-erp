# Setup scripts

Bash scripts in `setup/` automate first-time installation, deployment updates, local dev servers, CLI access, and an interactive ORM shell. They wrap the same bootstrap and CLI flows documented in [Configuration](configuration.md) and [CLI](cli.md).

Run all commands from the **project root**.

## Prerequisites

| Requirement | Used by |
|-------------|---------|
| Python 3.12+ | All scripts |
| PostgreSQL (reachable via `DB_*` in `.env`) | `install.sh`, `deploy.sh`, `run.sh`, `run-cli.sh`, `shell.sh` |
| `npm` | `install.sh`, `deploy.sh`, `run.sh` (`install.sh` / `deploy.sh` skip with a warning if missing) |

## Layout

```
setup/
  _common.sh    # Shared helpers (sourced by the other scripts)
  install.sh    # First-time local setup
  deploy.sh     # Update / deploy an instance
  run.sh        # Start backend + frontend dev servers
  run-cli.sh    # Module CLI (alycante-modules) with venv active
  shell.sh      # Launch interactive ORM shell
  shell.py      # Python REPL bootstrap (called by shell.sh)
```

## `install.sh`

First-time installation for local development.

### What it does

1. Creates `.env` from `.env.example` if missing (then exits so you can edit it)
2. Creates `.venv` if missing and installs Python dependencies (`pip install -r requirements.txt` + `pip install -e .`)
3. Runs `npm install` and `npm run generate:addons` in `frontend/` (unless `--skip-frontend`)
4. Checks PostgreSQL connectivity
5. Runs `python manage.py migrate` (Django internal tables only)
6. Runs `alycante-modules sync`
7. Optionally installs modules

Business tables (`demo_contact`, `core_*`, …) are **not** created by Django migrate — they are created by the Alycante ORM when modules are installed or when `bootstrap()` runs with `ALYCANTE_INIT_DB=True`.

### Usage

```bash
./setup/install.sh
./setup/install.sh --with-demo
./setup/install.sh --modules demo,myapp
./setup/install.sh --skip-frontend
./setup/install.sh --help
```

### Options

| Option | Description |
|--------|-------------|
| `--with-demo` | Install the `demo` module after sync |
| `--modules SLUGS` | Comma-separated module slugs to install (e.g. `demo,myapp`) |
| `--skip-frontend` | Skip `npm install` in `frontend/` |
| `-h`, `--help` | Show usage |

If both `--with-demo` and `--modules` are given, `--modules` takes precedence.

### After installation

```bash
./setup/run.sh              # backend + frontend
./setup/run-cli.sh list     # module catalog
./setup/shell.sh            # ORM shell
```

## `deploy.sh`

Update dependencies and apply schema/catalog changes on an existing instance (staging or production).

### What it does

1. Optionally runs `git pull --ff-only` (`--pull`)
2. Ensures `.env` exists
3. Reinstalls Python dependencies into `.venv`
4. Runs `npm install`, `npm run generate:addons`, and `npm run build` in `frontend/` (unless `--skip-frontend`)
5. Checks PostgreSQL connectivity
6. Runs `python manage.py migrate` (unless `--skip-migrate`)
7. Runs `alycante-modules sync`
8. Optionally installs modules

Restart your WSGI/ASGI process after deploy so code and HTTP route registries are reloaded.

### Usage

```bash
./setup/deploy.sh
./setup/deploy.sh --pull
./setup/deploy.sh --modules demo
ALYCANTE_MODULES_TO_INSTALL=demo ./setup/deploy.sh
./setup/deploy.sh --skip-frontend --skip-migrate
./setup/deploy.sh --help
```

### Options

| Option | Description |
|--------|-------------|
| `--modules SLUGS` | Comma-separated slugs to install after sync (overrides env) |
| `--skip-frontend` | Skip `npm install` and `npm run build` |
| `--skip-migrate` | Skip Django `migrate` |
| `--pull` | Run `git pull --ff-only` before deploy |
| `-h`, `--help` | Show usage |

### Environment

| Variable | Description |
|----------|-------------|
| `ALYCANTE_MODULES_TO_INSTALL` | Default comma-separated slugs for `--modules` when the flag is not passed |

`deploy.sh` runs **`install`**, not **`upgrade`**, on the listed modules. To upgrade already-installed modules after a code change, use the [CLI](cli.md):

```bash
alycante-modules upgrade demo
```

### Production notes

- Set `DEBUG=False` and a strong `SECRET_KEY` in `.env` — see [Configuration](configuration.md).
- Gunicorn is not bundled; install and configure it separately, for example:

  ```bash
  pip install gunicorn
  gunicorn config.wsgi:application --bind 0.0.0.0:8000
  ```

- The frontend build output lives in `frontend/dist/`. Serve it with your reverse proxy or static file server; Django currently exposes only `/api/` routes.

## `run.sh`

Start Django and Vite together for local full-stack development.

### What it does

1. Activates `.venv`
2. Starts `python manage.py runserver` (API on **http://127.0.0.1:8000**)
2. Starts `npm run dev` in `frontend/` (regenerates addon modules, then Vite on **http://localhost:5173**)

Both processes run in parallel. **Ctrl-C** stops both.

### Usage

```bash
./setup/run.sh
./setup/run.sh --help
```

Requires `.env`, a working PostgreSQL connection, and `npm` with frontend dependencies installed (`./setup/install.sh`).

## `run-cli.sh`

Run [module CLI](cli.md) commands with the project venv activated.

### What it does

1. Activates `.venv`
2. With arguments — runs `alycante-modules` and forwards all args
3. With no arguments — starts an interactive shell with the venv active

### Usage

```bash
./setup/run-cli.sh
./setup/run-cli.sh list
./setup/run-cli.sh -i demo
./setup/run-cli.sh help install
./setup/run-cli.sh --help
```

### Examples

```bash
# One-off command
./setup/run-cli.sh sync

# Interactive session (venv stays active)
./setup/run-cli.sh
$ alycante-modules -l
$ alycante-modules -u demo
```

## `shell.sh`

Interactive Python shell with a bootstrapped Alycante ORM environment.

### What it does

1. Ensures `.venv` exists (creates it if needed, but does not install dependencies)
2. Loads `.env` via `python-dotenv`
3. Calls `alycante.bootstrap()` and drops into a REPL

### Usage

```bash
./setup/shell.sh
```

Requires an existing `.env` (run `./setup/install.sh` first or copy `.env.example`).

### Available names

| Name | Description |
|------|-------------|
| `env` | Bootstrapped `Environment` (DB connection + loaded models) |
| `bootstrap` | `alycante.bootstrap()` — call again with explicit `addons=[...]` |
| `models` | Sorted list of registered model names |
| `ROOT` | Project root path |

### Examples

```python
>>> models
['core.model', 'core.model.access', 'core.module', ...]

>>> env["demo.contact"].search([])
Recordset(demo.contact, ids=[1, 2])

>>> env["core.user"].search([], limit=5)
Recordset(core.user, ids=[1])

>>> exit()
```

Press **Ctrl-D** or call `exit()` to quit.

Unlike the Django server, the shell does not bind HTTP routes or menus — it uses the same ORM bootstrap as [CLI](cli.md) commands.

## Shared helpers (`_common.sh`)

Internal functions used by the scripts above. Not meant to be run directly.

| Function | Purpose |
|----------|---------|
| `setup_root` | Resolve project root, venv paths, and `alycante-modules` |
| `require_python` | Enforce Python 3.12+ |
| `ensure_venv` | Create `.venv` if missing |
| `install_python_deps` | `pip install` requirements + editable package |
| `ensure_env_file` | Copy `.env.example` → `.env` when missing |
| `check_db_connection` | Verify PostgreSQL via `alycante.sql_db.db_connect()` |
| `run_django_migrate` | `manage.py migrate --noinput` |
| `run_module_sync` | `alycante-modules sync` |
| `install_modules` | `alycante-modules install` for each slug |
| `install_frontend_deps` | `npm install` + `npm run generate:addons` in `frontend/` |
| `generate_addon_modules` | Regenerate `frontend/src/generated/addonModules.ts` from `.env` |
| `build_frontend` | `npm run build` in `frontend/` (includes addon generation) |

## Common workflows

**Fresh developer machine**

```bash
cp .env.example .env          # or let install.sh create it
# edit .env with DB_* credentials and addon paths if needed
./setup/install.sh --with-demo
./setup/run.sh
```

If you change `ALYCANTE_ADDONS_PATH` or `CUSTOM_ADDONS_PATH` later, regenerate the frontend module map:

```bash
cd frontend && npm run generate:addons
```

**Day-to-day development**

```bash
./setup/run.sh                # API + UI
./setup/run-cli.sh -l         # check modules
./setup/run-cli.sh -u demo    # upgrade after code changes
```

**Deploy after pulling code**

```bash
./setup/deploy.sh --pull
./setup/run-cli.sh upgrade demo   # if demo (or other modules) changed
# restart gunicorn / systemd service
```

**Inspect data without starting the server**

```bash
./setup/shell.sh
>>> env["demo.contact"].search([("name", "ilike", "%ali%")])
```

## Exit codes

| Code | Meaning |
|------|---------|
| `0` | Success |
| `1` | Missing `.env`, DB connection failure, or other runtime error |
| `2` | Unknown CLI option (`--help` exits `0`) |

## Related

- [Configuration](configuration.md) — `.env` variables
- [CLI](cli.md) — module management commands
- [Module lifecycle](architecture/module-lifecycle.md) — install, upgrade, uninstall
- [Project README](../README.md) — manual setup without scripts
