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
