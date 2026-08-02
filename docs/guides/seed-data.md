# Seed data

YAML files listed in the manifest `data` key are loaded during **install** and **upgrade**. They create initial database records via the ORM.

## Manifest declaration

```python
"data": ["data/contacts.yaml"],
```

Paths are **relative to the addon root**. Absolute paths and path traversal outside the addon are rejected.

## File format

Root must be a **YAML list** of model blocks:

```yaml
- model: demo.contact
  noupdate: true
  records:
    - name: Alice
      email: alice@example.com
    - name: Bob
      email: bob@example.com
```

### Block fields

| Field | Required | Type | Description |
|-------|----------|------|-------------|
| `model` | Yes | string | ORM model name, e.g. `demo.contact` |
| `records` | No | list of dicts | Field values passed to `Model.create()` |
| `noupdate` | No | bool | Default `false`; if `true`, block skipped on **upgrade** |

## Install vs upgrade

| Phase | `noupdate: false` | `noupdate: true` |
|-------|-------------------|------------------|
| **Install** | Records created | Records created |
| **Upgrade** | Records created again (may duplicate) | Block **skipped** |

Use `noupdate: true` for demo/sample data that should only be inserted once.

Use `noupdate: false` (or omit) for reference data that should be re-applied on upgrade (with care for duplicates).

## Record identity (`yaml_ref` and `id`)

Every ORM model inherits a `yaml_ref` column (`Char`, readonly, unique, indexed). The seeder uses it as a **persistent unique key** for seed records. Records created outside the seeder leave `yaml_ref` empty.

YAML records can declare identity in two ways:

| YAML input | Stored `yaml_ref` | Short ref alias |
|------------|-------------------|-----------------|
| `yaml_ref: custom.document.key` | `custom.document.key` | `id` still registers a short alias if set |
| `id: workspace_blank_page_document` (no `yaml_ref`) | `{model_name}_{id}` → `document.document_workspace_blank_page_document` | `workspace_blank_page_document` |
| neither | *(none — record has no seed identity)* | — |

The auto-generation rule is `{model_name}_{id}` where `model_name` is the block's `model` value (including dots).

`id` is **not** an ORM field. It is stripped before `Model.create()` and only used to:

1. Compute the default `yaml_ref` when `yaml_ref` is omitted.
2. Register a **short ref alias** in the loader's in-memory map for the current file.

Both the short `id` and the full `yaml_ref` resolve `{ ref: ... }` values within the same file load.

### Duplicate protection

Before creating a record with a `yaml_ref`, the loader searches the target model for an existing row with the same value. If one exists, it raises `AlycanteError` — seed identity must be unique across installs. This mainly guards against accidental double-install or duplicate seed rows when a block runs again.

## Referencing other records

Many2one (and similar) fields can reference other seed records with a `ref` mapping:

```yaml
source_document_id:
  ref: workspace_blank_page_document
```

Resolution order:

1. **Short ref** — look up `ref` in the loader's in-memory map (records created earlier in the same file, keyed by YAML `id` or full `yaml_ref`).
2. **Full `yaml_ref`** — if the ref contains `.` (e.g. `document.document_workspace_blank_page_document`) and is not in memory, search all registered models by `yaml_ref` in the database and cache the result.
3. If still unresolved → `AlycanteError: Unknown seed data ref`.

Use short refs within a single file. Use the full `yaml_ref` to reference records from another file or from a previous install:

```yaml
source_document_id:
  ref: document.document_workspace_blank_page_document
```

### Workspace templates example

From `alycante/addons/workspace/data/templates.yaml`:

```yaml
- model: document.document
  noupdate: true
  records:
    - id: workspace_blank_page_document
      name: Blank page
      content_type: markdown
      content_markdown: ""
      is_template: true

- model: workspace.template
  noupdate: true
  records:
    - name: Blank page
      description: Empty markdown page
      is_global: true
      is_default: true
      source_document_id:
        ref: workspace_blank_page_document
```

The document record gets `yaml_ref: document.document_workspace_blank_page_document`. The template's `ref: workspace_blank_page_document` resolves via the short alias registered when the document was created.

## Examples

**Core users** (`alycante/addons/core/data/users.yaml`) — default accounts, typically `noupdate: false`:

```yaml
- model: core.users
  records:
    - name: Admin
      login: admin
```

**Demo contacts** (`alycante/addons/demo/data/contacts.yaml`) — sample data:

```yaml
- model: demo.contact
  noupdate: true
  records:
    - name: Alice
      email: alice@example.com
```

## Validation

The loader (`alycante/modules/data_loader.py`) raises `AlycanteError` when:

- File is not a YAML list
- Block is not a dict
- `model` is missing or empty
- `records` is not a list
- Model is not registered in the ORM
- Path escapes the addon directory
- `id` or `yaml_ref` is set but not a non-empty string
- Duplicate YAML `id` within the same file
- `yaml_ref` already exists on the target model (duplicate seed identity)
- `{ ref: ... }` references an unknown seed record

## Loading flow

```mermaid
flowchart TD
  install[install_module]
  upgrade[upgrade_module]
  manifest[Read manifest data]
  loader[data_loader.load_manifest_data_file]
  create[Model.create per record]

  install --> manifest
  upgrade --> manifest
  manifest --> loader
  loader --> create
```

Install calls `_load_install_data()` (all blocks). Upgrade calls `_load_manifest_data(upgrade=True)` which skips `noupdate: true` blocks.

## Related

- [Manifest reference](../manifest.md)
- [Models](models.md)
- [Module lifecycle](../architecture/module-lifecycle.md)
- [Creating a module](../creating-a-module.md)
