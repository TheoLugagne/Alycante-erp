# Writing Models in Addons

## Purpose & Scope

This guide provides practical patterns and rules for authoring, extending, and seeding ORM models in `addons/<slug>/models/`, overriding `create()`, implementing lifecycle hooks (`_check_write`, `_on_create`, `_on_write`, `_on_unlink`), and using `yaml_ref` for seed data.

## Key Files & Symbols

- `alycante/orm/__init__.py` — Exports `Model`, `fields`, `Environment`, `TableManager`, `ValidationError`, `Rule`, `RequiredRule`, `MaxLengthRule`, `InListRule`, `UniqueRule`.
- `alycante/decorators/__init__.py` — Exports `depends`, `onchange`.
- `alycante/modules/registry.py` — `_iter_addon_module_files(addon_name, "models")`, `_import_model_modules(addon_name, registry)`.
- `alycante/modules/data_loader.py` — `load_manifest_data_file(env, addon_slug, data_path, *, upgrade=False)`, `_seed_yaml_ref()`.
- `alycante/orm/models.py` — `Model`, `_CreateContext`, `_create_wrapper_class()`.

## Architecture & Data Flow

### Model File Discovery Rules (`models/__init__.py`)

When `load_addon(slug)` imports an addon's `models/` directory (`_iter_addon_module_files` in `alycante/modules/registry.py`):

| Directory Contents | What Gets Imported |
|--------------------|--------------------|
| `models/__init__.py` exists | **Only `models/__init__.py` is imported.** Any `models/Foo.py` not imported by `models/__init__.py` is ignored! |
| No `models/__init__.py` | Every `models/*.py` file (sorted alphabetically, excluding `_*.py`) is imported directly. |

**Best practice**: Always create `models/__init__.py` and explicitly import every model and extension class in dependency order:
```python
# alycante/addons/myaddon/models/__init__.py
from .Category import Category
from .Item import Item
from .ItemExtension import ItemExtension

__all__ = ["Category", "Item", "ItemExtension"]
```

### Naming Conventions & Class Attributes

```python
from alycante.orm import Model, fields


class ProjectTask(Model):
    _name = "project.task"           # Required on base/classical models: "<addon_slug>.<entity>"
    _description = "Project Task"    # Human-readable label synced to core.model
    _rec_name = "name"               # Field used by name_get() (defaults to "name")
    _order = "id desc"               # Optional convention; page views specify default list order

    name = fields.Char(required=True, string="Title")
    is_done = fields.Boolean(default=False)
```

| Class Attribute | Default | Role |
|-----------------|---------|------|
| `_name` | `None` | Technical model identifier (`"{addon_slug}.{name}"`). Must start with `{addon_slug}.` so `drop_addon_tables()` and `unregister_prefix()` clean it up on uninstall. |
| `_table` | `_name.replace(".", "_")` | PostgreSQL table name (e.g. `project_task`). Must match `^[a-z][a-z0-9_]*$`. |
| `_description` | `None` | Human-readable model description stored in `core.model`. |
| `_rec_name` | `"name"` | Field read by `name_get()` to build `display_name`. Falls back to the first `Char` field, then `f"#{id}"`. |
| `_auto` | `True` | When `True`, `TableManager` creates/syncs/drops the SQL table. |
| `_sequence` | `16` | Merge priority for `_inherit` extension classes (lower runs first). |

### Lifecycle Hooks vs Overriding `create()`

The ORM provides four classmethod lifecycle hooks (`LIFECYCLE_HOOKS` in `alycante/orm/inheritance.py`) plus cooperative `create()` overriding:

| Hook / Method | Signature | When Invoked | Transaction State |
|---------------|-----------|--------------|-------------------|
| `create` (instance method) | `def create(self, vals: dict \| Sequence[dict]) -> Recordset:` | Before SQL `INSERT` | Inside `create()` before commit; call `super().create(vals)` (on base model) or `Model.create(self, vals)` (on extension class) |
| `_check_write` | `@classmethod def _check_write(cls, recordset: Recordset, vals: dict[str, Any]) -> None:` | Inside `write()` **before** SQL `UPDATE` and commit | Raise `ValidationError` or `AlycanteError` to abort the write |
| `_on_create` | `@classmethod def _on_create(cls, recordset: Recordset, vals_list: list[dict[str, Any]]) -> None:` | At the end of `create()` **after** `env.cr.commit()` | `recordset` contains the newly created IDs |
| `_on_write` | `@classmethod def _on_write(cls, recordset: Recordset, vals: dict[str, Any]) -> None:` | At the end of `write()` **after** `env.cr.commit()` | `recordset` contains the updated IDs |
| `_on_unlink` | `@classmethod def _on_unlink(cls, recordset: Recordset) -> None:` | At the end of `unlink()` **after** `env.cr.commit()` | Rows are already deleted from SQL; `recordset.ids` still holds the deleted IDs |

Example of `_check_write` and `_on_write`:
```python
from alycante.exceptions import ValidationError
from alycante.orm import Model, fields


class Milestone(Model):
    _name = "project.milestone"

    name = fields.Char(required=True)
    start_date = fields.Date()
    end_date = fields.Date()

    @classmethod
    def _check_write(cls, recordset, vals):
        if "start_date" not in vals and "end_date" not in vals:
            return
        for row in recordset.read(["start_date", "end_date"]):
            start = vals.get("start_date", row.get("start_date"))
            end = vals.get("end_date", row.get("end_date"))
            if start and end and end < start:
                raise ValidationError("End date cannot precede start date.")
```

### Seed Data & `yaml_ref`

Every `Model` inherits `yaml_ref = Char(readonly=True, index=True, unique=True)` from `alycante/orm/models.py`. When `load_manifest_data_file()` (`alycante/modules/data_loader.py`) loads YAML files listed in `manifest["data"]`:
1. If a YAML record specifies `id: my_xml_id` (or explicit `yaml_ref: ...`), `_seed_yaml_ref()` generates `yaml_ref = f"{model_name}_{xml_id}"` (e.g. `"project.status_todo"`).
2. Because `create()` allows writing `readonly=True` fields (`if field.readonly and not create: continue` in `_split_values` and `_prepare_values`), `vals["yaml_ref"]` is persisted on insert but cannot be overwritten by later `write()` calls.
3. On module upgrade (`upgrade=True`), if a YAML block has `noupdate: true` and a row with that `yaml_ref` already exists in PostgreSQL, the existing row is preserved unchanged while still registering its database ID in `external_ids` so `{ref: my_xml_id}` relational references resolve cleanly.
4. `{ref: ...}` lookups check `external_ids` from the current YAML file first, then fall back to `_lookup_yaml_ref_in_db()` if the referenced string contains a dot (e.g. `{ref: core.groups_group_admin}`).

### Programmatic Usage

To use models in standalone scripts or CLI tools outside Django HTTP requests:
```python
from alycante import bootstrap
from alycante.orm.commands import Command

# Load specific addons (or omit addons=... to load all DB-installed modules)
env = bootstrap(addons=["core", "project"])

Project = env["project.project"]
Task = env["project.task"]

project = Project.create({"name": "Website Redesign"})
task = Task.create({
    "name": "Design landing page",
    "project_id": project.id,
})

# Read scalar and relational fields
print(project.read(["name", "task_ids"], expand_relational=True))

# Update via write()
task.write({"name": "Design & prototype landing page"})

# Delete
task.unlink()
project.unlink()
```

## Invariants & Gotchas

- **Model `_name` prefix must match the addon slug**: When `uninstall_module(env, slug)` runs, `TableManager.drop_addon()` drops tables for models whose `_name` starts with `f"{slug}."` (and `{slug}_%` tables). Defining a base model with `_name = "other.thing"` inside `addons/myaddon/` will leave orphaned tables and registry entries on uninstall.
- **Avoid infinite recursion in `_on_write` hooks**: If an `_on_write` hook calls `recordset.write(...)` on the same model, guard against re-entrancy with a module-level flag or check `if "target_field" not in vals: return`.
- **`create()` on non-empty recordset raises `ValueError`**: Always call `env["model.name"].create(vals)` on the empty model recordset, never on a browsed or searched recordset (`record.create(...)`).

## How to Extend or Modify

- **Add a new model to an addon**:
  1. Create `addons/<slug>/models/<ModelName>.py` subclassing `Model` with `_name = "<slug>.<model>"`.
  2. Export the class in `addons/<slug>/models/__init__.py`.
  3. Add access rules for `Admin` and `Internal` groups in `addons/<slug>/data/permissions.yaml` and ensure `"data/permissions.yaml"` is listed in `addons/<slug>/__manifest__.py` `data`.
  4. Run `./setup/run-cli.sh upgrade <slug>` (if already installed) or `./setup/run-cli.sh install <slug>` to create the PostgreSQL table and sync metadata.
