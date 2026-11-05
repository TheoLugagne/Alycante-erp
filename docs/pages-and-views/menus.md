# Sidebar Menus & Navigation Tree

## Purpose & Scope

Menus define the hierarchical navigation tree rendered in the application sidebar (`MenuShell.tsx`). Addons declare menu items in `views/menus.yaml` (or inline in `__manifest__.py` under `"menus"`). At HTTP bind time, the backend validates parent and page references, resolves `frontend_path` and `api_route` from `page_registry`, mirrors menu entries into the `core.menu.entry` database table, and serves the ACL-filtered tree via `GET /api/menus/`.

## Key Files & Symbols

- `alycante/http/pages.py` — `ViewMenuDefinition`, `ViewMenuRegistry` (`view_menu_registry`), `load_menus_from_manifest()`, `_load_menus_from_yaml_file()`, `_parse_menus_list()`, `_parse_menu()`, `_validate_references()`.
- `alycante/http/menu.py` — `MenuDefinition`, `MenuRegistry` (`menu_registry`), `register_menu()`: Holds bound menu definitions and builds the nested tree via `as_tree()`.
- `alycante/http/binding.py` — `_bind_menus()`, `_bind_menus_for_addon()`, `_resolve_frontend_path()`, `_route_name_for_page()`: Resolves `ViewMenuDefinition` entries against `page_registry` into `menu_registry`.
- `alycante/http/views.py` — `MenuListView`, `_allowed_page_ids()`, `_filter_menu_tree()`: Serves `GET /api/menus/` filtered by the current user's model `read` permissions.
- `alycante/modules/metadata_sync.py` — `sync_pages_and_menus()`, `_menu_row_vals()`, `purge_addon_metadata()`: Mirrors `view_menu_registry` into `core.menu.entry`.
- `alycante/addons/core/models/__init__.py` — `CoreMenuEntry` (`_name = "core.menu.entry"`, `_table = "core_menu_entry"`).

## Architecture & Data Flow

### 1. `menus.yaml` Schema & Manifest Loading (`alycante/http/pages.py`)

In `__manifest__.py`, `"menus"` may be:
1. A relative path string to a YAML file (most common): `"menus": "views/menus.yaml"`.
2. An inline Python `list` of menu entry dicts.
3. An inline Python `dict` of the form `{"menus": [...]}`.

In `views/menus.yaml`, the root YAML value can be either a mapping with a `menus:` list or a top-level YAML list:

```yaml
menus:
  - id: demo.menu
    name: Demo
    sequence: 5

  - id: demo.contacts
    name: Contacts
    parent_id: demo.menu
    page: demo.contact.list
    sequence: 10
```

Each menu entry is parsed by `_parse_menu(addon, raw)` into a `ViewMenuDefinition`:

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `id` | `str` | Yes | — | Globally unique menu entry ID (stored as `entry_id`). |
| `name` | `str` | Yes | — | Display label (translated at serialization time via `_(entry.name)`). |
| `sequence` | `int` | No | `10` | Sort order among siblings (`(sequence, entry_id)`). Must be an `int`. |
| `parent_id` | `str` | No | `None` | `id` of the parent menu entry for nesting. |
| `page` | `str` | No | `None` | Base `pageDefinition.id` opened when clicking this item. |

During `load_view_registries()`, `_validate_references(base_pages, menus_by_id)` checks every menu across all loaded addons:
- If `menu.parent_id` is set and not found in `menus_by_id`, raises `AlycanteError`.
- If `menu.page` is set and not found in `base_pages` (note: extension pages cannot be linked by menus), raises `AlycanteError`.

### 2. Resolution of `frontend_path` and `api_route` (`alycante/http/binding.py`)

When `_bind_menus(env=env)` (or `_bind_menus_for_addon()`) runs:

1. For each `ViewMenuDefinition` in `view_menu_registry.items()` (sorted by `(sequence, entry_id)`):
   - If `entry.page` is set, looks up `page = page_registry.get(entry.page)` and resolves:
     - `page_id = page.page_id`
     - `frontend_path = _resolve_frontend_path(page, env=env)`: Returns `page.path`, with a special case for `page.page_id == "core.parameters"` when `":id"` is in `page.path` and `env` is provided—it queries `env["core.parameters"].search([], limit=1)` and substitutes `:id` with `str(record.id)`.
     - `api_route = page.api_route`
     - `route_name = _route_name_for_page(page)` (`page.page_id` if `page.model` and `page.type in MODEL_PAGE_TYPES` and `page.api_route`, else `None`).
   - Registers a `MenuDefinition` in `menu_registry`.
2. In `menu_registry.as_tree()` (`alycante/http/menu.py`), `_resolve_api_route(entry)` returns `entry.api_route` if set, or falls back to looking up `entry.route_name` in `route_registry` and returning `f"/api/{route.path}"`.

### 3. `GET /api/menus/` & ACL Pruning (`alycante/http/views.py`)

`MenuListView` (`GET /api/menus/`, requires authentication) builds the nested tree and prunes inaccessible items:

1. `menu_registry.as_tree()` groups `MenuDefinition` items by `parent_id` (already sorted by `(sequence, entry_id)`) and recursively constructs nodes:
   ```json
   {
     "entry_id": "demo.contacts",
     "name": "Contacts",
     "page_id": "demo.contact.list",
     "frontend_path": "/demo/contacts",
     "api_route": "/api/demo/contacts/",
     "children": []
   }
   ```
2. `_allowed_page_ids(env)` computes the set of `page_id`s accessible to the current user:
   - Pages without a `model` are always allowed.
   - Pages with a `model` are allowed iff `has_access(env, page.model, "read")` is true.
3. `_filter_menu_tree(nodes, allowed_page_ids)` recursively filters the tree:
   - If a node has `page_id`, it is kept **only** if `page_id in allowed_page_ids` (along with its filtered `children`).
   - If a node has no `page_id` (a grouping folder such as `demo.menu`), it is kept **only** if its filtered `children` list is non-empty. Empty parent folders are automatically hidden from the sidebar.

### 4. `core.menu.entry` Database Mirror (`alycante/modules/metadata_sync.py`)

During `sync_metadata()` (startup, module install, module upgrade), `sync_pages_and_menus(env, addon_names)` upserts a row in `core.menu.entry` for each item in `view_menu_registry`:
- Fields stored on `core.menu.entry`: `entry_id`, `name`, `addon`, `parent_entry_id` (`entry.parent_id`), `page_id` (`Many2One("core.page")`), and `sequence`.
- Stale `core.menu.entry` rows for the synced addons that no longer exist in `view_menu_registry` are unlinked.
- On module uninstall, `purge_addon_metadata(env, slug)` unlinks all `core.menu.entry` rows where `addon == slug`.
- **Important**: Unlike `core.page` (which overlays `page_registry` via `merge_db_pages`), `core.menu.entry` is currently a **read-only mirror** for inspection in the admin UI (`/core/menus`); editing `core.menu.entry` rows in the database does not overlay `menu_registry`.

## Invariants & Gotchas

- **Cross-addon parent references require single-addon load awareness**: In `load_view_registries()`, `_validate_references()` runs after all addons in `addon_names` are loaded, so a child addon can set `parent_id` to a menu defined in a dependency addon (e.g. `core`). However, the dependency must be in `depends` so it is always installed and loaded first.
- **Menus cannot target extension pages**: `menu.page` must reference a base page in `page_registry`. Referencing an extension `pageDefinition.id` raises `AlycanteError: Menu '...' references unknown page '...'`.
- **Unauthenticated requests to `/api/menus/` return `401`**: `MenuListView` subclasses `AuthenticatedAPIView`.

## How to Extend or Modify

- **Adding a sidebar menu for a new addon**:
  1. Create `alycante/addons/<slug>/views/menus.yaml` with a top-level grouping item (`id: <slug>.menu`, `name: ...`, `sequence: ...`) and child items (`parent_id: <slug>.menu`, `page: <page_id>`).
  2. Set `"menus": "views/menus.yaml"` in `alycante/addons/<slug>/__manifest__.py`.
  3. Install or upgrade the module (`python cli/modules -u <slug>`).
- **See also**: [`./page-definition.md`](./page-definition.md), [`./page-metadata-sync.md`](./page-metadata-sync.md), and [`../http-api/generic-views-and-endpoints.md`](../http-api/generic-views-and-endpoints.md).
