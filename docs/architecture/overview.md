# Architecture Overview

## Purpose & Scope

Alycante is deployed **one instance per customer** (a dedicated server, PostgreSQL database, and on-disk filestore). Rather than using Django's ORM for business models, Alycante uses Django 5 + Django REST Framework strictly as an HTTP/session/CORS transport layer over its own custom ORM (`alycante/orm/`) and modular addon system (`alycante/modules/`). Business functionality is packaged into addons installed on top of a mandatory `core` platform addon.

## Key Files & Symbols

- `alycante/__init__.py` — `bootstrap(addons=None, uid=1, context=None, *, init_db=True)`: Top-level entry point that connects to PostgreSQL, loads `core` and installed addons, synchronizes database tables, binds HTTP/view registries, and returns an `Environment`.
- `api/alycante.py` — `get_base_env()`, `get_env()`, `reset_env()`: Process-wide lazy singleton bridging Django requests to the bootstrapped Alycante `Environment` scoped to the session user.
- `alycante/orm/models.py` — `Model`, `ModelRegistry`, `Recordset`: Core ORM abstractions for defining models and executing CRUD queries.
- `alycante/modules/registry.py` — `discover_addons()`, `load_addon()`, `load_addons()`, `reload_addon()`: Manifest discovery, dependency topological sorting, and dynamic Python module loading under `alycante.loaded_addons.<slug>`.
- `alycante/http/binding.py` — `bind_pages_and_menus()`, `rebind_pages_and_menus()`: Wires TSX page declarations, `menus.yaml`, manifest styles, and auto-generated DRF CRUD views into HTTP registries.
- `alycante/filestore.py` — `FileStore`, `get_filestore()`, `get_data_dir()`: Content-addressed SHA-256 disk storage for large document bodies (`{DATA_DIR}/{DB_NAME}/{ab}/{checksum}`).
- `frontend/scripts/generateAddonModules.mjs` — Build/dev script that reads `.env` addon roots (`ALYCANTE_ADDONS_PATH`, `CUSTOM_ADDONS_PATH`) and emits `frontend/src/generated/addonModules.ts` with `import.meta.glob` maps for TSX views and CSS files.

## Architecture & Data Flow

### Stack Layers

| Layer | Technology | Role |
|-------|------------|------|
| ORM | Custom Python (`alycante/orm/`, `psycopg2`) | Model metaclass, inheritance (`_inherit`, `_inherits`), CRUD, domain compiler, schema DDL (`TableManager`), ACL enforcement |
| Module system | `alycante/modules/` | Manifest discovery, topological dependency resolution, install/upgrade/uninstall lifecycle, YAML seed loader, metadata sync |
| HTTP & API | Django 5 + DRF (`config/`, `api/`, `alycante/http/`) | Signed-cookie sessions, locale activation, per-request transaction middleware, auto-bound CRUD views, custom `@route` controllers |
| Filestore | Local filesystem (`alycante/filestore.py`, `alycante/orm/filestore.py`) | Content-addressed storage for `filestore="..."` fields (e.g. `document.document` bodies) |
| Frontend | React 19 + Vite 8 + TypeScript (`frontend/`) | Dynamic SPA shell, lazy TSX view & style loading, view inheritance patching, TipTap HTML/Markdown editors |
| Config | `.env` at repository root | PostgreSQL credentials, `DATA_DIR`, Django secret/hosts/CORS, addon paths and startup flags |

### Two-Process Development Model

Full-stack local development runs two servers concurrently (automated via `./setup/run.sh`):

| Process | Command | URL | Responsibility |
|---------|---------|-----|----------------|
| Backend | `python manage.py runserver 127.0.0.1:8000` | `http://127.0.0.1:8000` | Serves `/api/*` endpoints via Django + DRF |
| Frontend | `cd frontend && npm run dev` | `http://localhost:5173` | Runs `generateAddonModules.mjs`, serves React SPA, and proxies `/api` to `http://127.0.0.1:8000` |

### Startup Sequence

```mermaid
sequenceDiagram
  participant Browser
  participant Django as Django Middleware / View
  participant Bridge as api/alycante.py
  participant Boot as alycante.bootstrap()
  participant PG as PostgreSQL
  participant Reg as HTTP & ORM Registries

  Browser->>Django: First HTTP request (/api/...)
  Django->>Bridge: AlycanteTransactionMiddleware -> get_env()
  Bridge->>Boot: bootstrap(init_db=settings.ALYCANTE_INIT_DB)
  Boot->>PG: db_connect() + _clear_stale_schema_locks()
  Boot->>Reg: load_addon("core") + resolve_inheritance()
  Boot->>PG: sync_registry(registry, cr)
  Boot->>PG: sync_available_modules(env) + ensure_core_installed(env)
  Boot->>Reg: get_startup_addon_names(env) -> load_addon(...) for each installed addon
  Boot->>PG: sync_registry(registry, cr) (all installed models + legacy filestore migration)
  Boot->>Reg: bind_pages_and_menus(addon_names, env=env)
  Boot->>PG: sync_metadata(env, addon_names)
  Boot-->>Bridge: Base Environment (uid=1, su=True)
  Bridge->>Django: refresh_urlpatterns() on api.urls
  Bridge-->>Django: env_for_uid(base, session_uid)
```

When `bootstrap()` is called with `addons=None` (production and dev server default):
1. Opens a thread-local connection (`db_connect()`) and terminates stale lock-holding backends (`_clear_stale_schema_locks`).
2. Loads `core` into a new `ModelRegistry` and syncs `core_*` tables (`sync_registry`).
3. Syncs disk addon manifests into `core.module` / `core.module.installation` (`sync_available_modules`) and marks `core` installed (`ensure_core_installed`).
4. Queries `get_startup_addon_names(env)` for all modules that are both installed in the DB and discoverable under `ALYCANTE_ADDONS`.
5. Loads each installed addon in dependency order, running `resolve_inheritance()` after each addon.
6. Runs `sync_registry(registry, cr)` across all loaded models (creating missing tables, adding missing nullable columns, creating `Many2Many` relation tables, and migrating legacy filestore `TEXT` columns).
7. If Django is configured (`_django_configured()`), calls `bind_pages_and_menus(addon_names, env=env)` to populate `page_registry`, `menu_registry`, `style_registry`, and `route_registry`. Otherwise (CLI/scripts), calls `load_view_registries(addon_names, env=env)` so metadata sync still sees pages and menus.
8. Calls `sync_metadata(env, addon_names)` to synchronize `core.model`, `core.field`, `core.page`, `core.page.list.column`, and `core.menu.entry` rows in PostgreSQL.
9. Rolls back any open read transaction in `finally` via `rollback_open_transaction(cr)`.

### CRUD & Filestore Data Flow

```mermaid
flowchart LR
  Browser[React SPA :5173] -->|"/api/demo/contacts/"| ViteProxy[Vite Proxy]
  ViteProxy --> Middleware[AlycanteTransactionMiddleware]
  Middleware --> DRFView[BoundListView / BoundDetailView]
  DRFView --> Env["get_env() (session uid)"]
  Env --> Recordset["Recordset.search / read / create / write / unlink"]
  Recordset --> ACL["alycante/orm/access.py"]
  Recordset --> PG[(PostgreSQL)]
  Recordset --> FS[(Filestore DATA_DIR/DB_NAME)]
```

1. **Request entry**: `AlycanteLocaleMiddleware` activates the language (`Accept-Language` or `core.parameters.default_language`); `AlycanteTransactionMiddleware` binds the request to thread-local context, obtains `get_env()`, and resets `env.cr.rollback()`.
2. **View dispatch**: Auto-generated `BoundListView`, `BoundDetailView`, `BoundUnlinkView` (or custom `@route` views) invoke `Recordset` methods on `get_env()[model_name]`.
3. **ORM & ACL**: `commands.py` checks model-level permissions (`core.model.access`) and record-level ownership (`user_id`, `group_id`, or custom `_check_access` / `_record_access_domain`), compiles domains (`domains.py`), and executes parameterized SQL via `env.cr.cursor()`.
4. **Filestore persistence**: For fields with `filestore="content_location"` (such as `document.document` `content_html`, `content_markdown`, `content_text`), `alycante/orm/filestore.py` writes UTF-8 payloads atomically to `{DATA_DIR}/{DB_NAME}/{checksum[:2]}/{checksum}` and stores only the relative path `{checksum[:2]}/{checksum}` in PostgreSQL.

### Addon Anatomy

Every addon is a directory under `ALYCANTE_ADDONS_PATH` (default `alycante/addons/`) or `CUSTOM_ADDONS_PATH`:

| Path | Purpose |
|------|---------|
| `__manifest__.py` | Defines `manifest = {"name": ..., "version": ..., "depends": [...], "pages": [...], "menus": ..., "styles": [...], "data": [...]}` |
| `models/` | Python ORM `Model` subclasses (`models/__init__.py` or `models/*.py`) |
| `controllers/` | Optional custom HTTP endpoints decorated with `@route` (`alycante/http/routing.py`) |
| `views/` | React TSX page/extension components (`export const pageDefinition = ...`) and `menus.yaml` |
| `styles/` | Optional CSS stylesheets listed in `manifest["styles"]` |
| `data/` | Optional YAML seed files (`permissions.yaml`, default records) loaded on install/upgrade |
| `i18n/` | Optional gettext `.po` translation catalogs |

### Feature Status

| Capability | Status | Location |
|------------|--------|----------|
| Custom ORM + PostgreSQL schema sync | Implemented | `alycante/orm/` |
| Model inheritance (`_inherit`, `_inherits`) | Implemented | `alycante/orm/inheritance.py` |
| Computed fields (`@depends`, local + 1-hop remote) & `@onchange` | Implemented | `alycante/orm/compute.py`, `alycante/orm/onchange.py` |
| Content-addressed filestore | Implemented | `alycante/filestore.py`, `alycante/orm/filestore.py` |
| Addon lifecycle (discover, install, upgrade, uninstall) | Implemented | `alycante/modules/`, `alycante/cli/modules.py` |
| Auto CRUD, dynamic pages, menus, styles, view inheritance | Implemented | `alycante/http/`, `frontend/src/core/` |
| Model ACL (`core.model.access`) + record ownership (`user_id`, `group_id`) | Implemented | `alycante/orm/access.py` |
| Celery / Redis background tasks | Planned (not wired) | — |

## Invariants & Gotchas

- **Never use Django ORM for business models**: `python manage.py migrate` only manages Django's internal tables (`django_session`, `django_content_type`). All Alycante tables are managed by `TableManager` (`init_registry`, `sync_registry`, `drop_addon_tables`).
- **Frontend module map must match `.env` addon paths**: Whenever `ALYCANTE_ADDONS_PATH` or `CUSTOM_ADDONS_PATH` changes, or new TSX/CSS files are added in addon directories, `frontend/src/generated/addonModules.ts` must be regenerated (`cd frontend && npm run generate:addons`, run automatically by `npm run dev` and `npm run build`).
- **`core` is mandatory**: `core` has no dependencies and is always loaded and installed first during `bootstrap()`.

## How to Extend or Modify

- **Add or modify ORM behavior**: See [`../orm/INDEX.md`](../orm/INDEX.md).
- **Add or modify HTTP routes, controllers, or auto-CRUD views**: See [`../http-api/INDEX.md`](../http-api/INDEX.md) and [`../pages-and-views/INDEX.md`](../pages-and-views/INDEX.md).
- **Create or extend an addon**: See [`../modules/INDEX.md`](../modules/INDEX.md) and [`./repository-layout.md`](./repository-layout.md).
- **Configure environment variables or run setup scripts**: See [`../operations/INDEX.md`](../operations/INDEX.md).
