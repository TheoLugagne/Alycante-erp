# Form Onchange (`@onchange`)

## Purpose & Scope

This document explains how reactive form field handlers (`@onchange`) and draft recordsets work in `alycante/orm/onchange.py`, `alycante/decorators/onchange.py`, `alycante/http/metadata.py`, and `alycante/http/views.py`. When a user edits a trigger field in a frontend form, the SPA calls `POST /api/models/<model_name>/onchange/`, which executes `@onchange` handlers and recomputes `@depends` fields in memory without touching PostgreSQL.

## Key Files & Symbols

- `alycante/decorators/_markers.py` — `ONCHANGE_FIELDS = "_onchange_fields"`.
- `alycante/decorators/onchange.py`
  - `onchange(*field_names: str)`: Decorator storing trigger field names on `func._onchange_fields`.
  - `get_onchange_fields(func) -> tuple[str, ...]`: Reads `getattr(func, "_onchange_fields", ())`.
- `alycante/orm/onchange.py`
  - `DRAFT_NEW_ID = -1`: Synthetic record ID used for unsaved (`create`) draft recordsets.
  - `_validate_onchange_method(model, method_name)`: Validates method signature (`self` only) and ensures all trigger fields exist in `model._fields`.
  - `validate_onchange_handlers(registry: ModelRegistry) -> None`: Runs at the end of `ModelRegistry.resolve_inheritance()` to populate `model._onchange_triggers` (`dict[str, list[str]]`) and `model._onchange_methods` (`dict[str, Callable]`).
  - `build_onchange_draft(env, model, values, *, record_id=None) -> Recordset`: Creates a `Recordset(..., draft=True)`, preloads existing DB columns when editing an existing record (`record_id >= 0`), and overlays form `values` into `env.cache`.
  - `run_onchange(env, model_name, field_name, values, *, record_id=None) -> dict[str, Any]`: Runs handlers for `field_name`, recomputes all computed fields on the draft, diffs the cache, guards against readonly mutations, and returns the `patch` dict.
  - `_cache_diff(before, after) -> dict[str, Any]`: Computes changed field values in the draft cache.
  - `_guard_readonly_patch(model, patch) -> None`: Raises `AlycanteError` if a non-computed `readonly=True` field was modified in `patch`.
- `alycante/http/metadata.py`
  - `introspect_model_form_triggers(model_cls) -> dict[str, list[str]]`: Returns `{"onchange": sorted(onchange_triggers), "compute": sorted(depends_inverse)}` included in `GET /api/models/<model_name>/fields/`.
- `alycante/http/views.py`
  - `ModelOnchangeView`: Handles `POST /api/models/<model_name>/onchange/`.

## Architecture & Data Flow

### Registration & Metadata Introspection

1. **Method decoration**: On a `Model` class, decorate an instance method accepting only `self` with `@onchange("field_a", "field_b")`.
2. **Validation (`validate_onchange_handlers`)**: During `ModelRegistry.resolve_inheritance()`, `_build_model_onchange_metadata(model)` inspects `vars(model)`:
   - Verifies each `@onchange` method is a function taking only `self` (extra parameters raise `AlycanteError`).
   - Verifies every trigger field name exists in `model._fields` (unknown fields raise `AlycanteError`).
   - Populates `model._onchange_triggers = {field_name: [method_name, ...]}` and `model._onchange_methods = {method_name: func}`.
3. **Frontend discovery (`introspect_model_form_triggers`)**: When a form mounts, the frontend fetches `GET /api/models/<model_name>/fields/`. The response includes:
   ```json
   {
     "fields": [...],
     "form_triggers": {
       "onchange": ["quantity", "unit_price"],
       "compute": ["partner_id", "quantity", "unit_price"]
     }
   }
   ```
   Whenever the user edits any field listed in either `form_triggers.onchange` or `form_triggers.compute`, the frontend posts to `/api/models/<model_name>/onchange/`.

### Execution Flow (`run_onchange`)

```mermaid
sequenceDiagram
  participant SPA as React ModelFormPage
  participant View as ModelOnchangeView
  participant Engine as alycante/orm/onchange.py
  participant Compute as alycante/orm/compute.py

  SPA->>View: POST /api/models/<model>/onchange/ {field, values, record_id?}
  View->>Engine: check_access("read") -> run_onchange(env, model_name, field, values, record_id)
  Engine->>Engine: build_onchange_draft() (id=-1 or record_id, draft=True)
  opt record_id is provided and exists()
    Engine->>Engine: draft.read(stored_fields) into env.cache
  end
  Engine->>Engine: draft._cache_update(draft_id, values)
  Engine->>Engine: before = _snapshot_record_cache()
  loop method_name in model._onchange_triggers.get(field, ())
    Engine->>Engine: getattr(model, method_name)(draft)
  end
  Engine->>Compute: recompute_onchange_fields(draft, None)
  Engine->>Engine: after = _snapshot_record_cache()
  Engine->>Engine: patch = _cache_diff(before, after) (drop "id")
  Engine->>Engine: _guard_readonly_patch(model, patch)
  Engine-->>View: patch dict
  View-->>SPA: 200 OK {"values": patch}
```

Step-by-step inside `run_onchange(env, model_name, field_name, values, *, record_id=None)`:
1. **Validate trigger field**: Confirms `field_name in model._fields` (raises `AlycanteError` if unknown).
2. **Build draft recordset (`build_onchange_draft`)**:
   - If `record_id is None or record_id < 0` (create form), constructs `Recordset(env, model, (DRAFT_NEW_ID,), draft=True)` where `DRAFT_NEW_ID = -1`.
   - If `record_id >= 0` (edit form), constructs `Recordset(env, model, (record_id,), draft=True)`. If `draft.exists()` is truthy, calls `draft.read(_stored_field_names(model))` so unmodified DB fields are populated in `env.cache`.
   - Overlays the incoming form `values` into `env.cache` via `draft._cache_update(draft_id, values)`.
3. **Snapshot before**: Copies `env.cache[model_name][draft_id]` into `before`.
4. **Run `@onchange` handlers**: Iterates `model._onchange_triggers.get(field_name, ())` and calls each handler with `draft`. Because `draft._draft` is `True`, `Recordset.__setattr__` (`_field_writes_to_cache_only`) writes all field assignments (`draft.other_field = ...`) strictly to `env.cache`.
5. **Recompute computed fields**: Calls `recompute_onchange_fields(draft, None)`, which runs `recompute_fields(draft, None)` across all computed fields on the model in topological order—even if the model has no `@onchange` handler for `field_name` (so editing a `@depends` dependency in a form live-updates computed fields).
6. **Compute diff & guard readonly**:
   - `patch = _cache_diff(before, after)` collects only fields whose cached value changed after step 3, and removes `"id"`.
   - `_guard_readonly_patch(model, patch)` checks every field in `patch`: if `field.readonly` is `True` and `not _is_computed_field(field)`, it raises `AlycanteError("Cannot update readonly field '<name>' via onchange.")`. Computed fields (`compute="..."`) are allowed in `patch` even though they are `readonly=True`.

## Invariants & Gotchas

- **Never call `self.write()` or `self.create()` on the draft recordset inside an `@onchange` handler**: Assign attributes directly (`for rec in self: rec.field = val`). Calling `self.write()` would execute SQL against `id = -1` or prematurely commit changes to an existing record.
- **Assigning to a non-computed `readonly=True` field inside `@onchange` raises `AlycanteError`**: If a field should be dynamically calculated and non-editable by the user, declare it as a computed field (`compute="..."` with `@depends(...)`) rather than modifying a plain `readonly=True` field in `@onchange`.
- **Methods on extension classes**: Because `_build_model_onchange_metadata(model)` inspects `vars(model)` **after** `merge_extension_methods()` has copied extension methods onto `base.__dict__`, `@onchange` handlers defined on `_inherit` extension classes are automatically registered on the target model.

## How to Extend or Modify

- **Add an `@onchange` handler to a model**:
  ```python
  from alycante.decorators import onchange
  from alycante.orm import Model, fields

  class Task(Model):
      _name = "project.task"

      project_id = fields.Many2One("project.project")
      milestone_id = fields.Many2One("project.milestone")

      @onchange("project_id")
      def _onchange_project_id(self) -> None:
          for task in self:
              # Clear milestone when project changes
              task.milestone_id = None
  ```
