# ORM Core Concepts

## Purpose & Scope

This document covers the foundational runtime components of the Alycante ORM: `ModelRegistry`, `Environment`, `Recordset` CRUD operations, `TableManager` schema synchronization, automatic audit and ownership columns, and the PostgreSQL connection layer in `alycante/sql_db.py`.

## Key Files & Symbols

- `alycante/orm/models.py`
  - `MetaModel`: Metaclass that collects `Field` descriptors into `_fields`, auto-injects `id` (`Integer(readonly=True)`), `user_id` (`Many2One("core.users")`), and `group_id` (`Many2One("core.groups")`) on addon models, derives `_table` (`model._name.replace(".", "_")`), and registers the class in `ModelRegistry`.
  - `Model`: Base class for all ORM models. Defines class attributes `_name`, `_inherit`, `_inherits`, `_table`, `_description`, `_rec_name = "name"`, `_register = False`, `_auto = True`, `_sequence = 16`, `_addon`, and the built-in `yaml_ref = Char(readonly=True, index=True, unique=True)` field.
  - `ModelRegistry`: Stores registered model classes (`_models`) and pending inheritance specs; exposes `register()`, `get()`, `resolve_inheritance()`, `unregister_prefix(prefix)`, and `clear()`. Global default instance: `registry`.
  - `Recordset`: Immutable tuple-backed container `(env, _model, _ids, _draft)` exposing `id`, `ids`, `ensure_one()`, `browse()`, `exists()`, `search()`, `create()`, `read()`, `write()`, `update()`, `unlink()`, `name_get()`, and per-record attribute access/caching.
- `alycante/orm/environments.py`
  - `Environment(cr, uid=1, context=None, registry=None, *, cache=None, su=False, access_cache=None)`: Execution context binding the database connection, user ID, context dict, `ModelRegistry`, field value cache (`cache[model_name][record_id][field_name]`), and ACL cache (`_access_cache`).
  - `env[model_name] -> Recordset`: Returns an empty `Recordset(env, model, ())`.
  - `env.with_user(user_id) -> Environment`: Clones environment with `uid=int(user_id)` and `su=False`, sharing `cache` and resetting `_access_cache`.
  - `env.sudo(user_id=None) -> Environment`: Clones environment with `su=True` (bypasses model and record ACLs), sharing `cache`.
  - `env.with_context(**kwargs) -> Environment`: Clones environment with merged `context`, sharing `cache` and `_access_cache`.
  - `env.clear_cache() -> None`: Clears both `self.cache` and `self._access_cache`.
- `alycante/orm/commands.py`
  - `create(recordset, vals_list)`, `search(recordset, domain, limit, offset, order)`, `read(recordset, fields, *, expand_relational=False)`, `write(recordset, vals)`, `update(recordset, vals)`, `unlink(recordset)`, `exists(recordset)`, `name_get(recordset)`.
- `alycante/orm/tables.py`
  - `TableManager`, `init_registry(registry, cr)`, `sync_registry(registry, cr)`, `drop_addon_tables(registry, cr, slug)`.
- `alycante/sql_db.py`
  - `Connection`, `Cursor`, `db_connect(database=None)`, `current_connection()`, `rollback_open_transaction(cr=None)`, `terminate_stale_backends(cr, *, min_age_seconds=5.0)`.

## Architecture & Data Flow

### `Environment` and Transaction Cache

```python
from alycante import bootstrap

env = bootstrap()                     # uid=1, su=True
user_env = env.with_user(7)           # uid=7, su=False (enforces ACL)
admin_env = user_env.sudo()           # uid=7, su=True (bypasses ACL)
Contact = user_env["demo.contact"]    # empty Recordset: Contact([])
```

- **Shared cache across clones**: `with_user()`, `sudo()`, and `with_context()` pass `cache=self.cache` to the cloned `Environment`. Field reads and writes through any clone update the same `dict[str, dict[int, dict[str, Any]]]`.
- **Thread-local cursor resolution**: `env.cr` checks whether `self._cr` is a `sql_db.Connection`. If so, it calls `db_connect()` to return the current thread's connection. If `self._cr` is a mock or custom cursor (in unit tests), `env.cr` returns `self._cr` untouched.

### `Recordset` CRUD Lifecycle

1. **`search(domain=None, limit=None, offset=0, order=None) -> Recordset`**:
   - Calls `check_access(env, model._name, "read")`.
   - Combines `record_access_domain(env, model)` with the caller's `domain` via `and_domains()`.
   - Compiles SQL via `build_domain_query()` and `parse_order()`, executes `SELECT __main.id ...`, and returns `Recordset(env, model, ids)`.
2. **`browse(ids) -> Recordset`**:
   - Wraps an `int` or iterable of `int`s into `Recordset(env, model, ids)` **without** querying the database. Use `.exists()` to filter to rows present in PostgreSQL (respecting read ACL).
3. **`create(vals_list) -> Recordset`**:
   - Must be called on an empty recordset (`if self._ids: raise ValueError`). Accepts a `dict` or sequence of `dict`s.
   - Dispatches through `_create_wrapper_class(model)(self)` so subclasses can override `def create(self, vals): return super().create(vals)`.
   - Applies default `user_id` (`apply_create_defaults`), validates owner assignment (`validate_owner_assignment`), and checks ACL (`check_record_operation(recordset, "create", vals=item)`).
   - Splits values into local columns, delegated parent values (`_inherits`), and `x2many` commands (`_split_values`).
   - Inserts delegated parent rows first (if any), persists filestore payloads (`persist_filestore_writes`), applies field defaults/conversions/validations (`_prepare_values`), appends audit columns (`create_uid`, `create_date`, `write_uid`, `write_date`), and runs `INSERT INTO "<table>" ... RETURNING id`.
   - Applies `x2many` link writes, updates the environment cache, recomputes stored computed fields (`_recompute_stored_after_write`), calls `env.cr.commit()`, and invokes `_on_create(created, vals_list)`.
4. **`read(fields=None, *, expand_relational=False) -> list[dict[str, Any]]`**:
   - Enforces `check_access(..., "read")` and `assert_records_readable(recordset)`.
   - Queries local columns + delegation FK columns + filestore location columns (`SELECT ... FROM "<table>" WHERE id IN (...) ORDER BY id`).
   - Hydrates filestore fields (`hydrate_filestore_rows`), recursively reads delegated parent fields, batch-loads `One2Many`/`Many2Many` IDs (`_load_x2many_values`), optionally expands relational display names/records (`_expand_relational_values`), and recomputes any requested non-stored computed fields (`recompute_fields`).
5. **`write(vals) -> bool`** (aliased as `update(vals)`):
   - Enforces `check_record_operation(recordset, "write", vals=vals)` and `validate_owner_assignment()`.
   - Routes delegated field updates to parent records, validates local values (`_prepare_values`), and invokes `_check_write(recordset, vals)`.
   - Persists filestore updates, executes `UPDATE "<table>" SET ..., "write_uid" = %s, "write_date" = %s WHERE id IN (...)`, applies `x2many` commands, updates `env.cache`, recomputes local and remote stored computed fields, calls `env.cr.commit()`, invokes `_on_write(recordset, vals)`, and deletes unreferenced old filestore files (`release_unreferenced_locations`).
6. **`unlink() -> bool`**:
   - Enforces `check_record_operation(recordset, "unlink")`.
   - Collects cascade-delete delegated parents (`ondelete="cascade"`) and current filestore locations, executes `DELETE FROM "<table>" WHERE id IN (...)`, commits (`env.cr.commit()`), invokes `_on_unlink(recordset)`, clears cache entries, releases unreferenced filestore files, and unlinks cascade parent records.
7. **`name_get() -> list[dict[str, Any]]`**:
   - Uses `model._rec_name_field()` (checks `_rec_name`, defaulting to `"name"`, or falls back to the first `char` field, or `"#<id>"`) and returns `[{"id": id, "display_name": "..."}]`.

### Schema Management (`TableManager`)

Defined in `alycante/orm/tables.py`:

| Function / Method | When Called | SQL Behavior |
|-------------------|-------------|--------------|
| `init_registry(registry, cr)` | Module install, tests | Runs `CREATE TABLE IF NOT EXISTS` for every model with `_auto = True` (including `id SERIAL PRIMARY KEY`, physical columns with `NOT NULL`/`NULL`, and audit columns), creates indexes (`{table}_{field}_index`), and creates `Many2Many` association tables (`init_relation_table`). |
| `sync_registry(registry, cr)` | `bootstrap(init_db=True)`, module upgrade | Calls `init_model` for new tables, then `sync_model_schema` to run `ALTER TABLE "<table>" ADD COLUMN "<col>" <type> NULL` for missing columns, `ALTER COLUMN ... TYPE VARCHAR(n)` when a bounded `VARCHAR` must grow (for example a `Selection` key got longer), and `CREATE INDEX IF NOT EXISTS`. It also initializes `Many2Many` tables and runs `migrate_legacy_filestore_columns(registry, cr)`. |
| `drop_addon_tables(registry, cr, slug)` | Module uninstall | Drops all model tables for `slug.*`, registered `Many2Many` relation tables, and any `{slug}_%` / `{slug}_%_rel` tables found in `pg_tables` via `DROP TABLE IF EXISTS ... CASCADE`. |

### Automatic Columns on Stored Models

Every stored model table automatically includes:
- `id`: `SERIAL PRIMARY KEY` (exposed as `Integer(readonly=True)` in `_fields`).
- `yaml_ref`: `VARCHAR NULL` with index and `UniqueRule` (defined on `Model` base class for YAML seed tracking).
- `user_id` & `group_id`: Injected by `MetaModel.__new__` on all registered addon models (`_addon` is set) as `Many2One("core.users", ondelete="set null", index=True)` and `Many2One("core.groups", ondelete="set null", index=True)`.
- Audit columns (`_AUDIT_COLUMNS` in `tables.py` — SQL columns only, not in `_fields`):
  - `create_uid INTEGER NULL`
  - `create_date TIMESTAMP NULL`
  - `write_uid INTEGER NULL`
  - `write_date TIMESTAMP NULL`

## Invariants & Gotchas

- **Direct attribute assignment on stored fields is forbidden**: `record.field_name = value` is only permitted on draft recordsets (`_draft=True` during `@onchange`) or computed/non-stored fields. Assigning to a regular stored field raises `AlycanteError("Direct assignment to stored field ... is not allowed; use write().")`.
- **Single-record attribute reads**: Reading `record.field_name` calls `self.ensure_one()`. Accessing a field attribute on an empty or multi-record `Recordset` raises `MissingError` or `AlycanteError`. Iterate (`for rec in records:`) or use `records.read([...])` for batches.
- **`sync_registry` adds columns as `NULL`able**: Even if a newly added field has `required=True` in Python, `sync_model_schema()` executes `ADD COLUMN ... NULL` so existing rows in PostgreSQL do not fail the migration. `RequiredRule` is still enforced in Python on subsequent `create()`/`write()` calls.
- **VARCHAR columns widen, they do not shrink or change type**: `sync_model_schema()` lengthens a bounded `character varying` column when the model declares a longer or unbounded `VARCHAR` (a new `Selection` key such as `calendar` on `core.page.page_type` is the usual case). It does not narrow a column, change a non-`VARCHAR` type, or drop removed model fields (except legacy `filestore=` `TEXT` columns).
- **Write operations auto-commit**: `create()`, `write()`, and `unlink()` call `env.cr.commit()` before running post-operation hooks (`_on_create`, `_on_write`, `_on_unlink`).

## How to Extend or Modify

- **Execute raw SQL safely when needed**:
  ```python
  with env.cr.cursor() as cursor:
      cursor.execute('SELECT id, "name" FROM "demo_contact" WHERE "email" = %s', [email])
      rows = cursor.fetchall()  # list[dict[str, Any]]
  ```
- **Isolate models in unit tests without global registry pollution**:
  Create a local `reg = ModelRegistry()`, set `_registry = reg` on test `Model` classes, and call `reg.resolve_inheritance()` after declaring the models.
