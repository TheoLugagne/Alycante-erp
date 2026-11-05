# Computed Fields

## Purpose & Scope

This document describes how computed fields (`compute="..."`) and dependency declarations (`@depends`) work in the Alycante ORM (`alycante/orm/compute.py`, `alycante/decorators/depends.py`), including flat and single-hop dotted dependency paths, cycle detection, topological evaluation, database persistence (`store=True`), and cross-model remote recomputation.

## Key Files & Symbols

- `alycante/decorators/_markers.py` — `DEPENDS_FIELDS = "_depends_fields"`.
- `alycante/decorators/depends.py`
  - `depends(*field_names: str)`: Decorator storing a deduplicated tuple of dependency strings on `func._depends_fields`.
  - `get_depends_fields(func) -> tuple[str, ...]`: Reads `getattr(func, "_depends_fields", ())`.
- `alycante/orm/compute.py`
  - `DependsPath(raw, local_field, remote_field, comodel)`: Frozen dataclass representing one parsed `@depends` entry.
  - `RemoteComputeSpec(owner_model, owner_fk, computed_field, compute_method)`: Frozen dataclass registered on a comodel when a dotted dependency (`"partner_id.name"`) targets a field on that comodel.
  - `parse_depends_path(model, path) -> DependsPath`: Validates and splits a flat or single-hop dotted path.
  - `validate_computed_fields(registry: ModelRegistry) -> None`: Runs during `ModelRegistry.resolve_inheritance()` to validate all compute methods, build per-model compute metadata, detect cycles, and populate `_remote_compute_triggers` across comodels.
  - `recompute_fields(recordset, field_names=None) -> None`: Expands transitive computed dependencies, sorts them topologically, and executes compute methods (updating `env.cache`).
  - `persist_stored_computed(recordset, field_names) -> None`: Flushes `store=True` computed field values from `env.cache` to PostgreSQL via `UPDATE`.
  - `recompute_and_persist(recordset, field_names=None) -> None`: Runs `recompute_fields()` followed by `persist_stored_computed()`.
  - `triggered_computed_fields(model, written_field_names) -> set[str]`: Looks up `model._depends_inverse` for `written_field_names` and expands transitive computed dependents.
  - `recompute_remote_triggers(recordset, written_field_names) -> None`: On comodel write, queries owner records referencing `recordset.ids` via `spec.owner_fk` and calls `recompute_and_persist()`.
  - `recompute_onchange_fields(recordset, field_names=None) -> None`: Cache-only recompute wrapper for draft form recordsets (`_draft=True`).
- `alycante/orm/commands.py`
  - `_recompute_stored_after_write(recordset, written_field_names)`, `_recompute_remote_after_comodel_write(recordset, written_field_names)`.

## Architecture & Data Flow

### Field Declaration & Storage Modes

When `compute="method_name"` is passed to `Field.__init__` (`alycante/orm/fields.py`):
- `self.readonly` is unconditionally forced to `True`.
- `self.store` defaults to `False` unless `store=True` is explicitly provided.

| Mode | Declaration | SQL Column | Evaluated On `read()` | Evaluated On `create()` / `write()` | Searchable in Domains |
|------|-------------|------------|-----------------------|-------------------------------------|-----------------------|
| Non-stored | `fields.Float(compute="_compute_total")` | No (`store=False`) | Yes (`recompute_fields`) | No | No |
| Stored | `fields.Float(compute="_compute_total", store=True)` | Yes (`store=True`) | No (reads SQL column directly) | Yes (`recompute_and_persist` when dependencies change) | Yes |

### Dependency Path Parsing (`DependsPath`)

`parse_depends_path(model, path)` supports two forms:
1. **Flat path (`"quantity"`)**:
   - `DependsPath(raw="quantity", local_field="quantity", remote_field=None, comodel=None)`
   - `local_field` must exist in `model._fields`.
2. **Single-hop dotted path (`"partner_id.name"`)**:
   - `DependsPath(raw="partner_id.name", local_field="partner_id", remote_field="name", comodel="res.partner")`
   - `local_field` (`partner_id`) must exist on `model` and have `_type == "many2one"`.
   - `remote_field` (`name`) must exist on the resolved `comodel` (`registry.get(path.comodel)._fields`).
   - Paths with more than one dot (e.g. `"partner_id.country_id.code"`, `len(segments) > 2`) raise `AlycanteError`.

### Compute Graph & Validation (`validate_computed_fields`)

At the end of `ModelRegistry.resolve_inheritance()`, `validate_computed_fields(registry)` populates four attributes on every model class:

| Model Attribute | Type | Contents |
|-----------------|------|----------|
| `_field_computed_by` | `dict[str, str]` | `{computed_field_name: compute_method_name}` |
| `_compute_methods` | `dict[str, Callable]` | `{compute_method_name: unwrapped_function}` |
| `_compute_depends_paths` | `dict[str, list[DependsPath]]` | `{computed_field_name: [DependsPath, ...]}` |
| `_depends_inverse` | `dict[str, set[str]]` | `{local_trigger_field_name: {computed_field_name, ...}}` |
| `_remote_compute_triggers` | `dict[str, list[RemoteComputeSpec]]` | Registered on the **comodel**: `{remote_field_name: [RemoteComputeSpec, ...]}` |

Validation rules enforced by `_validate_compute_method()`, `_validate_depends_paths()`, and `_detect_compute_cycles()`:
- Compute method must exist on the model, be a function, and accept **only** `self` (plus optional `*args`/`**kwargs`). Extra positional/keyword parameters raise `AlycanteError`.
- Compute method must be decorated with `@depends(...)` (non-empty).
- All flat and dotted dependency fields must exist.
- DFS cycle detection (`_detect_compute_cycles`) checks local dependencies between computed fields on the same model and raises `AlycanteError("Cyclic compute dependencies detected...")` if a cycle exists.

### Recompute & Persistence Pipeline

```mermaid
flowchart TD
  subgraph WritePath ["create() / write() in commands.py"]
    W1[Insert / Update SQL row] --> W2["_recompute_stored_after_write(recordset, written_fields)"]
    W2 --> W3["triggered_computed_fields(model, written_fields)"]
    W3 --> W4["recompute_and_persist(recordset, triggered)"]
    W4 --> W5["recompute_fields() -> topological order -> method(recordset)"]
    W5 --> W6["persist_stored_computed() -> UPDATE stored columns"]
    W1 --> W7["_recompute_remote_after_comodel_write(recordset, written_fields)"]
    W7 --> W8["recompute_remote_triggers() -> SELECT id WHERE fk IN (...) -> recompute_and_persist(owners)"]
  end
  subgraph ReadPath ["read() in commands.py"]
    R1[Request includes non-stored computed field] --> R2["recompute_fields(recordset, non_stored_fields)"]
    R2 --> R3[Copy values from env.cache into returned row dicts]
  end
  subgraph OnchangePath ["run_onchange() in onchange.py"]
    O1[After @onchange handlers run on draft] --> O2["recompute_onchange_fields(draft, None)"]
    O2 --> O3[Diff cache before/after -> return patch to frontend]
  end
```

1. **Inside a compute method**:
   - The method receives `self` (a `Recordset`, potentially containing multiple records).
   - Iterate `for record in self:` and assign `record.computed_field = value`.
   - `Recordset.__setattr__` sees `getattr(field, "compute", None)` is truthy (`_field_writes_to_cache_only` returns `True`), converts the value via `field.convert(value)`, and stores it in `env.cache[model_name][record.id][field_name]`.
2. **Transitive expansion & topological sort**:
   - If computed field `B` depends on computed field `A`, `_expand_with_computed_dependencies()` includes `A` and `_topological_compute_order()` (Kahn's indegree algorithm) guarantees `_compute_a` runs before `_compute_b`.
3. **Database flush (`persist_stored_computed`)**:
   - Filters target fields to those with `compute` and `store=True`.
   - For each `record_id` in `recordset._ids`, reads the computed value from `recordset._cache_get(record_id, name)` (skipping `_CACHE_MISS`), serializes via `field.convert_to_column(value)`, and executes:
     `UPDATE "<table>" SET "<field>" = %s, "write_uid" = %s, "write_date" = %s WHERE id = %s`.

## Invariants & Gotchas

- **Compute methods must iterate over `self`**: `recompute_fields()` invokes `method(recordset)` where `recordset` can hold 1 or many records (e.g. during batch `read()` or batch `write()`). Writing `self.amount = ...` without `for rec in self:` will fail with `AlycanteError` from `self.ensure_one()` when `len(self) > 1`.
- **Include the local FK alongside dotted dependencies if needed**: A dotted dependency `@depends("partner_id.name")` registers `partner_id` in `Order._depends_inverse` and `name` in `Partner._remote_compute_triggers`, so both changing `order.partner_id` and writing `partner.name` trigger recomputation.
- **Stored computed fields are only persisted when triggered**: On `read()`, `store=True` computed fields are read directly from their PostgreSQL column without running the compute method. If you change a compute method's formula in code, existing rows keep their stored SQL values until a dependency field is written or a manual `recompute_and_persist()` is run.
- **Multi-hop dotted paths are rejected**: `@depends("a.b.c")` raises `AlycanteError` at `resolve_inheritance()`.

## How to Extend or Modify

- **Add a computed field to a model**:
  ```python
  from alycante.decorators import depends
  from alycante.orm import Model, fields

  class InvoiceLine(Model):
      _name = "billing.invoice.line"

      quantity = fields.Integer(default=1)
      unit_price = fields.Float(default=0.0)
      subtotal = fields.Float(compute="_compute_subtotal", store=True)

      @depends("quantity", "unit_price")
      def _compute_subtotal(self) -> None:
          for line in self:
              line.subtotal = (line.quantity or 0) * (line.unit_price or 0.0)
  ```
- **Force manual recomputation of stored computed fields in a script or migration**:
  ```python
  from alycante.orm.compute import recompute_and_persist

  records = env["billing.invoice.line"].search([])
  recompute_and_persist(records, ["subtotal"])
  env.cr.commit()
  ```
