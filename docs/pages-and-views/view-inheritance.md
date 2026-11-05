# View Inheritance & XPath Patching

## Purpose & Scope

Alycante supports declarative view inheritance across addons without duplicating routes or components. An **extension page** declares `inherit: '<parent_page_id>'` in its `pageDefinition` and optionally exports a `viewPatches` array of XPath-like selectors. At startup, the backend merges extension metadata (`fields`, `field_specs`, `search`, `actions`, `tabs`) onto the root base page and attaches `extensions[]` metadata. At runtime, the frontend loads all transitive extension modules for the mounted base page and applies `viewPatches` to the rendered React element tree in a single pass.

## Key Files & Symbols

- `alycante/http/pages.py` — `PageExtensionDefinition`, `PageExtensionRegistry` (`page_extension_registry`), `_resolve_root_page_id()`, `_extension_depth()`, `_extension_sort_key()`, `_resolve_page_inheritance()`, `_merge_extension_metadata()`, `_attach_extensions_to_pages()`.
- `frontend/src/core/viewInheritance/types.ts` — `ViewPatchPosition`, `ViewPatch`, `PageExtensionModule`, `ResolvedViewPatch`, `ViewPatchApplyContext`, `ViewPatchContextValue`.
- `frontend/src/core/viewInheritance/pageExtensionLoader.ts` — `resolveRootPageId()`, `extensionDepth()`, `comparePageExtensions()`, `resolveTransitivePageExtensions()`.
- `frontend/src/core/viewInheritance/applyPatches.tsx` — `applyPatches()`, `resolveExtensionPatches()`, `parseTarget()`, `walkElements()`, `findFirstMatch()`, `countMatches()`, `isSectionScopedTarget()`, `createDefaultPatchVisibility()`.
- `frontend/src/core/viewInheritance/ViewPatchPageShell.tsx` — `ViewPatchPageShell`: Loads extensions via `loadPageExtensions(pageId)` and wraps page content in `ViewPatchProvider` and (unless `deferPatching` is true) `ViewPatchApplier`.
- `frontend/src/core/viewInheritance/ViewPatchProvider.tsx` — `ViewPatchProvider`, `useViewPatchContext()`, `useOptionalViewPatchContext()`.
- `frontend/src/core/viewInheritance/ViewPatchApplier.tsx` — `ViewPatchApplier`: Calls `applyPatches(children, patches, { activeSectionId, isPatchVisible })`.
- `alycante/addons/core/views/Parameters.tsx` & `ParametersGeneral.tsx` — Reference implementation of `deferPatching` (`deferViewPatching` on page component) and section-scoped patches (`sectionId`, `label`, `group`, `groupLabel`).

## Architecture & Data Flow

### 1. Backend Extension Resolution & Metadata Merge (`alycante/http/pages.py`)

When `load_view_registries()` or `load_addon_into_view_registries()` processes `pageDefinition` objects where `inherit` is set:

1. **Multi-level Chain & Cycle Detection (`_resolve_root_page_id`, `_extension_depth`)**:
   - Extensions can inherit from another extension (`C -> B -> A -> root_base_page`).
   - `_resolve_root_page_id(page_id, pages_by_id)` walks `page.inherit` up to the base page (`inherit is None`), raising `AlycanteError` on circular inheritance or unknown parent IDs.
   - `_extension_depth(extension, pages_by_id)` counts the number of inheritance hops to the root base page (`depth = 1` for direct children, `depth = 2` for grandchildren, etc.).
2. **Deterministic Sort Key (`_extension_sort_key`)**:
   - Extensions are sorted by `(depth, sequence, addon, page_id)` where `sequence` defaults to `10`. Shallower extensions always apply before deeper ones.
3. **Metadata Merge (`_merge_extension_metadata`)**:
   - In sorted order, each extension's metadata is merged into the root base `PageDefinition`:
     - `fields`: Appends new field names not already in `parent.fields`.
     - `field_specs`: Appends specs whose `name` is not already in `parent.field_specs`.
     - `search`: `parent.search.update(extension.search)`.
     - `actions`: Appends actions whose `id` is not already in `parent.actions`.
     - `tabs`: Appends tabs whose `id` is not already in `parent.tabs`, then sorts all tabs by `sequence` (`_sort_tabs`).
   - After merging all extensions onto the root page, `_validate_field_tab_references()` validates that every `tab` reference on `field_specs` exists in the merged `tabs` list (allowing an extension to place fields on a parent tab or on a newly added tab).
4. **Attachment (`_attach_extensions_to_pages`)**:
   - Populates `root.extensions` with `PageExtensionDefinition(page_id, addon, inherit=root_id, component, sequence, depth)` sorted by `(depth, sequence, addon, page_id)`.
   - Extension pages are **never** registered as standalone entries in `page_registry` and do not get their own route or menu entry.

### 2. Frontend Extension Loading & XPath v1 Engine (`frontend/src/core/viewInheritance/`)

1. **Route Wrapping (`discoverPages.tsx` & `ViewPatchPageShell.tsx`)**:
   - Every base page route is wrapped in `<ViewPatchPageShell pageId={page.page_id} deferPatching={Boolean(Component.deferViewPatching)}>`.
   - `ViewPatchPageShell` calls `loadPageExtensions(pageId)` (from `frontend/src/generated/addonModules.ts`, which uses `resolveTransitivePageExtensions()` in `pageExtensionLoader.ts`).
   - `ViewPatchProvider` flattens `extension.viewPatches` across all loaded extensions via `resolveExtensionPatches(extensions)` and sorts patches by `(patch.sequence ?? extension.sequence ?? 10, addon, pageId)`.
2. **XPath v1 Target Syntax (`parseTarget` in `applyPatches.tsx`)**:
   - Targets must start with `//` and consist of `//`-separated steps.
   - **HTML element steps** (lowercase start, e.g. `//table`, `//div`, `//nav`):
     - Can appear anywhere in a multi-step path (e.g. `//div[contains(@class,'parameters-page__content')]//table`).
     - Support bracketed predicates (multiple predicates on one step are ANDed):
       - `[@id='value']` — exact match on `props.id`.
       - `[@data-view='value']` — exact match on `props['data-view']`.
       - `[contains(@class,'token')]` — whitespace-tokenized match on `props.className`.
   - **React component steps** (uppercase start, `/^[A-Z]/`, e.g. `//ActionBar`):
     - Matched against `type.displayName ?? type.name` (or `forwardRef`/`memo` `displayName`/`render.name`).
     - **Terminal only**: `walkElements()` does **not** descend into custom React components (only native HTML elements and `Fragment`). Any path with a component step before the final step (e.g. `//ActionBar//button`) or with predicates on a component step is rejected with a console warning.
3. **Tree Walking & Match Policy (`applyPatchToTree`)**:
   - Counts matches across the rendered React tree via `countMatches(root, steps)`.
   - Logs `console.warn` if `matchCount === 0` (no-op) or `matchCount > 1` (applies to the **first** match in document order).
4. **Patch Positions (`ViewPatchPosition`)**:
   - `'before'` / `'after'`: Inserts `<PatchComponent key={...} />` as a sibling before or after the matched node (`insertSibling`).
   - `'inside'`: Appends `<PatchComponent key={...} />` as the last child of the matched node (`appendInside`). Warns if targeting a component whose `props.children` is `undefined`.
   - `'replace'`: Replaces the matched node with `<PatchComponent key={...} />` (`replaceNodeAtPath`).
   - `'remove'`: Replaces the matched node with `null`.
   - `'attributes'`: Merges `patch.attributes` onto the matched element via `cloneElement(target, patch.attributes)`.

### 3. Extending `core.parameters` (`deferViewPatching` & Section-Scoped Patches)

The core Parameters page (`alycante/addons/core/views/Parameters.tsx`, `id: 'core.parameters'`, path `/core/parameters`) is a layout shell whose tabs are contributed by extension views (including the built-in General tab in `ParametersGeneral.tsx`):

1. `ParametersPage` sets static property `ParametersPage.deferViewPatching = true`, causing `ViewPatchPageShell` to pass `deferPatching={true}` and skip the outer `ViewPatchApplier`.
2. Inside `ParametersPage`, `useOptionalViewPatchContext()` reads all resolved `patches`.
3. Sidebar navigation items are extracted from patches targeting `//nav[contains(@class,'parameters-nav')]` that define `sectionId` and `label` (plus optional `group`, `groupLabel`, and `sequence`).
4. `ParametersPage` resolves the active section from `?section=<sectionId>` (defaulting to the first section by `sequence`), then wraps its inner JSX in `<ViewPatchProvider pageId={page.page_id} patches={patches} activeSectionId={activeSectionId}><ViewPatchApplier>...</ViewPatchApplier></ViewPatchProvider>`.
5. `createDefaultPatchVisibility(activeSectionId)` filters section-scoped targets (`isSectionScopedTarget(target)` — targets containing `'content'` or `'panels'`, such as `//div[contains(@class,'parameters-page__content')]`) so only patches whose `sectionId === activeSectionId` render their panel component.

## Invariants & Gotchas

- **Extension pages must be listed in `__manifest__.py` `pages[]`**: Both backend metadata merging and frontend `generate:addons` discovery rely on manifest `pages[]`. Do not add extension pages to `menus.yaml`.
- **Component names in production builds**: Because `getNodeInfo()` checks `componentType.displayName ?? componentType.name`, any component targeted by `//ComponentName` in `viewPatches` should define an explicit `displayName` if bundler minification could mangle function names.
- **Walker does not pierce child components**: `applyPatches()` inspects the JSX tree returned directly by the base page component function. If a base page delegates its layout to `<ModelListPage page={page} />`, `ModelListPage` is a component boundary unless the patch targets `<ModelListPage>` itself or `ModelListPage` internally applies patches. Note: `ModelListPage`, `ModelDetailPage`, and `ModelFormPage` call `useOptionalViewPatchContext()` / `applyPatches()` on their rendered template tree (`ListViewTemplate`, `DetailViewTemplate`, `FormViewTemplate`) so XPath selectors like `//table[contains(@class,'model-table')]` or `//ActionBar` match inside standard model pages.
- **Parent field/tab precedence**: In `_merge_extension_metadata()`, if a parent page already defines a field spec or tab `id`, an extension with the same field `name` or tab `id` does **not** overwrite the parent's spec/tab; only new field names, action IDs, and tab IDs are appended (while `search` keys are updated via `dict.update`).

## How to Extend or Modify

- **Patching an existing base page**:
  1. Create `views/<Name>Extension.tsx` in your addon with `export const pageDefinition = { id: '<slug>.<target>.ext', inherit: '<parent_page_id>', sequence: 10 } as const`.
  2. Export `export const viewPatches = [{ target: "//...", position: 'before' | 'after' | 'inside' | 'replace' | 'remove' | 'attributes', component: 'MyWidget' }] as const satisfies readonly ViewPatch[]`.
  3. Export `function MyWidget()` (or a default export when `component` is omitted).
  4. Add `"views/<Name>Extension.tsx"` to `__manifest__.py` `pages[]`, run `npm run generate:addons` if needed, and upgrade the addon.
- **Adding a section tab to `/core/parameters`**:
  1. Create `views/Parameters<Section>.tsx` with `inherit: 'core.parameters'`.
  2. Export two `viewPatches` sharing the same `sectionId`:
     - `{ target: "//nav[contains(@class,'parameters-nav')]", position: 'inside', sectionId: '<id>', label: '<Label>', group?: '<group>', groupLabel?: '<Group Label>', sequence: 20 }`
     - `{ target: "//div[contains(@class,'parameters-page__content')]", position: 'inside', sectionId: '<id>' }`
  3. Export a default React component rendering `<div className="parameters-panel">...</div>`.
- **See also**: [`./page-definition.md`](./page-definition.md), [`../frontend/INDEX.md`](../frontend/INDEX.md), and [`../addon-core/INDEX.md`](../addon-core/INDEX.md).
