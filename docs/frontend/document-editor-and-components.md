# Document Editor & Reusable Workspace/Core Components

## Purpose & Scope

`frontend/src/core/components/` and `frontend/src/core/embeddedDatabase/` provide high-level UI building blocks shared across core views, the `document` addon, and the `workspace` addon. These include the full-canvas `DocumentEditor`, `EmbeddedView` (inline table/kanban for any ORM model), `GraphCanvas` (2D force-directed page graph), `PropertyPanel` (structured custom properties sidebar), `TableOfContents` (heading extraction and jump navigation), `TreeSidebar` (hierarchical drag-and-drop page tree), and `Modal` (accessible portal dialog).

## Key Files & Symbols

- `frontend/src/core/components/DocumentEditor/DocumentEditor.tsx` — `DocumentEditorBody`, `DocumentSettingsModal`: Full-screen document editing shell operating inside a `<ModelFormPage>` context. Manages the title input, `Document settings` modal (`name` and `content_type`), Markdown view mode switcher (`Write` / `Preview` / `Split`), and `ModelFormSaveButton`.
- `frontend/src/core/components/DocumentEditor/DocumentContentEditor.tsx` & `documentEditorShared.ts` — `DocumentContentEditor`, `contentFieldForType(contentType)`: Maps `content_type` (`'html' | 'markdown' | 'text'`) to the corresponding record field (`content_html`, `content_markdown`, `content_text`), loads scoped slash commands via `useSlashCommands()`, and renders `LazyHtmlEditor`, `MarkdownWikilinkTextarea` / `MarkdownDisplay`, or `SlashCommandTextarea`.
- `frontend/src/core/components/EmbeddedView/EmbeddedView.tsx` & `types.ts` — `EmbeddedView`: Renders an inline `'table'` or `'kanban'` view for any `modelName` using `useModelFields(modelName)`, `FieldCell`, `KanbanColumn`, and `KanbanCard`.
- `frontend/src/core/embeddedDatabase/registry.ts` — `registerEmbeddedModelShortcuts()`, `getEmbeddedModelShortcuts()`, `clearEmbeddedModelShortcuts()`: Client-side registry of quick-pick model presets (`EmbeddedModelShortcut`) for embedding live ORM tables/kanbans inside workspace pages.
- `frontend/src/core/components/GraphCanvas/GraphCanvas.tsx` & `types.ts` — `GraphCanvas`: Wraps `react-force-graph-2d` (`ForceGraph2D`) with `ResizeObserver` sizing, CSS custom property theming (`readCssColor`), node highlighting (`highlightNodeIds`), and click callbacks (`onNodeClick`).
- `frontend/src/core/components/PropertyPanel/PropertyPanel.tsx` & `types.ts` — `PropertyPanel`, `propertyBadges()`: Collapsible `<aside>` panel that sorts `PropertyEntry[]` by `(definition.sequence, definition.name)` and renders inputs for `'text' | 'number' | 'date' | 'select' | 'checkbox' | 'user'` property types.
- `frontend/src/core/components/TableOfContents/TableOfContents.tsx` & `extractHeadings.ts` — `TableOfContents`, `extractHeadings(content, contentType)`, `extractHeadingsFromHtml()`, `extractHeadingsFromMarkdown()`: Parses `<h1>`–`<h3>` tags or `#`–`###` Markdown lines into `TocHeading[]` (`{ id, level, text }`) and renders a hierarchical jump-link `<nav>`.
- `frontend/src/core/components/TreeSidebar/TreeSidebar.tsx` & `types.ts` — `TreeSidebar`: Recursive hierarchical navigation tree (`TreeNode`) with optional `+ New page` button (`onCreate`) and HTML5 drag-and-drop reparenting/reordering (`onMove(nodeId, parentId, sequence)`).
- `frontend/src/core/components/Modal.tsx` — `Modal`: Portal-based (`createPortal(..., document.body)`) accessible dialog (`role="dialog"`, `aria-modal="true"`) with focus trapping (`Tab` / `Shift+Tab`), `Escape` and backdrop close, body scroll lock, and `headerActions` / `footer` slots.

## Architecture & Data Flow

### 1. DocumentEditor & Content Type Dispatch
1. An addon page (such as `document` or `workspace` form views) wraps `<DocumentEditorBody page={page} ... />` inside `<ModelFormPage page={page}>`.
2. `DocumentEditorBody` reads `values`, `fieldsByName`, and `setFieldValue` from `useModelFormContext()`.
3. When creating a new document with `requireSettingsFirst={true}`, `DocumentSettingsModal` opens immediately so the user chooses `name` and `content_type` (`html`, `markdown`, or `text` — filtered by `EDITABLE_CONTENT_TYPES`) before the editor canvas is shown. Canceling before initial confirmation navigates back to `listPath`.
4. `contentFieldForType(values.content_type)` selects which underlying field (`content_html`, `content_markdown`, or `content_text`) is bound to `DocumentContentEditor`:
   - `'html'` → `<LazyHtmlEditor>` with `htmlEditorExtensions` and `enableWikilinks={Boolean(wikiPageOptions?.length)}`.
   - `'markdown'` → `<MarkdownWikilinkTextarea>` (when `wikiPageOptions` are passed) or `<SlashCommandTextarea>`, plus `<MarkdownDisplay>` when `markdownView` is `'preview'` or `'split'`.
   - `'text'` → `<SlashCommandTextarea>`.
5. Note on collapsible blocks in HTML documents: `sanitizeHtml.ts` allows `<details>` and `<summary>` tags alongside `<h1>`–`<h6>`, while `TableOfContents` (`extractHeadings.ts`) extracts `h1`–`h3` headings from HTML or Markdown content and `PropertyPanel` provides a collapsible metadata sidebar (`collapsed` / `onToggleCollapsed`).

### 2. EmbeddedView & Embedded Database Registry
- `EmbeddedView` accepts `modelName`, `viewType` (`'table' | 'kanban'`), `fields`, `records`, and optional `groupByField`, `onRecordClick`, `onRecordMove`, and `fullViewHref`.
- It fetches field metadata via `useModelFields(modelName)`, filters `fields` to valid model fields, and either renders a table of `<FieldCell mode="list">` cells or groups records via `kanbanColumnsFromField()` + `groupRecordsByField()` into drag-and-drop `<KanbanColumn>` / `<KanbanCard>` elements.
- Addons can register preset configurations via `registerEmbeddedModelShortcuts()` in `frontend/src/core/embeddedDatabase/registry.ts`.

### 3. TreeSidebar Drag-and-Drop & GraphCanvas
- `TreeSidebar` sorts sibling nodes by `(sequence, id)`. When `onMove` is provided, nodes become `draggable`. Dropping onto a node calls `onMove(dragNodeId, targetNode.id, (targetNode.sequence ?? 0) + 1)` (reparenting inside that node), while dropping onto the root list calls `onMove(dragNodeId, null, lastSequence + 10)`. Self-parenting (`dragNodeId === target.parentId`) is ignored.
- `GraphCanvas` converts `GraphNode[]` and `GraphEdge[]` into `ForceGraph2D` `nodes` and `links`, observes container resizes with `ResizeObserver` (minimum 320×240), and paints rounded label boxes on the HTML5 canvas using live theme CSS variables (`--color-surface-muted`, `--color-primary`, etc.).

## Invariants & Gotchas

- **`DocumentEditorBody` requires `ModelFormContext`**: `DocumentEditorBody` calls `useModelFormContext()` and `ModelFormSaveButton`. Always render it as a child of `<ModelFormPage>` or `<ModelFormShell>`.
- **`contentFieldForType` key reset**: `DocumentEditorBody` passes `key={contentField}` to `<DocumentContentEditor>` so switching `content_type` between `'html'`, `'markdown'`, and `'text'` cleanly remounts the underlying editor instance.
- **`Modal` focus trap and portal**: `Modal` renders into `document.body` via `createPortal` and locks `document.body.style.overflow = 'hidden'`. On unmount, it restores `overflow` and returns focus to `previouslyFocused`.

## How to Extend or Modify

- **Embedding `DocumentEditorBody` in a custom page**:
  Wrap `<DocumentEditorBody>` inside `<ModelFormPage page={page}>` and pass optional `wikiPageOptions`, `onPageSelect`, `htmlEditorExtensions` (e.g. `workspaceEditorExtensions`), `headerExtra`, or `readOnly`.
- **Adding a new property type to `PropertyPanel`**:
  Update `PropertyType` in `frontend/src/core/components/PropertyPanel/types.ts` and add a rendering branch in `PropertyField` inside `frontend/src/core/components/PropertyPanel/PropertyPanel.tsx`.
