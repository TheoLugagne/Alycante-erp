# System Metadata Models, Controllers & Technical Admin Views

## Purpose & Scope

The `core` addon persists and exposes the runtime metadata of the Alycante instance: discovered and installed addons (`core.module`, `core.module.installation`), registered ORM models and fields (`core.model`, `core.field`), UI pages and per-page list column layouts (`core.page`, `core.page.list.column`), and navigation menus (`core.menu.entry`). It also wires the core HTTP controllers (`health.py`, `modules.py`, `metadata.py`, `auth.py`) and provides the **Applications** and **Parameters → Technical / Interfaces** administration views.

## Key Files & Symbols

- `alycante/addons/core/models/__init__.py` — Metadata models:
  - `CoreModule` (`_name = "core.module"`): `slug` (`required=True, index=True`), `name` (`required=True`), `version`.
  - `CoreModuleInstallation` (`_name = "core.module.installation"`): `module_id` (`Many2One("core.module", required=True)`), `state` (`Selection: uninstalled | installed | to_remove`), `installed_version`, `is_enabled` (`default=True`).
  - `CoreModel` (`_name = "core.model"`): `name` (`required=True, index=True`), `table`, `description`, `module_id` (`Many2One("core.module")`).
  - `CoreField` (`_name = "core.field"`): `name`, `model_id` (`Many2One("core.model", required=True)`), `field_type`, `string`, `required`, `readonly`, `store`, `index`, `related_model_id` (`Many2One("core.model")`), `selection_options`.
  - `CorePage` (`_name = "core.page"`): `page_id` (`UniqueRule()`), `name`, `page_type` (`list | form | kanban | calendar`), `path`, `addon`, `component`, `model_id` (`Many2One("core.model")`), `action`, `fields_config`, `search_config`, `actions_config`, `api_prefix`, `api_route`, plus `_on_write()` hook calling `_rebind_after_page_change(env)`.
  - `CorePageListColumn` (`_name = "core.page.list.column"`): `page_id` (`Many2One("core.page", ondelete="cascade")`), `field_name`, `is_hidden`, `sequence`, `from_definition`, plus `_validate_unique_pair()` enforcing unique `(page_id, field_name)`.
  - `CoreMenuEntry` (`_name = "core.menu.entry"`): `entry_id`, `name`, `addon`, `parent_entry_id`, `page_id` (`Many2One("core.page")`), `sequence` (`default=10`).
- `alycante/addons/core/controllers/` — HTTP controllers:
  - `health.py`: `CoreHealthView` (`GET /api/health/`), `CoreBootstrapView` (`GET /api/bootstrap/`), `CoreMenuListView` (`GET /api/menus/`), `CorePageListView` (`GET /api/pages/`), `CorePageColumnsView` (`GET/PUT /api/pages/<page_id>/columns/`), `CoreStyleListView` (`GET /api/styles/`).
  - `modules.py`: `CoreModuleListView` (`GET /api/modules/`), `CoreModuleInstallView` (`POST /api/modules/<slug>/install/`), `CoreModuleUninstallView` (`POST /api/modules/<slug>/uninstall/`), `CoreModuleUpgradeView` (`POST /api/modules/<slug>/upgrade/`).
  - `metadata.py`: `CoreModelFieldsView` (`GET /api/models/<model_name>/fields/`), `CoreModelNameGetView` (`POST /api/models/<model_name>/name_get/`), `CoreModelOnchangeView` (`POST /api/models/<model_name>/onchange/`), `CoreModelReadView` (`POST /api/models/<model_name>/read/`).
  - `auth.py`: Session authentication endpoints (`/api/auth/register/`, `/api/auth/login/`, `/api/auth/logout/`, `/api/auth/me/`).
- `alycante/addons/core/views/` — Technical & interface admin views (note: `ModuleForm.tsx` and `ModelForm.tsx` replace legacy doc names `ModuleDetails.tsx` and `ModelDetails.tsx`; technical menu entries are declared in `views/menus.yaml` under `core.technical` rather than a separate `ParametersTechnical.tsx` file):
  - `ModulesList.tsx` (`core.modules.list`, `/core/modules`) & `ModuleForm.tsx` (`core.module.form`, `/core/modules/:slug`).
  - `ModelsList.tsx` (`core.models.list`, `/core/models`) & `ModelForm.tsx` (`core.model.form`, `/core/models/:id`).
  - `FieldsList.tsx` (`core.fields.list`, `/core/fields`).
  - `PagesList.tsx` (`core.pages.list`, `/core/pages`) & `PageForm.tsx` (`core.pages.form`, `/core/pages/:id`).
  - `MenusList.tsx` (`core.menus.list`, `/core/menus`).

## Architecture & Data Flow

### 1. Metadata Synchronization & Live Page Rebinding
1. When addons are installed, upgraded, or synced at startup (`alycante/modules/metadata_sync.py`), Alycante upserts rows into `core.module`, `core.model`, `core.field`, `core.page`, `core.page.list.column`, and `core.menu.entry`.
2. `CorePage` stores JSON/text overrides for a page's `name`, `path`, `fields_config`, `search_config`, `actions_config`, `api_prefix`, and `api_route`.
3. Whenever a `core.page` record is updated outside of metadata sync (for example via `PageForm.tsx` at `/core/pages/:id`), `CorePage._on_write()` invokes `_rebind_after_page_change(env)` (guarded against recursion by `_in_core_page_write_hook`), which calls `rebind_pages_and_menus()` and `refresh_urlpatterns()` so the backend immediately serves the updated page definition and routes. `PageForm.tsx` also calls `reloadApp()` in `afterSave` so the frontend re-fetches `/api/pages/`.

### 2. Per-Page List Column Customization (`core.page.list.column`)
1. Each list `core.page` has ordered `core.page.list.column` records tracking `field_name`, `is_hidden`, `sequence`, and `from_definition`.
2. `GET /api/pages/<page_id>/columns/` (`CorePageColumnsView`) returns the current column layout; `PUT /api/pages/<page_id>/columns/` updates visibility and drag-and-drop column order from `useListColumns()` (`frontend/src/core/listColumns/useListColumns.ts`).
3. `CorePageListColumn._validate_unique_pair()` ensures a `(page_id, field_name)` pair cannot be duplicated on `create` or `_on_write`.

### 3. Module Catalog & Lifecycle UI (`ModulesList.tsx` & `ModuleForm.tsx`)
1. `ModulesList.tsx` (`/core/modules`, linked from both top-level **Applications** `core.modules` and **Parameters → Technical → Modules** `core.technical.modules`) and `ModuleForm.tsx` (`/core/modules/:slug`) use `frontend/src/core/modulesApi.ts` to query `GET /api/modules/`.
2. Each `ModuleCatalogEntry` includes `slug`, `name`, `version`, `installed_version`, `state` (`'installed' | 'uninstalled'`), `depends`, `discoverable`, and `is_enabled`.
3. Helper functions in `modulesApi.ts` (`canInstall`, `canUpgrade`, `canUninstall`, `installBlockReason`, `uninstallBlockReason`, `upgradeBlockReason`) enforce client-side guards matching the backend:
   - The `core` module (`CORE_MODULE_SLUG = 'core'`) cannot be uninstalled.
   - An addon cannot be installed if any of its `depends` are missing or uninstalled.
   - An addon cannot be uninstalled while another installed addon depends on it.
4. Executing `installModule(slug)`, `upgradeModule(slug)`, or `uninstallModule(slug)` posts to `/api/modules/<slug>/<action>/` and then calls `reloadApp()` so newly installed pages, menus, and styles load immediately.

### 4. Core Menu Hierarchy (`views/menus.yaml`)
- Top-level entries:
  - `core.menu` (**Parameters**, `sequence: 998`, `page: core.parameters`)
  - `core.modules` (**Applications**, `sequence: 999`, `page: core.modules.list`)
- Under `core.menu` (**Parameters**):
  - `core.parameters` (**Parameters** → `core.parameters`)
  - `core.permissions` (**Permissions**): `core.users` (`core.users.list`), `core.groups` (`core.groups.list`), `core.rules` (`core.model.access.list`)
  - `core.interfaces` (**Interfaces**): `core.menus` (`core.menus.list`), `core.pages` (`core.pages.list`)
  - `core.technical` (**Technical**): `core.technical.modules` (`core.modules.list`), `core.technical.models` (`core.models.list`), `core.technical.fields` (`core.fields.list`)

## Invariants & Gotchas

- **Do not manually insert `core.model` or `core.field` rows in addon seed data**: They are populated automatically from Python `Model` classes by `metadata_sync.py`.
- **`core.module.form` uses `:slug`, not `:id`**: Unlike standard ORM form pages that route by numeric `:id`, `ModuleForm.tsx` routes at `/core/modules/:slug` and fetches from `/api/modules/` via `fetchModuleBySlug(slug)`.
- **`_in_core_page_write_hook` reentrancy guard**: Never bypass or reset `_in_core_page_write_hook` when writing to `core.page`; it prevents infinite recursion if rebinding triggers writes.

## How to Extend or Modify

- **Adding a new metadata or system endpoint to `core`**:
  1. Implement the view in `alycante/http/views.py` (or a controller module under `alycante/addons/core/controllers/`).
  2. Decorate the controller class with `@route("<subpath>/", name="core.<name>", module="core", methods=(...))` and import the controller module in `alycante/addons/core/__init__.py` (or existing controller package).
  3. See [`../http-api/INDEX.md`](../http-api/INDEX.md) and [`../modules/INDEX.md`](../modules/INDEX.md) for route registration and metadata sync details.
