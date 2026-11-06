# Fields, Relational Widgets & Form State

## Purpose & Scope

The field system in `frontend/src/core/fields/` and form state helpers in `frontend/src/core/` translate ORM field metadata (`/api/models/<model>/fields/`) and page-level `field_specs` into interactive display and edit widgets. This subsystem also manages 2-column and tabbed form layouts, debounced `onchange` updates, relational search/create modals, full-page picker state restoration, and multi-step nested `one2many` / `many2many` persistence.

## Key Files & Symbols

- `frontend/src/core/fields/registry.ts` — `registerFieldWidget(name, Component)` writes into `WIDGET_COMPONENTS`. `resolveFieldComponent(field, widget)` looks up that map **first**, then relational widget prefixes (`many2one*`, `one2one*`, `one2many*`, `many2many*`), then `TYPE_COMPONENTS` by field type (`char`, `text`, `html`, `markdown`, `boolean`, `integer`, `float`, `selection`, `date`, `datetime`, `many2one`, `one2one`, `one2many`, `many2many`), falling back to `CharField`.
- `frontend/src/core/fields/index.ts` — Re-exports `registerFieldWidget` and `resolveFieldComponent` alongside `FieldValue` / `FieldCell`.
- `frontend/src/core/fields/FieldCell.tsx` & `FieldValue.tsx` — `FieldCell`, `FieldValue`, `fieldLabel`: Looks up `FieldMeta` (falling back to `inferFieldMeta()`), merges matching `FieldSpec` (`widget`, `options`, `domain`), downgrades `edit` mode to `detail` when `field.readonly` is true, and renders the resolved widget.
- `frontend/src/core/fields/modes.ts` & `inferFieldMeta.ts` — `FieldDisplayMode` (`'list' | 'detail' | 'edit'`) and heuristic metadata inference when model field metadata is absent.
- `frontend/src/core/fields/parseValues.ts` — `parseRelationalRef`, `parseX2ManyValue`, `parseX2ManyRecord`, `recordDisplayName`, `isRelationalRef`, `isX2ManyValue`: Normalizes raw API payloads (numbers, `{ id, display_name }`, `{ ids, count, records }`) into typed relational structures.
- `frontend/src/core/fields/useModelFields.ts` — `useModelFields(modelName)`: Fetches and caches `GET /api/models/<model>/fields/`, returning `{ fields, fieldsByName, formTriggers }`.
- `frontend/src/core/fields/Many2One.tsx`, `One2One.tsx`, `Selection.tsx`, `One2Many.tsx`, `Many2Many.tsx` — Core relational and selection field widgets. `SelectionField` list/detail renders `<span class="field-selection field-selection--${key}" data-selection={key}>`; edit mode stays a `<select class="field-input field-input--selection">`.
- `frontend/src/core/fields/relational/RelationalPicker.tsx` & `RelationalCreateModal.tsx` — `RelationalPicker`, `RelationalCreateModal`: Renders the picker trigger button, opens `<Search>` modal to pick existing records, and opens `<RelationalCreateModal>` (or navigates to create page with `PickerReturnState`) to create new related records.
- `frontend/src/core/fields/relational/X2ManyFieldView.tsx` & `X2ManyEditable.tsx` — `X2ManyFieldView`, `X2ManyEditable`: Dispatches between readonly/detail views (`X2ManyRecordsTable` or `X2ManyBadges`) and editable views (`full` inline cell editing + "Add row" / "Add existing", or `link` add/remove only).
- `frontend/src/core/fields/relational/X2ManyRecordsTable.tsx` & `X2ManyBadges.tsx` — Table and chip badge renderers for x2many collections, supporting sortable/configurable columns (`useListColumns`), client-side domain filtering (`DomainSearchButton`), and `+N` overflow modal.
- `frontend/src/core/fields/relational/useX2ManyRecords.ts` & `useX2ManyRows.ts` — `useX2ManyRecords` (calls `POST /api/models/<model>/name_get/` for badge labels) and `useX2ManyRows` (calls `POST /api/models/<model>/read/` for table columns, merging negative-ID draft rows).
- `frontend/src/core/fields/relational/resolveX2ManyEditMode.ts`, `resolveX2ManyDisplayMode.ts`, `resolveX2ManyColumns.ts`, `x2manyRecordUtils.ts` — Resolution rules for x2many edit mode (`full` | `link` | `readonly`), display mode (`list` | `badge`), visible comodel columns (filtering out inverse `many2one` back-references to the parent model), and negative temporary row IDs (`-1`, `-2`, …).
- `frontend/src/core/formLayout.ts` — `layoutFormRegions()`, `layoutFormFields()`: Splits fields into header and declared `tabs`, sorts by `sequence` (default `10`), and packs fields into a 2-column grid (`left`, `right`, `full`).
- `frontend/src/core/formValues.ts` — `serializeRecordPayload`, `serializeOnchangePayload`, `applyFormUpdates`, `validateFormRecord`, `isFormChanged`, `applyX2ManyRowFieldChange`, `mergeNestedDomainContext`, `resolvePickerRestoreState`: Form serialization, validation, dirty-checking, onchange patching, and picker navigation state restoration.
- `frontend/src/core/x2manySave.ts` — `saveNestedX2ManyRecords()`: Persists new and modified `one2many` rows to the comodel API before or after saving the parent record.

## Architecture & Data Flow

### 1. Field Resolution & Display Modes
1. `FieldCell` receives `fieldName`, `value`, `mode` (`'list' | 'detail' | 'edit'`), `fieldsByName`, and `fieldSpecs`.
2. It extracts `spec = fieldSpecs?.find(s => s.name === fieldName)` and passes `widget`, `options`, and `domain` to `FieldValue`.
3. `FieldValue` calls `resolveFieldComponent(field, widget)`. Lookup order: named `WIDGET_COMPONENTS[widget]` (from `registerFieldWidget`), then relational prefix (`widget.startsWith('many2one'|'one2one'|'one2many'|'many2many')`), then `TYPE_COMPONENTS[field.type]` (default `CharField`). If `mode === 'edit'` and `field.readonly === true`, `FieldValue` forces `effectiveMode = 'detail'` and omits `onChange`.
4. Addons register named widgets at module load. Budget does this in `alycante/addons/budget/views/budgetUi.tsx` (`registerBudgetWidgets()` → `budget_signed`, `budget_progress`); list pages side-effect-import `./budgetUi` so the widgets exist in that lazy chunk. See [`../addon-budget/budget-addon.md`](../addon-budget/budget-addon.md).
5. `SelectionField` in list/detail uses the selection **value** as `key` (`String(value)`), not the translated label, for `className` / `data-selection`. Empty values render `field-empty`. Edit mode is unchanged (`<select>`).

### 2. Form Grid & Tab Layout (`formLayout.ts`)
1. `ModelFormFields` maps configured field names and `page.field_specs` into `FormRegionInput` items (`name`, `pos`, `fieldType`, `widget`, `tab`, `sequence`).
2. `layoutFormRegions(fields, page.tabs)` separates fields without a valid `tab` into `header` and groups tabbed fields by `tab.id`. Empty tabs are omitted.
3. Within each region, fields are sorted by `sequence` (default `10`, ties broken by declaration order) and passed to `layoutFormFields()`:
   - Any field with `pos: 'full'` or any relational list (`one2many` or `many2many` whose edit display mode is `'list'`) spans both columns (`column: 'full'`) on its own row.
   - Explicit `pos: 'left'` or `pos: 'right'` claims that column on the current row (or advances to a new row if already taken).
   - Automatic fields (`pos` omitted) fill `left` then `right` and never backfill a hole left earlier by an explicit `right`.

### 3. Relational Pickers & Create Modal / Navigation Flow
1. In `edit` mode, `Many2OneField` and `One2OneField` render `RelationalPicker`.
2. Clicking the trigger opens `<Search multi={false}>` filtered by `domain` and `domainContext`.
3. Clicking **Create new** inside `<Search>` checks `createInModal` (default `true`, disabled via `options: { create_in_modal: false }`) and `options.no_create`:
   - **Modal flow**: Opens `<RelationalCreateModal>`, which renders `<ModelFormShell recordIdOverride="new">` inside a `<Modal>`. Saving calls `commitSelection(savedRecordToRelationalRef(saved, page))`.
   - **Extend / Full-page flow**: Clicking the expand button (`⤢`) in `RelationalCreateModal` (or creating when `createInModal === false`) navigates to `createPath` with React Router `state: PickerCreateNavigationState` (`returnTo`, `pickerReturn`, `parentFormDraft`, `initialValues`).
   - When the full-page create form saves or cancels, `ModelFormPage` navigates back to `returnTo` with `PickerRestoreState`, and `resolvePickerRestoreState()` restores the unsaved parent draft plus the newly created selection (even for a nested `many2one` cell inside an `x2many` row via `PickerReturnTarget.nestedFieldName` and `x2ManyRecordId`).

### 4. X2Many Display, Inline Editing & Persistence (`x2manySave.ts`)
- **Display & Edit Modes**:
  - `resolveX2ManyDisplayMode()`: `*_list` → `'list'`; `*_badge` → `'badge'`; in `'list'` view mode → `'badge'`; otherwise `one2many` defaults to `'list'` and `many2many` defaults to `'badge'`.
  - `resolveX2ManyEditMode()`: Returns `'readonly'` if `field.readonly`, `!onChange`, or `mode !== 'edit'`. Otherwise uses `options.edit` (`'full'` | `'link'` | `'readonly'`, defaulting to `'full'`).
- **Inline Editing (`X2ManyEditable`)**:
  - Clicking **Add row** (`one2many` only) allocates a negative temporary ID via `nextTempX2ManyRecordId()` (`-1`, `-2`, …), pre-fills defaults (`user_id`, inverse parent `many2one`), and appends the draft to `value.records`.
  - Editing a cell calls `applyX2ManyRowFieldChange()` on the parent form draft so `isFormChanged()` detects nested `one2many` modifications.
- **Saving (`saveNestedX2ManyRecords`)**:
  - **On Edit (`!isCreate`)**: Runs *before* `PATCH` on the parent record. Creates new rows (`id < 0`) via `createModelRecord()` (setting `inverseFieldName = parentRecordId`), patches modified existing `one2many` rows via `patchModelRecord()`, and updates `values[fieldName].ids` so the subsequent parent `PATCH` links the final IDs.
  - **On Create (`isCreate`)**: Parent `POST` runs first to obtain `created.id`, then `saveNestedX2ManyRecords()` creates/patches nested rows with `parentRecordId = created.id`, followed by a follow-up parent `PATCH` if new comodel IDs need linking.

## Invariants & Gotchas

- **Named widgets beat relational prefixes**: `WIDGET_COMPONENTS[widget]` is consulted before `widget.startsWith('many2one'|'one2one'|…)`. A registered name such as `budget_signed` will never fall through to `FloatField` via type fallback. Unregistered names still follow prefix then type.
- **Addon widgets must load with the page chunk**: `registerFieldWidget` only fills the in-memory map. Budget list pages `import './budgetUi'` so `registerBudgetWidgets()` runs before `ModelListPage` renders those cells. Importing `registerFieldWidget` from `@/core/fields` (re-exported in `index.ts`) is the public API; do not mutate `TYPE_COMPONENTS` from an addon.
- **`SelectionField` `data-selection` is the option value**: list/detail use `String(value)` for both `field-selection--${key}` and `data-selection`. Styling kind chips (`.field-selection--expense|income|transfer`) lives in addon CSS (`styles/budget.css`), not in `Selection.tsx`. Edit mode stays a plain `<select>`.
- **Negative IDs are unsaved drafts**: `isNewX2ManyRecordId(id)` checks `id < 0`. Never send negative IDs to backend endpoints (`persistedX2ManyIds()` and `serializeFieldValue()` strip `id <= 0`).
- **Readonly fields in `onchange`**: `applyFormUpdates()` rejects updates to non-computed `readonly` fields with `validation.readonlyOnchange`. Computed readonly fields (`field.compute` truthy) are allowed to update via `onchange`.
- **Inverse column hiding**: `resolveX2ManyColumns()` automatically hides any `many2one` column on the comodel whose `related_model` matches `parentModelName` so embedded tables don't redundantly repeat the parent reference.

## How to Extend or Modify

- **Adding a new field widget**:
  1. Create the widget component accepting `FieldSnippetProps`. Core types live in `frontend/src/core/fields/<MyWidget>.tsx`. Addon-specific named widgets (e.g. budget `SignedAmountField`) can live next to the addon views.
  2. **New ORM field type**: add the component to `TYPE_COMPONENTS` in `frontend/src/core/fields/registry.ts`. **Named `widget` string** (including addon widgets): call `registerFieldWidget(name, Component)` so `WIDGET_COMPONENTS` wins **before** relational prefix matching. Do not add a one-off `if (widget === '…')` branch in `resolveFieldComponent()`.
  3. For addon widgets, invoke `registerFieldWidget` from a module that list/form pages import (budget: `registerBudgetWidgets()` at the bottom of `views/budgetUi.tsx`, plus `import './budgetUi'` on each list that declares the widget).
  4. Update `serializeFieldValue()`, `normalizeFormValue()`, and `isEmptyFormValue()` in `frontend/src/core/formValues.ts` if the value shape requires custom serialization or validation. Cover list/detail markup in `frontend/tests/core/fields/FieldValue.test.tsx` (`data-selection`, named widgets).
- **Configuring x2many or form layout in an addon view**:
  Declare field specs in `pageDefinition.fields`:
  ```ts
  { name: 'task_ids', widget: 'one2many_list', options: { edit: 'full' }, tab: 'tasks', sequence: 10 }
  ```
