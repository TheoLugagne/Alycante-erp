# Embedded Databases (`workspace.embedded.database`)

## Purpose & Scope

Embedded databases allow workspace HTML pages to embed live Table or Kanban views of any registered ORM model directly inside a page. Users trigger the `/embedded_database` slash command in the TipTap editor, select a registered model shortcut from `EmbeddedDatabaseModal`, and `WorkspaceDocumentPanel` renders live `EmbeddedDatabaseBlock` / `EmbeddedView` components for every `data-embedded-database-id` marker found in the page's HTML.

## Key Files & Symbols

- `alycante/addons/workspace/models/EmbeddedDatabase.py` — `EmbeddedDatabase` (`_name = "workspace.embedded.database"`, inherits `WorkspaceScopedAccess, Model`): Stores `document_id`, `model_name`, `view_type` (`"table"` | `"kanban"`), `fields_config` (JSON), `domain` (JSON), and `sequence`.
- `alycante/addons/workspace/controllers/workspace_api.py` — `WorkspaceEmbeddedRecordsView` (`GET /api/workspace/embedded-databases/<int:embedded_database_id>/records/`), `_embedded_fields_config`.
- `alycante/addons/workspace/data/slash_commands.yaml` — Seeds the `embedded_database` slash command (`action_type: builtin`, `target_content_type: html`, `editor_scope: workspace`, `action_key: embedded_database`).
- `frontend/src/core/workspace/workspaceEditorExtensions.ts` — Defines `WORKSPACE_EMBEDDED_DATABASE_EVENT = 'workspace:open-embedded-database-modal'` and imports `workspaceSlashCommandExecutors.ts`.
- `frontend/src/core/workspace/workspaceSlashCommandExecutors.ts` — Registers the `embedded_database` slash command executor via `registerSlashCommandExecutor('embedded_database', ...)`.
- `frontend/src/core/embeddedDatabase/registry.ts` — `EmbeddedModelShortcut`, `registerEmbeddedModelShortcuts`, `getEmbeddedModelShortcuts`, `clearEmbeddedModelShortcuts`.
- `alycante/addons/workspace/views/EmbeddedDatabaseModal.tsx` — `EmbeddedDatabaseModal`, `useEmbeddedDatabaseModal`, `embeddedDatabaseHtml`.
- `alycante/addons/workspace/views/EmbeddedDatabaseBlock.tsx` — `EmbeddedDatabaseBlock`, `EmbeddedDatabaseBlocks`.
- `alycante/addons/workspace/views/EmbeddedDatabaseConfig.tsx` — `EmbeddedDatabaseConfigModal` (`id: 'workspace.embedded-database.config'`, path `/workspace/_embedded-database-config`): Target page definition extended by bridge addons (such as `project_workspace`) to load their `registerEmbeddedModelShortcuts` calls.
- `alycante/addons/workspace/views/workspaceApi.ts` — `fetchEmbeddedDatabaseRecords`, `extractEmbeddedDatabaseIds`.
- `frontend/src/core/components/EmbeddedView/EmbeddedView.tsx` — `EmbeddedView`: Renders either a `<table class="embedded-view__table">` or drag-and-drop `KanbanColumn`/`KanbanCard` board with a link to `fullViewHref`.

## Architecture & Data Flow

1. **Slash Command → Modal Event Flow**:
   - In a workspace HTML page, typing `/embedded` and selecting **Inline database** invokes the `embedded_database` builtin executor in `frontend/src/core/workspace/workspaceSlashCommandExecutors.ts`.
   - The executor deletes the `/embedded` text range from TipTap and dispatches a `window` `CustomEvent`:
     ```ts
     window.dispatchEvent(
       new CustomEvent(WORKSPACE_EMBEDDED_DATABASE_EVENT, { detail: { editor } }),
     )
     ```
   - `useEmbeddedDatabaseModal(documentId)` (mounted inside `WorkspaceDocumentPanel` when `canManage` is true) listens for `'workspace:open-embedded-database-modal'`, captures `detail.editor`, and opens `EmbeddedDatabaseModal`.
2. **Creating the `workspace.embedded.database` Record & HTML Marker**:
   - `EmbeddedDatabaseModal` reads available model shortcuts from `getEmbeddedModelShortcuts()`.
   - Clicking a shortcut calls `createModelRecord('workspace.embedded.database', { document_id, model_name, view_type, fields_config: JSON.stringify(fields ?? ['name']), domain: JSON.stringify([]) })`.
   - Once created, `EmbeddedDatabaseModal` inserts a placeholder `<div>` into the TipTap editor:
     ```html
     <div data-embedded-database-id="<id>" class="embedded-database-block embedded-database-block--placeholder" contenteditable="false"><p>📊 <label></p></div><p></p>
     ```
3. **Extracting Marker IDs & Rendering Live Blocks (`EmbeddedDatabaseBlocks`)**:
   - Below `DocumentEditorBody` in `WorkspaceDocumentPanel`, `EmbeddedBlocksFromEditor` passes `values.content_html` to `<EmbeddedDatabaseBlocks contentHtml={...} />`.
   - `extractEmbeddedDatabaseIds(contentHtml)` (`alycante/addons/workspace/views/workspaceApi.ts`) scans the HTML with regexes `/data-embedded-database-id=["'](\d+)["']/gi` and `/data-embedded-database=["'](\d+)["']/gi` and returns unique numeric IDs in document order.
   - For each ID, `EmbeddedDatabaseBlock` calls `GET /api/workspace/embedded-databases/<id>/records/`.
4. **Backend Record Resolution (`WorkspaceEmbeddedRecordsView`)**:
   - Looks up `workspace.embedded.database` by ID (`MissingError` → 404 if absent).
   - Validates `model_name` exists in `env.registry`.
   - Parses `fields_config` via `_embedded_fields_config` (accepts a JSON list `["name", "status_id"]` or a dict `{"fields": [...]}`) and `domain` via `_parse_json_field` (must be a JSON list).
   - Searches `env[model_name].search(domain, order="id desc")` and reads records with `expand_relational=True`.
   - Returns `{"embedded_database_id", "model_name", "view_type", "records"}`.
5. **Interactive Table & Kanban View (`EmbeddedDatabaseBlock` & `EmbeddedView`)**:
   - `EmbeddedDatabaseBlock` looks up the target model's list page via `useListPageForModel(payload?.model_name)` to obtain `fullViewHref` (`listPage?.path`) and kanban configuration (`listPage?.kanban?.groupBy`, `titleField`, `cardFields`).
   - In `kanban` mode, dragging a card across columns triggers `handleRecordMove`, which calls `patchModelRecord(payload.model_name, Number(recordId), { [groupByField]: targetValue })` and reloads the embedded records.

## Invariants & Gotchas

- **HTML Editor Only**: The `embedded_database` slash command targets `target_content_type: html` (`alycante/addons/workspace/data/slash_commands.yaml`), and `EmbeddedBlocksFromEditor` in `WorkspaceDocumentPanel.tsx` only renders when `values.content_type === 'html'`.
- **Fields Config & Domain Format**: `fields_config` must be valid JSON representing a `list[str]` (or `{"fields": list[str]}`), and `domain` must be a valid JSON `list`. Passing invalid JSON or non-list payloads raises `ValidationError` (`400 Bad Request`).
- **Workspace Ownership Required to Create**: `workspace.embedded.database` is in `SCOPED_MODELS` (`alycante/addons/workspace/access.py`), resolving its workspace via `document_id.workspace_id`. Only users who can manage the parent document's workspace can create or modify `workspace.embedded.database` records.

## How to Extend or Modify

- **Registering New Model Shortcuts from an Addon**:
  1. Create a view extension inheriting `'workspace.embedded-database.config'` (for example `alycante/addons/project_workspace/views/EmbeddedDatabaseConfigExtension.tsx`).
  2. Call `registerEmbeddedModelShortcuts([{ model: 'my.model', label: 'My Records', viewType: 'table' | 'kanban', fields: [...], domain: [] }])` at module scope in that file and include the file in your addon's `__manifest__.py` `pages` list.
