# Module lifecycle

Modules are tracked in the database (`core.module` + `core.module.installation`) and on disk (`ALYCANTE_ADDONS_PATH`, optionally `CUSTOM_ADDONS_PATH`). Install, upgrade, and uninstall operations keep code, schema, data, and HTTP registries in sync.

## Catalog models

| Model | Purpose |
|-------|---------|
| `core.module` | One row per addon slug: name, version from manifest |
| `core.module.installation` | State per module: installed/uninstalled, `installed_version`, `is_enabled` |

`core` is always treated as installed and cannot be uninstalled.

## Discovery

Disk scan (`alycante/modules/registry.py`):

- List subdirectories of `ALYCANTE_ADDONS_PATH` and, when configured, `CUSTOM_ADDONS_PATH`, each containing `__manifest__.py`
- Primary path wins when the same slug exists in both trees
- Filter by `ALYCANTE_ADDONS` env var if set (empty = all)
- Resolve `depends` into topological load order

**Discoverable** = on disk AND allowed by `ALYCANTE_ADDONS`.

## Sync (catalog only)

```bash
python cli/modules sync
```

Function: `sync_available_modules(env)`

- Reads each manifest's `name` and `version`
- Upserts `core.module` rows
- Does **not** load Python code or create tables

Use after adding a new addon directory or changing manifest metadata.

## Install

```bash
python cli/modules install demo
# or POST /api/modules/demo/install/
```

Function: `install_module(env, slug)` in `alycante/modules/installation.py`

```mermaid
flowchart TD
  start[install_module]
  checkDep[Check dependencies installed]
  checkDisc[Check discoverable]
  load[load_addon if not loaded]
  schema[init_registry - create tables]
  data[Load YAML seed files]
  state[Set installation state installed]
  rebind[rebind_pages_and_menus + refresh URLs]

  start --> checkDisc --> checkDep
  checkDep --> load --> schema --> data --> state --> rebind
```

Steps:

1. Verify slug is discoverable
2. Verify all `depends` are installed
3. No-op if already installed
4. `load_addon()` — models + controllers
5. `init_registry()` — create missing tables
6. Load manifest `data` files (install mode)
7. Write `core.module.installation` with `installed_version`
8. Rebind HTTP registries and refresh Django URLs

## Upgrade

```bash
python cli/modules upgrade demo
# or POST /api/modules/demo/upgrade/
```

Function: `upgrade_module(env, slug)`

1. Verify installed and discoverable
2. `reload_addon()` — re-import Python modules
3. `sync_registry()` — add new tables/columns
4. Reload data files (skip blocks with `noupdate: true`)
5. Update `installed_version`
6. `env.clear_cache()`
7. Rebind HTTP + refresh URLs

Use after changing models, controllers, TSX pages, or manifest data.

## Uninstall

```bash
python cli/modules uninstall demo
# or POST /api/modules/demo/uninstall/
```

Function: `uninstall_module(env, slug)`

1. Block if slug is `core`
2. Block if other **installed** modules list this slug in `depends`
3. `drop_addon_tables()` — remove PostgreSQL tables
4. `registry.unregister_prefix("{slug}.")`
5. Set state `uninstalled`, clear `installed_version`
6. Rebind remaining installed addons

**Warning:** Uninstall destroys module data tables.

## Startup load set

When `bootstrap()` runs without an explicit addon list:

```python
get_startup_addon_names(env)
# = installed slugs ∩ discoverable slugs, topological order
```

Only **installed** modules have their code loaded at startup. Uninstalled modules appear in the catalog but are not loaded.

## Catalog API

`list_module_catalog(env)` returns entries like:

```json
{
  "slug": "demo",
  "name": "Demo",
  "version": "1.0.0",
  "installed_version": "1.0.0",
  "state": "installed",
  "is_enabled": true,
  "depends": ["core"],
  "discoverable": true
}
```

Exposed via `GET /api/modules/`, CLI `list`, and the core Modules UI.

## Dependency rules

| Operation | Rule |
|-----------|------|
| Install | All `depends` must be installed |
| Uninstall | No installed module may depend on this slug |
| Load order | Dependencies loaded before dependents |

## Interfaces

| Interface | Path |
|-----------|------|
| CLI | `python cli/modules` — see [CLI docs](../cli.md) |
| REST | `alycante/addons/core/controllers/modules.py` |
| UI | `core/views/ModulesList.tsx`, `ModuleDetails.tsx` |

All call the same functions in `alycante/modules/installation.py`.

## Server restart note

If Django was running before a CLI install, the cached ORM environment may be stale. Restart `runserver` or perform install via API (which rebinding handles in-process) to ensure routes and menus match.

## Related

- [Manifest reference](../manifest.md)
- [CLI](../cli.md)
- [Seed data](../guides/seed-data.md)
- [Django bridge](django-bridge.md)
