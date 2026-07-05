# Views and pages

Addon UI pages are React components in `views/*.tsx`. Each page exports a `pageDefinition` object that the **backend parses at startup** and the **frontend loads at runtime**.

## File layout

```
alycante/addons/demo/views/
├── ContactList.tsx
├── ContactDetail.tsx
└── menus.yaml
```

List TSX paths in the manifest:

```python
"pages": ["views/ContactList.tsx", "views/ContactDetail.tsx"],
```

## `pageDefinition` schema

Parsed from TSX by `alycante/http/tsx_pages.py`, validated in `alycante/http/pages.py`.

| Field | Required | Description |
|-------|----------|-------------|
| `id` | Yes | Unique page id, e.g. `demo.contact.list` |
| `type` | Yes | `list`, `detail`, `form`, or `custom` |
| `path` | Yes | Frontend route, e.g. `/demo/contacts` or `/demo/contacts/:id` |
| `model` | Yes for `list`/`detail`/`form` | ORM model name, e.g. `demo.contact` |
| `name` | No | Display name |
| `fields` | No | Field names exposed in API responses and generic UI |
| `search` | No | Query param → domain operator map, e.g. `{ name: "ilike" }` |
| `api_prefix` | No | Auto-derived from model if omitted |
| `api_route` | No | Auto-derived for model pages; required for custom API |

### Page types

| Type | Frontend | Auto API | Methods |
|------|----------|----------|---------|
| `list` | Table view | `/api/{prefix}/` | GET, POST |
| `detail` | Single record | `/api/{prefix}/<id>/` | GET, PATCH, DELETE |
| `form` | Same as detail | `/api/{prefix}/<id>/` | GET, PATCH, DELETE |
| `custom` | Your component | None (unless `api_route` set) | — |

### API prefix convention

From model `demo.contact`:

- Module: `demo`
- Pluralized model: `contacts`
- Prefix: `demo/contacts`
- List route: `/api/demo/contacts/`
- Detail route: `/api/demo/contacts/<id>/`

Pluralization rules live in `api_prefix_from_model()` in `alycante/http/pages.py`.

## Example: list page

```tsx
import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'demo.contact.list',
  name: 'Contacts',
  type: 'list',
  model: 'demo.contact',
  path: '/demo/contacts',
  fields: ['name', 'email'],
  search: { name: 'ilike' },
} as const

export default function ContactList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
```

`ModelListPage` fetches `page.api_route` from the `/api/pages/` metadata and renders a searchable table with links to the detail route.

## Example: detail page

```tsx
import { ModelDetailPage } from '@/core/ModelDetailPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'demo.contact.detail',
  name: 'Contact',
  type: 'detail',
  model: 'demo.contact',
  path: '/demo/contacts/:id',
  fields: ['name', 'email'],
} as const

export default function ContactDetail({ page }: AddonPageProps) {
  return <ModelDetailPage page={page} />
}
```

## Custom pages

For admin screens that are not tied to a single ORM model (e.g. module catalog):

```tsx
export const pageDefinition = {
  id: 'core.modules.list',
  name: 'Modules',
  type: 'custom',
  path: '/core/modules',
  api_route: '/api/modules/',
} as const
```

Implement your own data fetching inside the component. See `alycante/addons/core/views/ModulesList.tsx`.

## Dual discovery

Backend and frontend discover pages independently but must stay in sync:

```mermaid
sequenceDiagram
  participant Manifest
  participant Backend
  participant API
  participant Gen as generate:addons
  participant Vite

  Manifest->>Backend: pages[] paths
  Backend->>Backend: parse TSX pageDefinition
  Backend->>API: GET /api/pages/
  Gen->>Gen: read ALYCANTE_ADDONS_PATH / CUSTOM_ADDONS_PATH
  Gen->>Gen: write src/generated/addonModules.ts
  Vite->>API: fetch pages metadata
  Vite->>Vite: getPageModuleLoader(addon, component)
  Vite->>Vite: React Router routes
```

- Backend reads TSX **source text** (regex/JSON extraction) — no Node required.
- Frontend lazy-loads TSX via `import.meta.glob` paths generated from `.env` — no hardcoded addon paths in source.
- Regenerate the module map after changing addon paths: `npm run generate:addons`.

## Addon styles

Declare CSS in the manifest and co-locate files under `styles/`:

```python
"styles": ["styles/modules.css"],
```

At startup the backend registers styles in `style_registry` (`GET /api/styles/`). The frontend imports them through `discoverStyles.ts` using the same generated module map as pages.

Core platform CSS lives under `frontend/src/core/styles/` (split modules imported by `AppShell`). Put addon-specific rules in `styles/`, not in core CSS.

## Search filters

`search: { name: 'ilike' }` maps query parameter `?name=...` to domain `('name', 'ilike', value)` on list endpoints.

Defined on the bound `ModelListCreateView` in `alycante/http/binding.py`.

## Views Manage admin UI

The core addon provides admin pages under **Parameters** for managing DB-backed view metadata.

| Page id | Route | Model | Purpose |
|---------|-------|-------|---------|
| `core.pages.list` | `/core/pages` | `core.page` | Browse synced page definitions |
| `core.pages.form` | `/core/pages/:id` | `core.page` | Edit configurable overrides |
| `core.menus.list` | `/core/menus` | `core.menu.entry` | Browse menu entries |

List rows link directly to the form page. Editable fields on the form include `fields_config`, `search_config`, `actions_config`, `api_prefix`, and `api_route` (JSON text columns).

### Registry vs ORM API

Two different endpoints serve page data:

| Endpoint | Source | Use |
|----------|--------|-----|
| `GET /api/pages/` | In-memory page registry (TSX + DB merge) | Frontend route discovery |
| `GET /api/core/pages/` | `core.page` ORM records | Admin list/form CRUD |

Saving a page via `PATCH /api/core/pages/<id>/` sets `is_customized=True` and triggers `rebind_pages_and_menus()` so the registry reflects changes immediately without a server restart. The page form reloads the browser after save to refresh frontend metadata.

### `is_customized`

When `is_customized` is true on a `core.page` row, module install/upgrade sync skips that record so admin edits are preserved. Any write through the ORM automatically marks the page as customized.

## Related

- [Menus](menus.md)
- [HTTP and API](../architecture/http-and-api.md)
- [Frontend](../architecture/frontend.md)
- [Creating a module](../creating-a-module.md)
