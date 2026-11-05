# Relational Fields

## Purpose & Scope

This document explains how relational fields (`Many2One`, `One2One`, `One2Many`, `Many2Many`) are declared, validated, stored in PostgreSQL, expanded on `read()`, and mutated via `Command` tuples in `alycante/orm/fields_relational.py` and `alycante/orm/commands.py`.

## Key Files & Symbols

- `alycante/orm/fields_relational.py`
  - `_RelationalField(model, *, ondelete="restrict", **kwargs)`: Base class for all relational descriptors.
  - `Many2One(model, *, ondelete="restrict", **kwargs)`: Foreign key descriptor (`_type = "many2one"`, `_python_type = int`).
  - `One2One(model, *, ondelete="restrict", **kwargs)`: 1-to-1 foreign key descriptor (`_type = "one2one"`, `_python_type = int`).
  - `One2Many(model, *, inverse, **kwargs)`: Virtual inverse collection over a comodel `Many2One` (`_type = "one2many"`, `_python_type = list[int]`).
  - `Many2Many(model, *, relation=None, column1=None, column2=None, **kwargs)`: Virtual collection backed by a SQL junction table (`_type = "many2many"`, `_python_type = list[int]`).
  - `RelationTableSpec(table, column1, column2, owner_table, comodel_table)`: Frozen dataclass describing a `Many2Many` association table.
  - `relation_table_spec(field: Many2Many, owner_model: type[Model]) -> RelationTableSpec`: Computes the effective table and column names for a `Many2Many` field.
  - `validate_relational_fields(registry: ModelRegistry) -> None`: Runs at the end of `ModelRegistry.resolve_inheritance()` to unify reciprocal `Many2Many` pairs, validate `One2Many.inverse`, and verify SQL identifier uniqueness.
- `alycante/orm/commands.py`
  - `Command`: `IntEnum` (`CREATE=1`, `UPDATE=2`, `DELETE=3`, `UNLINK=4`, `LINK=5`, `CLEAR=6`, `SET=7`) with factory classmethods.
  - `_load_x2many_values()`, `_expand_relational_values()`, `_apply_x2many_writes()`, `_write_one2many_links()`, `_write_many2many_links()`.
- `alycante/orm/tables.py`
  - `TableManager.init_relation_table(spec, cr)`, `TableManager._collect_relation_specs(registry)`.

## Architecture & Data Flow

### Storage Model Overview

| Field Type | Column on Owner Table | Where Link Data Lives | `ondelete` Options |
|------------|-----------------------|-----------------------|--------------------|
| `Many2One` | `INTEGER REFERENCES "<target_table>"(id) ON DELETE <CLAUSE>` | FK column on owner table | `"restrict"` (default), `"cascade"`, `"set null"` |
| `One2One` | `INTEGER REFERENCES "<target_table>"(id) ON DELETE <CLAUSE>` | FK column on owner table | `"restrict"` (default), `"cascade"`, `"set null"` |
| `One2Many` | None (`_NON_COLUMN_FIELD_TYPES`) | Comodel rows where `comodel.<inverse> = owner.id` | Governed by the comodel's `Many2One` |
| `Many2Many` | None (`_NON_COLUMN_FIELD_TYPES`) | Junction table with `(column1, column2)` FKs (`ON DELETE CASCADE`) | Always `ON DELETE CASCADE` on junction FKs |

### `Many2One` and `One2One`

- `Many2One` and `One2One` normalize write inputs via `_relational_id(value)`:
  - `None`, `False`, or `""` -> `None`
  - `{"id": 5, "display_name": "..."}` -> `5`
  - `Recordset` instance -> `recordset.ids[0]` (or `None` if empty)
  - `int` / numeric string -> `int(value)`
- `Many2One` owns the SQL column and never takes an `inverse` parameter.

### `One2Many` & `inverse` Validation

`One2Many` is strictly a virtual projection over an existing `Many2One` on the comodel:
```python
class Project(Model):
    _name = "project.project"
    task_ids = fields.One2Many("project.task", inverse="project_id")

class Task(Model):
    _name = "project.task"
    project_id = fields.Many2One("project.project", ondelete="cascade")
```
- The keyword argument `inverse: str` is mandatory in `One2Many.__init__`.
- During `resolve_inheritance()`, `_validate_one2many()` checks that:
  1. The comodel exists in `registry`.
  2. `comodel._fields[field.inverse]` exists.
  3. The inverse field has `_type == "many2one"`.
  4. The inverse field's target model equals `owner_model._name`.
  Violating any of these raises `AlycanteError`.

### `Many2Many` Junction Table Unification (`RelationTableSpec`)

`Many2Many` links live in a dedicated association table created by `TableManager.init_relation_table()`:
```sql
CREATE TABLE IF NOT EXISTS "<spec.table>" (
    "<spec.column1>" INTEGER NOT NULL REFERENCES "<spec.owner_table>"(id) ON DELETE CASCADE,
    "<spec.column2>" INTEGER NOT NULL REFERENCES "<spec.comodel_table>"(id) ON DELETE CASCADE,
    UNIQUE ("<spec.column1>", "<spec.column2>")
)
```
Both `column1` and `column2` also receive `{table}_{column}_index` B-tree indexes.

Column prefix derivation (`_table_singular_prefix(table)`):
- Strips the addon prefix (`core_users` -> `users`, `core_groups` -> `groups`).
- Strips a trailing `"s"` if the stem is a single word not ending in `"ss"` (`users` -> `user`, `groups` -> `group`, `status` -> `status`).
- Appends `"_id"` (`user_id`, `group_id`).

During `validate_relational_fields(registry)`, `_resolve_reciprocal_many2many()` inspects all `(owner_model, comodel)` pairs:
1. **One-sided `Many2Many`** (only one model declares a `Many2Many` to the other, or explicit `relation=` is given):
   - Table defaults to `{owner_table}_{field_name}_rel` (e.g. `project_task_tag_ids_rel`).
   - `column1` = `{owner_singular}_id`, `column2` = `{comodel_singular}_id`.
2. **Reciprocal `Many2Many` pair** (Model A has exactly one `Many2Many` to Model B, and Model B has exactly one `Many2Many` to Model A, e.g. `core.groups.users` and `core.users.groups`):
   - `_unify_reciprocal_many2many_pair()` unifies both fields onto a single canonical table `{min(table_a, table_b)}_{max(table_a, table_b)}_rel` (e.g. `core_groups_core_users_rel`).
   - On Model A (`core.groups`), `column1 = "group_id"` and `column2 = "user_id"`.
   - On Model B (`core.users`), `column1 = "user_id"` and `column2 = "group_id"`.
   - If both sides specify different explicit `relation=` names, `AlycanteError` is raised.
3. **Disambiguation**:
   - If two models have **more than one** `Many2Many` between them, or a model has multiple self-referential `Many2Many` fields, `AlycanteError` is raised unless explicit `relation=`, `column1=`, and `column2=` are provided on each field.
   - Duplicate `(table, column1, column2)` specs across the registry also raise `AlycanteError`.

### Read Expansion (`_load_x2many_values` & `_expand_relational_values`)

When `read(fields, expand_relational=...)` runs in `alycante/orm/commands.py`:
1. `_load_x2many_values()` batch-fetches linked IDs for all parent rows in a single query per x2many field:
   - `One2Many`: `SELECT id, "<inverse>" FROM "<comodel_table>" WHERE "<inverse>" IN (...) ORDER BY id`
   - `Many2Many`: `SELECT "<column1>", "<column2>" FROM "<spec.table>" WHERE "<column1>" IN (...) ORDER BY "<column2>"`
2. When `expand_relational=False` (the default for programmatic `Recordset.read()`):
   - `Many2One` / `One2One`: returns `int | None` (e.g. `5`).
   - `One2Many` / `Many2Many`: returns `list[int]` (e.g. `[10, 12]`).
3. When `expand_relational=True` (used by DRF list/detail/read views):
   - `Many2One` / `One2One`: batch-calls `_batch_name_get()` (using `env.sudo()`) and returns `{"id": 5, "display_name": "Alice"}` (or `None` when null).
   - `One2Many` / `Many2Many`: batch-reads comodel records via `_batch_read_comodel_records()` and returns:
     ```json
     {
       "ids": [10, 12],
       "count": 2,
       "records": [
         {"id": 10, "display_name": "...", "...": "..."},
         {"id": 12, "display_name": "...", "...": "..."}
       ]
     }
     ```

### `Command` Write API

`_apply_x2many_writes()` accepts a plain list of IDs `[1, 2, 3]`, a single `Command` tuple, or a list of `Command` tuples from `alycante.orm.commands.Command`:

| Write Value / Command | Tuple Form | Effect on Target ID Set |
|-----------------------|------------|-------------------------|
| `[1, 2, 3]` or `Command.set([1, 2, 3])` | `(Command.SET, 0, [1, 2, 3])` | Replaces all current links with `{1, 2, 3}` |
| `[]` or `Command.clear()` | `(Command.CLEAR, 0, ())` | Removes all current links (`set()`) |
| `Command.link([4, 5])` | `(Command.LINK, 0, [4, 5])` | Adds `{4, 5}` to current links |
| `Command.unlink([2])` | `(Command.UNLINK, 0, [2])` | Removes `{2}` from current links |

SQL execution of the diff (`to_link = target_ids - current_ids`, `to_unlink = current_ids - target_ids`):
- **`Many2Many` (`_write_many2many_links`)**:
  - `to_unlink`: `DELETE FROM "<spec.table>" WHERE "<column1>" = %s AND "<column2>" IN (...)`
  - `to_link`: `INSERT INTO "<spec.table>" ("<column1>", "<column2>") VALUES (%s, %s)`
- **`One2Many` (`_write_one2many_links`)**:
  - `to_link`: `UPDATE "<comodel_table>" SET "<inverse>" = %s WHERE id IN (...)`
  - `to_unlink`: Checks `_inverse_unlink_deletes_comodel(comodel, inverse)`:
    - If the comodel's `inverse` `Many2One` field has `required=True` (`NOT NULL`), unlinking cannot set it to `NULL`, so the ORM executes `DELETE FROM "<comodel_table>" WHERE "<inverse>" = %s AND id IN (...)`.
    - Otherwise (`required=False`), executes `UPDATE "<comodel_table>" SET "<inverse>" = NULL WHERE "<inverse>" = %s AND id IN (...)`.

## Invariants & Gotchas

- **`Command.create`, `Command.update`, and `Command.delete` enum values exist on `Command`, but `_resolve_x2many_target_ids` only accepts `SET`, `LINK`, `UNLINK`, and `CLEAR`**: Passing `Command.CREATE`, `Command.UPDATE`, or `Command.DELETE` to `_apply_x2many_writes` raises `ValueError("Unsupported x2many command ...; expected SET, LINK, UNLINK, or CLEAR.")`. Frontend inline x2many creation/editing saves child records via separate REST calls first (see `frontend/src/core/x2manySave.ts`) and then passes the resulting IDs to the parent write.
- **Unlinking a `One2Many` child whose inverse `Many2One` is `required=True` deletes the child row**: Because the FK column is `NOT NULL`, `_write_one2many_links()` deletes the comodel row rather than setting the FK to `NULL`.
- **Self-referential `Many2Many` columns**: When a model has a `Many2Many` pointing to itself (e.g. `project.task` ` blocked_by_ids` / `blocking_ids`), always specify explicit `relation=`, `column1=`, and `column2=` because `_default_relation_columns` would otherwise generate identical `column1` and `column2` names (`task_id`, `task_id`).

## How to Extend or Modify

- **Add a `One2Many` / `Many2One` pair**:
  1. Add `parent_id = fields.Many2One("myaddon.parent", required=True, ondelete="cascade")` on the child model.
  2. Add `child_ids = fields.One2Many("myaddon.child", inverse="parent_id")` on the parent model.
- **Add a `Many2Many` field**:
  1. For a single relation between two different models, declare `tag_ids = fields.Many2Many("myaddon.tag")` (and optionally a reciprocal `Many2Many` on `myaddon.tag`).
  2. For self-referential or multiple relations between the same two models, always pass `relation="...", column1="...", column2="..."`.
