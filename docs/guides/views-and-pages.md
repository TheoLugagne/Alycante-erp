# Views and pages

Addon UI pages are React components in `views/*.tsx`. Each file exports a `pageDefinition` object that the **backend parses at startup** and the **frontend loads at runtime**.

There are two kinds of view files:

| Kind | Purpose | Gets a route? |
|------|---------|---------------|
| **Base page** | Declares a screen (`list`, `detail`, `form`, `custom`) | Yes |
| **Extension page** | Patches an existing base page via `inherit` + `viewPatches` | No |

Both kinds are listed in the addon manifest under `pages[]`.

## File layout

```
alycante/addons/demo/views/
├── ContactList.tsx           # base list page
├── ContactListExtension.tsx  # extension of demo.contact.list
├── ContactForm.tsx           # base detail/form page
└── menus.yaml
```

Register every TSX file (base **and** extension) in `__manifest__.py`:

```python
"pages": [
    "views/ContactList.tsx",
    "views/ContactListExtension.tsx",
    "views/ContactForm.tsx",
],
```

Extension files live next to base pages in `views/` — there is no separate `parameters/` folder or dedicated export convention.

## `pageDefinition` schema

Parsed from TSX by `alycante/http/tsx_pages.py`, validated in `alycante/http/pages.py`.

### Base page fields

| Field | Required | Description |
|-------|----------|-------------|
| `id` | Yes | Unique page id, e.g. `demo.contact.list` |
| `type` | Yes | `list`, `detail`, `form`, or `custom` |
| `path` | Yes | Frontend route, e.g. `/demo/contacts` or `/demo/contacts/:id` |
| `model` | Yes for `list`/`detail`/`form` | ORM model name, e.g. `demo.contact` |
| `name` | No | Display name |
| `fields` | No | Field names or [field specs](#x2many-field-configuration) exposed in API responses and generic UI |
| `tabs` | No | Form pages. `{ id, label, sequence? }` list rendered under the header grid. `sequence` sets tab order. See [Form tabs](#form-tabs). |
| `search` | No | Query param → domain operator map, e.g. `{ name: "ilike" }` |
| `create` | No | List pages only. Default **enabled** for model-bound lists: toolbar shows a **Create** link to `{listPath}/new` (or an explicit `/new` form page for the same model when registered). Set `false` to hide it. Use explicit `actions` with `id: 'create'` to override label or route. |
| `delete` | No | List and form pages. Default **enabled** for model-bound pages: list pages show row selection and a **Delete** toolbar button when rows are selected; form pages show a **Delete** button in the form footer with Save/Cancel (not on `/new` create pages). Set `false` to hide delete UI. Use explicit `actions` with `id: 'delete'` to override the built-in button. |
| `api_prefix` | No | Auto-derived from model if omitted |
| `api_route` | No | Auto-derived for model pages; required for custom API |

### Extension page fields

| Field | Required | Description |
|-------|----------|-------------|
| `id` | Yes | Unique extension id, e.g. `demo.contact.list.banner` |
| `inherit` | Yes | Parent base page id, e.g. `demo.contact.list` |
| `sequence` | No | Sort order when several extensions target the same node (default `10`) |
| `type`, `path`, `model` | No | Inherited from the parent page when omitted |

Extension pages do **not** create a React route or menu entry. The backend registers them against the parent page; the frontend loads them with `loadPageExtensions(parentPageId)`.

Also export a `viewPatches` array (see [Extending a page](#extending-a-page)).

### Page types

| Type | Frontend | Auto API | Methods |
|------|----------|----------|---------|
| `list` | Table view | `/api/{prefix}/`, `/api/{prefix}/unlink/` | GET, POST (list); POST (bulk unlink) |
| `detail` | Single record | `/api/{prefix}/<id>/` | GET, PATCH, DELETE |
| `form` | Same as detail | `/api/{prefix}/<id>/` | GET, PATCH, DELETE |
| `custom` | Your component | None (unless `api_route` set) | — |

List pages with default delete enabled (`delete` unset or `true`) expose row checkboxes and a toolbar **Delete** button. Bulk delete calls `POST /api/{prefix}/unlink/` with body `{ "ids": [1, 2, …] }`. Form pages delete a single record with `DELETE /api/{prefix}/<id>/`.

### API prefix convention

From model `demo.contact`:

- Module: `demo`
- Pluralized model: `contacts`
- Prefix: `demo/contacts`
- List route: `/api/demo/contacts/`
- Unlink route: `/api/demo/contacts/unlink/` (bulk delete from list UI)
- Detail route: `/api/demo/contacts/<id>/`

Pluralization rules live in `api_prefix_from_model()` in `alycante/http/pages.py`.

## Creating a base page

Every base page exports `pageDefinition` and a default React component. The component receives `{ page }` where `page` is the resolved metadata from `GET /api/pages/`.

### List page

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

`ModelListPage` fetches `page.api_route`, renders `ListViewTemplate`, and exposes stable DOM hooks (`model-table`, action bar components, …) that extensions can target with xpath `viewPatches`. When `delete` is enabled (default), the list shows a checkbox column (`model-table__select-*`) and a destructive toolbar button (`action-bar__btn--danger`) after row selection; set `delete: false` to hide selection and bulk delete.

Reference: `alycante/addons/demo/views/ContactList.tsx`.

### Detail / form page

```tsx
import { ModelDetailPage } from '@/core/ModelDetailPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'demo.contact.detail',
  name: 'Contact',
  type: 'form',
  model: 'demo.contact',
  path: '/demo/contacts/:id',
  fields: ['name', 'email'],
} as const

export default function ContactForm({ page }: AddonPageProps) {
  return <ModelDetailPage page={page} />
}
```

Use `ModelFormPage` for create flows (`type: 'form'` with a create path). Generic pages use `ViewPageLayout` with plain JSX — extensions target elements by tag, class, `data-view`, or component name.

Reference: `alycante/addons/demo/views/ContactForm.tsx`.

### Form field placement

Generated forms (`ModelFormFields`) lay fields out in a two-column grid. Pages that render `ModelFormFields` pick this up without a page-level flag, including custom bodies (parameters, slash commands, the relational create modal). Authors set `pos` on a field spec in `pageDefinition.fields`.

```tsx
fields: [
  { name: 'name', pos: 'left' },
  { name: 'priority', pos: 'right' },
  { name: 'description', pos: 'full' },
  'start_date', // next free cell: left, then right
  { name: 'task_ids', widget: 'one2many_list', options: { edit: 'full' } }, // always both columns
]
```

| `pos` | Effect |
|-------|--------|
| `left` | Place in the left column |
| `right` | Place in the right column |
| `full` | Close the current row and span both columns |
| omitted | Fill the next open cell, left then right |

- An automatic field (no `pos`) does not backfill a hole left by an explicit `right`. Later automatic fields continue on the next row.
- `full` closes the current row and spans both columns.
- A relational **list** display is always `full`, even when `pos` says otherwise. That is a `one2many` with no widget, or any x2many widget whose name ends in `_list` (`one2many_list`, `many2many_list`). Badge widgets stay in a column: a `many2many` with no widget, or any widget ending in `_badge`.
- Allowed values are `left`, `right`, and `full`. A missing `pos` is valid. Any other value is rejected when the page definition is loaded.
- Below 720px the grid stacks to one column. Form actions stay under the grid.

### Form tabs

The two-column grid stays at the top of the form. A page can declare `tabs` under that grid and assign fields to them with `tab` on the field spec. Fields that omit `tab` stay in the header grid. Save and Cancel stay under the tabs, so one submit covers every tab. A page that omits `tabs` keeps a single grid.

```tsx
fields: [
  'name',
  { name: 'priority', pos: 'right', sequence: 20 },
  { name: 'task_ids', widget: 'one2many_list', options: { edit: 'full' }, tab: 'tasks', sequence: 10 },
  { name: 'tag_ids', widget: 'many2many_badge', tab: 'tasks', sequence: 1 },
  { name: 'milestone_ids', widget: 'one2many_list', tab: 'milestones', sequence: 1 },
],
tabs: [
  { id: 'tasks', label: 'Tasks', sequence: 10 },
  { id: 'milestones', label: 'Milestones', sequence: 20 },
],
```

`tabs` is a list of `{ id, label, sequence? }`. `id` and `label` are non-empty strings. `sequence` is an integer that sets tab order: lower numbers come first, an omitted `sequence` defaults to `10`, and ties keep declaration order. Duplicate ids and a non-integer `sequence` are rejected when the page definition is loaded. Tab labels are translated with the rest of the page definition.

A field spec `tab` is the id of one of those tabs. A `tab` that does not match a declared id is rejected. On an extension page the check runs after inheritance merge, so an extension can place fields on a parent tab or add a new tab. Tabs merge by id: the parent label and sequence are kept, and an extension tab whose id is new is included. The merged list is ordered by `sequence`.

A declared tab with no visible fields is omitted. The first remaining tab is selected. Selection stays in the form component.

The header grid and each tab are separate regions. Inside a tab, the [two-column rules](#form-field-placement) still apply: `pos` of `left`, `right`, or `full`, automatic fill left then right, and relational lists span both columns.

Callers that pass a field-name subset to `ModelFormFields` (parameters, slash commands) tab and sort only that subset.

#### Field sequence

`sequence` on a field spec is an integer. It chooses which field comes first from top to bottom before the two-column layout runs. Lower numbers come first. An omitted `sequence` defaults to `10`. Ties keep declaration order. A non-integer `sequence` is rejected when the page definition is loaded.

Sequence is scoped to one region. The header (fields that omit `tab`) has its own sequence. Each tab starts again at its own sequence, so `sequence: 1` on a tab field is the first field in that tab. The same number in the header or in another tab does not change this region's order. In the example, `tag_ids` (`sequence: 1`) is above `task_ids` (`sequence: 10`) inside Tasks, while Milestones starts over at `sequence: 1`.

Sorting applies only when rendering the form. `page.fields` stays in declaration order, so list and kanban columns keep that order.

### X2many field configuration

Form pages can configure one2many and many2many fields with **widgets** (display layout) and **edit modes** (how users change related records). Use field spec objects in `pageDefinition.fields` instead of plain field name strings.

Reference: `alycante/addons/core/views/GroupsForm.tsx`.

#### Field spec shape

```tsx
fields: [
  'name',
  'description',
  { name: 'users', widget: 'many2many_badge', options: { edit: 'link' } },
  { name: 'model_access', widget: 'one2many_list', options: { edit: 'full' } },
  { name: 'rule_ids', options: { edit: 'readonly' } },
]
```

| Property | Description |
|----------|-------------|
| `name` | ORM field name (required) |
| `pos` | Optional column: `left`, `right`, or `full`. See [Form field placement](#form-field-placement). |
| `tab` | Optional tab id. Fields that omit `tab` stay in the header grid. See [Form tabs](#form-tabs). |
| `sequence` | Optional integer order within the header or within one tab. Lower comes first. Defaults to `10`. |
| `widget` | Optional display override: `one2many_list`, `many2many_badge`, … |
| `options.edit` | Optional edit behavior in form edit context (see below) |

The backend preserves arbitrary keys on field specs when filtering page fields; no extra manifest or API changes are required.

#### Edit modes (`options.edit`)

Default when omitted: **`full`** in form edit context (keeps legacy inline table editing).

| Mode | Inline cell edit | Add / remove records | Display in form |
|------|------------------|----------------------|-----------------|
| `full` | yes | yes | editable table |
| `link` | no | yes (search + add row for o2m) | table or badges (widget-dependent) |
| `readonly` | no | no | same as detail view |

`field.readonly` on the ORM model always forces readonly, regardless of `options.edit`.

#### Display widgets

| Widget | Field type | Layout |
|--------|------------|--------|
| `one2many_list` | one2many | Table with comodel columns |
| `many2many_badge` | many2many | Badge chips |

Without an explicit widget, one2many fields default to a table and many2many fields to badges in form/detail views.

In **`link`** mode, the widget controls whether related records appear as a read-only table (`one2many_list`) or removable badges (`many2many_badge`). Toolbar actions remain: **Add existing** for all x2many types; **Add row** only for one2many.

#### Example: groups form

```tsx
export const pageDefinition = {
  id: 'core.groups.form',
  type: 'form',
  model: 'core.groups',
  path: '/core/groups/:id',
  fields: [
    'name',
    'description',
    { name: 'users', widget: 'many2many_badge', options: { edit: 'link' } },
    { name: 'model_access', widget: 'one2many_list', options: { edit: 'full' } },
  ],
} as const
```

- **users** — pick members via search; badges with remove buttons, no inline edits.
- **model_access** — fully editable nested table (inline cells, add existing, add row).

### Custom page

For screens not tied to a single ORM model (settings, admin dashboards, module catalog):

```tsx
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'core.modules.list',
  name: 'Modules',
  type: 'custom',
  path: '/core/modules',
  api_route: '/api/modules/',
} as const

export default function ModulesList({ page }: AddonPageProps) {
  return (
    <div className="modules-page" data-view="modules-root">
      {/* your layout — use semantic class names or data-view for extension targets */}
    </div>
  )
}
```

Implement your own data fetching inside the component. Use stable `className` tokens or optional `data-view` attributes where extensions need to inject UI.

Reference: `alycante/addons/core/views/ModulesList.tsx`, `alycante/addons/core/views/Parameters.tsx`.

## Extending a page

Use an **extension page** when another addon already owns the route and you want to add or replace part of its UI without copying the whole component.

### Minimal list extension

```tsx
import type { ViewPatch } from '@/core/viewInheritance'

export const pageDefinition = {
  id: 'demo.contact.list.banner',
  inherit: 'demo.contact.list',
  sequence: 10,
} as const

export const viewPatches = [
  {
    target: "//table[contains(@class,'model-table')]",
    position: 'before',
    component: 'Banner',
  },
] as const satisfies readonly ViewPatch[]

export function Banner() {
  return (
    <p className="page-status">
      Extension banner injected above the contact list.
    </p>
  )
}
```

Add the file to manifest `pages[]`. No menu entry, no `path`. Visiting `/demo/contacts` loads the parent page and applies patches from all installed extensions.

Reference: `alycante/addons/demo/views/ContactListExtension.tsx`.

### `viewPatches` entries

Each patch targets a node in the base page's rendered React tree via an **xpath-like `target` expression** (TSX only — no XML templates):

| Field | Required | Description |
|-------|----------|-------------|
| `target` | Yes | XPath selector, e.g. `//table[contains(@class,'model-table')]` or `//ActionBar` |
| `position` | Yes | `inside`, `before`, `after`, `replace`, `remove`, or `attributes` |
| `component` | No | Named export from the extension module; default export when omitted |
| `sequence` | No | Order when several patches hit the same target (overrides extension-level `sequence`) |
| `sectionId` | No | For Parameters-style section filtering (see below) |
| `label` | No | Sidebar label when patching the parameters nav |
| `group` / `groupLabel` | No | Optional sidebar grouping |
| `attributes` | No | Props merged onto the matched node (`position: 'attributes'`) |

### XPath targeting (v1)

Extensions target **any element** in the page JSX tree. The engine walks the rendered React tree once at the page boundary and applies all patches in sorted order.

**Native HTML elements** — recursive match by tag + optional predicates:

| Expression | Matches |
|------------|---------|
| `//table` | First `<table>` in document order |
| `//div[@id='page-root']` | `<div id="page-root">` |
| `//nav[contains(@class,'parameters-nav')]` | `<nav>` whose `className` includes token `parameters-nav` |
| `//aside[@data-view='sidebar']` | Element with `data-view="sidebar"` |

**Component nodes (terminal only)** — match by `displayName` / function name on the `ReactElement`; the walker **does not descend** into a matched component's implementation:

| Expression | Effect with `position: 'before'` |
|------------|----------------------------------|
| `//ActionBar` | Insert sibling before `<ActionBar />` |
| `//ActionBar` + `after` | Insert after the component |
| `//ActionBar` + `replace` | Replace the whole component |
| `//ActionBar` + `attributes` | `cloneElement` to merge extra props |

**Composed paths** — intermediate steps must be HTML (or components you do not pierce):

- `//div[contains(@class,'parameters-page__content')]//table` — valid
- `//ActionBar//button` — **rejected** (cannot traverse inside a component)

Use `data-view` on a component's root DOM element when class-based targeting is fragile. Set explicit `displayName` on components you expect extensions to target (minification can strip function names in production builds).

**Match policy:** first node in document order (Odoo-style). The console warns when a target matches 0 or more than 1 node.

### Patch positions

| Position | Effect |
|----------|--------|
| `inside` | Append the component as a child (HTML always; components only when they accept `children`) |
| `before` / `after` | Insert as sibling before or after the matched node |
| `replace` | Replace the matched node entirely |
| `remove` | Remove the matched node |
| `attributes` | Merge `attributes` props onto the matched node (`cloneElement`) |

For a **full page override**, use `{ target: '//div[@data-view="page-root"]', position: 'replace' }` (or another stable root selector) and export the replacement layout as the module default.

### Extending the Parameters page

The core **Parameters** screen (`core.parameters`, route `/core/parameters`) is a **layout shell**. It renders the page chrome (header, sidebar, empty content slot) and delegates each settings tab to **extension pages** that inherit it.

The built-in **General** tab is itself an extension: `core.parameters.general` in `ParametersGeneral.tsx`. Your addon adds tabs the same way.

#### How it works

```mermaid
flowchart LR
  subgraph shell [Parameters shell]
    Nav[Sidebar from patch metadata]
    Content["Empty content div"]
  end
  subgraph ext [Extension pages]
    P1[core.parameters.general]
    P2[myapp.parameters.security]
  end
  P1 -->|"sectionId + label"| Nav
  P1 -->|"panel component"| Content
  P2 --> Nav
  P2 --> Content
```

1. User opens `/core/parameters` (or `/core/parameters?section=security`).
2. `ViewPatchPageShell` loads every extension whose root page is `core.parameters`.
3. The shell sets `deferViewPatching: true`, so **Parameters** reads `?section=` first, then applies patches with the matching `activeSectionId`.
4. Sidebar entries are built from patch **metadata** (`sectionId` + `label`) — not from DOM injection into the nav.
5. Panel content is injected via xpath into `//div[contains(@class,'parameters-page__content')]` when the active section matches.

Normal pages use default patching at the shell boundary. Parameters is the one exception: section-scoped content requires deferring patch application until the URL is known.

#### Add a Parameters section (step by step)

**1. Create an extension view** in your addon, e.g. `views/ParametersSecurity.tsx`:

```tsx
import type { ViewPatch } from '@/core/viewInheritance'

export const pageDefinition = {
  id: 'myapp.parameters.security',
  inherit: 'core.parameters',
  sequence: 20,
} as const

export const viewPatches = [
  {
    target: "//nav[contains(@class,'parameters-nav')]",
    position: 'inside',
    sectionId: 'security',
    label: 'Security',
    sequence: 20,
  },
  {
    target: "//div[contains(@class,'parameters-page__content')]",
    position: 'inside',
    sectionId: 'security',
  },
] as const satisfies readonly ViewPatch[]

export default function SecurityPanel() {
  return (
    <div className="parameters-panel">
      <header className="parameters-panel__header">
        <h2 className="parameters-panel__title">Security</h2>
        <p className="parameters-panel__description">
          Authentication and access settings.
        </p>
      </header>
      <section className="parameters-panel__section">
        {/* your settings UI */}
      </section>
    </div>
  )
}
```

**2. Register the file** in manifest `pages[]` (no menu entry):

```python
"pages": [
    # ... your other pages
    "views/ParametersSecurity.tsx",
],
```

**3. Reinstall or restart** the backend so the extension is registered against `core.parameters`.

Each section extension needs **two patches**:

| Patch | Target | Purpose |
|-------|--------|---------|
| Sidebar registration | `//nav[contains(@class,'parameters-nav')]` | Registers the tab via `sectionId` + `label` (no `component` required) |
| Panel content | `//div[contains(@class,'parameters-page__content')]` | Injects the default-export panel when that section is active |

Both patches must share the same `sectionId`. Only the sidebar patch needs `label`.

#### Patch metadata for Parameters sections

| Field | Required | Description |
|-------|----------|-------------|
| `sectionId` | Yes | Stable slug used in `?section=` (e.g. `general`, `security`) |
| `label` | Yes on sidebar patch | Text shown in the sidebar |
| `sequence` | No | Tab order (default `10`; lower appears first) |
| `group` / `groupLabel` | No | Optional sidebar grouping |

Content patches are **section-scoped**: only the panel whose `sectionId` matches the active `?section=` query param is rendered. Sidebar patches are always visible (they only carry metadata for the shell).

#### Section navigation

| URL | Active tab |
|-----|------------|
| `/core/parameters` | First section by `sequence` (usually General) |
| `/core/parameters?section=security` | Section with `sectionId: 'security'` |

If `?section=` points to an unknown id, the shell redirects to the default section.

#### Styling

Reuse the BEM classes from `core` addon `styles/parameters.css`:

| Class | Use |
|-------|-----|
| `parameters-panel` | Root wrapper for a section panel |
| `parameters-panel__header` / `__title` / `__description` | Panel title block |
| `parameters-panel__section` / `__section-title` | Subsections inside a panel |
| `parameters-form` / `parameters-form__field` | Settings forms |

Add addon-specific rules in your own `styles/*.css` and declare them in manifest `styles[]`.

#### Grouped sidebar sections

```tsx
export const viewPatches = [
  {
    target: "//nav[contains(@class,'parameters-nav')]",
    position: 'inside',
    sectionId: 'security',
    label: 'Security',
    group: 'admin',
    groupLabel: 'Administration',
    sequence: 10,
  },
  // content patch unchanged
] as const satisfies readonly ViewPatch[]
```

#### Reference implementation

| File | Role |
|------|------|
| `alycante/addons/core/views/Parameters.tsx` | Layout shell, sidebar from patches, `deferViewPatching` |
| `alycante/addons/core/views/ParametersGeneral.tsx` | General tab extension (`sectionId: 'general'`) |

#### Checklist

| Step | Action |
|------|--------|
| 1 | Create `views/Parameters*.tsx` with `inherit: 'core.parameters'` |
| 2 | Export two `viewPatches` (nav metadata + content panel) with the same `sectionId` |
| 3 | Export default component wrapped in `parameters-panel` |
| 4 | Add file to manifest `pages[]` |
| 5 | Restart backend / reinstall module |
| 6 | Open `/core/parameters?section=<your-sectionId>` to verify |

Do **not** add a menu entry — Parameters is already linked from the core menu. Do **not** set `path` on the extension `pageDefinition`.

### Multi-level inheritance

Extensions can inherit from other extensions, forming chains such as `C inherit B inherit A inherit base`. The backend and frontend both resolve the **root base page** and attach every transitive extension to it.

Extensions are sorted by `(depth, sequence, addon, page_id)` so shallower layers apply before deeper ones when sequences tie.

### Migration from anchor ids (v0)

| Old anchor id | New `target` (xpath) | Typical `position` |
|---------------|----------------------|--------------------|
| `list.toolbar` | `//table[contains(@class,'model-table')]` | `before` |
| `list.table` | `//table[contains(@class,'model-table')]` | `inside` / `attributes` |
| `list.row.actions` | Target row action cell via stable class or `data-view` | `inside` |
| `page.root` | `//div[@data-view='page-root']` or root layout class | `replace` |
| `page.header` | `//header[contains(@class,'page-header')]` (or template-specific class) | `inside` |
| `page.toolbar` | `//ActionBar` | `before` / `after` / `attributes` |
| `page.content` | Main content wrapper class, e.g. `//div[contains(@class,'page-content')]` | `inside` |
| `parameters.sidebar.sections` | `//nav[contains(@class,'parameters-nav')]` | `inside` |
| `parameters.content.panels` | `//div[contains(@class,'parameters-page__content')]` | `inside` |

Rename `op` → `position` in all `viewPatches` entries. Remove `<ViewAnchor>` from base page templates — use plain JSX with stable classes instead.

### Extension resolution order

When several extensions patch the same target, patches are sorted by `(sequence, addon, page_id)` after extensions are ordered by `(depth, sequence, addon, page_id)`. The backend exposes registered extensions on the parent page via `GET /api/pages/` → `extensions[]` (each entry includes `depth`).

## How patches are applied at runtime

```mermaid
sequenceDiagram
  participant Route
  participant Shell as ViewPatchPageShell
  participant Loader as loadPageExtensions()
  participant Provider as ViewPatchProvider
  participant Applier as ViewPatchApplier
  participant Engine as applyPatches

  Route->>Shell: mount base page
  Shell->>Loader: loadPageExtensions(pageId)
  Loader->>Loader: resolve transitive inherit chain, sort by depth
  Shell->>Provider: extensions → resolved patches
  Provider->>Applier: context (patches, section visibility)
  Applier->>Engine: applyPatches(full page tree)
  Engine->>Applier: merged React tree
```

1. `discoverPages()` registers a React route only for **base** pages (no `inherit`-only entries in `/api/pages/`).
2. Each lazy-loaded page is wrapped in `ViewPatchPageShell`, which calls `loadPageExtensions(pageId)`.
3. `ViewPatchProvider` resolves `viewPatches` from all transitive extensions into `ResolvedViewPatch[]`.
4. `ViewPatchApplier` calls `applyPatches()` once on the full page element tree (Parameters defers this to apply section-scoped patches after reading `?section=`).

Module map: `frontend/src/generated/addonModules.ts` (generated by `npm run generate:addons`).

## Discovery and loading

Backend and frontend discover pages independently but must stay in sync:

```mermaid
sequenceDiagram
  participant Manifest
  participant Backend
  participant API
  participant Gen as generate:addons
  participant Vite

  Manifest->>Backend: pages[] paths (base + extensions)
  Backend->>Backend: parse TSX pageDefinition
  Backend->>Backend: attach extensions to parent pages
  Backend->>API: GET /api/pages/
  Gen->>Gen: read ALYCANTE_ADDONS_PATH / CUSTOM_ADDONS_PATH
  Gen->>Gen: write src/generated/addonModules.ts
  Vite->>API: fetch pages metadata
  Vite->>Vite: getPageModuleLoader(addon, component)
  Vite->>Vite: React Router routes (base pages only)
  Vite->>Vite: loadPageExtensions(parentPageId) at runtime
```

- Backend reads TSX **source text** (regex/JSON extraction) — no Node required.
- Frontend lazy-loads base page TSX via `import.meta.glob` paths generated from `.env`.
- Extension modules are loaded on demand by `loadPageExtensions()`, not as separate routes.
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

Saving a page via `PATCH /api/core/pages/<id>/` triggers `rebind_pages_and_menus()` so the registry reflects changes immediately without a server restart. The page form reloads the browser after save to refresh frontend metadata.

On startup, page metadata comes from TSX manifests. DB rows are kept in sync as a mirror; admin edits overlay the registry only after a save (via rebind), not on cold start.

## Checklist

| Step | Base page | Extension page |
|------|-----------|----------------|
| Create `views/MyPage.tsx` | Yes | Yes |
| Export `pageDefinition` | `id`, `type`, `path`, … | `id`, `inherit` |
| Export default component | Yes | Optional (panel content) |
| Export `viewPatches` | — | Yes |
| Add to manifest `pages[]` | Yes | Yes |
| Add menu entry | Usually | No |
| Reinstall / restart backend | After manifest change | After manifest change |
| `npm run generate:addons` | If addon paths changed | If addon paths changed |

## Related

- [Creating a module](../creating-a-module.md) — step-by-step module walkthrough
- [Menus](menus.md)
- [Manifest reference](../manifest.md) — `pages[]` key
- [HTTP and API](../architecture/http-and-api.md)
- [Frontend](../architecture/frontend.md)
