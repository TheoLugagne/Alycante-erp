# Manifest reference (`__manifest__.py`)

Every addon is a directory under `ALYCANTE_ADDONS_PATH` or `CUSTOM_ADDONS_PATH` whose **slug** is the folder name (e.g. `demo`). Discovery requires a file named `__manifest__.py` at the addon root.

The file must define a top-level Python dict named `manifest`:

```python
manifest = {
    "name": "Demo",
    "version": "1.0.0",
    "depends": ["core"],
    "pages": ["views/ContactList.tsx", "views/ContactForm.tsx"],
    "menus": "views/menus.yaml",
    "data": ["data/contacts.yaml"],
}
```

**Important:** The framework reads **only** the seven keys documented below. Any other key is ignored.

## Supported keys

| Key | Type | Required | Default | Read by |
|-----|------|----------|---------|---------|
| `name` | `str` | Yes (for catalog sync) | — | `sync_available_modules()` |
| `version` | `str` | No | `None` | sync, install, upgrade |
| `depends` | `list[str]` | No | `[]` | discovery, load order, install |
| `pages` | `list[str]` | No | — | `load_view_registries()` |
| `menus` | `str` \| `list` \| `dict` | No | — | `load_menus_from_manifest()` |
| `styles` | `list[str]` | No | — | `load_style_registries()` |
| `data` | `list[str]` | No | — | install, upgrade (`data_loader`) |

### `name`

Human-readable module title stored in `core.module.name`.

- Must be a non-empty string when syncing the catalog.
- If missing or invalid during sync, `AlycanteError` is raised.

### `version`

Free-form version string (e.g. `"1.0.0"`).

- Stored in `core.module.version` on sync.
- On install/upgrade, copied to `core.module.installation.installed_version`.
- Used by the module catalog UI/CLI to show `installed → available` when they differ.

### `depends`

List of addon slugs that must be loaded **before** this addon.

- Resolved recursively with topological ordering.
- Circular dependencies raise `AlycanteError`.
- Install fails if any dependency is not in the `installed` state.
- Uninstall fails if another **installed** module lists this slug in `depends`.

Example: `demo` depends on `core`:

```python
"depends": ["core"],
```

`core` itself uses an empty list:

```python
"depends": [],
```

### `pages`

List of paths to React TSX files **relative to the addon root**. Each file must export a `pageDefinition` object (see [Views and pages](guides/views-and-pages.md)).

```python
"pages": [
    "views/ContactList.tsx",
    "views/ContactListExtension.tsx",  # extension page (inherit + viewPatches)
    "views/ContactForm.tsx",
],
```

Two kinds of entries share this list:

| Kind | `pageDefinition` | Route | Menu |
|------|------------------|-------|------|
| **Base page** | `id`, `type`, `path`, … | Yes | Usually linked from `menus` |
| **Extension page** | `id`, `inherit`, optional `viewPatches` | No | No |

At startup (or after install), the backend parses every file. Base pages are registered in `page_registry` and get React routes. Extension pages are attached to their parent page (metadata merge + `extensions[]` on `/api/pages/`). List/detail base pages with a `model` field also get auto-generated CRUD routes.

### `menus`

Menu tree for the sidebar. Three accepted shapes:

**1. Path to a YAML file** (most common):

```python
"menus": "views/menus.yaml",
```

**2. Inline list** of menu entry dicts (same schema as YAML entries).

**3. Inline dict** with a `menus` key:

```python
"menus": {"menus": [{"id": "demo.menu", "name": "Demo"}]},
```

See [Menus](guides/menus.md) for entry fields.

### `styles`

List of CSS file paths **relative to the addon root**, loaded at app startup for installed addons:

```python
"styles": ["styles/modules.css"],
```

Each path must point to an existing file. Stylesheets are registered in `style_registry` and exposed via `GET /api/styles/`. The frontend resolves and imports them through Vite (see `discoverStyles.ts`).

Co-locate addon-specific CSS under `styles/` and declare every file here — undeclared CSS is not loaded at runtime.

### `data`

List of YAML seed file paths **relative to the addon root**, loaded on install and upgrade:

```python
"data": ["data/contacts.yaml"],
```

See [Seed data](guides/seed-data.md) for file format.

## When each key is used

| Phase | Keys involved | What happens |
|-------|---------------|--------------|
| **Discovery** | (directory + manifest file) | Addon appears in disk scan if `__manifest__.py` exists |
| **Sync** (`sync` CLI / `sync_available_modules`) | `name`, `version` | Upserts `core.module` rows; no code load |
| **Code load** (`load_addon`) | `depends` | Imports models/controllers; does not read `pages`/`menus`/`data` directly |
| **HTTP bind** (`bind_pages_and_menus`) | `pages`, `menus`, `styles` | Parses TSX + YAML; registers CRUD routes, menus, and styles |
| **Frontend dev/build** | `.env` addon paths | `npm run generate:addons` writes TSX/CSS glob map |
| **Install** | all + `data` | Load code, create tables, seed data, mark installed |
| **Upgrade** | all + `data` | Reload code, sync schema, reload data (respecting `noupdate`) |
| **Uninstall** | — | Drops tables; manifest on disk unchanged |

## Examples

### `core` manifest

```python
manifest = {
    "name": "Core",
    "version": "1.0.0",
    "depends": [],
    "pages": [
        "views/UsersList.tsx",
        "views/UserDetails.tsx",
        "views/ModulesList.tsx",
        "views/ModuleDetails.tsx",
        "views/ModelsList.tsx",
        "views/ModelDetails.tsx",
    ],
    "menus": "views/menus.yaml",
    "styles": ["styles/modules.css"],
    "data": ["data/users.yaml"],
}
```

Path: `alycante/addons/core/__manifest__.py`

### `demo` manifest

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
    "data": ["data/contacts.yaml"],
}
```

Path: `alycante/addons/demo/__manifest__.py`

## Validation errors

Common failures:

| Error | Cause |
|-------|-------|
| `Addon 'x' has no __manifest__.py` | Missing manifest file |
| `manifest must define a manifest dict` | No `manifest = {...}` in file |
| `manifest 'name' must define a string` | Invalid or empty `name` on sync |
| `manifest 'version' must be a string` | Non-string `version` |
| `manifest 'data' must be a list` | Wrong type for `data` |
| `depends on 'x', which is not installed` | Install order violation |

## Related

- [Creating a module](creating-a-module.md) — step-by-step walkthrough
- [Module lifecycle](architecture/module-lifecycle.md) — install/upgrade/uninstall internals
