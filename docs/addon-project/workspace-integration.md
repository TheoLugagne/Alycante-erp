# Project–Workspace Integration (`project_workspace` Addon)

## Purpose & Scope

The `project_workspace` addon (`alycante/addons/project_workspace/`) is a bridge module (`depends: ["project", "workspace"]`) that links projects and workspaces bidirectionally (`project.project.workspace_ids` ↔ `workspace.workspace.project_id`), extends both models' form views to expose the relationship, and registers `project.task`, `project.project`, and `project.milestone` shortcuts for workspace inline embedded databases.

## Key Files & Symbols

- `alycante/addons/project_workspace/__manifest__.py` — `manifest`: Declares `depends: ["project", "workspace"]` and pages (`views/WorkspaceFormExtension.tsx`, `views/ProjectFormExtension.tsx`, `views/EmbeddedDatabaseConfigExtension.tsx`).
- `alycante/addons/project_workspace/models/ProjectWorkspaceExtension.py` — `ProjectWorkspaceExtension` (`_inherit = "project.project"`, `_sequence = 10`): Adds `workspace_ids` (`One2Many("workspace.workspace", inverse="project_id", string="Workspaces")`).
- `alycante/addons/project_workspace/models/WorkspaceProjectExtension.py` — `WorkspaceProjectExtension` (`_inherit = "workspace.workspace"`, `_sequence = 10`): Adds `project_id` (`Many2One("project.project", string="Project", index=True, ondelete="set null")`).
- `alycante/addons/project_workspace/views/ProjectFormExtension.tsx` — `pageDefinition` (`id: 'project_workspace.project.form'`, `inherit: 'project.project.form'`, `sequence: 10`): Adds the **Workspaces** tab (`project_workspace.project.form.tab.workspaces`, `sequence: 15`) and `workspace_ids` `one2many_list` field (`options: { edit: 'link' }`).
- `alycante/addons/project_workspace/views/WorkspaceFormExtension.tsx` — `pageDefinition` (`id: 'project_workspace.workspace.form'`, `inherit: 'workspace.workspace.form'`, `sequence: 10`): Appends `project_id` to the Workspace settings form (`/workspace/workspaces/:id`).
- `alycante/addons/project_workspace/views/EmbeddedDatabaseConfigExtension.tsx` — `pageDefinition` (`id: 'project_workspace.embedded-database.config'`, `inherit: 'workspace.embedded-database.config'`, `sequence: 10`): Calls `registerEmbeddedModelShortcuts` for `project.task`, `project.project`, and `project.milestone`.

## Architecture & Data Flow

1. **Bidirectional ORM Relation**:
   - `WorkspaceProjectExtension` adds `project_id = fields.Many2One("project.project", string="Project", index=True, ondelete="set null")` to `workspace.workspace`.
   - `ProjectWorkspaceExtension` adds the inverse `workspace_ids = fields.One2Many("workspace.workspace", inverse="project_id", string="Workspaces")` to `project.project`.
   - Because `ondelete="set null"` is used on `workspace.workspace.project_id`, deleting a project unlinks its associated workspaces rather than cascading deletion to the workspaces and their documents.
2. **Form View Inheritance**:
   - `ProjectFormExtension.tsx` inherits `project.project.form` (`/project/projects/:id`) and inserts a **Workspaces** tab (`sequence: 15`, positioned between `Tasks` at `10` and `Milestones` at `20`). The `workspace_ids` field uses `widget: 'one2many_list'` with `options: { edit: 'link' }` so users can link/unlink existing workspaces from a project.
   - `WorkspaceFormExtension.tsx` inherits `workspace.workspace.form` (`/workspace/workspaces/:id`) and adds the `project_id` Many2One selector to the workspace settings page.
3. **Workspace Embedded Database Shortcuts (`EmbeddedDatabaseConfigExtension.tsx`)**:
   - When `EmbeddedDatabaseConfigExtension.tsx` is loaded by the frontend page registry, it registers three shortcuts via `registerEmbeddedModelShortcuts` (`@/core/embeddedDatabase/registry`):
     1. **`project.task`** — Label: `'Project tasks'`, `viewType: 'kanban'`, `fields: ['name', 'status_id', 'priority', 'due_date', 'assignee_id', 'project_id']`, `domain: []`.
     2. **`project.project`** — Label: `'Projects'`, `viewType: 'table'`, `fields: ['name', 'status_id', 'priority', 'responsible_id']`, `domain: []`.
     3. **`project.milestone`** — Label: `'Milestones'`, `viewType: 'table'`, `fields: ['name', 'project_id', 'due_date', 'status']`, `domain: []`.
   - These shortcuts populate `EmbeddedDatabaseModal` when a user runs the `/embedded_database` slash command in a workspace HTML page (see [`../addon-workspace/embedded-databases.md`](../addon-workspace/embedded-databases.md)).

## Invariants & Gotchas

- **Bridge Addon Pattern**: Neither `project` nor `workspace` depends on the other. All cross-domain fields (`project_id`, `workspace_ids`), form extensions, and embedded database shortcuts must live in `project_workspace` so either base addon can be installed independently.
- **Note on `project.milestone` Shortcut Field Name**: In `EmbeddedDatabaseConfigExtension.tsx`, the `project.milestone` shortcut specifies `fields: ['name', 'project_id', 'due_date', 'status']`, whereas the field on `project.milestone` is `status_id`. When `EmbeddedDatabaseBlock` renders records, it derives columns from the returned record keys (`Object.keys(payload.records[0])`), and `EmbeddedView` filters `columns` via `fields.filter((fieldName) => fieldsByName.has(fieldName))`. If `fields_config` is passed to `WorkspaceEmbeddedRecordsView`, passing an unknown field name like `'status'` in `recordset.read(field_names)` should be avoided or updated to `'status_id'` when modifying milestone shortcuts.

## How to Extend or Modify

- **Adding Project-Scoped Filtering to Embedded Databases**:
  1. Update `EmbeddedDatabaseModal.tsx` or `EmbeddedDatabaseConfigExtension.tsx` to populate `domain` (e.g. `[['project_id', '=', projectId]]`) when creating a `workspace.embedded.database` record inside a workspace that has `project_id` set.
- **Adding Additional Project Models to Embedded Database Shortcuts**:
  1. Add an entry to the `registerEmbeddedModelShortcuts([...])` array in `alycante/addons/project_workspace/views/EmbeddedDatabaseConfigExtension.tsx`.
