# Bootstrap and Django Bridge

## Purpose & Scope

This document explains how Alycante boots its custom ORM, manages thread-local PostgreSQL connections and timeouts, bridges ORM environments and dynamic routes into Django (`config/`, `api/`, `alycante/http/middleware.py`), and prevents schema lock deadlocks during startup and management commands.

## Key Files & Symbols

- `alycante/__init__.py`
  - `bootstrap(addons=None, uid=1, context=None, *, init_db=True) -> Environment`: Initializes PostgreSQL connection, clears stale schema locks, loads addons, runs `sync_registry`, binds HTTP/view registries, syncs metadata, and returns a superuser `Environment`.
  - `_clear_stale_schema_locks(cr)`: Invokes `terminate_stale_backends(cr)` before DDL sync.
  - `_django_configured() -> bool`: Checks `django.conf.settings.configured` to decide whether to run full `bind_pages_and_menus` or headless `load_view_registries`.
- `api/alycante.py`
  - `get_base_env() -> Environment`: Thread-safe (`_env_lock = threading.RLock()`) lazy initializer for the process-wide `_env` singleton. Calls `bootstrap(init_db=settings.ALYCANTE_INIT_DB)` and `refresh_urlpatterns()`.
  - `get_env() -> Environment`: Registered via `set_env_provider(get_env)`. Reads the active `HttpRequest` from `get_current_request()` and scopes `get_base_env()` to the session user via `env_for_uid(base, get_request_uid(request))`.
  - `should_bootstrap_orm() -> bool`: Inspects `sys.argv[1:]` and returns `False` when running commands in `_SKIP_ORM_BOOTSTRAP_COMMANDS`.
  - `_SKIP_ORM_BOOTSTRAP_COMMANDS`: `frozenset({"migrate", "makemigrations", "showmigrations", "sqlmigrate", "squashmigrations"})`.
  - `is_bootstrapping() -> bool` / `_bootstrapping`: Guard flag that raises `RuntimeError` if `get_base_env()` is called recursively while bootstrap is in progress.
  - `reset_env() -> None`: Resets `_env = None` for test isolation.
- `api/apps.py`
  - `ApiConfig.ready()`: Imports `api.alycante` to register the `get_env` provider without triggering `get_base_env()`.
- `api/urls.py`
  - `_build_urlpatterns() -> list[URLPattern]`: Imports `api.alycante` and converts `route_registry.as_django_urls()` into Django `URLPattern` objects.
  - `_reset_url_resolver_state()`: Clears internal caches (`_populated`, `_reverse_dict`, `_namespace_dict`, `_app_dict`, `_callback_strs`, `url_patterns`, `urlconf_module`) on `URLResolver` instances in `config.urls.urlpatterns`.
  - `refresh_urlpatterns() -> None`: Replaces `api.urls.urlpatterns[:]` in place, resets resolver state, and calls `django.urls.clear_url_caches()`.
- `config/settings.py`
  - Loads `.env` from `PROJECT_ROOT / ".env"`, configures `DATABASES["default"]`, `MIDDLEWARE`, `CORS_ALLOWED_ORIGINS`, `SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"`, and Alycante settings (`ALYCANTE_ADDONS_PATH`, `CUSTOM_ADDONS_PATH`, `ALYCANTE_ADDONS`, `ALYCANTE_INIT_DB`).
- `config/urls.py`
  - Mounts `path("api/", include("api.urls"))`.
- `alycante/http/middleware.py`
  - `AlycanteLocaleMiddleware`: Activates language from `Accept-Language` header or `default_language_from_parameters()`, and calls `translation.deactivate()` + `rollback_open_transaction()` in `finally`.
  - `AlycanteTransactionMiddleware`: Calls `set_current_request(request)`, initializes `env = get_env()`, calls `env.cr.rollback()` before the view, and calls `rollback_open_transaction(env.cr)` + `set_current_request(None)` in `finally`.
- `alycante/sql_db.py`
  - `Connection`, `Cursor`, `db_connect(database=None)`, `current_connection()`, `rollback_open_transaction(cr=None)`, `terminate_stale_backends(cr, *, min_age_seconds=5.0)`.

## Architecture & Data Flow

### Deferred Bootstrap on First Request

1. When `python manage.py runserver` starts, `ApiConfig.ready()` and `config/urls.py` -> `api/urls.py` import `api.alycante`.
2. Importing `api.alycante` registers `set_env_provider(get_env)` in `alycante/http/env.py`, and `api/urls.py` builds an initial (empty) `urlpatterns` list from `route_registry`. **No database connection or addon loading happens during `ready()`**, allowing `runserver` to bind port `8000` immediately.
3. On the first incoming HTTP request, `AlycanteTransactionMiddleware.__call__` invokes `get_env()` -> `get_base_env()`.
4. `get_base_env()` acquires `_env_lock`, verifies `should_bootstrap_orm()` is `True` and `_bootstrapping` is `False`, sets `_bootstrapping = True`, and calls `bootstrap(init_db=settings.ALYCANTE_INIT_DB)`.
5. Once `bootstrap()` returns `_env`, `get_base_env()` sets `_bootstrapping = False` and calls `refresh_urlpatterns()` so Django's URL resolver immediately sees all routes bound by `bind_pages_and_menus()`.
6. If `bootstrap()` raises an exception, `get_base_env()` calls `rollback_open_transaction()`, resets `_bootstrapping = False`, and re-raises.

### Explicit vs Default `bootstrap()` Modes

`bootstrap(addons=None, uid=1, context=None, *, init_db=True)` in `alycante/__init__.py` has two execution branches:

- **Explicit addon list (`addons=["core", "demo"]`)**: Used by tests and standalone scripts.
  1. Calls `load_addons(addons)` which discovers dependencies, loads models/controllers, runs `resolve_inheritance()`, and (if Django is configured) runs `bind_pages_and_menus(names)`.
  2. If `init_db=True`, runs `sync_registry(registry, cr)`.
  3. Creates `Environment(cr, uid=uid, context=context, registry=registry, su=True)`.
  4. Calls `load_view_registries(addons, env=env)` and `sync_metadata(env, addons)`.
- **Default mode (`addons=None`)**: Used by the Django server, `alycante-modules` CLI, and `setup/shell.py`.
  1. Instantiates `ModelRegistry()`, loads `core` (`load_addon("core", registry, load_http=load_http)`), and if `init_db=True`, syncs `core` tables.
  2. Creates `Environment(cr, uid=uid, context=context, registry=registry, su=True)`.
  3. Runs `sync_available_modules(env)` and `ensure_core_installed(env)`.
  4. Resolves `addon_names = get_startup_addon_names(env)` (installed modules filtered by `ALYCANTE_ADDONS`) and loads each addon into `registry`.
  5. If `init_db=True`, runs `sync_registry(registry, cr)` for all loaded addons.
  6. Runs `bind_pages_and_menus(addon_names, env=env)` (when `load_http=True`) or `load_view_registries(addon_names, env=env)` (when `load_http=False`).
  7. Runs `sync_metadata(env, addon_names)`.

### Thread-Local Connections, Session Timeouts, and Lock Recovery

`alycante/sql_db.py` manages PostgreSQL connections via `psycopg2`:

1. **Thread-local socket**: `db_connect()` stores one `Connection` instance per thread on `_thread_local.connection`. In `Environment.cr`, if `self._cr` is a live `sql_db.Connection`, accessing `env.cr` always delegates to `db_connect()` so multi-threaded `runserver` workers never share a connection across threads. (If `self._cr` is a test double/mock not subclassing `sql_db.Connection`, `env.cr` returns `self._cr` directly.)
2. **Automatic reconnect**: `Connection.cursor()` checks `self._conn.closed` and catches `psycopg2.InterfaceError`, reconnecting via `self._connect()` and returning a `Cursor` wrapping `RealDictCursor`.
3. **Session timeouts**: Every new connection in `Connection._connect()` executes:
   - `SET lock_timeout = '15s'`
   - `SET statement_timeout = '300s'`
   - `SET idle_in_transaction_session_timeout = '60s'`
4. **Stale backend termination**: `terminate_stale_backends(cr, *, min_age_seconds=5.0)` queries `pg_stat_activity` for other backends in the same database and `current_user` whose state is `'idle in transaction'`, `'idle in transaction (aborted)'`, or `'active'` with `wait_event_type = 'Lock'` older than `min_age_seconds`, and terminates them via `SELECT pg_terminate_backend(pid)`.
   - Called at the start of `bootstrap(init_db=True)` with default `min_age_seconds=5.0`.
   - Called inside `TableManager._execute_schema_change()` with `min_age_seconds=0` if an `ALTER TABLE` hits `psycopg2.errors.LockNotAvailable`, before retrying the DDL statement once.

## Invariants & Gotchas

- **Never call `get_env()` or `get_base_env()` during `bootstrap()`**: While `_bootstrapping` is `True`, calling `get_base_env()` raises `RuntimeError("get_env() called recursively during bootstrap. Defer URL or env access until bootstrap completes.")`. Functions called during bootstrap (`bind_pages_and_menus`, `load_view_registries`, `sync_metadata`) must accept `env: Environment | None = None` explicitly rather than calling `get_env()`.
- **Django migration commands skip ORM bootstrap**: Running `python manage.py migrate` matches `_SKIP_ORM_BOOTSTRAP_COMMANDS`. Calling `get_base_env()` during those commands raises `RuntimeError`. This prevents `AppConfig.ready()` or URL checks from opening a second connection that locks tables needed by `migrate`.
- **In-place `urlpatterns` mutation requires resolver cache reset**: When modules are installed, upgraded, or uninstalled at runtime, `refresh_urlpatterns()` must mutate `api.urls.urlpatterns[:]` in place AND call `_reset_url_resolver_state()` + `clear_url_caches()`, because Django's root `URLResolver` caches child patterns on first resolution.
- **Uncommitted reads leave transactions open in `psycopg2`**: Every `SELECT` in `psycopg2` opens a transaction block until `commit()` or `rollback()`. `AlycanteTransactionMiddleware` and `AlycanteLocaleMiddleware` call `rollback_open_transaction()` in their `finally` blocks so finished HTTP requests never leave connections `idle in transaction`.

## How to Extend or Modify

- **Add a new Django middleware that accesses the ORM**:
  1. Place it **after** `django.contrib.sessions.middleware.SessionMiddleware` in `config/settings.py` `MIDDLEWARE`.
  2. Always wrap request handling in `try ... finally: rollback_open_transaction()` so exceptions or read-only queries do not leave an open transaction on the thread-local connection.
- **Add a management command that should not trigger ORM bootstrap**:
  1. Add the command name to `_SKIP_ORM_BOOTSTRAP_COMMANDS` in `api/alycante.py`.
- **Trigger URL route refresh after dynamic route changes**:
  1. Call `rebind_pages_and_menus(addon_names, env=env)` from `alycante/http/binding.py`.
  2. Call `refresh_urlpatterns()` from `api/urls.py`.
