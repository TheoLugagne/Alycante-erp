# Wikilinks, Page Mentions & Link Graph

## Purpose & Scope

The workspace addon automatically extracts internal page links (`[[Page Name]]`, `[[Page Name|Alias]]`) and page mentions (`@PageName`) from Markdown and HTML documents, persists them as directed edges in the `workspace.link` model, exposes incoming links in the browser's Backlinks panel, and renders a workspace-wide interactive 2D force-directed graph (`WorkspaceGraph.tsx` / `GraphCanvas.tsx`).

## Key Files & Symbols

- `alycante/tools/wikilinks.py` — `WIKILINK_PATTERN`, `PAGE_MENTION_PATTERN`, `HTML_WIKILINK_ATTR_PATTERN`, `HTML_MENTION_ATTR_PATTERN`, `extract_wikilinks_from_markdown`, `extract_page_mentions_from_markdown`, `extract_linked_page_names`, `resolve_page_name_to_id`, `sync_document_links`.
- `alycante/addons/workspace/models/Link.py` — `Link` (`_name = "workspace.link"`, inherits `WorkspaceScopedAccess, Model`): Directed edge model (`source_id`, `target_id`, `link_type`) with `_validate_unique_pair`.
- `alycante/addons/workspace/models/DocumentExtension.py` — `DocumentWorkspaceExtension._on_create` and `_on_write`: Triggers `sync_document_links` whenever a document is created or its content changes.
- `alycante/addons/workspace/controllers/workspace_api.py` — `WorkspaceGraphView` (`GET /api/workspace/workspaces/<id>/graph/`) and `WorkspaceBacklinksView` (`GET /api/workspace/documents/<id>/backlinks/`).
- `frontend/src/core/fields/richText/WikilinkExtension.tsx` — `WikilinkMark`, `PageMentionMark`, `createWikilinkExtensions` (TipTap marks, input rules, `[[` and `@` autocomplete popups, normalizer, and click navigation handler).
- `frontend/src/core/fields/richText/MarkdownWikilinkTextarea.tsx` & `frontend/src/core/utils/wikilinks.ts` — Markdown textarea autocomplete for `[[` and `@` and HTML/Markdown wikilink formatting helpers (`wikilinkHtml`, `pageMentionHtml`, `replacePlainWikilinksInHtml`).
- `alycante/addons/workspace/views/WorkspaceGraph.tsx` — `WorkspaceGraph` (`pageDefinition.id = 'workspace.graph'`, path `/workspace/workspaces/:id/graph`): Graph page view.
- `frontend/src/core/components/GraphCanvas/GraphCanvas.tsx` — `GraphCanvas`: Canvas component wrapping `react-force-graph-2d` (`ForceGraph2D`).

## Architecture & Data Flow

1. **Parsing Wikilinks & Mentions (`alycante/tools/wikilinks.py`)**:
   - `extract_linked_page_names(content: str, content_type: str) -> list[str]`:
     - When `content_type == "markdown"`, runs `WIKILINK_PATTERN` (`r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]"`) and `PAGE_MENTION_PATTERN` (`r"@([^\s@][^\s@]*)"`).
     - When `content_type == "html"`, extracts `data-wikilink="..."` (`HTML_WIKILINK_ATTR_PATTERN`) and `data-page-mention="..."` (`HTML_MENTION_ATTR_PATTERN`) attributes (HTML-unescaped), AND also strips HTML tags (`_extract_from_html_text_content`) to extract any plain-text `[[...]]` or `@...` syntax inside visible text nodes.
     - When `content_type == "text"` (or `"pdf"`), returns `[]` (plain text documents do not extract wikilinks).
     - Returns a sorted, deduplicated list of target page names.
2. **Synchronizing `workspace.link` Records (`sync_document_links`)**:
   - Invoked automatically by `DocumentWorkspaceExtension._on_create` and `_on_write` (when `vals` touches any field in `{"content_html", "content_markdown", "content_text", "content_type"}`).
   - Reads the document's `workspace_id`, `content_type`, and content fields:
     - If `workspace_id is None`, deletes any existing outgoing `workspace.link` rows (`source_id = document_id`) and returns.
     - Otherwise loads all pages in the same workspace (`Document.search([("workspace_id", "=", workspace_id)]).read(["id", "name"])`).
     - Resolves each extracted page name via `resolve_page_name_to_id(page_name, page_rows)` using case-insensitive trimmed matching (`name.strip().lower()`).
     - Ignores unresolved page names and self-links (`target_id == document_id`).
     - Diffs resolved `target_ids` against existing `workspace.link` rows for `source_id = document_id`: unlinks stale edges and creates missing edges with `link_type = "wikilink"`.
3. **Link Model Invariants (`workspace.link`)**:
   - Fields: `source_id` (`Many2One("document.document", required=True, ondelete="cascade")`), `target_id` (`Many2One("document.document", required=True, ondelete="cascade")`), `link_type` (`Selection([("wikilink", "Wikilink"), ("explicit", "Explicit")], default="wikilink")`).
   - `Link._validate_unique_pair` rejects self-links (`source_id == target_id` → `ValidationError("A document cannot link to itself.")`) and duplicate `(source_id, target_id)` pairs (`ValidationError("This link already exists.")`).
4. **Frontend Editor Integration (`WikilinkExtension.tsx`)**:
   - `WorkspaceDocumentPanel` builds `wikiPages` from the workspace sidebar tree and passes `createWikilinkExtensions({ pages: wikiPages, onPageSelect })` into `DocumentEditorBody`.
   - In TipTap (`html` mode):
     - Typing `[[` opens the `wikilinkSuggestions` popup (allows spaces in query); selecting a page inserts `<a href="#" data-wikilink="Page Name">Page Name</a>` (`WikilinkMark`).
     - Typing `@` opens the `pageMentionSuggestions` popup; selecting a page inserts `<span class="page-mention" data-page-mention="Page Name">@Page Name</span>` (`PageMentionMark`).
     - `wikilinkNormalizer` converts plain `[[Page]]` text in HTML into `data-wikilink` anchor tags on editor creation.
     - `wikilinkClickHandler` intercepts clicks on `[data-wikilink]` and `[data-page-mention]` elements, matches the page name case-insensitively against `pages`, and calls `onPageSelect(page)`.
   - In Markdown mode, `MarkdownWikilinkTextarea` provides `[[` and `@` autocomplete and Ctrl+click navigation, while `MarkdownDisplay` renders clickable wikilinks in preview/split modes.
5. **Graph View & Backlinks**:
   - **Backlinks**: `WorkspaceMainPanel` fetches `GET /api/workspace/documents/<id>/backlinks/` on load and after every auto-save (`onSave`), rendering incoming links in the right-hand collapsible Backlinks section.
   - **Graph View**: `WorkspaceGraph.tsx` (`/workspace/workspaces/:id/graph`) fetches `GET /api/workspace/workspaces/<id>/graph/` and passes `nodes`, `edges`, and optional `?page=<id>` (`highlightNodeIds`) to `GraphCanvas.tsx`. Clicking a node navigates to `/workspace/workspaces/:id/browse?page=<node.id>`.

## Invariants & Gotchas

- **Same-Workspace Resolution Only**: `sync_document_links` only resolves target pages within the same `workspace_id`. Links to page names in other workspaces or non-existent pages are not stored in `workspace.link`.
- **Renaming a Target Page Does Not Rewrite Content**: Because `sync_document_links` runs when a source document is created or its content is written, renaming a target page will not automatically rewrite `[[Old Name]]` inside other documents' content.
- **Unique `(source_id, target_id)` Constraint**: `workspace.link` enforces at most one link record per `(source_id, target_id)` pair regardless of `link_type`.

## How to Extend or Modify

- **Supporting Additional Link Syntaxes**:
  1. Add extraction regexes/helpers in `alycante/tools/wikilinks.py` and include them in `extract_linked_page_names`.
  2. Add corresponding TipTap marks/input rules in `frontend/src/core/fields/richText/WikilinkExtension.tsx` and utilities in `frontend/src/core/utils/wikilinks.ts`.
- **Customizing the Force Graph Appearance**:
  1. Edit `frontend/src/core/components/GraphCanvas/GraphCanvas.tsx` (which reads theme CSS variables via `readCssColor` in `graphThemeColors()`) and `alycante/addons/workspace/styles/graph.css`.
