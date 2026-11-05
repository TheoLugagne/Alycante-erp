# Page & Model Metadata Sync (`metadata_sync.py`)

## Purpose & Scope

Alycante mirrors in-memory ORM models, fields, TSX page definitions, list columns, and YAML menus into database tables (`core.model`, `core.field`, `core.page`, `core.page.list.column`, `core.menu.entry`) during bootstrap, module install, and module upgrade. In addition, `core.page` supports runtime configuration overrides: editing a `core.page` record via the admin UI overlays the in-memory `page_registry` and rebinds CRUD routes without restarting the server.

## Key Files & Symbols

- `alycante/modules/metadata_sync.py`:
  - `sync_metadata(env, addon_names)`: Top-level entry point that runs under `env.sudo()` and sets the `_syncing_metadata` guard flag.
  - `is_syncing_metadata()`: Returns `True` while `sync_metadata()` is executing so `CorePage._on_write` does not trigger recursive rebinding.
  - `sync_models_and_fields(env, addon_names)`: Upserts `core.model` and `core.field` rows and unlinks stale fields/models for the given addons.
  - `sync_pages_and_menus(env, addon_names)`: Upserts `core.page`, `core.page.list.column` (via `_sync_list_page_columns`), and `core.menu.entry` rows, and unlinks stale rows.
  - `_sync_list_page_columns(env, page, page_db_id)`: Synchronizes default list columns from `pageDefinition` without wiping user layout customizations.
  - `purge_addon_metadata(env, slug)`: Deletes all metadata rows (`core.menu.entry`, `core.page.list.column`, `core.page`, `core.field`, `core.model`) when an addon is uninstalled.
- `alycante/http/pages.py` — `merge_db_pages(env)`, `_overlay_page_from_db(page, row)`, `_page_definition_from_db_row(row, model_names=...)`, `_apply_filtered_page_fields(env, page)`.
- `alycante/addons/core/models/__init__.py` — `CoreModel`, `CoreField`, `CorePage`, `CorePageListColumn`, `CoreMenuEntry`, `CorePage._on_write()`, `_rebind_after_page_change()`.

## Architecture & Data Flow

### 1. Startup vs Runtime Sync Flow

1. **Cold Bootstrap (`alycante/__init__.py` → `bootstrap()`)**:
   - Loads installed addons and binds TSX pages and YAML menus from disk (`overlay_db=False` on cold start, so TSX definitions are the canonical baseline).
   - Calls `sync_metadata(env, addon_names)` to upsert `core.model`, `core.field`, `core.page`, `core.page.list.column`, and `core.menu.entry` from the in-memory registries.
2. **Module Install / Upgrade (`alycante/modules/installation.py`)**:
   - Calls `_apply_installed_addon_views(env, slug)`, which calls `refresh_addon_pages_and_menus(slug, env=env)` (loading the addon's views with `overlay_db=True`) followed by `sync_metadata(env, [slug])`.
3. **Module Uninstall (`uninstall_module`)**:
   - After dropping the addon's PostgreSQL tables and unregistering its models, calls `purge_addon_metadata(env, slug)`:
     - Unlinks `core.menu.entry` rows for `addon == slug`.
     - Unlinks `core.page.list.column` and `core.page` rows for `addon == slug`.
     - Clears foreign keys (`related_model_id = None` on `core.field`, `model_id = None` on `core.page`) pointing to the addon's `core.model` rows, then unlinks the addon's `core.field` and `core.model` rows.

### 2. Model & Field Sync (`sync_models_and_fields`)

For every model in `env.registry` whose addon prefix (`model_name.partition(".")[0]`) is in `addon_names`:
1. Requires a matching `core.module` row for the addon slug (raises `AlycanteError` if missing).
2. Upserts `core.model` (`name`, `table`, `description`, `module_id`).
3. Upserts `core.field` for each entry in `model_cls._fields` (`name`, `model_id`, `field_type`, `string`, `required`, `readonly`, `store`, `index`, `related_model_id`, `selection_options` as JSON).
4. Unlinks stale `core.field` rows on each synced model whose `name` is no longer in `model_cls._fields`.
5. Unlinks stale `core.model` rows (and their `core.field` rows) belonging to `module_id` whose `name` is no longer in `env.registry`.

### 3. Page, List Column & Menu Sync (`sync_pages_and_menus` & `_sync_list_page_columns`)

1. **`core.page` upsert**:
   - For each `PageDefinition` in `page_registry.items()` matching `addon_names`, upserts `core.page` with `page_id`, `name`, `page_type`, `path`, `addon`, `component`, `model_id`, `fields_config` (JSON list of field specs), `search_config` (JSON object), `actions_config` (JSON list), `api_prefix`, and `api_route`.
2. **List column sync (`_sync_list_page_columns(env, page, page_db_id)`)**:
   - Runs for every `page` where `page.type == "list"`.
   - Extracts declared field names in definition order via `_declared_list_field_names(page)`.
   - Inspects existing `core.page.list.column` rows for `page_db_id`:
     - **New declared field**: Creates a row with `is_hidden=False`, `sequence=index`, `from_definition=True`, `user_id=None`, `group_id=None`.
     - **Existing row for a declared field**: Preserves its existing `sequence` and `is_hidden` (so user column reordering/hiding is not reset on upgrade); if `from_definition` was `False`, updates `from_definition=True`.
     - **Removed declared field**: If an existing row is no longer in `declared_set` and has `from_definition=True`, unlinks it. Rows with `from_definition=False` (extra model columns enabled by a user) are kept intact.
3. **`core.menu.entry` upsert & stale cleanup**:
   - Upserts `core.menu.entry` for each item in `view_menu_registry`, then unlinks any `core.menu.entry` and `core.page` rows (along with their `core.page.list.column` rows) for the synced addons that are no longer registered.

### 4. Runtime `core.page` Edits & `merge_db_pages` (`alycante/http/pages.py`)

When an administrator edits a `core.page` record (e.g. via `/core/pages/:id`, which sends `PATCH /api/core/pages/<id>/`):

1. `CorePage._on_write(recordset, vals)` in `alycante/addons/core/models/__init__.py` runs after the DB write.
2. Guards against recursion and startup sync:
   - If `_in_core_page_write_hook` is true or `is_syncing_metadata()` is true, returns immediately.
3. Calls `_rebind_after_page_change(env)`:
   - Computes `addon_names = get_startup_addon_names(env)`.
   - Calls `rebind_pages_and_menus(addon_names, env=env)` (which passes `overlay_db=True` to `load_view_registries`) and `refresh_urlpatterns()`.
4. Inside `load_view_registries(..., overlay_db=True)`, `merge_db_pages(env)` runs after TSX pages are parsed:
   - For each row in `core.page`:
     - If `page_id` is already in `page_registry`, calls `_overlay_page_from_db(page, row)` to override `name`, `path`, `field_specs` & `fields` (from `fields_config`), `search` (from `search_config`), `actions` (from `actions_config`), `api_prefix`, and `api_route`, then re-runs `_apply_filtered_page_fields(env, page)`.
     - If `page_id` is not in `page_registry` (a DB-only page), constructs a `PageDefinition` via `_page_definition_from_db_row(row, model_names=model_names)` and registers it if its model exists in `env.registry`.

## Invariants & Gotchas

- **`is_syncing_metadata()` prevents infinite rebind loops**: `sync_pages_and_menus()` calls `existing.write(...)` on `core.page` records. Without the `_syncing_metadata` flag in `sync_metadata()`, every `core.page` write during startup or module upgrade would trigger `CorePage._on_write` → `rebind_pages_and_menus()`. Never call `sync_pages_and_menus()` directly outside `sync_metadata()` if you want to suppress `_on_write` rebinding.
- **Cold start uses TSX as source of truth**: `bootstrap()` calls `load_addons()` with `overlay_db=False` and then runs `sync_metadata()`, which overwrites `core.page` rows with the current TSX manifest definitions. Runtime `core.page` edits overlay the registry in-process via `rebind_pages_and_menus(..., overlay_db=True)` until the next cold bootstrap/upgrade.
- **Shared list columns must have `user_id=None, group_id=None`**: Because addon models automatically receive record ownership columns (`user_id`, `group_id`), `_sync_list_page_columns()` and `_replace_page_columns()` explicitly pass `user_id=None, group_id=None` when creating `core.page.list.column` rows so the shared column layout is not owned exclusively by the user who ran the upgrade or column save.

## How to Extend or Modify

- **Syncing a new `PageDefinition` attribute into `core.page`**:
  1. Add the column to `CorePage` in `alycante/addons/core/models/__init__.py`.
  2. Include the value in `_page_row_vals()` in `alycante/modules/metadata_sync.py`.
  3. Read and apply the column in `merge_db_pages()`, `_overlay_page_from_db()`, and `_page_definition_from_db_row()` in `alycante/http/pages.py`.
- **See also**: [`./page-definition.md`](./page-definition.md), [`./list-columns.md`](./list-columns.md), [`./menus.md`](./menus.md), and [`../modules/lifecycle.md`](../modules/lifecycle.md).
