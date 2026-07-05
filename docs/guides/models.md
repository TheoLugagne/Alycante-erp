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

**Note:** `one2many` and `many2many` are not stored as SQL columns in the current version.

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
| **Install** | `init_registry()` — `CREATE TABLE IF NOT EXISTS` for new models |
| **Upgrade** | `sync_registry()` — add new tables and **nullable** columns |
| **Uninstall** | `drop_addon_tables()` — drop all tables for the addon prefix |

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
| `core.permission` | Permission definitions (planned enforcement) |

## Related

- [Creating a module](../creating-a-module.md)
- [ORM architecture](../architecture/orm.md)
- [Seed data](seed-data.md)
