# Search, Domain Filtering & Client-Side Domain Matching

## Purpose & Scope

Alycante uses prefix-notation domain filters (aligned with the backend ORM domain syntax) across list page search bars, x2many table filter modals, and relational picker dialogs. `frontend/src/core/search/` provides the visual condition builder, quick-search bar, URL synchronization, and `project.status` label resolution, while `frontend/src/core/domain/matchesDomain.ts` evaluates domains client-side for relational pickers, x2many tables, and embedded views.

## Key Files & Symbols

- `frontend/src/core/search/domain.ts` — Core domain parser and builder:
  - `DOMAIN_OPERATORS`: `['=', '!=', '>', '<', '>=', '<=', 'in', 'like', 'ilike']`
  - `hasListSearch(page)`: Returns `true` when `page.search` has at least one configured field.
  - `conditionsFromDomain(domain)`: Parses a flat leaf array or left-chained prefix domain (`['&', '|', leaf1, leaf2, leaf3]`) into visual `ConditionDraft[]` rows (`{ field, operator, connector, value }`), or `null` for arbitrary non-left-chained domains.
  - `rowsToDomain(rows, searchConfig)`: Converts visual `ConditionRow[]` back into canonical prefix notation (or a flat leaf array when all connectors are `'&'`).
  - `parseDomainText(text, searchConfig)` & `domainToText(domain)`: Validates JSON domain strings against `searchConfig` and `DOMAIN_OPERATORS`.
  - `domainFromSearchParam(raw, searchConfig)` & `appendDomainParam(apiRoute, domain)`: Reads/writes `?domain=<json>` query parameters.
  - `quickSearchField(searchConfig)` & `appendQuickSearch(domain, searchConfig, query)`: Appends a quick-search leaf on the first `ilike`/`like` field in `page.search`.
- `frontend/src/core/search/DomainSearch.tsx` — `DomainSearch`, `DomainSearchButton`:
  - `DomainSearch`: Renders the list page search bar with active filter chips, quick-search input (`Enter` submits `appendQuickSearch`), Clear button, and collapsible visual filter builder (`DomainSearchPanel`).
  - `DomainSearchButton`: Compact filter icon button used in `X2ManyRecordsTable` toolbars that opens `DomainSearch` with `pinnedFilters` inside a `<Modal>`.
- `frontend/src/core/search/searchValueDomain.ts` & `useStatusNames.ts` — `isStatusField`, `searchValueDomain`, `statusIdsFromDomain`, `statusPickerValue`, `statusChipLabel`, `useStatusNames`: Special-cases `many2one` fields targeting `project.status` so status pickers inside `DomainSearch` filter by `[['target_slug', '=', page.model]]` and filter chips display human-readable status names instead of raw numeric IDs.
- `frontend/src/core/search/Search.tsx`, `useSearch.ts`, `buildSearchUrl.ts` — `Search`, `useSearch(model, query)`, `buildSearchUrl()`: Modal record picker used by `RelationalPicker` (single-select) and `X2ManyEditable` (multi-select). Debounces query input (300ms), fetches from the model's list API route with `?<firstSearchField>=<query>`, and filters results client-side via `matchesDomain(row, domain, domainContext)` and `excludeIds`.
- `frontend/src/core/domain/matchesDomain.ts` — `matchesDomain(record, domain, context)`: Client-side evaluator supporting all `DOMAIN_OPERATORS`, prefix `&` / `|` combinators, relational IDs/refs, x2many array membership, and dynamic `{ ref: 'field_name' }` context resolution.

## Architecture & Data Flow

### 1. List Page Domain Search (`DomainSearch` → API)
1. A list page declares `search: { name: 'ilike', status_id: '=' }` in its `pageDefinition`.
2. `ModelListPage` reads `searchParams.get('domain')`, validates it with `domainFromSearchParam(raw, page.search)`, and appends `?domain=[...]` to `page.api_route` via `appendDomainParam()`.
3. In `DomainSearch`:
   - Typing in the search box and pressing `Enter` calls `appendQuickSearch(domain, searchConfig, query)`, which picks the first `ilike`/`like` field (or the first key in `searchConfig`) and joins `[field, operator, query]` with `'&'`.
   - Opening the **Filters** popover renders `DomainSearchPanel`, where each row uses `ConditionValue` (`<FieldValue mode="edit" commitToForm={false} />`) so relational, selection, boolean, and date fields render their native input widgets.
   - Clicking **Apply** converts rows via `rowsToDomain()` and updates `?domain=` in the URL.

### 2. Prefix Notation & Left-Chain Tree Structure
Domains with mixed `'&'` and `'|'` connectors use Polish (prefix) notation:
- Two conditions joined by OR: `['|', ['name', 'ilike', 'a'], ['email', 'ilike', 'a']]`
- Three conditions `((A | B) & C)`: `['&', '|', A, B, C]`
- `rowsToDomain()` folds rows left-to-right: `expr = [row.connector, ...expr, leaf]`.
- `conditionsFromDomain()` parses prefix tokens into a binary `DomainExpr` tree and verifies `isLeftChain(expr)` (every right child of a binary operator is a single leaf). If a domain is not a left-chain, `conditionsFromDomain()` returns `null` and `SearchBar` displays a single `"Custom domain"` chip that can be cleared.

### 3. Client-Side Domain Matching & `{ ref }` Contexts (`matchesDomain.ts`)
Used in `<Search>` (relational picker modal) and `<X2ManyFieldView>` / `<X2ManyEditable>` (embedded table filter):
1. Each leaf `[field, operator, expectedRaw]` first resolves `expectedRaw`: if `expectedRaw` is `{ ref: 'some_field' }`, `resolveDomainExpected()` looks up `context?.['some_field']` (e.g. `{ ref: 'project_id' }` resolves to the current form's `project_id` value).
2. Both actual record values and expected values are normalized via `normalizeDomainValue()` (extracting `.id` from `RelationalRef` objects and converting `''` / `false` / `undefined` to `null`).
3. If the record's field is an `x2many` value (`{ ids, count }` or array), `matchesX2Many()` evaluates `'='` (contains all expected IDs), `'!='` (contains none), and `'in'` (contains any).
4. Prefix tokens (`'&'`, `'|'`) are evaluated right-to-left using a boolean stack in `matchesPrefix()`.

## Invariants & Gotchas

- **`page.search` gates `DomainSearch` visibility and validation**: `hasListSearch(page)` returns `false` if `page.search` is empty or undefined. Furthermore, `parseDomainText()` and `domainFromSearchParam()` reject any domain leaf whose field is not a key in `page.search` (`error: 'unknown_field'`). Every field you want users to filter on in `DomainSearch` must be listed in `pageDefinition.search`.
- **`commitToForm={false}` in filter inputs**: `ConditionValue` inside `DomainSearch` renders `<FieldValue commitToForm={false} />`. Without `commitToForm={false}`, a `RelationalPicker` rendered inside an `X2ManyRecordsTable` filter modal on a form page would overwrite the parent form's field value instead of updating the filter condition row.
- **Nested row domain context**: When picking a relational field inside an inline-editable `one2many` row (`X2ManyEditable`), `domainContextForRow` merges parent form values with the current row (`mergeNestedDomainContext(formContext?.values, row, inverseFieldName)`) so `{ ref: 'project_id' }` works whether `project_id` lives on the parent form or the child row.

## How to Extend or Modify

- **Enabling search and filters on a list page**:
  Add `search: { field_name: 'ilike', other_field: '=' }` to `pageDefinition` in the list TSX view. `ModelListPage` and `X2ManyFieldView` (for comodels using that list page) will automatically enable `DomainSearch` and `DomainSearchButton`.
- **Adding a field-scoped domain to a relational picker**:
  In `pageDefinition.fields`, specify `domain` on the field spec:
  ```ts
  { name: 'milestone_id', domain: [['project_id', '=', { ref: 'project_id' }]] }
  ```
  Both `<Search>` (client-side via `matchesDomain`) and backend domain validation will respect the constraint.
