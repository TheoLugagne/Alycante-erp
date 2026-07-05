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

Each environment has a field cache cleared on `env.clear_cache()` (called after module upgrade).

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
| `init_registry()` | Install | `CREATE TABLE IF NOT EXISTS` + indexes |
| `sync_registry()` | Bootstrap, upgrade | Create missing tables; **add nullable columns** |
| `drop_addon_tables()` | Uninstall | Drop all tables for addon prefix |

**Limitations today:**

- No automatic column drop or type change on upgrade
- `one2many` / `many2many` not stored as SQL columns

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
