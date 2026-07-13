# Models in addons

ORM models define your business schema and logic. They live in `addons/<slug>/models/` and are registered when the addon is loaded.

## Basic model

```python
from alycante.orm import Model, fields


class Contact(Model):
    _name = "demo.contact"
    _description = "Contact"

    name = fields.Char(required=True)
    email = fields.Char()
```

| Attribute | Purpose |
|-----------|---------|
| `_name` | Global model identifier: `{slug}.{model}` |
| `_description` | Human-readable label |

## Table naming

Model `demo.contact` maps to PostgreSQL table `demo_contact` (dot → underscore).

Audit columns are added automatically on every stored model:

- `create_uid`, `create_date`
- `write_uid`, `write_date`

## Field types

Fields are imported from `alycante.orm.fields` (re-exported as `alycante.orm.fields`):

| Module file | Types |
|-------------|-------|
| `fields_textual.py` | `Char`, `Text` |
| `fields_numerics.py` | `Integer`, `Float` |
| `fields_boolean.py` | `Boolean` |
| `fields_temporal.py` | `Date`, `Datetime` |
| `fields_selection.py` | `Selection` |
| `fields_relational.py` | `Many2One`, `One2Many`, `Many2Many` |

Common options:

- `required=True` — validation on create/write
- `readonly=True` — skipped on write
- `store=True` / `store=False` — persisted vs computed-only

## Relational fields

Relational fields link models together. Each type has a distinct storage role:

| Type | Storage on owner table | Role |
|------|------------------------|------|
| `Many2One` | Real `INTEGER REFERENCES …` column | Owns the foreign key |
| `One2Many` | No column (virtual) | Python view over the comodel's `Many2One` FK |
| `Many2Many` | No column (virtual) | Junction rows in a separate association table |

### Many2One

`Many2One` is a plain foreign-key field. It owns the SQL column and does not take an `inverse` parameter. A `Many2One` can exist without any `One2Many` on the related model (delegation, metadata, or standalone FKs).

```python
class OrderLine(Model):
    _name = "sale.order.line"

    order_id = fields.Many2One("sale.order", required=True, ondelete="cascade")
```

`ondelete` controls PostgreSQL referential action: `"restrict"` (default), `"cascade"`, or `"set null"`.

### One2Many

`One2Many` is a virtual field on the “one” side of a one-to-many relation. It does **not** create a FK column — it reads and writes through an **existing** `Many2One` on the comodel.

The `inverse` parameter is **required** and must name that comodel FK field:

```python
class Order(Model):
    _name = "sale.order"

    line_ids = fields.One2Many("sale.order.line", inverse="order_id")


class OrderLine(Model):
    _name = "sale.order.line"

    order_id = fields.Many2One("sale.order", required=True)
```

Validation runs at `resolve_inheritance()`:

| Condition | Error |
|-----------|-------|
| `inverse` omitted | `TypeError` at field construction |
| `inverse` names a missing field on the comodel | `AlycanteError` |
| `inverse` is not a `Many2One` | `AlycanteError` |
| comodel `Many2One` does not point to the owner model | `AlycanteError` |
| comodel cannot be resolved | `AlycanteError` |

**Read** — returns a list of linked record ids (or `{ids, count}` when `expand_relational=True`):

```python
order.read(["line_ids"])
# [{"id": 1, "line_ids": [101, 102]}]

order.read(["line_ids"], expand_relational=True)
# [{"id": 1, "line_ids": {"ids": [101, 102], "count": 2}}]
```

**Write** — pass a list of ids or `Command` tuples. Lists are treated as `Command.set()` (replace all links):

```python
from alycante.orm.commands import Command

Order.create({"name": "SO001", "line_ids": [101, 102]})
order.write({"line_ids": Command.link([103])})
order.write({"line_ids": Command.unlink([101])})
order.write({"line_ids": Command.clear()})
order.write({"line_ids": Command.set([102, 103])})
```

One2Many writes update the comodel FK column: linked ids get the parent id; unlinked ids are set to `NULL`.

### Many2Many

`Many2Many` stores links in a separate association table. The owner model has no SQL column for the field.

```python
class Group(Model):
    _name = "core.groups"

    users = fields.Many2Many("core.users")
```

When table and column names are omitted, they are auto-generated:

- table: `{owner_table}_{field_name}_rel` (e.g. `core_groups_users_rel`)
- columns: `{owner_table_singular}_id`, `{comodel_singular}_id` (e.g. `group_id`, `user_id`)

Override explicitly when needed:

```python
tag_ids = fields.Many2Many(
    "blog.tag",
    relation="blog_article_tag_rel",
    column1="article_id",
    column2="tag_id",
)
```

Association tables are created by `init_registry()` / `sync_registry()` with `ON DELETE CASCADE` on both FKs and a `UNIQUE (column1, column2)` constraint.

**Read** — same shape as One2Many (list of ids, or `{ids, count}` with `expand_relational=True`).

**Write** — same `Command` API as One2Many; writes insert or delete junction rows:

```python
group.write({"users": [1, 2, 3]})                    # replace
group.write({"users": Command.set([4, 5])})            # replace
group.write({"users": Command.link([6])})              # add
group.write({"users": Command.unlink([2])})            # remove specific
group.write({"users": Command.clear()})                # remove all
```

When a parent or linked record is deleted, junction rows are removed by PostgreSQL `CASCADE` on the association table FKs.

## Model inheritance

Models can be composed across addons without Python subclassing. Three modes are supported, declared with `_inherit` or `_inherits` on the model class.

| Mode | Declaration | Table | Behavior |
|------|-------------|-------|----------|
| **Extension** | `_inherit = 'demo.contact'` (no `_name`, or `_name == _inherit`) | Same as parent | Add or override fields and methods on an existing model |
| **Classical** | `_name = 'myapp.business_contact'` + `_inherit = 'demo.contact'` | New table | New model inheriting parent fields and methods |
| **Delegation** | `_inherits = {'demo.contact': 'contact_id'}` + required `Many2One` | Child + parent tables | Parent fields proxied through a foreign key |

Composition runs in a **resolve pass** after all addons load (see [ORM architecture](../architecture/orm.md#model-inheritance)). Extension classes are queued during import and merged onto the registered base model once dependencies are satisfied.

### Extension inheritance

Use extension mode to add fields or logic to a model defined in another addon (or your own). The extension class does not get its own table — new columns are added to the parent table on upgrade.

```python
from alycante.orm import Model, fields


class ContactExtension(Model):
    _inherit = "demo.contact"
    _sequence = 10

    phone = fields.Char()
    notes = fields.Text()

    @classmethod
    def _on_write(cls, recordset, vals):
        if "phone" in vals and isinstance(vals["phone"], str):
            vals["phone"] = vals["phone"].strip()
```

| Attribute | Purpose |
|-----------|---------|
| `_inherit` | Target model slug to extend |
| `_sequence` | Merge order when multiple extensions target the same model (lower runs first; default `16`) |

Rules:

- Omit `_name` or set `_name` equal to `_inherit` — both mean extension mode.
- The base model must already be registered (declare `depends` on the addon that owns the base model).
- All extensions target the **base model slug directly** (flat extensions). There is no extension-of-extension indirection.
- On field name conflicts, the later extension wins. A type change on a required field raises `AlycanteError` at resolve time.
- Non-hook methods from extensions are attached to the merged base class; the last extension wins on override.
- Lifecycle hooks (`_on_create`, `_on_write`, `_on_unlink`) **chain** in order: base first, then extensions sorted by `(sequence, addon, class name)`.

Import extension classes from `models/__init__.py` after the base model:

```python
from .Contact import Contact
from .ContactExtension import ContactExtension
```

After `load_addon()` / `resolve_inheritance()`, access the merged model by its base name:

```python
Contact = env["demo.contact"]
assert "phone" in Contact._fields
```

### Classical inheritance

Use classical mode when you need a **new model** with its own table that reuses a parent's schema and behavior.

```python
from alycante.orm import Model, fields


class BusinessContact(Model):
    _name = "myapp.business_contact"
    _description = "Business contact"
    _inherit = "demo.contact"

    company = fields.Char()
```

| Attribute | Purpose |
|-----------|---------|
| `_name` | New global model identifier (must differ from `_inherit`) |
| `_inherit` | Parent model slug (string, or list of parents — see below) |

Rules:

- Registers as a separate model with its own `_table` (e.g. `myapp_business_contact`).
- `_fields` = parent fields + child fields; child overrides win on name conflicts.
- Parent methods are copied unless the child defines its own.
- Classical children see fields merged from the parent's extensions (extension resolve runs first).
- `create()` / `write()` / `unlink()` operate on the child table only.
- The parent must be registered before resolve (use manifest `depends`).

`_inherit` may also be a **list of parent slugs** for multiple inheritance. Parents are merged in declaration order; the child still overrides on conflicts:

```python
class FullContact(Model):
    _name = "myapp.full_contact"
    _inherit = ["demo.contact", "mail.thread"]  # mail.thread must exist
```

### Delegation inheritance (`_inherits`)

Delegation composes models at the **database** level: the child table holds a foreign key to the parent, and parent fields appear as proxies on the child.

```python
from alycante.orm import Model, fields


class Employee(Model):
    _name = "demo.employee"
    _description = "Employee"
    _inherits = {"demo.contact": "contact_id"}

    contact_id = fields.Many2One("demo.contact", required=True, ondelete="cascade")
    department = fields.Char()
```

| Attribute | Purpose |
|-----------|---------|
| `_inherits` | Map of `{parent_model: fk_field_name}` |

Rules:

- Each `fk_field` must be a `Many2One` pointing at the corresponding parent model.
- Parent fields (except `id` and audit columns) are injected on the child as delegated proxies (`field.inherited = True`). They are **not** stored as columns on the child table.
- **Create** — delegated field values create the parent row first, then set the FK and insert the child row:

  ```python
  Employee.create({"name": "Alice", "department": "Sales"})
  # Creates demo.contact + demo.employee rows
  ```

- **Read** — local fields from the child table; delegated fields fetched via the parent FK.
- **Write** — delegated field values are routed to the parent table; local fields update the child table.
- **Unlink** — deletes the child row; deletes the parent when the FK has `ondelete="cascade"`.
- **Search** — domains on delegated fields generate `JOIN`s to the parent table.

Set `ondelete="cascade"` on the FK when the parent should be removed with the child.

### Inheritance and schema sync

| Mode | Schema effect |
|------|---------------|
| Extension | `sync_registry()` adds **nullable** columns to the parent table |
| Classical | New table created for the child model |
| Delegation | Child table gets only local columns + FK; parent table unchanged |

Uninstalling or reloading an addon calls `unregister_prefix()` then `resolve_inheritance()` to rebuild base models without removed extensions.

## Loading behavior

When `load_addon(slug)` runs, models are imported from `models/`:

| Layout | Behavior |
|--------|----------|
| `models/__init__.py` exists | **Only** that file is imported |
| No `models/__init__.py` | Every `models/*.py` file is imported (except `_*.py`) |

**Recommendation:** For multiple models, use `models/__init__.py` that imports all model classes:

```python
# models/__init__.py
from .Contact import Contact
from .Company import Company
```

Every class that subclasses `Model` and defines `_name` is registered in the global `ModelRegistry`.

## Using models (Recordset API)

After bootstrap, access models through the environment:

```python
from alycante import bootstrap

env = bootstrap(addons=["core", "demo"])

Contact = env["demo.contact"]

# Create
contact = Contact.create({"name": "Alice", "email": "a@example.com"})

# Read
contact.read(["name", "email"])

# Search
Contact.search([("name", "ilike", "%ali%")])

# Update
contact.write({"email": "alice@example.com"})

# Delete
contact.unlink()
```

Domain operators (`=`, `ilike`, `in`, …) are parsed in `alycante/orm/domains.py`.

## Schema lifecycle

| Event | Schema action |
|-------|---------------|
| **Install** | `init_registry()` — `CREATE TABLE IF NOT EXISTS` for new models and Many2Many association tables |
| **Upgrade** | `sync_registry()` — add new tables, association tables, and **nullable** columns |
| **Uninstall** | `drop_addon_tables()` — drop all model tables and `{slug}_%_rel` association tables for the addon prefix |

Column type changes and drops are **not** supported automatically on upgrade.

## Core metadata models

The `core` addon defines platform models in `alycante/addons/core/models/`:

| Model | Purpose |
|-------|---------|
| `core.module` | Addon catalog (slug, name, version) |
| `core.module.installation` | Install state per module |
| `core.users` | User records |
| `core.model` | Registered model metadata |
| `core.model.access` | CRUD access rules (planned enforcement) |

## Related

- [Creating a module](../creating-a-module.md)
- [ORM architecture](../architecture/orm.md)
- [Seed data](seed-data.md)
