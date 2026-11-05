# Editor Slash Commands (`document.slash.command`)

## Purpose & Scope

The slash command subsystem allows users to type `/` inside HTML (TipTap), Markdown, or plain-text document editors to open a searchable command menu. Commands are stored in the `document.slash.command` ORM model and can either insert static snippets (`action_type = "insert_text"`) or invoke custom frontend TypeScript handlers (`action_type = "builtin"`).

## Key Files & Symbols

- `alycante/addons/document/models/SlashCommand.py` — `SlashCommand` (`_name = "document.slash.command"`): Model definition and `_validate_vals`, `_required_content_fields`, `_on_create`, `_on_write` validation hooks.
- `alycante/addons/document/controllers/slash_commands.py` — `SlashCommandListView`: Custom `ModelListCreateView` registered at `@route("document/slash/commands/", name="document.slash.command.list", module="document", methods=("GET", "POST"))`.
- `alycante/addons/document/data/slash_commands.yaml` — Default `document`-scoped slash commands (`heading_1`, `heading_2`, `heading_3`, `bullet_list`, `ordered_list`, `blockquote`, `code_block`, `horizontal_rule`, and builtin `link`).
- `alycante/addons/workspace/data/slash_commands.yaml` — Workspace-scoped slash commands (`workspace_task_list`, `workspace_toggle`, `workspace_callout`, `wikilink`, and builtin `embedded_database`).
- `alycante/addons/document/views/SlashCommandList.tsx` — `SlashCommandList` (`id: 'document.slash.command.list'`, path `/document/slash-commands`).
- `alycante/addons/document/views/SlashCommandForm.tsx` — `SlashCommandForm` (`id: 'document.slash.command.form'`, path `/document/slash-commands/:id`): Dynamic form that conditionally renders `content_html`, `content_markdown`, `content_text`, or `action_key` based on `action_type` and `target_content_type`, and lists registered frontend `builtin` keys via `getRegisteredSlashCommandKeys()`.
- `frontend/src/core/fields/richText/slashCommandExecutors.ts` — `registerSlashCommandExecutor`, `getSlashCommandExecutor`, `getRegisteredSlashCommandKeys`, `resolveSlashCommandExecutor`, `buildHtmlSlashCommandItems`, `buildTextAreaSlashCommandItems`, `filterSlashCommandMenuItems`.
- `frontend/src/core/fields/richText/useSlashCommands.ts` — Fetches `/api/document/slash/commands/?target_content_type=<type>&editor_scope=<scope>` and builds menu items for the active editor.

## Architecture & Data Flow

1. **Model Schema (`document.slash.command`)**:
   - `title` (`fields.Char(required=True)`): Display label in the `/` popup menu.
   - `description` (`fields.Char(required=True)`): Subtitle shown in the `/` popup menu.
   - `keywords` (`fields.Char()`): Comma-separated search keywords matched alongside `title` and `description`.
   - `target_content_type` (`fields.Selection` — `all`, `html`, `markdown`, `text`, default `"all"`): Controls which editor types receive this command.
   - `editor_scope` (`fields.Selection` — `document`, `workspace`, default `"document"`): Controls whether the command is available everywhere (`document`) or only in workspace pages (`workspace`).
   - `action_type` (`fields.Selection` — `insert_text`, `builtin`, default `"insert_text"`): Determines whether the command inserts snippet fields or dispatches to a registered frontend executor.
   - `content_html`, `content_markdown`, `content_text` (`fields.Text()`): Snippets inserted when `action_type == "insert_text"`.
   - `action_key` (`fields.Char()`): Identifier for `builtin` executors (and optional stable key for `insert_text` commands).
   - `sequence` (`fields.Integer(default=10)`), `active` (`fields.Boolean(default=True)`).
2. **Server-Side Validation (`SlashCommand._validate_vals`)**:
   - Triggered on `_on_create` and `_on_write` (merging updated `vals` with existing record values).
   - If `action_type == "builtin"`, `action_key` must be a non-empty string (`ValidationError("Built-in slash commands require an action key.")`).
   - If `action_type == "insert_text"`, every content field required by `_required_content_fields(target_content_type)` must be non-empty (`content_html`, `content_markdown`, `content_text` when `target_content_type == "all"`, or the single corresponding field otherwise).
3. **API Filtering (`GET /api/document/slash/commands/`)**:
   - When called without `target_content_type` (e.g. from the admin list view `SlashCommandList.tsx`), `SlashCommandListView` returns all records matching standard list filters.
   - When called by the editor with `?target_content_type=<html|markdown|text>&editor_scope=<document|workspace>`:
     - Validates `target_content_type` against `{"all", "html", "markdown", "text"}` and `editor_scope` against `{"document", "workspace"}`.
     - Appends `("active", "=", True)` and `("target_content_type", "in", [content_type, "all"])`.
     - If `editor_scope == "document"`, appends `("editor_scope", "=", "document")` AND post-filters the response in `get()` to exclude any command whose `action_key` is in `_WORKSPACE_ACTION_KEYS` (`{"embedded_database", "wikilink", "workspace_callout", "workspace_task_list", "workspace_toggle"}`).
     - If `editor_scope == "workspace"`, both `document` and `workspace` scoped commands are returned.
4. **Frontend Resolution & Execution**:
   - `DocumentContentEditor` determines `editorScope = hasWikiPages ? 'workspace' : 'document'` and calls `useSlashCommands(contentType, editorScope)`.
   - `resolveSlashCommandExecutor(config)` checks `action_type`:
     - For `insert_text`, `buildInsertTextExecutor` creates handlers that delete the `/query` range and insert `content_html` (via TipTap `editor.chain().focus().deleteRange(range).insertContent(content).run()`), `content_markdown`, or `content_text`.
     - For `builtin`, `getSlashCommandExecutor(config.action_key)` looks up the handler registered via `registerSlashCommandExecutor(key, executor)`.

## Invariants & Gotchas

- **Dual Filtering for Workspace Commands**: `SlashCommandListView` filters by `editor_scope == "document"` in the SQL domain AND also strips `_WORKSPACE_ACTION_KEYS` in `get()` when `editor_scope == "document"`. If you add a new workspace-only slash command in YAML, always set `editor_scope: workspace` (and add its `action_key` to `_WORKSPACE_ACTION_KEYS` in `alycante/addons/document/controllers/slash_commands.py` if it must never leak into standalone documents even if edited).
- **Literal HTML Snippets**: For `insert_text` commands targeting `html`, `content_html` is passed directly to TipTap's `insertContent(...)` (e.g. `'<h1></h1>'`, `'<ul><li><p></p></li></ul>'`), not TipTap toggle commands.
- **Unregistered Builtin Keys Are Silently Omitted**: If a `builtin` record exists in the database whose `action_key` has no matching `registerSlashCommandExecutor` registration for the current `contentType`, `buildSlashCommandItemsForType` skips it so the `/` menu never renders a broken command.

## How to Extend or Modify

- **Adding an `insert_text` slash command (YAML or UI)**:
  1. Add a record to `data/slash_commands.yaml` (or create via `/document/slash-commands`) with `action_type: insert_text`, `target_content_type`, `editor_scope`, and non-empty `content_*` fields for every targeted editor type.
- **Adding a `builtin` slash command with custom frontend logic**:
  1. Seed a `document.slash.command` record with `action_type: builtin` and `action_key: "<my_key>"`.
  2. Call `registerSlashCommandExecutor('<my_key>', { html: ({ editor, range }) => { ... }, markdown: ({ insertText }) => { ... }, text: ({ insertText }) => { ... } })` in a frontend module imported at startup or view load (for example `frontend/src/core/workspace/workspaceSlashCommandExecutors.ts`).
