# Menus

Menus define the sidebar navigation tree. They are declared in the manifest `menus` key and loaded at HTTP bind time.

## Declaration

In `__manifest__.py`:

```python
"menus": "views/menus.yaml",
```

Or inline (list or `{ "menus": [...] }` dict) — see [Manifest reference](../manifest.md).

## YAML schema

Root shape:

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

### Entry fields

| Field | Required | Description |
|-------|----------|-------------|
| `id` | Yes | Globally unique menu id |
| `name` | Yes | Label shown in sidebar |
| `sequence` | No | Sort order among siblings (default: 10) |
| `parent_id` | No | Parent menu `id` for nesting |
| `page` | No | `pageDefinition.id` — links menu item to a page |

When `page` is set, the framework resolves:

- `frontend_path` — from the page's `path`
- `api_route` — from the page's auto or explicit API route

Leaf menus without `page` act as grouping nodes only.

## Example: demo addon

File: `alycante/addons/demo/views/menus.yaml`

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

The `page` value `demo.contact.list` must match `pageDefinition.id` in `ContactList.tsx`.

## API output

`GET /api/menus/` returns a nested tree:

```json
[
  {
    "id": "demo.menu",
    "name": "Demo",
    "sequence": 5,
    "children": [
      {
        "id": "demo.contacts",
        "name": "Contacts",
        "sequence": 10,
        "page_id": "demo.contact.list",
        "frontend_path": "/demo/contacts",
        "api_route": "/api/demo/contacts/"
      }
    ]
  }
]
```

The React shell (`MenuShell.tsx`) renders this tree and highlights the active module via `ModuleContext`.

## Menu binding flow

```mermaid
flowchart LR
  yaml[menus.yaml]
  manifest[__manifest__.py]
  registry[view_menu_registry]
  bind[_bind_menus]
  api[GET /api/menus/]

  manifest --> yaml
  yaml --> registry
  registry --> bind
  bind --> api
```

Menus are rebuilt when modules are installed, upgraded, or uninstalled (`rebind_pages_and_menus()`), and when a `core.page` record is saved from the Views Manage admin UI.

## Menu admin UI

The core addon exposes `core.menus.list` at `/core/menus` (under **Parameters → Menus**) for browsing `core.menu.entry` records synced from manifest YAML. Menu entries can be inspected via the generic list view; runtime sidebar menus still come from manifest binding at startup (DB edits do not overlay the live menu tree yet).

## Tips

- Use `{slug}.menu` as the top-level id for your addon (e.g. `demo.menu`).
- Set `sequence` to control ordering relative to other addons (`core` uses low numbers for platform menus).
- Link list pages in menus; detail pages are usually reached from list links, not the sidebar.

## Related

- [Views and pages](views-and-pages.md)
- [Frontend architecture](../architecture/frontend.md)
- [Creating a module](../creating-a-module.md)
