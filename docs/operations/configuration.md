# Configuration (`.env`)

## Purpose & Scope

Alycante reads all instance configuration from a `.env` file at the repository root (`/home/tlugagne/Alycante/.env`), initialized from `.env.example`. Because the Django backend, custom ORM connection layer, filestore, CLI, and Vite frontend build scripts all read from `.env`, this document catalogs every supported variable, its default, validation rules, and the exact files that consume it.

## Key Files & Symbols

- `.env.example` — Template copied to `.env` by `setup/_common.sh` (`ensure_env_file`).
- `config/settings.py` — Loads `PROJECT_ROOT / ".env"` via `dotenv.load_dotenv()`; defines `_env_bool()`, `_env_list()`, `DATABASES`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `SESSION_COOKIE_SECURE`, `ALYCANTE_ADDONS_PATH`, `CUSTOM_ADDONS_PATH`, `ALYCANTE_ADDONS`, `ALYCANTE_INIT_DB`.
- `alycante/sql_db.py` — `_ensure_dotenv_loaded()`, `get_connection_params()` (reads `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`).
- `alycante/filestore.py` — `_ensure_dotenv_loaded()`, `get_data_dir()` (reads `DATA_DIR`), `_db_name()` (reads `DB_NAME`).
- `alycante/modules/registry.py` — `_ensure_dotenv_loaded()`, `get_addons_root()` (reads `ALYCANTE_ADDONS_PATH`), `get_custom_addons_root()` (reads `CUSTOM_ADDONS_PATH`), `addons_from_env()` (reads `ALYCANTE_ADDONS`).
- `alycante/cli/_env.py` — `_init_db_enabled()` (reads `ALYCANTE_INIT_DB`).
- `api/alycante.py` — Reads `settings.ALYCANTE_INIT_DB` in `get_base_env()`.
- `frontend/scripts/generateAddonModules.mjs` & `frontend/vite.config.ts` (`frontend/vite.addons.ts`) — Read `ALYCANTE_ADDONS_PATH` and `CUSTOM_ADDONS_PATH` to generate `frontend/src/generated/addonModules.ts` and Vite `@addons/*` aliases.

## Architecture & Data Flow

### Complete `.env` Variable Reference

#### 1. PostgreSQL (`DB_*`)

| Variable | Required | Default | Read By | Behavior |
|----------|----------|---------|---------|----------|
| `DB_HOST` | No | `localhost` | `alycante/sql_db.py`, `config/settings.py` | PostgreSQL hostname or socket directory. |
| `DB_PORT` | No | `5432` | `alycante/sql_db.py` (`int()`), `config/settings.py` | PostgreSQL port. |
| `DB_NAME` | **Yes** | `alycante` (in `settings.py` only; required in `sql_db.py` & `filestore.py`) | `alycante/sql_db.py`, `alycante/filestore.py`, `config/settings.py` | Database name and per-database subdirectory name inside `DATA_DIR`. Missing or empty `DB_NAME` raises `AlycanteError("DB_NAME is required in .env")`. |
| `DB_USER` | **Yes** | `alycante` (in `settings.py` only; required in `sql_db.py`) | `alycante/sql_db.py`, `config/settings.py` | PostgreSQL role name. Missing or empty `DB_USER` raises `AlycanteError("DB_USER is required in .env")`. |
| `DB_PASSWORD` | No | `""` | `alycante/sql_db.py`, `config/settings.py` | PostgreSQL password. |

#### 2. Filestore (`DATA_DIR`)

| Variable | Required | Default | Read By | Behavior |
|----------|----------|---------|---------|----------|
| `DATA_DIR` | No | `filestore` (`{project_root}/filestore`) | `alycante/filestore.py` (`get_data_dir()`) | Root directory for content-addressed files. Relative paths are resolved against the project root. Files are stored under `{DATA_DIR}/{DB_NAME}/{checksum[:2]}/{checksum}`. |

#### 3. Django & HTTP (`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `SESSION_COOKIE_SECURE`)

| Variable | Required | Default | Read By | Behavior |
|----------|----------|---------|---------|----------|
| `SECRET_KEY` | No (dev) / **Yes (prod)** | `"django-insecure-change-me"` | `config/settings.py` | Signs Django's `signed_cookies` sessions. Must be set to a strong random string in production. |
| `DEBUG` | No | `True` | `config/settings.py` (`_env_bool`) | Accepts `1`, `true`, `yes`, `on` (case-insensitive) as `True`. Set `DEBUG=False` in production. |
| `ALLOWED_HOSTS` | No | `localhost,127.0.0.1` | `config/settings.py` (`_env_list`) | Comma-separated list of allowed HTTP `Host` headers. |
| `CORS_ALLOWED_ORIGINS` | No | `http://localhost:5173,http://127.0.0.1:5173` | `config/settings.py` (`_env_list`) | Comma-separated origins allowed to make cross-origin credentialed requests (`CORS_ALLOW_CREDENTIALS = True`). |
| `SESSION_COOKIE_SECURE` | No | `False` | `config/settings.py` (`_env_bool`) | Whether session cookies require HTTPS. |

#### 4. Addon Discovery & ORM Bootstrap (`ALYCANTE_*`, `CUSTOM_ADDONS_PATH`)

| Variable | Required | Default | Read By | Behavior |
|----------|----------|---------|---------|----------|
| `ALYCANTE_ADDONS_PATH` | No | `alycante/addons` | `alycante/modules/registry.py`, `config/settings.py`, `frontend/scripts/generateAddonModules.mjs`, `frontend/vite.addons.ts` | Primary directory containing addon folders. Relative paths resolve from project root; raises `AlycanteError` if directory does not exist. |
| `CUSTOM_ADDONS_PATH` | No | `""` (`addons` in `.env.example`) | `alycante/modules/registry.py`, `config/settings.py`, `frontend/scripts/generateAddonModules.mjs`, `frontend/vite.addons.ts` | Optional secondary addon root searched **after** `ALYCANTE_ADDONS_PATH`. Ignored if empty or if the directory does not exist on disk. |
| `ALYCANTE_ADDONS` | No | `""` (all discoverable addons) | `alycante/modules/registry.py` (`addons_from_env()`), `config/settings.py` | Comma-separated allowlist of addon slugs. When empty (`None` from `addons_from_env()`), all subdirectories with `__manifest__.py` under `get_addons_roots()` are discoverable. When set, only listed slugs are discoverable in the module catalog and startup sequence. |
| `ALYCANTE_INIT_DB` | No | `True` | `config/settings.py`, `api/alycante.py`, `alycante/cli/_env.py` | When `True`, `bootstrap()` runs `sync_registry()` to create missing tables, add missing nullable columns, and migrate legacy filestore columns. When `False`, startup skips schema DDL (`install` and `upgrade` commands still run DDL). |

#### 5. Deployment Script Environment Variable

| Variable | Required | Default | Read By | Behavior |
|----------|----------|---------|---------|----------|
| `ALYCANTE_MODULES_TO_INSTALL` | No | `""` | `setup/deploy.sh` | Comma-separated module slugs passed to `install_modules` during `./setup/deploy.sh` when `--modules` is not passed on the command line. |

## Invariants & Gotchas

- **`load_dotenv()` does not override existing environment variables**: Both `sql_db.py`, `filestore.py`, `registry.py`, and `config/settings.py` call `load_dotenv(env_file)` without `override=True`, and `_ensure_dotenv_loaded()` only runs once per process (`_dotenv_loaded = True`). In tests, `monkeypatch.setenv("DATA_DIR", ...)` or `monkeypatch.setenv("DB_NAME", ...)` takes precedence as long as `_ensure_dotenv_loaded()` has already run or the variable is set in `os.environ`.
- **`DB_NAME` is validated against path traversal in `filestore.py`**: `_db_name()` rejects `.`, `..`, `/`, and `\` in `DB_NAME` with `AlycanteError` because `DB_NAME` is used as a path segment under `DATA_DIR`.
- **Changing `ALYCANTE_ADDONS_PATH` or `CUSTOM_ADDONS_PATH` requires regenerating frontend imports**: Vite static glob imports live in `frontend/src/generated/addonModules.ts`. Run `cd frontend && npm run generate:addons` after modifying addon paths in `.env`.

## How to Extend or Modify

- **Add a new `.env` setting**:
  1. Document the default in `.env.example`.
  2. If consumed by Django/HTTP, read it in `config/settings.py` using `os.getenv()`, `_env_bool()`, or `_env_list()`.
  3. If consumed by standalone ORM/CLI code (which can run without Django settings), read it via `os.getenv()` after calling `_ensure_dotenv_loaded()`.
