# Workspace Models & Scoped Access Control

## Purpose & Scope

The `workspace` addon (`alycante/addons/workspace/`) introduces `workspace.workspace` containers, extends `document.document` (`DocumentWorkspaceExtension`) to organize pages into a tree per workspace, tracks per-user favorites (`workspace.favorite`) and recent views (`workspace.page.view`), and enforces workspace-level ownership on reads and mutations across all workspace-scoped models via `alycante/addons/workspace/access.py`.

## Key Files & Symbols

- `alycante/addons/workspace/models/Workspace.py` — `Workspace` (`_name = "workspace.workspace"`, inherits `WorkspaceScopedAccess, Model`): Defines `name`, `description`, `page_ids`, `property_definition_ids`, `template_ids` (plus automatic ORM ownership fields `user_id` and `group_id`).
- `alycante/addons/workspace/models/DocumentExtension.py` — `DocumentWorkspaceExtension` (`_inherit = "document.document"`, `_sequence = 10`): Adds hierarchy, workspace relations, `_check_access`, `_validate_parent_cycle`, and `_on_create`/`_on_write` hooks.
- `alycante/addons/workspace/models/Favorite.py` — `Favorite` (`_name = "workspace.favorite"`): Per-user starred pages (`user_id`, `document_id`) with `_validate_unique_pair`.
- `alycante/addons/workspace/models/PageView.py` — `PageView` (`_name = "workspace.page.view"`): Per-user recent page view timestamps (`user_id`, `document_id`, `last_viewed`).
- `alycante/addons/workspace/access.py` — `SCOPED_MODELS`, `WorkspaceScopedAccess`, `can_manage_workspace`, `assert_can_manage_workspace`, `workspace_ids_for`, `enforce_workspace_scope`.
- `alycante/addons/workspace/data/permissions.yaml` — Model-level ACLs (`core.model.access`) for `Administration` and `Internal` groups.

## Architecture & Data Flow

1. **Workspace Container (`workspace.workspace`)**:
   - Fields:
     - `name` (`fields.Char(required=True)`), `description` (`fields.Text()`).
     - `page_ids` (`fields.One2Many("document.document", inverse="workspace_id")`).
     - `property_definition_ids` (`fields.One2Many("workspace.property.definition", inverse="workspace_id")`).
     - `template_ids` (`fields.One2Many("workspace.template", inverse="workspace_id")`).
     - `user_id` (`Many2One("core.users")`) and `group_id` (`Many2One("core.groups")`): Automatically injected by the ORM onto all non-core models (`alycante/orm/access.py`) to track record ownership.
     - When `project_workspace` is installed, `project_id` (`Many2One("project.project")`) is also added (see [`../addon-project/workspace-integration.md`](../addon-project/workspace-integration.md)).
2. **Document Workspace Extension (`DocumentWorkspaceExtension`)**:
   - Extends `document.document` with:
     - `workspace_id` (`Many2One("workspace.workspace", index=True, ondelete="cascade")`)
     - `parent_id` (`Many2One("document.document", index=True, ondelete="set null")`) and `child_ids` (`One2Many("document.document", inverse="parent_id")`)
     - `sequence` (`Integer(default=10)`), `icon` (`Char()`), `is_template` (`Boolean(default=False)`)
     - One2Many inverses: `property_value_ids`, `embedded_database_ids`, `link_source_ids`, `link_target_ids`, `favorite_ids`, `page_view_ids`
     - *(Note: `DocumentWorkspaceExtension` does not define `cover_image` or `is_archived` fields; only `icon` and `is_template` are present on `document.document`.)*
   - **Parent Cycle Detection (`_validate_parent_cycle`)**:
     - Called in `_on_write` whenever `"parent_id"` is in `vals`.
     - Rejects self-parenting (`int(parent_id) == int(document_id)` → `ValidationError("A document cannot be its own parent.")`).
     - Walks upward through `parent.read(["parent_id"])` tracking `seen: set[int]`. If an ancestor repeats, raises `ValidationError("Parent assignment would create a cycle.")`.
   - **Link Synchronization (`_on_create`, `_on_write`)**:
     - On create, calls `sync_document_links(recordset.env, id)` for each created document.
     - On write, if `CONTENT_FIELDS` (`{"content_html", "content_markdown", "content_text", "content_type"}`) intersects `vals.keys()`, calls `sync_document_links(recordset.env, id)` (see [`./wikilinks-and-graph.md`](./wikilinks-and-graph.md)).
3. **User Activity Models (`workspace.favorite` & `workspace.page.view`)**:
   - `workspace.favorite` links `user_id` (`core.users`, `ondelete="cascade"`) and `document_id` (`document.document`, `ondelete="cascade"`). `_validate_unique_pair` prevents duplicate `(user_id, document_id)` rows on `create` and `_on_write`.
   - `workspace.page.view` stores `user_id`, `document_id`, and `last_viewed` (`fields.Datetime(required=True, index=True)`).
   - In `data/permissions.yaml`, `Internal` users have `perm_read: true`, `perm_write: true`, `perm_create: true`, `perm_unlink: true` on both `workspace.favorite` and `workspace.page.view` so any logged-in user can favorite and record page views on any page they can read.
4. **Workspace-Scoped Access Control (`alycante/addons/workspace/access.py`)**:
   - `SCOPED_MODELS` contains:
     - `"workspace.workspace"`
     - `"document.document"`
     - `"workspace.property.definition"`
     - `"workspace.property.value"`
     - `"workspace.template"`
     - `"workspace.embedded.database"`
     - `"workspace.link"`
   - `WorkspaceScopedAccess` (mixin on `Workspace`, `Link`, `Template`, `PropertyDefinition`, `PropertyValue`, `EmbeddedDatabase`, and mirrored on `DocumentWorkspaceExtension`) sets:
     - `_record_access_domain(cls, env)`: Restricts `search()` and `read()` through `workspace_access_domain(env, model_name)`:
       - `workspace.workspace` → workspaces whose `user_id` is the user or whose `group_id` is one of their groups. Unowned workspaces are visible to superusers only.
       - `workspace.property.definition`, `workspace.template` → same rule on `workspace_id`; global templates are readable by everyone.
       - `document.document` → pages follow their workspace; standalone documents follow the default owner domain (unowned, own, or group); source documents of global templates are readable by everyone.
       - `workspace.property.value`, `workspace.embedded.database`, `workspace.link` → follow their document(s).
     - `_check_access(cls, recordset, operation, vals=None) -> bool`: Delegates to `enforce_workspace_scope(recordset, operation, vals)`.
   - **How `enforce_workspace_scope` works**:
     - Only intercepts `operation in {"create", "write", "unlink"}` for models in `SCOPED_MODELS`.
     - Resolves related workspace IDs via `workspace_ids_for(recordset, vals)`:
       - `workspace.workspace` → record IDs themselves.
       - `document.document`, `workspace.property.definition`, `workspace.template` → `workspace_id` on existing records and/or `vals["workspace_id"]`.
       - `workspace.property.value`, `workspace.embedded.database` → `document_id` → parent document's `workspace_id`.
       - `workspace.link` → both `source_id` and `target_id` → parent documents' `workspace_id`.
     - If no concrete (non-`None`) `workspace_id` is found, returns `False` so the ORM falls back to standard ACL / record ownership checks (e.g., standalone documents with `workspace_id=None` or global templates with `is_global=True, workspace_id=None`).
     - For every concrete `workspace_id`, calls `assert_can_manage_workspace(env, workspace_id)`, which checks `can_manage_workspace(env, workspace_id)`:
       - Returns `True` if `env.su`, `not access_enforced(env)`, or `is_superuser(env)`.
       - Otherwise reads `["user_id", "group_id"]` on `workspace.workspace` via `env.sudo()` and checks `_record_is_owned_by(row, env)` (i.e. `workspace.user_id == env.uid` or `workspace.group_id` is in the user's groups).
       - Raises `AccessError("You are not allowed to modify this workspace.")` if the user does not own the workspace.
     - If `None in workspace_ids` (e.g. a batch mixing workspace-bound and standalone records, or creating a `workspace.workspace` where `ids` is empty), returns `False` so standard ACLs also run; otherwise returns `True` (granting mutation access to the workspace owner even though `Internal` has `perm_write: false` on `document.document` and `workspace.*` in `permissions.yaml`).

## Invariants & Gotchas

- **Mixed Standalone and Workspace Documents**: Because `enforce_workspace_scope` returns `False` whenever `None in workspace_ids`, standalone `document.document` records (`workspace_id=None`) continue to use standard `core` ACLs, whereas workspace pages (`workspace_id=<id>`) authorize `create`/`write`/`unlink` solely through `can_manage_workspace(env, workspace_id)`.
- **Creating a New `workspace.workspace`**: During `env["workspace.workspace"].create(vals)`, `recordset._ids` is empty, so `workspace_ids_for` returns `[]` and `enforce_workspace_scope` returns `False`. This means creating a workspace requires model-level `perm_create` on `workspace.workspace` (granted to `Administration` by default, or any group given `perm_create` on `workspace.workspace`). Once created, a workspace owned by an `Internal` user (`user_id` or `group_id`) can be edited (`write`/`unlink`) and populated with pages by that owner via `enforce_workspace_scope`.
- **Cycle Validation Runs on `_on_write`**: `DocumentWorkspaceExtension._validate_parent_cycle` runs in `_on_write` when `"parent_id"` is in `vals`. Because `_on_write` executes inside the same database transaction as `write()`, raising `ValidationError` rolls back the invalid `parent_id` update.

## How to Extend or Modify

- **Adding a New Workspace-Scoped Model**:
  1. Inherit from `(WorkspaceScopedAccess, Model)` in `alycante/addons/workspace/models/`.
  2. Add the model's `_name` to `SCOPED_MODELS` in `alycante/addons/workspace/access.py`.
  3. Add the model's read rule to `workspace_access_domain(env, model_name)` and update `workspace_ids_for(recordset, vals)` in `alycante/addons/workspace/access.py` to resolve the model's `workspace_id` (either directly via ` _ids_from_m2o_field` or indirectly via `_document_ids_from_field`).
  4. Add `Administration` and `Internal` (`perm_read: true`) access rules in `alycante/addons/workspace/data/permissions.yaml`.
