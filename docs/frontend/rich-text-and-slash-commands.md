# Rich-Text Editors, Wikilinks & Slash Commands

## Purpose & Scope

`frontend/src/core/fields/richText/` and `frontend/src/core/workspace/` provide the rich-text editing and rendering stack for `html`, `markdown`, and `text` fields across standard model forms, the `document` addon, and the `workspace` addon. This includes the TipTap WYSIWYG HTML editor, Markdown/plain-text editors, DOMPurify HTML sanitization, `[[Page]]` wikilink and `@Page` mention autocomplete/navigation, and extensible `/` slash commands backed by `/api/document/slash/commands/`.

## Key Files & Symbols

- `frontend/src/core/fields/richText/HtmlEditor.tsx` & `LazyHtmlEditor.tsx` — `HtmlEditor`, `LazyHtmlEditor`, `HtmlEditorBubbleMenu`: TipTap editor configured with `StarterKit` (including `link` and `underline`), `Placeholder`, `createHtmlSlashCommandsExtension`, and optional extra extensions (such as wikilinks and task lists). `LazyHtmlEditor` wraps `HtmlEditor` in `React.lazy()` + `<Suspense>` to keep TipTap out of the initial bundle.
- `frontend/src/core/fields/richText/MarkdownEditor.tsx` — `MarkdownEditor`: Side-by-side/stacked `<textarea>` source input and live `<MarkdownDisplay>` preview used by standard `markdown` form fields (`frontend/src/core/fields/Markdown.tsx`).
- `frontend/src/core/fields/richText/HtmlDisplay.tsx` & `MarkdownDisplay.tsx` — `HtmlDisplay`, `MarkdownDisplay`: Read-only renderers. `HtmlDisplay` sanitizes HTML via `sanitizeHtml()` before rendering; `MarkdownDisplay` preprocesses `[[Page]]` and `@Page` syntax into custom `wikilink:` / `page-mention:` links and renders via `react-markdown` + `remark-breaks`.
- `frontend/src/core/fields/richText/sanitizeHtml.ts` — `sanitizeHtml(value)`, `ALLOWED_TAGS`, `ALLOWED_ATTR`, `ALLOWED_PROTOCOLS`: Client-side DOMPurify sanitizer mirrored with backend `alycante/tools/html_sanitize.py`.
- `frontend/src/core/fields/richText/WikilinkExtension.tsx` & `frontend/src/core/utils/wikilinks.ts` — `createWikilinkExtensions()`, `WikilinkMark`, `PageMentionMark`, `extractLinkedPageNames()`, `replacePlainWikilinksInHtml()`, `preprocessMarkdownWikilinks()`, `resolvePageNameToId()`: TipTap marks, input rules, ProseMirror click handlers, and `[[` / `@` suggestion popups for HTML, plus regex parsers/preprocessors for Markdown and HTML.
- `frontend/src/core/fields/richText/MarkdownWikilinkTextarea.tsx` & `SlashCommandTextarea.tsx` — Auto-resizing `<textarea>` components supporting `/` slash command menus (`useTextAreaSlashMenu`, `TextAreaSlashCommandMenu`, `textareaCaretUtils.ts`) and, in `MarkdownWikilinkTextarea`, `[[` wikilink and `@` mention autocomplete popups plus `Ctrl+Click` / `Cmd+Click` link navigation.
- `frontend/src/core/fields/richText/useSlashCommands.ts` — `useSlashCommands(contentType, editorScope)`, `clearSlashCommandsCache()`: Fetches and caches `GET /api/document/slash/commands/?target_content_type=<type>&editor_scope=<scope>` and builds menu items for `'html'`, `'markdown'`, or `'text'`.
- `frontend/src/core/fields/richText/slashCommandExecutors.ts` & `slashCommandTypes.ts` — `registerSlashCommandExecutor(key, executor)`, `resolveSlashCommandExecutor(config)`, `buildInsertTextExecutor(config)`, `filterSlashCommandMenuItems()`: Registry of client-side `builtin` slash command executors (e.g. `'link'`) and builder for dynamic `insert_text` commands configured in the database.
- `frontend/src/core/workspace/workspaceEditorExtensions.ts` & `workspaceSlashCommandExecutors.ts` — Configures TipTap `TaskList` / `TaskItem` extensions and registers the `'embedded_database'` slash command executor, which dispatches the `workspace:open-embedded-database-modal` `CustomEvent`.

## Architecture & Data Flow

### 1. Slash Command Discovery & Execution
1. When an editor mounts (`DocumentContentEditor`), it calls `useSlashCommands(contentType, editorScope)` where `editorScope` is `'workspace'` (when `wikiPageOptions` are present) or `'document'`.
2. `useSlashCommands` queries `/api/document/slash/commands/?target_content_type=<html|markdown|text>&editor_scope=<document|workspace>` and caches the promise by `${contentType}:${editorScope}`.
3. Each returned `SlashCommandConfig` row is converted into an executable menu item by `resolveSlashCommandExecutor(config)`:
   - **`insert_text` commands**: Built dynamically by `buildInsertTextExecutor(config)` using `config.content_html`, `config.content_markdown`, or `config.content_text`.
   - **`builtin` commands**: Looked up by `config.action_key` in the `slashCommandExecutors` map populated via `registerSlashCommandExecutor(key, { html, markdown, text })` (e.g., `'link'` in `slashCommandExecutors.ts` and `'embedded_database'` in `workspaceSlashCommandExecutors.ts`).
4. In **HTML mode** (`HtmlEditor`), `createHtmlSlashCommandsExtension` uses `@tiptap/suggestion` triggered on `'/'` to render `<SlashCommandList>` and invoke `item.command({ editor, range })`.
5. In **Markdown / Text mode** (`MarkdownWikilinkTextarea`, `SlashCommandTextarea`), `useTextAreaSlashMenu` tracks the cursor position, detects `/query` tokens, computes pixel coordinates via `getCaretCoordinates()` (`textareaCaretUtils.ts`), renders `<TextAreaSlashCommandMenu>`, and replaces `/query` via `insertText()`.

### 2. Wikilinks (`[[Page]]`) & Page Mentions (`@Page`)
- **HTML (`HtmlEditor` + `createWikilinkExtensions`)**:
  - Typing `[[` or `@` opens `WikilinkSuggestionList` filtering `options.pages` (up to 12 items). Selecting an item inserts `<a href="#" data-wikilink="Page Name">Page Name</a>` or `<span data-page-mention="Page Name">@Page Name</span>`.
  - Input rules also convert completed `[[Page]]` / `[[Page|Alias]]` and `@Page` patterns as the user types, and `replacePlainWikilinksInHtml()` normalizes plain-text brackets on load/update.
  - Clicking an element with `[data-wikilink]` or `[data-page-mention]` triggers the ProseMirror `wikilinkClickHandler` plugin, which resolves the page name case-insensitively and calls `options.onPageSelect(page)`.
- **Markdown (`MarkdownWikilinkTextarea` + `MarkdownDisplay`)**:
  - While editing, `getActiveSuggestion()` detects open `[[query` or `@query` before the caret and displays the autocomplete popup. `Ctrl+Click` / `Cmd+Click` on a link token resolves the target page via `findWikilinkAtCursor()` / `findPageMentionAtCursor()` and calls `onPageSelect(pageId)`.
  - In preview/read mode (`MarkdownDisplay`), `preprocessMarkdownWikilinks()` rewrites `[[Page|Alias]]` to `[Alias](wikilink:Page)` and `@Page` to `[@Page](page-mention:Page)`, which the custom `WikiLink` `<a>` renderer turns into `<button class="markdown-wikilink">` elements that invoke `onPageSelect(pageId)`.

## Invariants & Gotchas

- **Keep HTML sanitization allowlists synchronized**: `ALLOWED_TAGS`, `ALLOWED_ATTR`, and `ALLOWED_PROTOCOLS` in `frontend/src/core/fields/richText/sanitizeHtml.ts` MUST stay in sync with `alycante/tools/html_sanitize.py`. If you introduce a new custom HTML attribute for TipTap nodes/marks (such as `data-wikilink`, `data-page-mention`, `data-embedded-database-id`, `data-callout`, `data-type`, `data-checked`), add it to both files or DOMPurify / backend sanitization will strip it.
- **Slash command cache invalidation**: `useSlashCommands` caches API responses in-memory per `${contentType}:${editorScope}`. In tests or after mutating `document.slash.command` records, call `clearSlashCommandsCache()` if fresh results are required without a full page reload.
- **Slash menu vs. Wikilink menu precedence**: In `MarkdownWikilinkTextarea`, `handleSlashKeyDown` runs first and `showWikilinkMenu` is suppressed whenever `showSlashMenu` is active.

## How to Extend or Modify

- **Adding a new `insert_text` slash command**:
  Add a record to `document.slash.command` (via seed YAML or UI) with `action_type: 'insert_text'` and populate `content_html`, `content_markdown`, and/or `content_text`. No frontend code changes are required.
- **Adding a new `builtin` slash command**:
  1. Call `registerSlashCommandExecutor('my_action_key', { html: ({ editor, range }) => { ... }, markdown: ({ insertText }) => { ... }, text: ({ insertText }) => { ... } })` in `slashCommandExecutors.ts` (or a module imported by the target editor such as `workspaceSlashCommandExecutors.ts`).
  2. Create a corresponding `document.slash.command` record on the backend with `action_type: 'builtin'` and `action_key: 'my_action_key'`.
