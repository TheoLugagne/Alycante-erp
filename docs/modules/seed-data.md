# Seed Data Loader (`data_loader.py`)

## Purpose & Scope

Addons declare YAML seed files in `__manifest__.py` under `"data": ["data/..."]`. During `install_module()` and `upgrade_module()`, `alycante/modules/data_loader.py` parses each YAML file, resolves cross-record relational references (`{ ref: ... }`), enforces record identity uniqueness via the ORM's built-in `yaml_ref` column, and creates records under `env.sudo()`.

## Key Files & Symbols

- `alycante/modules/data_loader.py`:
  - `load_manifest_data_file(env, addon_slug, data_path, *, upgrade=False)`: Main entry point that loads one YAML seed file.
  - `_resolve_data_file(addon_slug, data_path)`: Resolves `data_path` relative to `get_addon_root(addon_slug)` and blocks path traversal outside the addon root.
  - `_parse_data_document(addon_slug, data_path, raw)`: Validates the YAML root list and model blocks (`model`, `noupdate`, `records`).
  - `_seed_yaml_ref(model_name, record)`: Computes the persistent `yaml_ref` key from explicit `yaml_ref` or `{model_name}_{id}`.
  - `_resolve_seed_record(record, env, external_ids)` & `_resolve_seed_value(value, env, external_ids)`: Strips `id` and `yaml_ref` keys from field values and recursively resolves `{"ref": "<target>"}` dicts into integer record IDs.
  - `_lookup_yaml_ref_in_db(env, ref, external_ids)`: Searches all registered models in the database for `yaml_ref == ref` when a dotted reference is not in the current file's in-memory `external_ids` map.
- `alycante/modules/installation.py` — `_load_manifest_data(env, slug, manifest, *, upgrade=False)`: Syncs `core.model` and `core.field` rows for `[slug]` first (so `core.model.access` seed rows can look up `core.model`), then calls `load_manifest_data_file()` for each path in `manifest["data"]`.

## Architecture & Data Flow

### 1. YAML Document & Block Schema

Each file listed in `manifest["data"]` must parse to a top-level YAML `list` (an empty YAML file `None` is treated as `[]`). Every item in the list is a model block mapping:

```yaml
- model: workspace.template
  noupdate: true
  records:
    - id: default_blank_template
      name: Blank page
      is_global: true
      source_document_id:
        ref: workspace_blank_page_document
```

| Block Key | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `model` | `str` | Yes | — | Registered ORM model name (e.g. `"core.users"`, `"demo.contact"`). Must exist in `env.registry`. |
| `noupdate` | `bool` | No | `False` | Controls upgrade behavior (must be a `bool` when set). |
| `records` | `list[dict]` | No | `[]` | List of record value dictionaries passed to `env.sudo()[model_name].create(vals)`. |

### 2. Record Identity (`id` vs `yaml_ref`)

Every Alycante ORM model automatically includes a stored column `yaml_ref = fields.Char(readonly=True, unique=True, index=True)`. Seed records can declare identity using `id`, `yaml_ref`, or both:

1. **Explicit `yaml_ref`**: If a record dict sets `yaml_ref: "custom.seed.key"`, `_seed_yaml_ref()` returns `"custom.seed.key"`.
2. **Short `id` (`xml_id`)**: If `yaml_ref` is omitted and `id: "alice"` is set on a block with `model: "demo.contact"`, `_seed_yaml_ref()` auto-generates `yaml_ref = f"{model_name}_{id}"` → `"demo.contact_alice"`.
3. **Both `id` and `yaml_ref` omitted**: `_seed_yaml_ref()` returns `None` (the created record has `yaml_ref = None`).
4. **Field stripping**: `_resolve_seed_record()` strips both `"id"` and `"yaml_ref"` from `vals` before resolving field values; `load_manifest_data_file()` then sets `vals["yaml_ref"] = yaml_ref` when `yaml_ref is not None`.
5. **In-memory alias registration (`external_ids`)**:
   - After creating (or matching an existing `noupdate` record on upgrade), the loader registers the record's integer database `.id` in `external_ids` (a per-file `dict[str, int]`):
     - If `id` (`xml_id`) was set, registers `external_ids[xml_id] = record_id` (raising `AlycanteError("Duplicate seed data id ...")` if `xml_id` was already used in the same file).
     - If `yaml_ref` was set/generated, registers `external_ids[yaml_ref] = record_id`.

### 3. Install vs Upgrade & Duplicate Protection

For each record in a block:

1. **Record has a `yaml_ref` (`yaml_ref is not None`)**:
   - Searches `existing = Model.search([("yaml_ref", "=", yaml_ref)], limit=1)`.
   - **If `existing` is found**:
     - When `upgrade=True` and `noupdate=True`: **Skips creation/modification** of the existing record, registers `external_ids[xml_id] = existing.id` and `external_ids[yaml_ref] = existing.id` (so later records in the file can still reference it via `{ ref: ... }`), and continues to the next record.
     - Otherwise (install mode, or `upgrade=True` with `noupdate=False`): Raises `AlycanteError(f"Seed data yaml_ref {yaml_ref!r} already exists on {model_name!r}.")`.
   - **If `existing` is not found**:
     - Even when `upgrade=True` and `noupdate=True`, a **newly added** seed record whose `yaml_ref` does not yet exist in the database **is created**!
2. **Record has no `yaml_ref` (`id` and `yaml_ref` both omitted)**:
   - When `upgrade=True` and `noupdate=True`: Skipped (`continue`) to avoid duplicating anonymous seed rows on upgrade.
   - Otherwise: Created via `Model.create(vals)`.

### 4. Relational Reference Resolution (`{ ref: ... }`)

Any field value (or nested list/dict item inside a field value, such as Many2Many ID lists `[{ ref: ... }]`) that is a single-key dict `{"ref": "<target>"}` is resolved by `_resolve_seed_value()` to an `int` database ID:

1. **In-file lookup (`external_ids.get(ref)`)**: Checks the current file's `external_ids` map. Matches either a short `id` (e.g. `ref: workspace_blank_page_document`) or a full `yaml_ref` created/matched earlier in the same YAML file.
2. **Cross-file / Cross-addon DB lookup (`_lookup_yaml_ref_in_db`)**:
   - If not in `external_ids` and `"." in ref`, iterates over `env.registry.items()` and runs `env[model_name].search([("yaml_ref", "=", ref)], limit=1)`.
   - When found, caches `external_ids[ref] = int(found.id)` and returns the integer ID.
3. **Unresolved error**: If neither lookup finds a record, raises `AlycanteError(f"Unknown seed data ref {ref!r}.")`.

## Invariants & Gotchas

- **Short `id` refs only work within the same YAML file**: `_lookup_yaml_ref_in_db()` returns `None` immediately if `"." not in ref`. To reference a seed record defined in another YAML file or another addon, you **must** use its full `yaml_ref` (e.g. `ref: document.document_workspace_blank_page_document` or `ref: core.groups_group_internal`), which contains a dot from `{model_name}_{id}`.
- **`noupdate: false` with `id`/`yaml_ref` fails on upgrade**: Because `load_manifest_data_file` raises `AlycanteError("Seed data yaml_ref ... already exists")` when `existing` is found and not `(upgrade and noupdate)`, any seed record that declares `id` or `yaml_ref` **must** be placed in a block with `noupdate: true` if the module will ever be upgraded.
- **Path traversal is blocked**: `_resolve_data_file()` resolves `(addon_root / data_path).resolve()` and checks `.relative_to(addon_root)`, raising `AlycanteError` if a path is absolute or escapes the addon directory.

## How to Extend or Modify

- **Seeding `core.model.access` rules for a new addon**:
  - Create `data/access.yaml` with `model: core.model.access` and `noupdate: true`:
    ```yaml
    - model: core.model.access
      noupdate: true
      records:
        - id: access_myapp_contact_internal
          model_name: myapp.contact
          group_name: Internal
          perm_read: true
          perm_write: true
          perm_create: true
          perm_unlink: true
    ```
  - Remember that `CoreModelAccess.create()` automatically resolves `model_name` → `model_id` (possible because `_load_manifest_data` runs `sync_models_and_fields` before loading YAML files) and `group_name` → `group_id`.
- **See also**: [`./manifest.md`](./manifest.md), [`./lifecycle.md`](./lifecycle.md), and [`./creating-a-module.md`](./creating-a-module.md).
