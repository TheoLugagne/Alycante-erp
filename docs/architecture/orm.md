# ORM

Alycante implements its own ORM on top of PostgreSQL (psycopg2). It is **not** Django ORM. All business data access goes through `Environment` and `Recordset`.

## Core concepts

### ModelRegistry

Global map of model name → model class. Populated when addons load (`load_addon` imports `models/`).

```python
env.registry  # ModelRegistry instance
"demo.contact" in env.registry
```

### Environment

Binds a database cursor, user id (`uid`), optional context dict, and the registry:

```python
from alycante import bootstrap

env = bootstrap()
Contact = env["demo.contact"]
```

File: `alycante/orm/environments.py`

Each environment has a field cache cleared on `env.clear_cache()` (called after module upgrade). `with_user(uid)` scopes ACL to that user. `sudo()` sets `env.su` and bypasses model and record permissions.

### Recordset

The public API for CRUD. Every model access returns a recordset (possibly empty):

```python
contacts = Contact.search([("name", "ilike", "%ali%")])
contact = Contact.create({"name": "Alice"})
contact.read(["name", "email"])
contact.write({"email": "alice@example.com"})
contact.unlink()
```

Implementation: `alycante/orm/models.py` (Recordset) + `alycante/orm/commands.py` (SQL).

### Model classes

Subclass `alycante.orm.models.Model` with `_name` and field descriptors:

```python
class Contact(Model):
    _name = "demo.contact"
    name = fields.Char(required=True)
```

Fields validate on create/write. Readonly fields are skipped on write.

## Model inheritance

Model classes can be composed across addons using `_inherit` (extension and classical) or `_inherits` (delegation). Implementation lives in `alycante/orm/inheritance.py` and `ModelRegistry.resolve_inheritance()` in `alycante/orm/models.py`.

### Load and resolve flow

```mermaid
flowchart TD
  subgraph load [Addon load]
    A[load_addon deps first] --> B[import models/*.py]
    B --> C{inheritance mode?}
    C -->|base model| D[register in ModelRegistry]
    C -->|extension| E[queue in pending extensions]
    C -->|classical/delegation| F[register with parent refs]
  end
  subgraph resolve [After all addons loaded]
    G[resolve_inheritance] --> H[merge extension fields/methods]
    G --> I[wire classical parent fields]
    G --> J[attach delegated field proxies]
    H --> K[sync_registry + sync_metadata]
  end
  load --> resolve
```

During `load_addon(slug)`, each model class is classified by `classify_model()`:

| Mode | Registration |
|------|----------------|
| `base` | `register()` — stored in `_models` |
| `extension` | `register_extension()` — queued in `_pending_extensions[target]` |
| `classical` | `register_classical()` — registered, then queued in `_pending_classical` |
| `delegation` | `register_delegation()` — registered, then queued in `_pending_delegation` |

`resolve_inheritance()` runs at the end of `load_addons()` and after `reload_addon()`:

1. **Extensions** — validate each target exists; sort by `(sequence, addon, class name)`; merge fields and methods onto the base class; store `base._extension_classes`.
2. **Classical** — merge parent `_fields` and methods onto each child (child overrides win); set `child._inherit_parents`. Resolves in dependency order; circular chains raise `AlycanteError`.
3. **Delegation** — validate FK fields; inject parent fields as proxies with `inherited`, `inherited_from`, `delegate_via`; set `child._inherits_map` and `child._delegation_parents`.
4. **Relational fields** — `validate_relational_fields()` in `alycante/orm/fields_relational.py` checks every `One2Many` and `Many2Many` definition (see [Relational fields](#relational-fields)).
5. **Computed fields** — `validate_computed_fields()` in `alycante/orm/compute.py` validates compute methods, `@depends` paths, and builds the compute graph (see [Computed fields](#computed-fields)).
6. **Onchange handlers** — `validate_onchange_handlers()` in `alycante/orm/onchange.py` registers `@onchange` metadata.

Before each merge, `restore_model_inheritance_state()` resets the class to its pre-merge snapshot so resolve is idempotent across reloads.

Field conflicts: later extension or child field wins. Type changes on required fields raise at resolve time.

### Lifecycle hook chaining

CRUD commands in `alycante/orm/commands.py` call `_invoke_hooks()` after create, write, and unlink:

| Hook | When | Chaining |
|------|------|----------|
| `_on_create` | after `create()` | base → extensions in sort order |
| `_on_write` | after `write()` | same |
| `_on_unlink` | after `unlink()` | same |

`merge_extension_methods()` builds chained classmethods for hooks when multiple handlers exist. Non-hook methods from extensions follow last-wins override semantics.

### Delegation data flow

Delegation models split values in `_split_values()` (`commands.py`):

| Operation | Behavior |
|-----------|----------|
| **read** | Local columns from child table; delegated fields read from parent via FK |
| **create** | Create parent row(s) from delegated vals, set FK, insert child row |
| **write** | Route delegated field vals to parent table; local vals to child table |
| **unlink** | Delete child row; delete parent when FK `ondelete="cascade"` |
| **search** | `parse_domain()` in `domains.py` adds `JOIN`s for delegated field conditions |

`TableManager.sync_model_schema()` skips inherited (delegated) columns on child tables — only local fields and the FK are persisted.

See [Models guide — Model inheritance](../guides/models.md#model-inheritance) for declaration examples.

## Relational fields

Implementation: `alycante/orm/fields_relational.py` (field classes, `RelationTableSpec`, validation) + CRUD in `alycante/orm/commands.py` + schema in `alycante/orm/tables.py`.

### Storage model

```mermaid
flowchart LR
    subgraph parent [ParentModel_table]
        o2m["One2Many child_ids\n(no SQL column)"]
    end
    subgraph child [ChildModel_table]
        m2o["Many2One parent_id\nINTEGER FK column"]
    end
    subgraph rel [association_table]
        m2m["Many2Many tags\njunction rows"]
    end
    o2m -->|"reads via inverse FK"| m2o
    m2m --> parent
    m2m --> child
```

| Type | Owner table column | Where data lives |
|------|-------------------|------------------|
| `Many2One` | `INTEGER REFERENCES …` | FK column on the owning model |
| `One2Many` | none (virtual) | Comodel rows where `inverse` FK = parent id |
| `Many2Many` | none (virtual) | Rows in association table (`{owner_table}_{field}_rel` one-sided, or `{min_table}_{max_table}_rel` reciprocal) |

`Many2One` owns the FK and has no `inverse` parameter. `One2Many` never auto-creates a FK — `inverse` must name an existing comodel `Many2One` that points back to the owner model. Validation errors are raised at `resolve_inheritance()`.

### Many2Many association tables

`relation_table_spec(field, owner_model)` returns the effective table and column names (explicit or auto-generated).

During `resolve_inheritance()`, reciprocal `Many2Many` pairs (exactly one field on each of two different models pointing to each other) are unified to a single junction table named `{min_table}_{max_table}_rel`, with per-side column assignments (`column1` = owner id, `column2` = comodel id). One-sided fields keep `{owner_table}_{field_name}_rel`. Multiple links between the same model pair, or multiple self-referential fields, require explicit `relation=` overrides.

`TableManager.init_relation_table()` creates:

- `{column1} INTEGER NOT NULL REFERENCES "{owner_table}"(id) ON DELETE CASCADE`
- `{column2} INTEGER NOT NULL REFERENCES "{comodel_table}"(id) ON DELETE CASCADE`
- `UNIQUE (column1, column2)` plus indexes on both columns

`init_registry()` and `sync_registry()` create model tables first, then association tables. `drop_addon()` drops relation tables registered via specs and any `{slug}_%_rel` tables found in `pg_tables`.

### Read expansion

After loading parent rows, `_load_x2many_values()` batch-fetches links:

- **One2Many** — `SELECT id, "{inverse}" FROM "{comodel_table}" WHERE "{inverse}" IN %s`, grouped by FK value
- **Many2Many** — `SELECT "{column1}", "{column2}" FROM "{relation_table}" WHERE "{column1}" IN %s`

`_expand_relational_values()` formats results:

- `many2one` / `one2one` → `{id, display_name}`
- `one2many` / `many2many` → `{ids, count}` (when `expand_relational=True`; otherwise a plain list of ids)

Both x2many types are included in default readable field names when requested in `read()`.

### Write support

`_split_values()` separates x2many fields from column values. After the main row insert/update, `_apply_x2many_writes()` processes link commands:

| Input | Behavior |
|-------|----------|
| `[1, 2, 3]` or `Command.set([1, 2, 3])` | Replace links |
| `Command.link([4, 5])` | Add links |
| `Command.clear()` | Remove all links |
| `Command.unlink([2])` | Remove specific links |

- **One2Many** — `UPDATE` comodel FK: set `inverse` for linked ids, `NULL` for unlinked ids
- **Many2Many** — `INSERT` / `DELETE` rows in the association table

`Command` is defined in `alycante/orm/commands.py`. Nested create/update/delete commands on x2many fields are not supported in v1.

### Unlink cleanup

- **Many2Many** — junction rows removed by PostgreSQL `CASCADE` on association-table FKs; no extra application logic
- **One2Many** — child FK behavior follows the comodel `Many2One` `ondelete` (`cascade`, `restrict`, `set null`)

See [Models guide — Relational fields](../guides/models.md#relational-fields) for declaration examples.

## Computed fields

Implementation: `alycante/orm/compute.py` (validation, dependency paths, recompute, persist) + field declaration in `alycante/orm/fields.py` + hooks in `alycante/orm/commands.py` + columns via `TableManager._is_physical_column()` in `alycante/orm/tables.py`.

`@depends` and `@onchange` decorators live in `alycante/decorators/` and store metadata only; the ORM parses paths and runs compute/onchange logic.

### Field declaration

When `compute="method_name"` is set on a field descriptor:

- `readonly` is forced to `True`
- `store` defaults to `False` unless `store=True` is passed explicitly

Stored computed fields (`store=True`) get a PostgreSQL column like any other stored scalar field. Non-stored computed fields have no column.

### Dependency path parsing

`parse_depends_path(model, path)` turns each `@depends` string into a `DependsPath`:

| Attribute | Meaning |
|-----------|---------|
| `raw` | Original string (e.g. `"partner_id.name"`) |
| `local_field` | First segment — trigger field on the owner model (e.g. `partner_id`) |
| `remote_field` | Second segment after one dot, or `None` for flat deps (e.g. `name`) |
| `comodel` | Resolved model name for dotted paths, or `None` |

Rules:

- **Flat** `"quantity"` — local field on the owner model.
- **Dotted** `"partner_id.name"` — `partner_id` must be `Many2One`; `name` must exist on the comodel. **Single hop only** — paths with more than one dot (e.g. `a.b.c`) raise `AlycanteError`.
- Mixed flat and dotted deps on one method are supported.

### Compute graph metadata

`validate_computed_fields(registry)` runs at the end of `resolve_inheritance()` and builds per-model metadata:

| Attribute | Purpose |
|-----------|---------|
| `_field_computed_by` | Computed field name → compute method name |
| `_compute_methods` | Compute method name → unwrapped function |
| `_compute_depends_paths` | Computed field name → list of parsed `DependsPath` |
| `_depends_inverse` | **Local trigger field** → set of computed field names |

For `_depends_inverse`, dotted paths register under their `local_field`. For example, `partner_id.name` registers under `partner_id`, so a change to `partner_id` on the owner triggers recomputation.

Cross-model triggers are registered on comodels:

| Attribute | Purpose |
|-----------|---------|
| `_remote_compute_triggers` | Comodel field name → list of `RemoteComputeSpec` |

Each `RemoteComputeSpec` holds `(owner_model, owner_fk, computed_field, compute_method)`. When `name` is written on `res.partner`, the ORM looks up `_remote_compute_triggers["name"]`, finds owner rows where `partner_id` matches, and recomputes the stored computed field on those owners.

Cycle detection runs over computed-field dependencies (local segments that are themselves computed) and raises `AlycanteError` on cycles.

### Recordset assignment

`Recordset.__setattr__` routes field assignments from compute methods:

| Context | Assignment target |
|---------|---------------------|
| Draft recordset (`draft=True`, onchange) | Cache only |
| Non-stored computed (`compute` + `store=False`) | Cache only |
| Stored computed (`compute` + `store=True`) | Cache during compute; `persist_stored_computed()` flushes to SQL after the batch |

Direct assignment to non-computed stored fields outside `write()` raises `AlycanteError`.

### Recompute pipeline

```mermaid
flowchart TB
  subgraph triggers [Recompute triggers]
    READ[read non-stored computed]
    CW[create/write local deps]
    REM[comodel write remote dep]
    ONC[onchange draft]
  end
  subgraph engine [alycante.orm.compute]
    REC[recompute_fields]
    PERSIST[persist_stored_computed]
    RAP[recompute_and_persist]
  end
  READ --> REC
  CW --> RAP
  RAP --> REC --> PERSIST
  REM --> RAP
  ONC --> REC
```

Core functions:

| Function | Role |
|----------|------|
| `recompute_fields(recordset, field_names)` | Topological order over compute deps; call compute methods; write results to cache |
| `persist_stored_computed(recordset, field_names)` | `UPDATE` stored computed columns from cache |
| `recompute_and_persist(recordset, field_names)` | `recompute_fields` then `persist_stored_computed` for `store=True` fields |
| `triggered_computed_fields(model, written_field_names)` | Lookup `_depends_inverse` for fields to recompute after a write |
| `recompute_remote_triggers(recordset, written_field_names)` | On comodel write, find owners via FK and call `recompute_and_persist` |
| `recompute_onchange_fields(recordset, field_names)` | Cache-only recompute for draft form recordsets |

### When recomputation runs

| Event | Action |
|-------|--------|
| `read()` requests non-stored computed | `recompute_fields` only; values merged into read result from cache |
| `read()` requests stored computed | Value read from SQL column (no recompute in v1) |
| `create()` / `write()` after stored columns | If any written field ∈ `_depends_inverse` → `recompute_and_persist` for affected records |
| Comodel `write()` (e.g. `Partner.name`) | `recompute_remote_triggers` → find owners via FK → `recompute_and_persist` |
| `run_onchange()` after handlers | `recompute_onchange_fields`; stored computed values included in form patch from cache |

Hooks live in `alycante/orm/commands.py`:

- `_recompute_stored_after_write()` — after create/write on the owner model
- `_recompute_remote_after_comodel_write()` — after write on a model that has `_remote_compute_triggers`
- Non-stored computed fields are recomputed inside `read()` when requested

Onchange integration is in `alycante/orm/onchange.py`: after `@onchange` handlers run, `recompute_onchange_fields(draft, None)` refreshes all computed fields on the draft recordset.

### Limitations (v1)

- Multi-hop dotted depends (`partner_id.country_id.code`) — single dot only.
- Search/domain on **non-stored** computed fields — not supported.
- Stored computed `read()` does not detect stale values; the database column is the source of truth until a dependency write triggers recompute.

See [Models guide — Computed fields](../guides/models.md#computed-fields) for declaration examples.

## Search domains

Domains are lists of conditions passed to `search()`:

```python
Contact.search([("name", "=", "Alice")])
Contact.search([("name", "ilike", "%ali%")])
Contact.search([("id", "in", [1, 2, 3])])
```

Parsed to SQL in `alycante/orm/domains.py`. Order, limit, and offset are supported:

```python
Contact.search([], order="name asc", limit=10, offset=20)
```

## Schema management

Handled by `TableManager` in `alycante/orm/tables.py`:

| Function | When | Behavior |
|----------|------|----------|
| `init_registry()` | Install | `CREATE TABLE IF NOT EXISTS` for models + Many2Many association tables + indexes |
| `sync_registry()` | Bootstrap, upgrade | Create missing model and association tables; **add nullable columns** |
| `drop_addon_tables()` | Uninstall | Drop model tables and `{slug}_%_rel` association tables for addon prefix |

**Limitations today:**

- No automatic column drop or type change on upgrade
- `One2Many` and `Many2Many` have no column on the owner table (links live on the comodel FK or in association tables)
- Non-stored computed fields have no column; stored computed fields (`compute` + `store=True`) are included in schema sync like other stored scalars

### Audit columns

Automatically added to stored models:

- `create_uid`, `create_date` — set on insert
- `write_uid`, `write_date` — updated on every write

Uses `env.uid` and UTC timestamp.

## Database connection

`alycante/sql_db.py`:

- Reads `DB_*` from `.env`
- Thread-local connection per request/thread
- `RealDictCursor` for row dicts
- Explicit `commit()` after write operations in commands

## Bootstrap integration

```python
def bootstrap(addons=None, uid=1, context=None, *, init_db=True) -> Environment:
```

| `addons` | Behavior |
|----------|----------|
| Explicit list | Load exactly those addons (tests, scripts) |
| `None` (default) | Load `core` + DB-installed discoverable modules |

| `init_db` | Behavior |
|-----------|----------|
| `True` | Run `sync_registry` during bootstrap |
| `False` | Skip schema sync |

Controlled in production by `ALYCANTE_INIT_DB` (see [Configuration](../configuration.md)).

## Programmatic usage

```python
from alycante import bootstrap

env = bootstrap(addons=["core", "demo"])
contact = env["demo.contact"].create({"name": "Alice", "email": "a@x.com"})
print(contact.read(["name", "email"]))
```

Smoke test: `python scripts/orm_smoke.py`

## Related

- [Models guide](../guides/models.md)
- [Module lifecycle](module-lifecycle.md)
- [Architecture overview](overview.md)
