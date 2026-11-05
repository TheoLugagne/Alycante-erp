# Module Lifecycle & Registry (`registry.py` & `installation.py`)

## Purpose & Scope

This guide documents how Alycante discovers addons on disk, resolves dependencies, loads/reloads Python models and controllers in-process, tracks installation state in `core.module` and `core.module.installation`, and executes `sync_available_modules`, `install_module`, `upgrade_module`, and `uninstall_module`.

## Key Files & Symbols

- `alycante/modules/registry.py`:
  - Path & discovery helpers: `get_addons_root()`, `get_custom_addons_root()`, `get_addons_roots()`, `get_addon_root()`, `addons_from_env()`, `_list_available_addons()`, `_resolve_addon_load_order()`, `discover_addons()`.
  - Code loading & reloading: `load_addons()`, `load_addon()`, `reload_addon()`, `_import_model_modules()`, `_import_controller_modules()`, `_purge_addon_modules()`.
- `alycante/modules/installation.py`:
  - Constants & catalog: `CORE_SLUG` (`"core"`), `STATE_INSTALLED`, `STATE_UNINSTALLED`, `sync_available_modules()`, `ensure_core_installed()`, `get_installed_addon_names()`, `get_startup_addon_names()`, `list_module_catalog()`, `module_action_catalog()`.
  - Lifecycle actions: `install_module()`, `upgrade_module()`, `uninstall_module()`, `_installed_dependents()`, `_apply_installed_addon_views()`, `_remove_installed_addon_views()`, `_rebuild_view_registries()`.
- `alycante/modules/metadata_sync.py` — `sync_metadata()`, `sync_models_and_fields()`, `sync_pages_and_menus()`, `purge_addon_metadata()`.
- `alycante/orm/tables.py` — `init_registry()`, `sync_registry()`, `drop_addon_tables()`.
- `alycante/addons/core/models/__init__.py` — `CoreModule` (`core.module`), `CoreModuleInstallation` (`core.module.installation`).

## Architecture & Data Flow

### 1. Addon Discovery & Dependency Resolution (`alycante/modules/registry.py`)

1. **Search Roots (`get_addons_roots`)**:
   - Primary root: `ALYCANTE_ADDONS_PATH` (default `"alycante/addons"`). Raises `AlycanteError` if directory does not exist.
   - Optional secondary root: `CUSTOM_ADDONS_PATH` (if set in environment/`.env` and directory exists).
   - If the same addon slug exists in both directories, `get_addon_root(slug)` returns the primary root (`ALYCANTE_ADDONS_PATH`).
2. **Available vs Discoverable Addons**:
   - `_list_available_addons()` returns all subdirectory names across `get_addons_roots()` that contain `__manifest__.py`.
   - `addons_from_env()` parses the optional comma-separated `ALYCANTE_ADDONS` environment variable (returns `None` when unset/empty).
   - `_discoverable_addon_names()` (`discover_addons(addons_from_env())`) returns the topological load order of addons permitted by `ALYCANTE_ADDONS` (plus their transitive `depends`).
3. **Topological Load Order (`_resolve_addon_load_order` & `load_addon`)**:
   - Recursively visits each addon's `depends` before appending the addon itself.
   - `load_addon()` tracks a `loading` set to detect circular dependencies (`AlycanteError: Circular addon dependency involving '...'`).
   - After importing an addon's `models/` (and `controllers/` when Django is configured), `load_addon()` calls `target_registry.resolve_inheritance()` so `_inherit` model extensions are applied immediately.

### 2. Startup Load Set & Catalog (`alycante/modules/installation.py`)

- **`get_startup_addon_names(env)`**:
  - Queries `core.module.installation` for rows with `state == "installed"`, always includes `"core"`, intersects with `_discoverable_addon_names()`, and expands/orders via `discover_addons(...)`.
  - Called by `alycante.bootstrap()` so only installed, discoverable modules have their Python code, tables, and routes loaded at server startup.
- **`sync_available_modules(env)`**:
  - Scans `_list_available_addons()` on disk, validates `name` (non-empty `str`) and `version` (optional `str`), and upserts `core.module` rows by `slug`. Does **not** load code or alter installation state.
- **`ensure_core_installed(env)`**:
  - Guarantees `core` has a `core.module.installation` row with `state = "installed"` and `installed_version`, ensures a default `core.parameters` row exists (`_ensure_default_parameters`), and loads `core` seed data if `core.users` is empty (`_core_seed_data_missing`).
- **`list_module_catalog(env, sync_available=True)`**:
  - Optionally calls `sync_available_modules(env)` first, backfills `installed_version` from the manifest if empty on an installed module (`_backfill_installed_version`), and returns sorted catalog dicts: `{"slug", "name", "version", "installed_version", "state", "is_enabled", "depends", "discoverable"}`.

### 3. `install_module(env, slug)`

Executed via `python cli/modules -i <slug>` or `POST /api/modules/<slug>/install/` (requires `write` access on `core.module`):

1. **Special case for `"core"`**: Runs `sync_registry`, loads core seed data if missing, calls `ensure_core_installed(env)`, and refreshes views/metadata.
2. **Validation**:
   - Checks `slug in _discoverable_addon_names()` (raises `AlycanteError` if not discoverable).
   - Checks `installed = get_installed_addon_names(env)`. If `slug in installed`, returns immediately (idempotent no-op).
   - Verifies every dependency in `manifest.get("depends", [])` is in `installed`; raises `AlycanteError` if any dependency is uninstalled.
3. **Code Load & Schema Sync**:
   - Calls `reload_addon(slug, env.registry, _loaded=set(installed))` to unregister any stale prefix, purge `alycante.loaded_addons.<slug>.*` from `sys.modules`, import models/controllers, and resolve ORM inheritance.
   - Calls `sync_registry(env.registry, env.cr)` (`alycante/orm/tables.py`) to create missing PostgreSQL tables, columns, and M2M join tables.
4. **Seed Data & State Update**:
   - Calls `_prepare_and_load_install_data(env, slug, manifest)` (`upgrade=False`), which syncs `core.model`/`core.field` for `[slug]` and loads all YAML files in `manifest["data"]`.
   - Calls `_set_module_state(env, slug, "installed", installed_version=version)` to upsert `core.module.installation`.
5. **View Binding & Metadata Sync (`_apply_installed_addon_views`)**:
   - If Django is configured, calls `refresh_addon_pages_and_menus(slug, env=env)` (which updates registries and calls `api.urls.refresh_urlpatterns()`); otherwise updates view registries directly.
   - Calls `sync_metadata(env, [slug])` to populate `core.model`, `core.field`, `core.page`, `core.page.list.column`, and `core.menu.entry`.

### 4. `upgrade_module(env, slug)`

Executed via `python cli/modules -u <slug>` or `POST /api/modules/<slug>/upgrade/` (requires `write` access on `core.module`):

1. Verifies `slug` is discoverable, currently in `get_installed_addon_names(env)`, and all its `depends` are installed.
2. Calls `reload_addon(slug, env.registry, _loaded=other_installed)` to re-import Python models and controllers from disk.
3. Calls `sync_registry(env.registry, env.cr)` to create any new tables or `ALTER TABLE ADD COLUMN` for newly added fields.
4. Calls `_load_manifest_data(env, slug, manifest, upgrade=True)` (existing `noupdate: true` records matched by `yaml_ref` are skipped; missing records and `noupdate: false` records are processed).
5. Updates `installed_version` on `core.module.installation` and calls `env.clear_cache()`.
6. Calls `_apply_installed_addon_views(env, slug)` to re-parse TSX/YAML views, rebind routes/menus, refresh Django URLs, and run `sync_metadata(env, [slug])`.

### 5. `uninstall_module(env, slug)`

Executed via `python cli/modules -d <slug>` or `POST /api/modules/<slug>/uninstall/` (requires `unlink` access on `core.module`):

1. **Core guard**: Raises `AlycanteError("The core module cannot be uninstalled.")` if `slug == "core"`.
2. **Installed check**: Raises `AlycanteError` if `slug` is not currently installed.
3. **Dependents guard (`_installed_dependents`)**: Inspects `_read_manifest(name).get("depends", [])` for every installed module. If any installed module depends on `slug`, raises `AlycanteError: Cannot uninstall '<slug>': installed module(s) depend on it: ...`.
4. **Ensure code loaded for table discovery**: If `_is_addon_code_loaded(env, slug)` is false, calls `load_addon(slug, env.registry, ...)` so the ORM knows all tables belonging to `slug`.
5. **Drop database tables (`drop_addon_tables`)**: Drops all PostgreSQL tables and M2M join tables owned by `{slug}.*` models (`DROP TABLE IF EXISTS ... CASCADE`).
6. **Unregister & clear cache**: Calls `env.registry.unregister_prefix(f"{slug}.")` and `env.clear_cache()`.
7. **State & Metadata Purge**:
   - Sets `core.module.installation` to `state = "uninstalled"`, `is_enabled = False`, `installed_version = None`.
   - Calls `purge_addon_metadata(env, slug)` (`alycante/modules/metadata_sync.py`) to delete all `core.menu.entry`, `core.page.list.column`, `core.page`, `core.field`, and `core.model` rows for `slug` (nullifying incoming `related_model_id` and `model_id` FKs first).
   - Calls `_remove_installed_addon_views(slug)` (`unregister_addon_views(slug)`), removing routes, pages, extensions, and menus and refreshing Django URLs.

## Invariants & Gotchas

- **`core` is non-removable**: `CORE_SLUG = "core"` is always included in `get_installed_addon_names()` and `get_startup_addon_names()`, and cannot be uninstalled.
- **Uninstalling an addon that extended another addon's model (`_inherit`)**: `env.registry.unregister_prefix(f"{slug}.")` unregisters models whose `_name` starts with `{slug}.`. If an addon also contributed `_inherit` extension fields to another addon's model, restarting the server or upgrading the parent addon cleanly rebuilds the parent model class without the extension.
- **CLI vs running Django server**: Running `python cli/modules -i/-u/-d` executes in a separate CLI process. If `python manage.py runserver` is already running in another process, its in-memory registries will not reflect CLI changes until `runserver` reloads or the action is triggered via `/api/modules/<slug>/.../`.

## How to Extend or Modify

- **Adding a custom hook during module install/upgrade/uninstall**:
  - Hook into `install_module()`, `upgrade_module()`, and `uninstall_module()` in `alycante/modules/installation.py` so CLI, REST API, and UI actions all execute the identical logic.
- **See also**: [`./manifest.md`](./manifest.md), [`./seed-data.md`](./seed-data.md), [`./cli.md`](./cli.md), and [`../pages-and-views/page-metadata-sync.md`](../pages-and-views/page-metadata-sync.md).
