# Workspace & Workspace PDF Addons — Documentation Index

## Overview

The `workspace` (`alycante/addons/workspace/`) and `workspace_pdf` (`alycante/addons/workspace_pdf/`) addons turn `document.document` records into a hierarchical, Notion-like knowledge base with workspaces, nested page trees, `[[wikilinks]]` and `@page` mentions, force-directed link graphs, page templates, typed custom properties, inline embedded ORM databases, and workspace-scoped PDF imports.

Primary codebase locations:
- `alycante/addons/workspace/` — Workspace ORM models (`workspace.workspace`, `DocumentWorkspaceExtension`, `workspace.link`, `workspace.template`, `workspace.property.definition`, `workspace.property.value`, `workspace.embedded.database`, `workspace.favorite`, `workspace.page.view`), workspace-scoped access control (`access.py`), custom REST API (`controllers/workspace_api.py`), and React workspace views (`views/`).
- `alycante/addons/workspace_pdf/` — Workspace-scoped PDF import and streaming controller (`controllers/workspace_pdf_api.py`) and browser UI integration (`views/`).
- `alycante/tools/wikilinks.py` — Parser and link synchronization engine for Markdown and HTML wikilinks/mentions.
- `frontend/src/core/workspace/`, `frontend/src/core/components/{GraphCanvas,PropertyPanel,EmbeddedView,TableOfContents}/`, `frontend/src/core/fields/richText/WikilinkExtension.tsx` — Shared frontend primitives for workspace editing and visualization.

## Topic Guides

| Guide | Summary | When to Read |
|-------|---------|--------------|
| [`./models-and-access.md`](./models-and-access.md) | `workspace.workspace`, `DocumentWorkspaceExtension`, `workspace.favorite`, `workspace.page.view`, and `WorkspaceScopedAccess` ownership rules in `access.py` | Modifying workspace models, debugging `AccessError` on workspace/document mutations, or changing parent/child page hierarchy rules |
| [`./api-endpoints.md`](./api-endpoints.md) | All 14 HTTP operations across 13 `@route` views in `controllers/workspace_api.py`, `WorkspaceMixin._handle`, and frontend `views/workspaceApi.ts` helpers | Adding or modifying `/api/workspace/...` endpoints, page move/duplicate/convert logic, or frontend API client functions |
| [`./wikilinks-and-graph.md`](./wikilinks-and-graph.md) | `alycante/tools/wikilinks.py`, `workspace.link` model, graph & backlinks APIs, `WikilinkExtension.tsx`, `WorkspaceGraph.tsx`, and `GraphCanvas.tsx` | Debugging `[[Page]]` or `@Page` extraction, link synchronization on document save, backlinks panel, or the 2D force-directed graph view |
| [`./templates-and-properties.md`](./templates-and-properties.md) | `workspace.template` invariants, `workspace.property.definition` & `workspace.property.value` typed storage, `TemplatePicker`, and `PropertyPanel` | Working on global vs workspace templates, page creation from templates, or custom page properties and header badges |
| [`./embedded-databases.md`](./embedded-databases.md) | `workspace.embedded.database` model, `/records/` endpoint, `/embedded_database` slash command event flow, `EmbeddedDatabaseBlock`, `EmbeddedDatabaseModal`, `EmbeddedView`, and model shortcuts registry | Adding new embeddable models, modifying inline table/kanban database blocks, or debugging the `/embedded_database` slash command modal |
| [`./browser-ui.md`](./browser-ui.md) | `WorkspaceBrowser`, `WorkspaceSidebar`, `WorkspaceShellHeader`, `WorkspacePageHeader`, `WorkspaceDocumentPanel`, `TableOfContents`, and extension registries (`workspaceBrowserActions`, `workspaceDocumentBody`) | Modifying the 3-column workspace browser layout, auto-save behavior, collapsible sidebars/TOC, or plugging new actions/renderers into the browser |
| [`./pdf-support.md`](./pdf-support.md) | `workspace_pdf` addon: workspace-scoped PDF upload and streaming endpoints, `_pdf_row_in_workspace` isolation, and browser PDF viewer integration | Working on PDF imports inside workspaces, debugging cross-workspace PDF access errors, or modifying `WorkspacePdfDocument` |
