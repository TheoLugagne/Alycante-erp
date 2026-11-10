# Page Definitions, Form Layout & X2many Specs

## Purpose & Scope

Every addon UI file listed in `__manifest__.py` under `pages[]` is a React TSX module that exports `export const pageDefinition = { ... }`. The backend statically extracts this object literal from TSX source text at startup (`alycante/http/tsx_pages.py`), validates and normalizes it into a `PageDefinition` (`alycante/http/pages.py`), binds auto-CRUD routes (`alycante/http/binding.py`), and serves the metadata via `GET /api/pages/`. This guide documents the `pageDefinition` schema, static TSX parser rules, form two-column field placement, form tabs, and X2many field widget/edit specifications.

## Key Files & Symbols

- `alycante/http/tsx_pages.py` — `extract_page_definition()`, `load_page_definitions_from_manifest()`, `parse_kanban_config()`, `_extract_braced_object()`, `_js_object_literal_to_json()`: Regex + balanced-brace extractor that converts the `pageDefinition` JS object literal into a Python `dict` without running Node.js.
- `alycante/http/pages.py` — `PageDefinition`, `PAGE_TYPES` (`{"list", "form", "kanban", "calendar"}`), `ACTION_TYPES` (`{"refresh", "navigate", "api", "custom"}`), `FIELD_SPEC_POSITIONS` (`{"left", "right", "full"}`), `_build_page_definition()`, `_parse_fields_and_specs()`, `_parse_tabs()`, `_validate_field_tab_references()`, `_apply_filtered_page_fields()`.
- `alycante/http/metadata.py` — `resolve_page_field_names()`, `resolve_model_read_fields()`: Filters `page.fields` and `page.field_specs` against actual ORM model fields (stored columns, x2many fields, non-stored computed fields, and filestore fields), also resolving `<name>` to `<name>_id` for `many2one`/`one2one` fields.
- `frontend/src/core/ModelListPage.tsx`, `ModelFormPage.tsx`, `ModelKanbanPage.tsx`, `ModelCalendarPage.tsx` — Standard page components used by base pages.
- `frontend/src/core/components/ModelFormFields.tsx` — Renders the two-column header grid and tabbed form regions using `field_specs` and `tabs`.

## Architecture & Data Flow

### 1. Static TSX Parsing (`alycante/http/tsx_pages.py`)

When loading an addon's manifest `pages`:

1. `load_page_definitions_from_manifest(addon_name, page_paths)` reads each `.tsx` file as UTF-8 text. The file stem (e.g. `"ContactList"` from `"views/ContactList.tsx"`) becomes `page.component`.
2. `extract_page_definition(source, context=...)` searches for `export const pageDefinition = {` (`_PAGE_DEFINITION_PATTERN`), extracts the balanced `{ ... }` substring via `_extract_braced_object()`, strips trailing `as const` / `satisfies ...` suffixes, strips `//` and `/* ... */` comments, converts single-quoted strings and unquoted identifier keys to valid JSON (`_js_object_literal_to_json()`), and runs `json.loads()`.
3. Because parsing is purely static JSON conversion, `pageDefinition` **must** contain only literal values (strings, numbers, booleans, arrays, plain objects)—no JS variables, template literals, function calls, or computed property names.

### 2. `pageDefinition` Schema (`alycante/http/pages.py`)

`_build_page_definition()` validates and constructs `PageDefinition`:

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `id` | `str` | Yes | Globally unique page ID (e.g. `'demo.contact.list'`). Stored as `page.page_id`. |
| `type` | `'list' \| 'form' \| 'detail' \| 'kanban' \| 'calendar'` | Yes on base pages (optional on extensions) | `'detail'` is normalized to `'form'` (`_parse_page_type`). Note: DB rows in `core.page` with legacy `'custom'` normalize to `'list'`. |
| `path` | `str` | Yes on base pages | React Router path (e.g. `'/demo/contacts'`, `'/demo/contacts/:id'`). |
| `inherit` | `str` | Only on extensions | Parent `pageDefinition.id` to extend (see [`./view-inheritance.md`](./view-inheritance.md)). |
| `sequence` | `int` | No (default `10`) | Extension sort order when multiple extensions target the same page. |
| `name` | `str` | No | Human-readable title (translated via `_(self.name)` in `as_dict()`). |
| `model` | `str` | Required for model CRUD | ORM model name (e.g. `'demo.contact'`). |
| `fields` | `list[str \| dict]` | No | Ordered list of field names or field spec dicts (`{ name, pos?, tab?, sequence?, widget?, options?, ... }`). Populates both `page.fields` (`list[str]`) and `page.field_specs` (`list[dict]`). |
| `tabs` | `list[dict]` | No | Form tab definitions: `[{ id: str, label: str, sequence?: int }]`. |
| `search` | `dict[str, str]` | No | Maps query parameter / field name to domain operator (e.g. `{ name: 'ilike', stage_id: '=' }`). |
| `actions` | `list[dict]` | No | Toolbar/header action items: `[{ id: str, label: str, type: 'refresh' \| 'navigate' \| 'api' \| 'custom', ... }]`. |
| `create` | `bool` | No | Controls Create button on `list`/`kanban` pages (defaults to `True` for model pages when user has `create` ACL). |
| `delete` | `bool` | No | Controls row selection + bulk Delete on `list` pages and Delete button on `form` pages (defaults to `True` when user has `unlink` ACL). |
| `kanban` | `dict` | Required when `type: 'kanban'` | `{ groupBy: str, titleField?: str, cardFields?: list[str], groupByDomain?: list }` (see [`./kanban-views.md`](./kanban-views.md)). |
| `calendar` | `dict` | Required when `type: 'calendar'` | `{ dateStart: str, dateStop?: str, titleField?: str, colorField?: str, allDayField?: str }` (see [`./calendar-views.md`](./calendar-views.md)). |
| `api_prefix` | `str` | No | Overrides `api_prefix_from_model(model)` (e.g. `'demo/contacts'`). |
| `api_route` | `str` | No | Overrides `api_route_for_page(type, api_prefix)` (e.g. `'/api/demo/contacts/'`). |

When `env` is present during view loading, `_apply_filtered_page_fields(env, page)` filters `page.fields` and `page.field_specs` through `resolve_page_field_names(model_cls, ...)` so unknown/uninstalled fields are stripped and shorthand relational names (e.g. `'partner'` for `'partner_id'`) are resolved to their actual ORM field name.

### 3. Two-Column Form Field Placement (`pos`)

`ModelFormFields` renders form fields in a responsive two-column CSS grid (collapsing to one column below `720px`). Each field spec in `pageDefinition.fields` can set `pos`:

- `pos: 'left'`: Places the field in the left column.
- `pos: 'right'`: Places the field in the right column.
- `pos: 'full'`: Closes the current row and spans both columns (`1 / -1`).
- `pos` omitted: Fills the next open cell in row order (left, then right). An automatic field never backfills a hole left by an explicit `'right'` earlier in the row; subsequent automatic fields advance to the next row.
- **Relational list override**: Any `one2many` field without a widget, or any x2many field whose `widget` ends in `_list` (`'one2many_list'`, `'many2many_list'`), always spans both columns (`full`) regardless of `pos`. Badge widgets (`many2many` default or `*_badge`) fit in a single column.
- `_validate_field_spec_pos()` rejects any `pos` value outside `FIELD_SPEC_POSITIONS` (`{"left", "right", "full"}`).

### 4. Form Tabs (`tabs`, `tab`, and `sequence`)

Forms can organize fields into a top header grid plus a tabbed section below it:

1. **Declaring tabs**: Add `tabs: [{ id: 'tasks', label: 'Tasks', sequence: 10 }, ...]` to `pageDefinition`.
   - `_parse_tabs()` requires non-empty string `id` and `label`, rejects duplicate `id` values, validates optional `sequence` as a strict `int` (`type(sequence) is int`, defaulting to `10`), and sorts tabs by `sequence` preserving declaration order on ties.
2. **Assigning fields to tabs**: Set `tab: '<tab_id>'` on a field spec in `fields`.
   - Fields without `tab` render in the top header grid above the tab bar.
   - `_validate_field_tab_references()` verifies that every `spec["tab"]` matches a declared tab `id`. For base pages this runs immediately in `_build_page_definition()`; for extension pages it runs in `_merge_extension_metadata()` after merging parent and extension `tabs` and `field_specs`.
   - Empty tabs (with no visible fields) are omitted by the frontend renderer.
3. **Region-scoped `sequence`**:
   - Each field spec may include an integer `sequence` (default `10`, validated by `_validate_field_spec_sequence()`).
   - `sequence` is scoped **per region**: the header grid sorts its fields by `sequence`, and each tab independently sorts its own fields by `sequence` before running the two-column placement algorithm.
   - `page.fields` preserves raw declaration order so list and kanban views are unaffected by form `sequence`.

### 5. X2many Field Configuration (`widget` and `options.edit`)

Relational `one2many` and `many2many` fields accept rich field specs in `pageDefinition.fields`:

```tsx
fields: [
  'name',
  { name: 'users', widget: 'many2many_badge', options: { edit: 'link' } },
  { name: 'model_access', widget: 'one2many_list', options: { edit: 'full' } },
  { name: 'rule_ids', options: { edit: 'readonly' } },
]
```

- **Widgets (`widget`)**:
  - `'one2many_list'`: Renders related records as a nested table with comodel columns (default for `one2many`).
  - `'many2many_badge'`: Renders related records as badge chips (default for `many2many`).
- **Edit Modes (`options.edit`)**:
  - `'full'` (default when omitted in form edit mode): Editable inline table cells + Add existing + Add row (for `one2many`) + remove.
  - `'link'`: No inline cell editing; users can link/unlink existing records via search (and add rows for `one2many`), displayed as a read-only table or removable badges depending on `widget`.
  - `'readonly'`: Read-only display in form edit mode (note: `field.readonly = True` on the ORM model always forces readonly regardless of `options.edit`).

## Invariants & Gotchas

- **`pageDefinition` must be statically parseable as JSON-like syntax**: `_js_object_literal_to_json()` uses regex substitutions. Do not use imported constants, spread operators (`...`), trailing function calls, or multiline template strings inside `export const pageDefinition = { ... }`.
- **Strict integer check on `sequence`**: Both `_validate_field_spec_sequence()` and `_parse_tabs()` check `type(sequence) is not int` (rejecting floats and booleans).
- **Owner fields on `form` pages**: When `GET /api/pages/` serializes a `form` page for an authenticated user, `_append_owner_fields()` automatically appends `user_id` and `group_id` to `fields` and `field_specs` with eligible ID domains.
- **Kanban fields auto-added to `page.fields`**: When `kanban` is configured on a page, `_build_page_definition()` automatically appends `kanban.groupBy`, `kanban.titleField`, and `kanban.cardFields` to `page.fields` and `page.field_specs` if not already listed.
- **Calendar fields auto-added to `page.fields`**: When `calendar` is configured, `dateStart`, `titleField` (default `name`), and any set `dateStop`, `colorField`, or `allDayField` are appended the same way.

## How to Extend or Modify

- **Adding a new base page**:
  1. Create `alycante/addons/<slug>/views/<MyPage>.tsx` exporting `export const pageDefinition = { id: '...', type: '...', path: '...', model: '...' } as const` and a default React component accepting `AddonPageProps`.
  2. Add `"views/<MyPage>.tsx"` to `"pages"` in `alycante/addons/<slug>/__manifest__.py`.
  3. If adding a new addon root path, run `npm run generate:addons` in `frontend/`.
  4. Upgrade or install the module (`python cli/modules -u <slug>`).
- **Adding a new validated key to `pageDefinition` or field specs**:
  1. Parse and validate the key in `_build_page_definition()` or `_parse_fields_and_specs()` in `alycante/http/pages.py`.
  2. Include it in `PageDefinition.as_dict()` (and `_merge_extension_metadata()` if extensions can contribute to it).
  3. Update `PageDefinition` / `FieldSpec` TypeScript interfaces in `frontend/src/core/types.ts`.
- **See also**: [`./view-inheritance.md`](./view-inheritance.md), [`./kanban-views.md`](./kanban-views.md), [`./calendar-views.md`](./calendar-views.md), [`./list-columns.md`](./list-columns.md), and [`../http-api/routing-and-registries.md`](../http-api/routing-and-registries.md).
