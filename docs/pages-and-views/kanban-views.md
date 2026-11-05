# Kanban Views (`ModelKanbanPage` & `kanbanUtils.ts`)

## Purpose & Scope

Kanban views display model records grouped into vertical board columns by a `Selection` or `Many2One` field and support moving cards across columns via HTML5 drag-and-drop (`PATCH` on the record's detail route). This guide covers declaring kanban configuration in `pageDefinition`, backend validation in `alycante/http/tsx_pages.py` and `pages.py`, and frontend rendering and drag-and-drop state updates in `ModelKanbanPage.tsx`, `KanbanViewTemplate.tsx`, and `kanbanUtils.ts`.

## Key Files & Symbols

- `alycante/http/tsx_pages.py` — `parse_kanban_config(raw, *, page_type, context)`: Validates the `kanban` dict extracted from `pageDefinition`.
- `alycante/http/pages.py` — `_validate_kanban_group_by_field(env, page)`, `_build_page_definition()`: Ensures `kanban.groupBy` references a `Selection` or `Many2One` field on the model and auto-includes kanban fields in `page.fields`.
- `alycante/http/binding.py` — `_register_model_page_route()`, `_has_list_page_for_route()`: Binds `GET/POST /api/<prefix>/` for `kanban` pages unless a `list` page already registered that route.
- `frontend/src/core/ModelKanbanPage.tsx` — `ModelKanbanPage`: Fetches records from `page.api_route`, handles optimistic drag-and-drop updates via `PATCH`, and renders `KanbanViewTemplate`.
- `frontend/src/core/templates/KanbanViewTemplate.tsx` — `KanbanViewTemplate`: Loads related `Many2One` column records, computes columns and grouped rows, and renders `KanbanColumn` and `KanbanCard` components.
- `frontend/src/core/kanbanUtils.ts` — `KANBAN_NO_VALUE`, `KanbanColumnDefinition`, `normalizeGroupValue()`, `matchesKanbanDomain()`, `kanbanColumnsFromRecords()`, `kanbanColumnsFromField()`, `groupRecordsByField()`, `kanbanDragPayload()`, `parseKanbanDragPayload()`, `kanbanPatchValue()`.

## Architecture & Data Flow

### 1. Declaring a Kanban Page & Backend Validation

A kanban page sets `type: 'kanban'` (or adds a `kanban` block to a `type: 'list'` page) in `pageDefinition`:

```tsx
import { ModelKanbanPage } from '@/core/ModelKanbanPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.task.kanban',
  name: 'Tasks Kanban',
  type: 'kanban',
  model: 'project.task',
  path: '/project/tasks/kanban',
  fields: ['name', 'stage_id', 'user_id'],
  kanban: {
    groupBy: 'stage_id',
    titleField: 'name',
    cardFields: ['user_id'],
    groupByDomain: [['is_closed', '=', false]],
  },
} as const

export default function TaskKanban({ page }: AddonPageProps) {
  return <ModelKanbanPage page={page} />
}
```

Backend validation happens in two stages:

1. **Static Schema Validation (`parse_kanban_config` in `alycante/http/tsx_pages.py`)**:
   - If `page_type == "kanban"`, a `kanban` dict is **required** (raises `AlycanteError` if missing).
   - If `kanban` is present on a page whose `type` is not `"list"` or `"kanban"`, raises `AlycanteError`.
   - `groupBy`: Required non-empty string.
   - `titleField`: Optional non-empty string (defaults to `"name"`).
   - `cardFields`: Optional list of non-empty strings (defaults to `[]`).
   - `groupByDomain`: Optional list (e.g. `[["field", "=", value]]`).
   - In `_build_page_definition()` (`alycante/http/pages.py`), `groupBy`, `titleField`, and all `cardFields` are automatically appended to `page.fields` and `page.field_specs` if not already declared.
2. **ORM Field Validation (`_validate_kanban_group_by_field` in `alycante/http/pages.py`)**:
   - Called during `_apply_filtered_page_fields(env, page)` when `env` is present.
   - Verifies that `page.kanban["groupBy"]` exists on `env.registry[page.model]._fields` and is an instance of `Selection` or `Many2One` (`alycante.orm.fields_selection.Selection`, `alycante.orm.fields_relational.Many2One`). Any other field type raises `AlycanteError`.

### 2. Route Binding (`alycante/http/binding.py`)

- `api_route_for_page("kanban", api_prefix)` resolves to `/api/{api_prefix}/` (the same list collection URL as `type: "list"`).
- In `_register_model_page_route()`, if `page.type == "kanban"` and `_has_list_page_for_route(page)` is true (another page with `type == "list"` shares the same `api_route`), route registration is skipped so the kanban page reuses the list page's `ModelListCreateView` endpoint without route collision.
- Note that if a `list` page and a `kanban` page share `/api/{api_prefix}/`, the bound `ModelListCreateView.fields` comes from the `list` page unless the kanban fields are also on the list page (or merged via extensions).

### 3. Column Resolution & Record Grouping (`KanbanViewTemplate.tsx` & `kanbanUtils.ts`)

1. **Column Generation (`kanbanColumnsFromField`)**:
   - **`Many2One` `groupBy` field**: `KanbanViewTemplate` fetches `/api/${apiPrefixFromModel(relatedModel)}/` using `dedupedFetchJson`. It filters the related records client-side via `matchesKanbanDomain(record, groupDomain)` (where `groupDomain` is `kanbanConfig.groupByDomain` or `searchValueDomain({ model: page.model }, groupByFieldMeta)`—note `matchesKanbanDomain` evaluates 3-element `[field, '=', expected]` terms). `kanbanColumnsFromRecords()` sorts related records by `Number(record.sequence ?? 0)` ascending, then alphabetically by `recordDisplayName(record)`, mapping each to `{ value: String(record.id), label }`, and appends a final `{ value: null, label: t('kanban.noValue') }` column.
   - **`Selection` `groupBy` field**: `kanbanColumnsFromField()` maps each `field.selection` option `{ value, label }` in declaration order and appends `{ value: null, label: t('kanban.noValue') }`.
2. **Grouping Rows (`groupRecordsByField` & `normalizeGroupValue`)**:
   - `normalizeGroupValue(value)` returns `null` for `null`, `undefined`, `false`, or `''`; extracts `String(ref.id)` for expanded relational objects/tuples via `parseRelationalRef(value)`; or returns `String(value)`.
   - `groupRecordsByField(rows, groupByField, columns)` initializes a `Map<string | null, ModelRecord[]>` with an empty array for each column's `value`, then buckets each record by `normalizeGroupValue(record[groupByField])`.
3. **Quick Create in a Column**:
   - Clicking the `+` button on a `KanbanColumn` navigates to `createPath` with React Router location state `{ initialValues: { [groupByField]: ... } }` pre-populated with that column's value (converted to `Number` if numeric).

### 4. Drag-and-Drop `PATCH` Flow (`ModelKanbanPage.tsx` & `kanbanUtils.ts`)

1. **Drag Start**: Each `KanbanCard` serializes `kanbanDragPayload(recordId, sourceValue)` (`JSON.stringify({ recordId, sourceValue })`) into `dataTransfer` (`text/plain`).
2. **Drop on Column**: `KanbanColumn.onDrop` parses the payload via `parseKanbanDragPayload()`. If `normalizeGroupValue(payload.sourceValue) !== column.value`, it invokes `onMoveRecord(payload.recordId, column.value)`.
3. **Optimistic Update & `PATCH` (`ModelKanbanPage.handleMoveRecord`)**:
   - Computes the detail endpoint from `detailApiRouteForPage(page)` + `apiRouteForRecord(..., recordId)`.
   - Computes `patchValue = kanbanPatchValue(groupByFieldMeta, targetValue)`:
     - When `targetValue == null` (dropped into the "No value" / unassigned column), returns `false` (the ORM convention for clearing a relational/nullable field).
     - When `groupByFieldMeta?.type === 'many2one'`, converts numeric string `targetValue` to `Number(targetValue)`.
     - Otherwise returns `targetValue` string.
   - Optimistically updates `rows` in state (setting `row[groupByField]` to `null` when `patchValue === false`, else `patchValue`) and sets `movingRecordId`.
   - Sends `PATCH /api/<prefix>/<recordId>/` with body `JSON.stringify({ [groupByField]: patchValue })`.
   - On `200 OK`, replaces the row in state with the server's updated record (which includes expanded relational display names); on error, reverts `rows` to `previousRows` and displays the error banner.

## Invariants & Gotchas

- **`kanban.groupBy` only supports `Selection` and `Many2One`**: `_validate_kanban_group_by_field()` raises `AlycanteError` at view load time if `groupBy` points to a `Char`, `Boolean`, `Integer`, or x2many field.
- **Shared API route between `list` and `kanban` pages**: Because `_register_model_page_route()` skips registering a `kanban` route when a `list` page exists for the same `/api/<prefix>/`, ensure the `list` page's `fields` (or model default fields) include any fields needed by the kanban cards, or declare those fields on the list page as well.
- **Clearing `groupBy` sends `false` in `PATCH`, not `null` in `kanbanPatchValue`**: `kanbanPatchValue(field, null)` returns `false`, while optimistic UI state stores `null` (`patchValue === false ? null : patchValue`). Do not change `kanbanPatchValue` to return `undefined`, or dropping a card onto the unassigned column will become a no-op on the backend.

## How to Extend or Modify

- **Adding a Kanban view to an addon**:
  1. Ensure the target model has a `fields.Selection` or `fields.Many2One` field to group by (if `Many2One`, adding an integer `sequence` field on the comodel controls column ordering).
  2. Create `views/<Model>Kanban.tsx` exporting `pageDefinition` with `type: 'kanban'` and `kanban: { groupBy: '...', titleField: '...', cardFields: [...] }`, rendering `<ModelKanbanPage page={page} />`.
  3. Register the TSX file in `__manifest__.py` `pages[]` and optionally link its `pageDefinition.id` in `views/menus.yaml` or via a `navigate` action in the list page's `actions[]`.
- **Supporting additional operators in `groupByDomain`**:
  - Extend `matchesKanbanDomain()` in `frontend/src/core/kanbanUtils.ts` (currently only `[field, '=', expected]` terms are evaluated client-side).
- **See also**: [`./page-definition.md`](./page-definition.md) and [`../http-api/generic-views-and-endpoints.md`](../http-api/generic-views-and-endpoints.md).
