# Access Control (Model ACL & Record Ownership)

## Purpose & Scope

This document explains how Alycante enforces two-tier authorization inside the ORM (`alycante/orm/access.py`):
1. **Model-level RBAC** via `core.model.access` and user groups (`core.groups`, `core.users`).
2. **Record-level ownership** via automatic `user_id` and `group_id` fields (`OWNER_FIELDS`) and optional per-model hooks (`_record_access_domain`, `_check_access`).

## Key Files & Symbols

- `alycante/orm/access.py`
  - `OWNER_FIELDS = ("user_id", "group_id")`, `_PERM_FIELDS = {"read": "perm_read", "write": "perm_write", "create": "perm_create", "unlink": "perm_unlink"}`.
  - `access_enforced(env) -> bool`: Returns `True` when both `"core.model.access"` and `"core.users"` are registered in `env.registry`.
  - `is_superuser(env) -> bool`: Returns `True` if `env.su` is `True` or the user row in `core.users` has `is_superuser=True`.
  - `user_group_ids(env) -> list[int]`: Returns the cached list of `core.groups` IDs for `env.uid` (stored in `env._access_cache["user"]`).
  - `check_access(env, model_name, operation) -> None`: Raises `AccessError` if `env` lacks model-level permission (`"read"`, `"write"`, `"create"`, `"unlink"`).
  - `has_access(env, model_name, operation) -> bool`: Boolean wrapper around `check_access()`.
  - `record_access_domain(env, model) -> list[Any]`: Returns the domain filter automatically prepended to `search()`.
  - `check_record_operation(recordset, operation, vals=None) -> None`: Enforces model + record ACL on `create`, `write`, and `unlink`.
  - `assert_records_readable(recordset) -> None`: Enforces record-level readability on `read()`.
  - `apply_create_defaults(env, model, vals) -> None` & `resolve_create_user_id(env, value, *, present)`: Defaults `user_id` to `env.uid` on `create()`.
  - `eligible_group_ids(env, model_name) -> list[int]` & `eligible_user_ids(env, model_name) -> list[int]`: Returns groups/users that have `core.model.access` rows for `model_name`.
  - `validate_owner_assignment(env, model, vals) -> None`: Raises `ValidationError` if `user_id` or `group_id` in `vals` is set to a user/group without model-level access on `model._name`.
  - `and_domains(left, right) -> list[Any]`: Joins two domains in prefix notation.
- `alycante/addons/core/models/__init__.py` — `CoreModelAccess` (`core.model.access`).
- `alycante/addons/workspace/access.py` — `WorkspaceScopedAccess` (real-world example of custom `_record_access_domain` and `_check_access`).

## Architecture & Data Flow

### When ACL Is Bypassed

All checks in `alycante/orm/access.py` immediately succeed (no-op) when any of the following holds:
1. `env.su is True` (created via `bootstrap()` or `env.sudo()`).
2. `not access_enforced(env)` (e.g. unit tests using a minimal `ModelRegistry` that does not load `core.users` and `core.model.access`).
3. `is_superuser(env)` is `True` (`core.users.is_superuser == True` for `env.uid`).

### Tier 1: Model-Level Access (`core.model.access`)

`CoreModelAccess` (`core_model_access`) links a `model_name` (`core.model`) and a `group_id` (`core.groups`) with four boolean flags: `perm_read`, `perm_write`, `perm_create`, `perm_unlink`.

When `_has_model_perm(env, model_name, operation)` runs:
1. Looks up `group_ids = user_group_ids(env)` (cached per `Environment` in `env._access_cache["user"]`). If the user belongs to no groups, returns `False`.
2. Searches `env.sudo()["core.model.access"]` for any row matching:
   `[("model_name", "=", model_name), ("group_id", "in", group_ids), (perm_field, "=", True)]`.
3. If no row matches, `check_access()` raises `AccessError` (which DRF views convert to HTTP `403 Forbidden`).

### Tier 2: Record Ownership (`user_id` & `group_id`)

`MetaModel.__new__` automatically injects two `Many2One` fields onto every model defined in an addon (`_addon` is set):
- `user_id = Many2One("core.users", ondelete="set null", index=True, string="User")`
- `group_id = Many2One("core.groups", ondelete="set null", index=True, string="Group")`

A record is:
- **Unowned** (`_record_is_unowned`) when both `user_id` is `None` and `group_id` is `None` (typical for system/seed records loaded under `env.sudo()`).
- **Owned by the current user** (`_record_is_owned_by`) when `row["user_id"] == env.uid` OR `row["group_id"] in user_group_ids(env)`.

#### Behavior per CRUD Operation

| Operation | Model-Level Check | Record-Level Check |
|-----------|-------------------|--------------------|
| **`search()`** | Requires `check_access(env, model_name, "read")`. | Prepends `record_access_domain(env, model)` to the search domain: returns records that are **unowned** (`user_id IS NULL AND group_id IS NULL`) OR **owned by `env.uid`** (`user_id = env.uid`) OR **owned by one of user's groups** (`group_id IN user_group_ids`). |
| **`read()`** | Requires `check_access(env, model_name, "read")`. | `assert_records_readable(recordset)`: If `record_access_domain(env, model)` is non-empty, verifies every requested ID is either unowned or owned by the user/group; otherwise raises `AccessError`. |
| **`create()`** | Requires `check_access(env, model_name, "create")` (unless custom `_check_access` returns `True`). | `apply_create_defaults()` sets `vals["user_id"] = env.uid` when `user_id` is omitted or empty (for non-`su` envs). `validate_owner_assignment()` verifies `user_id`/`group_id` have model access. |
| **`write()`** | Checked via `has_access(env, model_name, "write")` for unowned records. | `check_record_operation(recordset, "write", vals)`: **Owned records can be written by their owner even if the user lacks model-level `perm_write`!** Unowned records require model-level `perm_write`. Record owned by someone else raises `AccessError`. |
| **`unlink()`** | Checked via `has_access(env, model_name, "unlink")` for unowned records. | `check_record_operation(recordset, "unlink")`: **Owned records can be deleted by their owner even without model-level `perm_unlink`!** Unowned records require model-level `perm_unlink`. Record owned by someone else raises `AccessError`. |

### Owner Assignment Validation (`validate_owner_assignment`)

On `create()` and `write()`, if a non-superuser sets `user_id` or `group_id`:
- `eligible_group_ids(env, model_name)` finds all groups referenced by any `core.model.access` rule for `model_name`.
- `eligible_user_ids(env, model_name)` finds all users belonging to those eligible groups plus all `is_superuser=True` users.
- Assigning a `user_id` or `group_id` outside those sets raises `ValidationError`.
- The HTTP metadata endpoint (`ModelFieldsView` and `_append_owner_fields` in `alycante/http/views.py`) also attaches `domain: [("id", "in", eligible_ids)]` to `user_id` and `group_id` on form pages so the UI picker only lists eligible owners.

### Custom Model Access Hooks (`_record_access_domain` & `_check_access`)

Models can override default record-level ownership rules by defining two optional `@classmethod` hooks:

1. **`_record_access_domain(cls, env) -> list[Any]`**:
   - Called by `record_access_domain(env, model)`.
   - Return `[]` to allow any user with model-level `perm_read` to search and read all rows regardless of `user_id`/`group_id` (note: `assert_records_readable` also checks `if not record_access_domain(env, model): return`).
   - Or return a custom domain list, applied by both `search()` and `read()` (`assert_records_readable`).
   - On models with this hook, relational expansion drops unreadable x2many records and shows `#id` instead of the label of unreadable many2one targets (`filter_readable_ids`).
   - Linking such records through a parent's one2many field requires write access on them, and `SET`/`CLEAR` leave unreadable rows attached.
2. **`_check_access(cls, recordset, operation: str, vals: dict[str, Any] | None = None) -> bool`**:
   - Called at the start of `check_record_operation(recordset, operation, vals)` for `"create"`, `"write"`, and `"unlink"`.
   - If `_check_access` returns `True`, the operation is immediately permitted (bypassing standard model/owner checks).
   - If `_check_access` raises `AccessError`, the operation is immediately rejected.
   - If `_check_access` returns `False` (or anything other than `True`), `check_record_operation` falls back to standard model + owner ACL checks.

Example in `alycante/addons/workspace/access.py`: `WorkspaceScopedAccess` returns a `_record_access_domain` limited to workspaces the user owns directly or through a group and implements `_check_access` via `enforce_workspace_scope()` so `create`, `write`, and `unlink` on documents, properties, templates, links, and embedded databases are gated by ownership of the parent `workspace.workspace` record.

## Invariants & Gotchas

- **Seed data and system records stay unowned only because `data_loader.py` uses `env.sudo()`**: In `resolve_create_user_id()`, when `env.su` is `True` and `user_id` is explicitly `None` in `vals`, `None` is preserved; if `user_id` is omitted (`present=False`), even `su=True` defaults `user_id` to `env.uid` (`1`). To create an unowned system record programmatically under `sudo()`, pass `"user_id": None` explicitly (as `_replace_page_columns` does for `core.page.list.column`).
- **`env._access_cache` is per-`Environment`**: If you modify a user's `groups` or `is_superuser` flag during a transaction, call `env.clear_cache()` so subsequent ACL checks re-query `core.users`.
- **UI page and menu visibility**: `PageListView` and `MenuListView` (`alycante/http/views.py`) call `has_access(env, page.model, "read")`. If a user's groups have no `core.model.access` row with `perm_read=True` for a page's `model`, the page and its menu entries are automatically hidden from the frontend.

## How to Extend or Modify

- **Grant model permissions in an addon (`data/permissions.yaml`)**:
  1. Add `"data/permissions.yaml"` to `manifest["data"]` in `__manifest__.py`.
  2. Define `core.model.access` records using `model_name` and `group_name` (`CoreModelAccess.create` resolves `model_id`, `group_id`, and `name` automatically):
     ```yaml
     - model: core.model.access
       noupdate: true
       records:
         - id: access_my_model_admin
           model_name: myaddon.item
           group_name: Admin
           perm_read: true
           perm_write: true
           perm_create: true
           perm_unlink: true
         - id: access_my_model_internal
           model_name: myaddon.item
           group_name: Internal
           perm_read: true
           perm_write: false
           perm_create: true
           perm_unlink: false
     ```
