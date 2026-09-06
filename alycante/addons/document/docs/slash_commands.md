# Slash commands

Editor `/` menus are driven by `document.slash.command` records. Most commands can be
configured entirely from the admin form without frontend code.

## Action types

### Insert text (default)

Set **Action type** to *Insert text* and fill the content fields for each editor you
target:

| Field | Used in |
|-------|---------|
| `content_html` | HTML (TipTap) editor — inserted via `insertContent` |
| `content_markdown` | Markdown editor |
| `content_text` | Plain-text editor |

`target_content_type` controls which editors show the command (`all`, `html`, `markdown`,
`text`). Validation requires content for every applicable editor type.

HTML snippets use literal markup (for example `<h1></h1>`, `<ul><li>…</li></ul>`), not
TipTap toggle commands.

### Built-in

Set **Action type** to *Built-in* and provide an **Action key** that matches a frontend
executor registered by a module. Use this for prompts, modals, or other custom logic.

## Registering a built-in executor from a module

1. **Seed or create** a `document.slash.command` row with `action_type: builtin` and a
   unique `action_key` (via YAML or Documents → Slash commands).

2. **Register the executor** in frontend code when your module loads:

```typescript
import { registerSlashCommandExecutor } from '@/core/fields/richText/slashCommandExecutors'

registerSlashCommandExecutor('my_module_action', {
  html: ({ editor, range }) => {
    editor.chain().focus().deleteRange(range).run()
    // custom logic…
  },
  markdown: ({ insertText }) => {
    insertText('snippet')
  },
})
```

The workspace addon follows this pattern in
[`frontend/src/core/workspace/workspaceSlashCommandExecutors.ts`](../../../frontend/src/core/workspace/workspaceSlashCommandExecutors.ts)
(imported from `workspaceEditorExtensions.ts`).

Core registers `link` (URL prompt) in
[`frontend/src/core/fields/richText/slashCommandExecutors.ts`](../../../frontend/src/core/fields/richText/slashCommandExecutors.ts).

3. **Upgrade** the document module (or create the record in admin) so the menu item
   appears.

## API

Active commands for an editor type:

```
GET /api/document/slash/commands/?target_content_type=html
```

Returns metadata plus `action_type` and content fields. The frontend merges rows with
registered built-in executors in `resolveSlashCommandExecutor`.

## Adding a simple command (no code)

1. Documents → Slash commands → Create
2. Action type = **Insert text**
3. Fill title, description, keywords, target editor type, and content snippet(s)
4. Save

The command appears in the `/` menu after the API cache refreshes (reload the editor page).
