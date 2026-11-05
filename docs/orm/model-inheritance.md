# Model Inheritance

## Purpose & Scope

This document explains how Alycante composes ORM models across addons using three inheritance mechanisms in `alycante/orm/inheritance.py` and `ModelRegistry.resolve_inheritance()` (`alycante/orm/models.py`):
1. **Extension inheritance** (`_inherit = "target.model"`, in-place modification on the same SQL table)
2. **Classical inheritance** (`_name = "new.model"` + `_inherit = "parent.model"`, new SQL table copying fields/methods)
3. **Delegation inheritance** (`_inherits = {"parent.model": "fk_field"}`, separate child and parent SQL tables linked by `Many2One`)

## Key Files & Symbols

- `alycante/orm/inheritance.py`
  - `InheritanceMode`: Enum (`base`, `extension`, `classical`, `delegation`).
  - `ExtensionSpec(cls, addon, sequence)`, `ClassicalSpec(cls, addon)`, `DelegationSpec(cls, addon)`.
  - `LIFECYCLE_HOOKS`: `frozenset({"_on_create", "_check_write", "_on_write", "_on_unlink"})`.
  - `_DELEGATION_SKIP_FIELDS`: `frozenset({"id", "create_uid", "create_date", "write_uid", "write_date", "user_id", "group_id"})`.
  - `classify_model(cls) -> InheritanceMode`: Determines how `MetaModel` registers `cls`.
  - `extension_target(cls) -> str`, `classical_parents(cls) -> list[str]`.
  - `sort_extensions(specs) -> list[ExtensionSpec]`: Sorts by `(spec.sequence, spec.addon, spec.cls.__name__)`.
  - `snapshot_model_inheritance_state(cls)` & `restore_model_inheritance_state(cls)`: Saves and restores pristine `_fields` and class methods so `resolve_inheritance()` is idempotent across addon reloads/uninstalls.
  - `merge_extension_fields(base, extensions)`, `merge_extension_methods(base, extensions)`, `_chain_lifecycle_hooks(hook_name, handlers)`.
  - `merge_classical_fields(child, parents)`, `merge_classical_methods(child, parents)`.
  - `validate_delegation_inherits(child, inherits)`, `merge_delegation_fields(child, inherits, parents)`.
- `alycante/orm/models.py`
  - `ModelRegistry.register()`, `register_extension()`, `register_classical()`, `register_delegation()`, `resolve_inheritance()`, `unregister_prefix(prefix)`, `_reapply_extension_inheritance(target_names)`.

## Architecture & Data Flow

### Classification Rules (`classify_model`)

When `MetaModel.__new__` creates a `Model` subclass with `register=True`:
1. If `_inherits` is a non-empty `dict` -> **`InheritanceMode.delegation`** (`register_delegation`).
2. Else if `_inherit` is `None` -> **`InheritanceMode.base`** (`register`).
3. Else if `_inherit` is a `str`:
   - If `_name` is `None` or `_name == _inherit` -> **`InheritanceMode.extension`** (`register_extension`). (`MetaModel` sets `namespace["_name"] = inherit` when `_name is None`.)
   - If `_name != _inherit` -> **`InheritanceMode.classical`** (`register_classical`).
4. Else if `_inherit` is a `list[str]`:
   - `_name` is required (raises `AlycanteError` if `None`).
   - If `_name in _inherit` -> **`InheritanceMode.extension`**.
   - Otherwise -> **`InheritanceMode.classical`**.

### The `resolve_inheritance()` Pipeline

`ModelRegistry.resolve_inheritance()` runs at the end of every `load_addon()` and `reload_addon()` call in a strict 7-stage order:

```mermaid
flowchart TD
  S1["1. Validate & merge Extensions\n(restore_model_inheritance_state -> sort_extensions -> merge_extension_fields/methods)"] --> S2["2. Resolve Classical models\n(_resolve_classical_models in topological parent order)"]
  S2 --> S3["3. Resolve Delegation models\n(_resolve_delegation_models -> validate_delegation_inherits -> merge_delegation_fields)"]
  S3 --> S4["4. validate_relational_fields(self)"]
  S4 --> S5["5. validate_computed_fields(self)"]
  S5 --> S6["6. validate_onchange_handlers(self)"]
  S6 --> S7["7. validate_filestore_fields(self)"]
```

#### Stage 1: Extension Inheritance (`_pending_extensions`)

- Verifies every target model name in `_pending_extensions` exists in `self._models` (otherwise raises `AlycanteError`).
- Calls `restore_model_inheritance_state(base)` so repeated calls do not duplicate fields or chain hooks multiple times.
- Sorts specs by `(sequence, addon, cls.__name__)` (`_sequence` defaults to `16`).
- **Field merging (`merge_extension_fields`)**: Copies base fields, then overlays each extension's fields. Note: `MetaModel` automatically injects `user_id` and `group_id` on every addon model class, so extensions copy matching `user_id`/`group_id` descriptors harmlessly. If an extension changes the `_type` of an existing field and either the existing or new field has `required=True`, `_validate_field_override()` raises `AlycanteError`.
- **Method & hook merging (`merge_extension_methods`)**:
  - Regular methods and properties follow **last-extension-wins** (`setattr(base, attr_name, value)`).
  - Lifecycle hooks in `LIFECYCLE_HOOKS` (`_on_create`, `_check_write`, `_on_write`, `_on_unlink`) are **chained** in order: `[base_hook, ext1_hook, ext2_hook, ...]` via `_chain_lifecycle_hooks()`.
- Stores `base._extension_classes = tuple(spec.cls for spec in sorted_specs)`.

#### Stage 2: Classical Inheritance (`_pending_classical`)

- Iteratively resolves children whose `classical_parents(child)` have all been resolved (after extensions have been applied to those parents, so classical children inherit extension fields too).
- Detects missing parents or circular classical inheritance chains and raises `AlycanteError`.
- Calls `restore_model_inheritance_state(child)`, merges parent `_fields` in parent list order with child field overrides winning (`merge_classical_fields`), copies parent methods not overridden on `child` (`merge_classical_methods`), and sets `child._inherit_parents = tuple(parents)`.
- Each classical child has its own PostgreSQL table (`child._table`).

#### Stage 3: Delegation Inheritance (`_pending_delegation`)

- Validates via `validate_delegation_inherits(child, inherits)` that every `{parent_name: fk_field}` entry in `child._inherits` has a corresponding `Many2One` field `fk_field` on `child` pointing to `parent_name`.
- Calls `restore_model_inheritance_state(child)` and runs `merge_delegation_fields(child, inherits, parents)`:
  - Copies all fields from each parent except `_DELEGATION_SKIP_FIELDS` (`id`, `create_uid`, `create_date`, `write_uid`, `write_date`, `user_id`, `group_id`) and any field name already defined locally on `child`.
  - Marks each proxied field with `copy.inherited = True`, `copy.inherited_from = parent_name`, and `copy.delegate_via = fk_field`.
- Sets `child._inherits_map = dict(inherits)` and `child._delegation_parents = tuple(...)`.
- **Database & CRUD behavior for delegation**:
  - `TableManager._is_physical_column()` returns `False` when `field.inherited` is `True`, so delegated fields have **no column on the child table**.
  - `create()`: `_split_values()` separates delegated field values by `inherited_from`. If the FK field wasn't explicitly supplied, `commands.create()` inserts a new row into each parent table first, sets `local_vals[fk_field] = parent_row["id"]`, and inserts the child row.
  - `read()`: Reads local columns and `fk_field` from the child table, then recursively calls `read()` on the parent model for requested delegated fields and merges the values into the result dict.
  - `write()`: Splits delegated values and calls `write()` on the parent recordset (using `env.sudo()` if ACL is enforced on the child) before updating local child columns.
  - `unlink()`: Deletes the child row first; for any parent FK in `_inherits_map` configured with `ondelete="cascade"`, deletes the parent record(s) afterward.
  - `search()`: `domains.py` automatically adds `JOIN "<parent_table>" AS __del_<parent> ON __main."<fk>" = __del_<parent>.id` when filtering or ordering on a delegated field.

### Unregistering Addons (`unregister_prefix`)

When an addon is uninstalled or reloaded (`reload_addon(slug)`):
1. `ModelRegistry.unregister_prefix(f"{slug}.")` finds all base models that had extension classes from `slug` (`_extension_classes` or `_pending_extensions`).
2. Removes all models starting with `f"{slug}."` from `_models`, and filters `slug` out of `_pending_extensions`, `_pending_classical`, and `_pending_delegation`.
3. Calls `_reapply_extension_inheritance(affected_targets)` which runs `restore_model_inheritance_state(base)`, re-merges any remaining extensions, and re-runs the 4 validation passes (`validate_relational_fields`, `validate_computed_fields`, `validate_onchange_handlers`, `validate_filestore_fields`).

## Invariants & Gotchas

- **Extensions cannot change the type of a required field**: `_validate_field_override` raises `AlycanteError` if `existing._type != new._type` and `existing.required or new.required`. However, overriding a `Selection` field with an expanded selection list (same `_type == "selection"`, as in `DocumentPdfExtension` adding `("pdf", "PDF")` to `document.document.content_type`) is valid.
- **Cooperative `create()` in extensions vs base**: `create` is NOT in `LIFECYCLE_HOOKS`; it is a normal method on `Model`. When overriding `create(self, vals)` on an extension class (e.g. `alycante/addons/document_pdf/models/DocumentExtension.py`), call `Model.create(self, vals)` (or use `@classmethod def _on_create(cls, recordset, vals_list)` if post-insert logic suffices) because extension methods overwrite `base.create` rather than building a Python MRO subclass chain.
- **Lifecycle hooks (`_on_create`, `_check_write`, `_on_write`, `_on_unlink`) must be `@classmethod`s**: When chained by `_chain_lifecycle_hooks`, each unwrapped handler is called as `handler(cls, recordset, *args, **kwargs)`.

## How to Extend or Modify

- **Extend an existing model in another addon**:
  1. Add the target model's addon to `depends` in `__manifest__.py`.
  2. Create `models/MyExtension.py`:
     ```python
     from alycante.orm import Model, fields

     class DocumentWorkspaceExtension(Model):
         _inherit = "document.document"
         _sequence = 10  # optional, default 16

         workspace_id = fields.Many2One("workspace.workspace", ondelete="cascade", index=True)
     ```
  3. Import `DocumentWorkspaceExtension` in `models/__init__.py`.
