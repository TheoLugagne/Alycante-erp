# Shell, Page/Style Discovery & Generic CRUD Pages

## Purpose & Scope

The frontend application in `frontend/` is a dynamic React 19 shell that discovers routes, navigation menus, and addon stylesheets from the backend at runtime and pairs them with co-located addon TSX and CSS modules on disk. It also provides the generic CRUD page containers (`ModelListPage`, `ModelFormPage`, `ModelKanbanPage`, `ModelCalendarPage`) that addon views delegate to.

## Key Files & Symbols

- `frontend/src/main.tsx` — `bootstrap()`: Restores reload hash (`restorePathFromReloadHash()`), initializes i18n and theme via `initI18n()`, and mounts `<AppSettingsProvider>` + `<App>`.
- `frontend/src/App.tsx` — `App`, `AppContent`: Fetches menus (`fetchMenus()`), pages (`discoverPages()`), and styles (`discoverStyles()`), then registers React Router `<Route>` elements wrapped in `<AuthGate>`, `<PagePathsProvider>`, `<AppShell>`, and `<ModelProvider>`.
- `frontend/src/core/AppShell.tsx` — `AppShell`, `AuthNav`: Imports `src/core/styles/index.css`, renders top header with `<MenuShell>` and user profile/login links, and sets `<ModuleProvider>` from the active menu branch.
- `frontend/src/core/AuthGate.tsx` — `AuthGate`, `PUBLIC_PATHS`: Redirects unauthenticated visitors to `/login` unless visiting `/login` or `/register`.
- `frontend/src/core/AuthContext.tsx` — `AuthProvider`, `useAuth`, `useOptionalAuth`: Manages session state via `/api/auth/me/`, `/api/auth/login/`, `/api/auth/logout/`, and `/api/auth/register/`.
- `frontend/src/core/AppSettingsContext.tsx` — `AppSettingsProvider`, `useAppSettings`, `useApplicationName`: Exposes `applicationName` from bootstrap payload and `applyParameters()` (which triggers `reloadApp()`).
- `frontend/src/core/MenuShell.tsx` & `frontend/src/core/menuUtils.ts` — `MenuShell`, `findActiveModule`, `moduleMenuItems`: Renders top-level brand link (`applicationName`) and nested dropdowns for the active module's menu subtree.
- `frontend/src/core/ModuleContext.tsx` & `frontend/src/core/ModelContext.tsx` — `ModuleProvider`/`useModule` and `ModelProvider`/`useModel`: React contexts providing active module `(id, name)` and current page model `(id, name)`.
- `frontend/src/core/PagePathsContext.tsx` — `PagePathsProvider`, `useDetailPathForModel`, `useCreatePathForModel`, `useCreatePageForModel`, `useListPageForModel`, `detailUrlForRecord`: Indexes discovered `PageDefinition` entries by `model` so relational links, pickers, and list toolbars can resolve detail/create/list routes.
- `frontend/src/core/discoverPages.ts` — `discoverPages()`, `comparePagePaths`: Fetches `GET /api/pages/`, resolves each base page's TSX module via `getPageModuleLoader()`, wraps it in `React.lazy()` and `wrapPageWithExtensions()`, and sorts routes by parameter specificity.
- `frontend/src/core/wrapPageWithExtensions.tsx` — `wrapPageWithExtensions()`: Invokes the base page component function so `ViewPatchPageShell` can inspect and patch its returned React element tree (or defers patching when `pageDefinition.deferViewPatching` is `true`).
- `frontend/src/core/discoverStyles.ts` — `discoverStyles()`: Fetches `GET /api/styles/` and dynamically imports each addon CSS file via `getStyleModuleLoader()`.
- `frontend/scripts/generateAddonModules.mjs` & `frontend/src/generated/addonModules.ts` — Generates `import.meta.glob` maps for `*/views/*.tsx` and `*/styles/*.css` across `ALYCANTE_ADDONS_PATH` and `CUSTOM_ADDONS_PATH`, exporting `getPageModuleLoader`, `loadPageExtensions`, and `getStyleModuleLoader`.
- `frontend/vite.config.ts`, `frontend/vite.addons.ts`, `frontend/vite.addonModulesPlugin.ts` — Configures Vite aliases (`@/`, `@app`, `@addons/<slug>`, `@addons/<slug>/styles`), regenerates `src/generated/addonModules.ts` on build/dev start, allows filesystem access to addon roots, and proxies `/api` to `http://127.0.0.1:8000`.
- `frontend/src/core/ModelListPage.tsx` — `ModelListPage`: Generic list/kanban/calendar toggle container (`type: 'list'`), handling URL `?domain=`, `?view=kanban`, and `?view=calendar` params, column customization, row selection, bulk unlink (`POST /api/<prefix>/unlink/`), and kanban drag-and-drop `PATCH`.
- `frontend/src/core/ModelFormPage.tsx` — `ModelFormPage`, `ModelFormShell`, `ModelFormFields`, `ModelFormSaveButton`, `useModelFormContext`: Unified detail/edit/create form container (`type: 'form'`; note: legacy docs sometimes referred to `ModelDetailPage`, which is now unified into `ModelFormPage`). Handles record fetching, `onchange` debouncing, validation, nested `x2many` saving, picker draft restoration, and `DELETE`.
- `frontend/src/core/ModelKanbanPage.tsx` — `ModelKanbanPage`: Standalone kanban page container (`type: 'kanban'`) grouping records by `page.kanban.groupBy` and patching moved cards.
- `frontend/src/core/ModelCalendarPage.tsx` — `ModelCalendarPage`: Month, week, and day container (`type: 'calendar'`, or `?view=calendar` on a list). Loads `calendar.event` occurrences or an overlap domain, and patches a dragged simple event.

## Architecture & Data Flow

### 1. Build-Time Addon Module Generation & Vite Aliases
1. Both backend and frontend read `.env` in the repository root for `ALYCANTE_ADDONS_PATH` (default `alycante/addons`) and optional `CUSTOM_ADDONS_PATH`.
2. Running `npm run generate:addons` (or starting Vite via `vite.addonModulesPlugin.ts`) executes `frontend/scripts/generateAddonModules.mjs`, which writes `frontend/src/generated/addonModules.ts`.
3. `vite.config.ts` registers `@` / `@app` → `frontend/src` and, for every non-`core` addon directory, `@addons/<slug>` → `<addonRoot>/<slug>/views` and `@addons/<slug>/styles` → `<addonRoot>/<slug>/styles`. It also pins `react`, `react-dom`, `react-router-dom`, `i18next`, and `react-i18next` to `frontend/node_modules/` so TSX files located outside `frontend/` resolve the same singleton packages.

### 2. Runtime Bootstrap & Discovery Flow
1. `main.tsx` calls `restorePathFromReloadHash()` (restoring URLs saved by `reloadApp()`), awaits `initI18n()` (`GET /api/bootstrap/`), applies dark mode, and mounts `<AppSettingsProvider>` + `<App>`.
2. `AuthProvider` calls `GET /api/auth/me/` to hydrate `user` (`UserProfile | null`).
3. Once `authLoading` finishes, `AppContent` runs in parallel:
   - `fetchMenus()` (`GET /api/menus/`, only when `user` is authenticated)
   - `discoverPages()` (`GET /api/pages/`)
   - `discoverStyles()` (`GET /api/styles/`)
4. `discoverPages()` iterates over base pages returned by `/api/pages/`, looks up `getPageModuleLoader(page.addon, page.component)`, and wraps the default export in `React.lazy()` + `wrapPageWithExtensions()`. Routes are sorted by `comparePagePaths()` (fewer `:param` segments first, then lexicographically) so static paths like `/demo/contacts/new` match before `/demo/contacts/:id`.
5. `AuthGate` guards all routes except `/login` and `/register`. Inside `AppShell`, `HomePage` renders at `/` (hiding the module menu bar), while all other paths resolve the active module via `findActiveModule(menus, pathname)` and display its menu tree in `MenuShell`.

### 3. Generic CRUD Page Lifecycle
- **`ModelListPage`**: Reads `page.api_route` and `page.fields`, synchronizes visible columns with `ListViewTemplate` (`useListColumns`), parses `?domain=` from URL search params via `domainFromSearchParam()`, and fetches records with `dedupedFetchJson()`. If `page.kanban` is configured, users can toggle `?view=kanban` in `ActionBar` to render `KanbanViewTemplate` with optimistic drag-and-drop `PATCH` updates.
- **`ModelFormPage`**: Determines create vs. edit mode via `isCreateFormPage(page.path, recordId)` (`page.path.endsWith('/new')` or `:id === 'new'`). Fetches field metadata and `form_triggers` via `useModelFields(page.model)`. On field edits, if `fieldTriggersOnchange()` is true, debounces (300ms) a `POST /api/models/<model>/onchange/` call and merges returned field updates. On save, validates required fields, persists nested `one2many`/`many2many` edits via `saveNestedX2ManyRecords()`, and sends `POST` (create) or `PATCH` (edit).

### 4. Core CSS Architecture
`AppShell.tsx` imports `frontend/src/core/styles/index.css`, which chains:
- `base.css` (design tokens, reset, buttons), `status.css` (loading/error banners), `shell.css` (`app-shell`, `menu-shell`), `home.css` (module grid), `model-page.css` (tables, forms, tabs), `templates.css` (`action-bar`), `kanban.css`, `fields.css`, `tree-sidebar.css`, `graph-canvas.css`, `property-panel.css`, `table-of-contents.css`, and `embedded-view.css`.
- Addon stylesheets declared in `__manifest__.py` `styles` are dynamically imported by `discoverStyles()`.

## Invariants & Gotchas

- **Never edit `frontend/src/generated/addonModules.ts` by hand**: It is overwritten by `npm run generate:addons` and Vite startup.
- **Direct invocation in `wrapPageWithExtensions`**: `wrapPageWithExtensions` calls `PageComponent(props)` as a function rather than rendering `<PageComponent {...props} />` so that XPath `viewPatches` in `ViewPatchPageShell` can traverse the JSX returned by `ModelListPage` or `ModelFormPage`. Because of this, hooks inside a base page component run inside `PageWithExtensions`. If a page needs to place `ViewPatchProvider` and `ViewPatchApplier` around its own inner subtree (like `core/views/Parameters.tsx`), it must set `deferViewPatching: true` on `pageDefinition`.
- **Full-page reload after structural changes**: Installing/upgrading/uninstalling a module or saving `core.parameters` / `core.page` calls `reloadApp()` (`frontend/src/core/reloadApp.ts`), which stashes the current route in `sessionStorage` and reloads `window.location` so routes, menus, styles, and locale re-bootstrap cleanly.
- **Record ownership fallback on forms**: `ModelFormPage` checks `recordIsOwned(values, user)` (`values.user_id === user.id` or `values.group_id` in `user.group_ids`) to enable write/delete buttons on owned records even when page-level `write`/`delete` flags are false.

## How to Extend or Modify

- **Adding a new addon page**:
  1. Create `alycante/addons/<addon>/views/<MyPage>.tsx` exporting `pageDefinition` and a default component accepting `AddonPageProps`.
  2. Register `"views/<MyPage>.tsx"` in `alycante/addons/<addon>/__manifest__.py` under `"pages"`.
  3. Run `cd frontend && npm run generate:addons` (automatic in `npm run dev` / `npm run build`).
  4. See [`../pages-and-views/INDEX.md`](../pages-and-views/INDEX.md) for `pageDefinition` schema and XPath view inheritance details.
- **Adding addon-specific CSS**:
  1. Place the stylesheet in `alycante/addons/<addon>/styles/<name>.css`.
  2. Add `"styles/<name>.css"` to `"styles"` in `__manifest__.py`. `discoverStyles()` will load it automatically when the addon is installed.
- **Building a custom form layout that still uses `ModelFormPage` state**:
  Pass `children` to `<ModelFormPage page={page}>...</ModelFormPage>` (which delegates to `ModelFormShell`), and use `<ModelFormFields names={[...]} />`, `<ModelFormSaveButton />`, and `useModelFormContext()` inside child components.
