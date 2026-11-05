# Addon Manifest (`__manifest__.py`)

## Purpose & Scope

Every Alycante addon is identified by a `__manifest__.py` file at the root of its addon directory (`<addons_root>/<slug>/__manifest__.py`). The file must define a top-level Python dictionary named `manifest`. This document specifies the seven supported manifest keys, when each key is read during the module lifecycle, the exact validation rules enforced by the backend, and examples from built-in addons.

## Key Files & Symbols

- `alycante/modules/registry.py` — `_read_manifest(addon_name)`, `get_addon_root(addon_name)`, `_list_available_addons()`, `_resolve_addon_load_order()`, `discover_addons()`.
- `alycante/modules/installation.py` — `sync_available_modules()`, `_manifest_version()`, `_load_manifest_data()`, `list_module_catalog()`, `_installed_dependents()`.
- `alycante/http/pages.py` — `load_view_registries()`, `load_addon_into_view_registries()`, `load_menus_from_manifest()`.
- `alycante/http/tsx_pages.py` — `load_page_definitions_from_manifest()`.
- `alycante/http/styles.py` — `load_style_registries()`, `_load_styles_from_manifest()`.
- `alycante/modules/data_loader.py` — `load_manifest_data_file()`.

## Architecture & Data Flow

### 1. Formal Schema of `manifest`

`_read_manifest(addon_name)` executes `<addon_root>/__manifest__.py` as module `alycante.loaded_addons.<addon_name>._manifest` and verifies that `manifest` is a `dict`. Only the seven keys below are read by the framework (any extra keys are ignored):

| Key | Type | Required | Default | Consumed By |
|-----|------|----------|---------|-------------|
| `name` | `str` | Yes (non-empty on sync) | `slug` fallback before strip check | `sync_available_modules()` → `core.module.name` |
| `version` | `str` | No | `None` | `sync_available_modules()`, `install_module()`, `upgrade_module()` → `core.module.version` & `core.module.installation.installed_version` |
| `depends` | `list[str]` | No | `[]` | `discover_addons()`, `_resolve_addon_load_order()`, `load_addon()`, `install_module()`, `upgrade_module()`, `_installed_dependents()` |
| `pages` | `list[str]` | No | `[]` | `load_view_registries()`, `load_addon_into_view_registries()` → `load_page_definitions_from_manifest()` |
| `menus` | `str \| list[dict] \| dict` | No | `None` | `load_menus_from_manifest()` (`"views/menus.yaml"`, inline `[...]`, or `{"menus": [...]}`) |
| `styles` | `list[str]` | No | `[]` | `load_style_registries()` → `style_registry` (`GET /api/styles/`) |
| `data` | `list[str]` | No | `[]` | `_load_manifest_data()` during `install_module()` and `upgrade_module()` |

### 2. When Each Key Is Read

1. **Disk Discovery (`_list_available_addons`)**: Checks only that `<root>/<slug>/__manifest__.py` is a file.
2. **Catalog Sync (`sync_available_modules`)**: Reads `name` and `version` from every addon on disk and upserts `core.module` rows. Does not read `pages`, `menus`, `styles`, or `data`.
3. **Dependency Resolution & Code Load (`discover_addons`, `load_addon`)**: Reads `depends` to expand the load set and compute a topological load order before importing `models/` and `controllers/`.
4. **HTTP & View Binding (`load_view_registries`, `load_addon_into_view_registries`)**: Reads `pages`, `menus`, and `styles` for installed addons to populate `page_registry`, `page_extension_registry`, `view_menu_registry`, `menu_registry`, `route_registry`, and `style_registry`.
5. **Install & Upgrade (`install_module`, `upgrade_module`)**: Reads `depends` (verifying all dependencies are installed), `version` (saving `installed_version`), `data` (loading YAML seed files via `load_manifest_data_file`), and `pages`/`menus`/`styles` (rebinding views and syncing metadata).

### 3. Built-in Addon Examples

#### `alycante/addons/core/__manifest__.py`
```python
manifest = {
    "name": "Core",
    "version": "1.0.0",
    "depends": [],
    "pages": [
        "views/Login.tsx",
        "views/Register.tsx",
        "views/Profile.tsx",
        "views/UsersList.tsx",
        "views/UserDetails.tsx",
        "views/GroupsList.tsx",
        "views/GroupsForm.tsx",
        "views/ModulesList.tsx",
        "views/ModuleDetails.tsx",
        "views/ModelsList.tsx",
        "views/ModelDetails.tsx",
        "views/PagesList.tsx",
        "views/PageForm.tsx",
        "views/MenusList.tsx",
        "views/Parameters.tsx",
        "views/ParametersGeneral.tsx",
    ],
    "menus": "views/menus.yaml",
    "styles": [
        "styles/auth.css",
        "styles/modules.css",
        "styles/parameters.css",
    ],
    "data": [
        "data/groups.yaml",
        "data/users.yaml",
    ],
}
```

#### `alycante/addons/demo/__manifest__.py`
```python
manifest = {
    "name": "Demo",
    "version": "1.0.0",
    "depends": ["core"],
    "pages": [
        "views/ContactList.tsx",
        "views/ContactListExtension.tsx",
        "views/ContactForm.tsx",
    ],
    "menus": "views/menus.yaml",
    "data": [
        "data/access.yaml",
        "data/contacts.yaml",
    ],
}
```

## Invariants & Gotchas

- **Top-level variable must be named `manifest`**: `_read_manifest()` looks up `getattr(module, "manifest", None)`. Using another variable name or returning a non-`dict` raises `AlycanteError`.
- **All file paths are relative to the addon root**:
  - `pages`: Each entry must be a non-empty relative path to an existing `.tsx` file exporting `pageDefinition`, or `load_page_definitions_from_manifest()` raises `AlycanteError`.
  - `styles`: Each entry must be a non-empty relative path to an existing `.css` file, or `_load_styles_from_manifest()` raises `AlycanteError`.
  - `menus`: When a string, must point to an existing `.yaml` file under the addon root.
  - `data`: Each entry must be a relative path that resolves inside the addon root (`_resolve_data_file` rejects absolute paths and `..` traversal outside the addon root) and points to an existing YAML file.
- **Order of `data` files matters**: `_load_manifest_data()` loads files sequentially in the exact list order declared in `"data"`. Always list security/group/access YAML files (e.g. `"data/access.yaml"`) or parent records before seed files that depend on them.
- **Primary addon root wins on duplicate slugs**: When both `ALYCANTE_ADDONS_PATH` and `CUSTOM_ADDONS_PATH` are configured, `get_addon_root(addon_name)` searches `get_addons_roots()` in priority order (`ALYCANTE_ADDONS_PATH` first, then `CUSTOM_ADDONS_PATH`).

## How to Extend or Modify

- **Adding a new manifest key to the platform**:
  1. Read and validate the key in the appropriate loader (`alycante/modules/installation.py`, `alycante/http/pages.py`, or `alycante/http/styles.py`).
  2. If the key should be persisted in the database catalog, add a field to `CoreModule` (`alycante/addons/core/models/__init__.py`), include it in `sync_available_modules()` and `list_module_catalog()` (`alycante/modules/installation.py`), and update this guide.
- **See also**: [`./creating-a-module.md`](./creating-a-module.md), [`./lifecycle.md`](./lifecycle.md), [`./seed-data.md`](./seed-data.md), and [`../pages-and-views/page-definition.md`](../pages-and-views/page-definition.md).
