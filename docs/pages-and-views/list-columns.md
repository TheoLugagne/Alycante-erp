# List Columns & Table Layout (`listColumns`)

## Purpose & Scope

Model list pages (`type: 'list'`) allow users to toggle column visibility (including stored model fields not originally declared in `pageDefinition.fields`), drag-and-drop column headers to reorder columns, and sort rows client-side by clicking column headers. Column layout state is persisted in the `core.page.list.column` model via `GET/PUT /api/pages/<page_id>/columns/` and managed on the frontend by the `frontend/src/core/listColumns/` module.

## Key Files & Symbols

- `alycante/addons/core/models/__init__.py` — `CorePageListColumn` (`_name = "core.page.list.column"`, `_table = "core_page_list_column"`), `_validate_unique_pair()`.
- `alycante/modules/metadata_sync.py` — `_sync_list_page_columns()`, `_declared_list_field_names()`, `_unlink_list_columns()`.
- `alycante/http/views.py` — `PageListColumnsView`, `_read_page_columns()`, `_replace_page_columns()`, `_parse_column_payload()`, `_is_user_column_field()`, `_fields_query_names()`, `_list_read_field_names()`.
- `alycante/addons/core/controllers/health.py` — `CorePageColumnsView` (`@route("pages/<str:page_id>/columns/", methods=("GET", "PUT"))`).
- `frontend/src/core/listColumns/layout.ts` — `ListSort`, `ColumnPanelField`, `listRouteWithFields()`, `synthesizeColumns()`, `visibleColumnNames()`, `isColumnVisible()`, `buildPanelFields()`, `withColumnVisibility()`, `reorderVisibleColumns()`, `sortRecords()`.
- `frontend/src/core/listColumns/useListColumns.ts` — `useListColumns()`.
- `frontend/src/core/listColumns/ListColumnSettings.tsx` — `ListColumnSettings`: Gear popover button with checkboxes for toggling columns.
- `frontend/src/core/listColumns/SortableColumnHeader.tsx` — `SortableColumnHeader`, `sortAria()`: `<th>` component supporting click/keyboard sorting (`▲`/`▼`) and HTML5 drag-and-drop column reordering.

## Architecture & Data Flow

### 1. Backend Model & Sync (`core.page.list.column`)

`CorePageListColumn` (`alycante/addons/core/models/__init__.py`) stores one row per configured column on a list page:

- `page_id`: `Many2One("core.page", required=True, ondelete="cascade", index=True)`
- `field_name`: `Char(required=True)`
- `is_hidden`: `Boolean(default=False)`
- `sequence`: `Integer(default=0)`
- `from_definition`: `Boolean(default=False)` — `True` if `field_name` is declared in `pageDefinition.fields`; `False` if added from optional model fields via the column settings panel.
- Ownership columns (`user_id`, `group_id`): Inherited from the ORM ownership system, but explicitly written as `user_id=None, group_id=None` by `_sync_list_page_columns()` and `_replace_page_columns()` so the column layout is shared across users rather than owned by a single user.
- Uniqueness constraint: `CorePageListColumn._validate_unique_pair()` enforces uniqueness on `(page_id, field_name)` during `create()` and `_on_write()`.

During `sync_pages_and_menus()` (`alycante/modules/metadata_sync.py`), `_sync_list_page_columns(env, page, page_db_id)` seeds missing `from_definition=True` rows in declaration order (`sequence = index`), preserves `sequence` and `is_hidden` on existing rows, promotes user-added rows to `from_definition=True` if later added to `pageDefinition.fields`, and unlinks removed `from_definition=True` rows while keeping user-added (`from_definition=False`) rows.

### 2. Column Persistence API (`PageListColumnsView`)

Mounted at `GET /api/pages/<str:page_id>/columns/` and `PUT /api/pages/<str:page_id>/columns/` (note: frontend `api.ts` calls `/api/pages/${encodeURIComponent(pageId)}/columns/`):

1. **Validation (`_list_page` & `_require_page_read`)**:
   - Looks up `page_id` in `page_registry` (`404` if missing).
   - Requires `page.type == "list"` and `bool(page.model)` (`400` otherwise).
   - Verifies `check_access(env, page.model, "read")` (`403` if denied).
2. **`GET`**:
   - Queries `env.sudo()["core.page.list.column"].search([("page_id", "=", page_record.id)], order="sequence asc, id asc")` and returns `[{"id", "field_name", "is_hidden", "sequence", "from_definition"}]`.
3. **`PUT` (`_replace_page_columns`)**:
   - Expects a JSON list of `{"field_name": str, "is_hidden": bool, "sequence": int}`.
   - Checks each field against `declared = set(page.fields)`. If `field_name` is not in `declared`, verifies `_is_user_column_field(model_cls, field_name)`: the field must exist on `model_cls._fields`, have `field.store == True`, `field_name != "id"`, and `field._type != "one2many"`.
   - Unlinks any existing `core.page.list.column` rows for the page not present in the new payload, updates existing rows, and creates new rows with `user_id=None, group_id=None`.

### 3. Frontend State & Layout Calculation (`frontend/src/core/listColumns/`)

1. **`useListColumns(pageId, modelName, fallbackFields)`**:
   - Fetches saved column rows via `fetchListColumns(pageId)` on mount and introspection metadata via `useModelFields(modelName)`.
   - Computes `visibleColumns = visibleColumnNames(records, fallback)` and `panelFields = buildPanelFields(modelFields, fallback, records)`.
   - Optimistically updates `records` on `toggleField(fieldName, visible)` and `moveColumn(source, target)` and persists the full array via `saveListColumns(pageId, ...)` (using a monotonic `saveIdRef` counter to ignore out-of-order responses and roll back on error).
2. **Layout Helpers (`layout.ts`)**:
   - `synthesizeColumns(fallback)`: When `records` is null/empty, synthesizes default `ListColumnRecord[]` from `page.fields` with `is_hidden: false`, `sequence: (index + 1) * 10`, `from_definition: true`.
   - `visibleColumnNames(records, fallback)`: Filters `!record.is_hidden`, sorts by `(sequence, field_name)`, and returns field names (or `fallback` if `records` is empty).
   - `buildPanelFields(modelFields, fallback, records)`: Lists `fallback` fields first in declaration order, followed by optional model fields (`field.store && field.name !== 'id' && field.type !== 'one2many'`) sorted alphabetically by translated label.
   - `withColumnVisibility(records, fallback, fieldName, visible)`: Toggles `is_hidden` on an existing row or appends a new row at `maxSequence + 10`.
   - `reorderVisibleColumns(records, fallback, source, target)`: Moves `source` to `target`'s index among visible columns and reassigns `sequence = (index + 1) * 10` on visible columns followed by hidden columns.
   - `listRouteWithFields(apiRoute, pageFields, visible)`: Computes any visible columns not in `pageFields` (`extras`) and appends `?fields=col1,col2` to `apiRoute`. On the backend, `ModelListCreateView.get()` parses `?fields=` via `_fields_query_names(request)` and includes those extra model fields in `records.read(...)`.
3. **Client-Side Sorting (`sortRecords` & `SortableColumnHeader`)**:
   - `toggleSort(field)` cycles `asc` → `desc` when clicking the same column header (`SortableColumnHeader`), or starts at `asc` for a new field.
   - `sortRecords(rows, sort)` sorts a copy of `rows`: empty values (`null`, `undefined`, `''`, `NaN`, empty array) always sort **last** regardless of `asc`/`desc` direction; booleans and numbers compare numerically; strings, arrays of display items, and relational objects (`display_name`) compare via `localeCompare(..., { numeric: true, sensitivity: 'base' })`, with `record.id` as tie-breaker.

## Invariants & Gotchas

- **`id` and `one2many` fields cannot be list columns**: Both backend `_is_user_column_field()` and frontend `isOptionalColumnField()` exclude `id`, non-stored fields (`store: false`), and `one2many` fields ( note: stored `many2many` fields *are* allowed).
- **Extra columns require `listRouteWithFields()`**: Because a bound `ModelListCreateView` only reads `self.fields` (`page.fields`) by default, `ModelListPage` must pass `visibleColumns` through `listRouteWithFields(page.api_route, page.fields, visibleColumns)` before fetching rows, or extra user-enabled columns will be `undefined` in the response.
- **Empty values always sort last**: In `sortRecords()`, the empty-value check returns `comparePrepared(leftValue, rightValue)` **before** multiplying by `direction`, so empty cells remain at the bottom of the table in both ascending and descending sorts.

## How to Extend or Modify

- **Changing which field types can be added as optional list columns**:
  - Update both `_is_user_column_field()` in `alycante/http/views.py` and `isOptionalColumnField()` in `frontend/src/core/listColumns/layout.ts` so frontend checkbox options and backend `PUT` validation stay aligned.
- **See also**: [`./page-metadata-sync.md`](./page-metadata-sync.md), [`./page-definition.md`](./page-definition.md), and [`../http-api/generic-views-and-endpoints.md`](../http-api/generic-views-and-endpoints.md).
