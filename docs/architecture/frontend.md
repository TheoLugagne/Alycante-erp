# Frontend

The React application in `frontend/` is a **shell** that loads menus, pages, and addon styles dynamically from the backend. Addon UI components and CSS live co-located with Python addons under the directories configured by `ALYCANTE_ADDONS_PATH` and `CUSTOM_ADDONS_PATH`.

## Stack

- React 19 + TypeScript
- Vite dev server with `/api` proxy to Django :8000
- React Router for client-side navigation

## Startup flow

```mermaid
sequenceDiagram
  participant App as App.tsx
  participant API
  participant Pages as discoverPages()
  participant Styles as discoverStyles()
  participant Router

  App->>API: GET /api/menus/
  par Metadata
    App->>Pages: discoverPages()
    Pages->>API: GET /api/pages/
    Pages->>Pages: getPageModuleLoader(addon, component)
    App->>Styles: discoverStyles()
    Styles->>API: GET /api/styles/
    Styles->>Styles: getStyleModuleLoader(addon, path)
  end
  App->>Router: register Route per page.path
```

File: `frontend/src/App.tsx`

Until menus and pages load, the app shows a loading state. Core CSS is imported by `AppShell` from `src/core/styles/index.css`.

## Addon path resolution

Neither backend nor frontend hardcode `alycante/addons/` in source. Both read `.env` at the project root:

| Variable | Default | Used by |
|----------|---------|---------|
| `ALYCANTE_ADDONS_PATH` | `alycante/addons` | Backend registry, Vite |
| `CUSTOM_ADDONS_PATH` | optional (`addons` in `.env.example`) | Backend registry, Vite |

The backend resolves an addon slug with `get_addon_root()` across both trees (primary wins on duplicate slugs).

The frontend generates `src/generated/addonModules.ts` before dev/build:

```bash
cd frontend && npm run generate:addons
```

That file contains `import.meta.glob` paths computed relative to the configured addon roots. Do not edit it by hand.

Setup scripts run this step automatically (`setup/_common.sh` → `generate_addon_modules`).

## Page discovery

`frontend/src/core/discoverPages.ts`:

1. Fetch page metadata from `GET /api/pages/` (base pages only — extension pages are listed under each parent's `extensions[]`)
2. For each page with a `component` stem, resolve the TSX loader via `getPageModuleLoader(page.addon, page.component)` from `src/generated/addonModules.ts`
3. Wrap in `React.lazy()` and `wrapPageWithExtensions()` for code splitting + extension loading
4. Sort by `path` for stable route order

If a page is in the API but no TSX file matches, a console warning is emitted and the page is skipped.

## View inheritance

Extensions are TSX modules with `pageDefinition.inherit` and an exported `viewPatches` array. They are **not** separate routes. Extensions can inherit from other extensions (multi-level chains); all transitive extensions whose root is the current base page are loaded and sorted by `(depth, sequence, addon, page_id)`.

| Module | Role |
|--------|------|
| `viewInheritance/ViewPatchPageShell.tsx` | Loads extensions via `loadPageExtensions(pageId)` |
| `viewInheritance/ViewPatchProvider.tsx` | Context: resolved patches, section visibility |
| `viewInheritance/ViewPatchApplier.tsx` | Applies patches to the full page tree at the page boundary |
| `viewInheritance/applyPatches.tsx` | XPath `target` matching; `before` / `after` / `inside` / `replace` / `remove` / `attributes` |
| `viewInheritance/pageExtensionLoader.ts` | Resolves transitive `inherit` graph, computes `depth` |
| `generated/addonModules.ts` → `loadPageExtensions()` | Imports all `views/*.tsx` with `inherit`, filters by root page |

Flow: `discoverPages()` → lazy base component → `ViewPatchPageShell` → `ViewPatchProvider` → `ViewPatchApplier` → `applyPatches()` on the full rendered tree.

XPath targeting, patch positions, and migration from legacy anchor ids are documented in [Views and pages](../guides/views-and-pages.md#xpath-targeting-v1).

Adding a settings tab to **Parameters** (`core.parameters`) follows the same extension model with section-scoped patches — see [Extending the Parameters page](../guides/views-and-pages.md#extending-the-parameters-page).
## Style discovery

`frontend/src/core/discoverStyles.ts`:

1. Fetch stylesheet metadata from `GET /api/styles/` (manifest `styles[]`, installed addons only)
2. For each entry, call `getStyleModuleLoader(style.addon, style.path)` from the generated module map
3. Dynamic `import()` loads the CSS into the bundle

Undeclared CSS files under `styles/` are **not** loaded at runtime.

## Page metadata shape

From `/api/pages/` (matches backend `PageDefinition.as_dict()`):

```ts
interface PageDefinition {
  page_id: string
  type: 'list' | 'detail' | 'form' | 'custom'
  path: string
  addon: string
  name?: string
  model?: string
  component?: string
  fields?: string[]
  field_specs?: FieldSpec[]
  search?: Record<string, string>
  actions?: ActionDefinition[]
  create?: boolean
  write?: boolean
  delete?: boolean
  api_prefix?: string
  api_route?: string
  extensions?: PageExtension[]  // child extension pages registered on this base page
}

interface PageExtension {
  page_id: string
  addon: string
  component?: string
  sequence: number
  depth: number
}
```

Style entries from `/api/styles/`:

```ts
interface StyleDefinition {
  addon: string
  path: string      // manifest-relative, e.g. styles/modules.css
  href: string      // addon/path for debugging
}
```

The frontend uses `api_route` for data fetching in generic pages.

## Core CSS layout

Core styles are split under `frontend/src/core/styles/`:

| File | Contents |
|------|----------|
| `base.css` | Design tokens, reset, buttons |
| `status.css` | Loading and error states |
| `shell.css` | App shell and navigation |
| `home.css` | Home page module grid |
| `model-page.css` | Generic list/detail layouts |
| `templates.css` | Action bar and form toolbar |
| `fields.css` | Field snippet widgets |
| `index.css` | `@import` chain (entry point for `AppShell`) |

Addon-specific CSS belongs in `alycante/addons/<slug>/styles/` (or under `CUSTOM_ADDONS_PATH`) and must be listed in manifest `styles[]`.

## Generic CRUD components

| Component | Used for | File |
|-----------|----------|------|
| `ModelListPage` | `type: list` | `frontend/src/core/ModelListPage.tsx` |
| `ModelDetailPage` | `type: detail` | `frontend/src/core/ModelDetailPage.tsx` |
| `ModelFormPage` | `type: form` | `frontend/src/core/ModelFormPage.tsx` |

These fetch from `page.api_route`, render via view templates and field snippets, and handle refresh/actions.

Addon TSX files typically delegate to them:

```tsx
export default function ContactList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
```

`ListViewTemplate` and `ViewPageLayout` render plain JSX with stable BEM classes (`model-table`, `page-header`, …) and named components such as `ActionBar` that extensions target via xpath `viewPatches`.

Custom pages (e.g. module admin) implement their own UI — see `ModulesList.tsx` in the `core` addon. Multi-section **Parameters** uses a layout shell (`Parameters.tsx`) plus one extension page per tab; see [Extending the Parameters page](../guides/views-and-pages.md#extending-the-parameters-page).

## Menu shell

`MenuShell.tsx` renders the sidebar from `GET /api/menus/`:

- Nested tree with expand/collapse
- Links use `frontend_path` on leaf items
- Active item derived from current URL

`menuUtils.ts` provides tree helpers (`findActiveModule`, etc.).

## ModuleContext

`ModuleContext.tsx` exposes the **active top-level module name** (from menu tree) for page titles and breadcrumbs.

Set by `AppShell.tsx` based on current pathname.

## Module admin UI

`frontend/src/core/modulesApi.ts` wraps module catalog API:

- `fetchModuleCatalog()` → `GET /api/modules/`
- `installModule(slug)` → `POST /api/modules/{slug}/install/`
- `upgradeModule(slug)` / `uninstallModule(slug)`
- Helper functions: `canInstall`, `canUpgrade`, `canUninstall`, block reason messages

Used by `core` addon views `ModulesList.tsx` and `ModuleDetails.tsx` (styled via `styles/modules.css`).

## Vite configuration

`frontend/vite.config.ts`:

- Loads `.env` from the project root via `loadEnv()`
- Resolves addon roots with `getAddonsRoots()` (`vite.addons.ts`)
- Regenerates `src/generated/addonModules.ts` on each Vite run (`vite.addonModulesPlugin.ts`)
- `@/` → `frontend/src/`
- `@addons/<slug>` → `<addon-root>/<slug>/views/` (non-`core` addons)
- `@addons/<slug>/styles` → `<addon-root>/<slug>/styles/`
- `server.fs.allow` includes the project root and all configured addon roots
- Proxy `/api` → `http://127.0.0.1:8000`

## npm scripts

| Script | Command |
|--------|---------|
| `generate:addons` | `node scripts/generateAddonModules.mjs` |
| `dev` | `generate:addons` then `vite` |
| `build` | `generate:addons`, `tsc -b`, `vite build` |

## Dual source of truth

| Concern | Backend | Frontend |
|---------|---------|----------|
| Page metadata | Parses TSX `pageDefinition` text | Fetches `/api/pages/` |
| Style metadata | Reads manifest `styles[]` | Fetches `/api/styles/` |
| Component code | Not executed | Lazy-imports TSX via generated glob map |
| Addon CSS | Validates paths exist | Dynamic import via generated glob map |
| Routes | Registers API URLs | React Router `path` |

Both sides must agree on `pageDefinition.id`, `path`, manifest `pages[]`, and manifest `styles[]` entries.

## Related

- [Views and pages guide](../guides/views-and-pages.md)
- [Menus guide](../guides/menus.md)
- [Manifest reference](../manifest.md) — `styles` key
- [HTTP and API](http-and-api.md)
- [Configuration](../configuration.md)
- [Creating a module](../creating-a-module.md)
- [Frontend README](../../frontend/README.md)
