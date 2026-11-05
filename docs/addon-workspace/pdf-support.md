# Workspace PDF Support (`workspace_pdf` Addon)

## Purpose & Scope

The `workspace_pdf` addon (`alycante/addons/workspace_pdf/`) integrates PDF documents into workspaces. It provides workspace-scoped endpoints to import a PDF directly into a workspace (`POST /api/workspace_pdf/workspaces/<wid>/import/`) and stream a PDF only if it belongs to that workspace (`GET /api/workspace_pdf/workspaces/<wid>/documents/<did>/file/`), registers an **Import PDF** button in the Workspace Browser header, and registers an inline `<iframe>` PDF renderer inside `WorkspaceDocumentPanel`.

## Key Files & Symbols

- `alycante/addons/workspace_pdf/__manifest__.py` — `manifest`: Declares `depends: ["document_pdf", "workspace"]`, pages (`WorkspaceBrowserExtension.tsx`, `WorkspacePdfViewer.tsx`), and styles (`styles/workspace-pdf.css`).
- `alycante/addons/workspace_pdf/controllers/workspace_pdf_api.py` — `WorkspacePdfImportView` (`POST /api/workspace_pdf/workspaces/<int:workspace_id>/import/`), `WorkspacePdfViewerView` (`GET /api/workspace_pdf/workspaces/<int:workspace_id>/documents/<int:document_id>/file/`), `_pdf_row_in_workspace`, `_request_parent_id`, `_uploaded_pdf`.
- `alycante/addons/workspace_pdf/views/WorkspaceBrowserExtension.tsx` — `WorkspacePdfBrowserTools` (`pageDefinition.id = 'workspace_pdf.browser'`, `inherit: 'workspace.browser'`): Calls `registerWorkspacePdfBody` and `registerWorkspaceBrowserAction('workspace_pdf.import', WorkspacePdfBrowserTools)`.
- `alycante/addons/workspace_pdf/views/WorkspacePdfDocument.tsx` — `WorkspacePdfDocument`: Renders the read-only PDF header (`document-editor__title-input`, `PDF` badge) and `<iframe src={workspacePdfFileUrl(workspaceId, documentId)} />` inside the workspace document panel.
- `alycante/addons/workspace_pdf/views/WorkspacePdfViewer.tsx` — `WorkspacePdfViewer` (`pageDefinition.id = 'workspace_pdf.viewer'`, path `/workspace/workspaces/:id/pdf/:documentId`): Redirects to `/workspace/workspaces/:id/browse?page=:documentId`.
- `alycante/addons/workspace_pdf/views/workspacePdfRoutes.ts` — Route and helper functions: `workspacePdfImportUrl`, `workspacePdfFileUrl`, `workspacePdfViewerPath`, `workspaceSidebarUrl`, `relatedId`, `sidebarContainsDocument`.

## Architecture & Data Flow

1. **Importing a PDF into a Workspace (`POST /api/workspace_pdf/workspaces/<wid>/import/`)**:
   - `WorkspacePdfImportView.post` validates the uploaded file via `_uploaded_pdf(request)` (same `.pdf` extension, `<= 25 MB` `MAX_PDF_BYTES`, and `%PDF-` magic header rules as `document_pdf`; see [`../addon-document/pdf-support.md`](../addon-document/pdf-support.md)) and extracts optional `parent_id` from `request.data` or `request.query_params` via `_request_parent_id(request)`.
   - Verifies the workspace exists (`_get_workspace(env, workspace_id)`) and checks workspace ownership via `assert_can_manage_workspace(env, workspace_id)` (raising `AccessError` → `403` if the user cannot manage the workspace).
   - **Parent Validation**: If `parent_id is not None`, fetches the parent document (`_get_document(env, parent_id)`) and verifies its `workspace_id` matches `int(workspace_id)`. If the parent belongs to a different workspace or has `workspace_id = None`, raises `MissingError("Document does not belong to this workspace.")` (`404`).
   - Stores the PDF bytes in the content-addressed filestore (`store.put(payload)`), creates the `document.document` record with:
     ```python
     {
         "name": filename,
         "content_type": "pdf",
         "content_location": location,
         "workspace_id": int(workspace_id),
         "parent_id": parent_id,
         "is_template": False,
     }
     ```
     and cleans up the filestore blob on failure if `not existed`.
   - Returns `201 Created` with `{"id", "name", "content_type": "pdf", "workspace_id", "parent_id"}`.
2. **Workspace-Scoped PDF Streaming (`GET /api/workspace_pdf/workspaces/<wid>/documents/<did>/file/`)**:
   - `WorkspacePdfViewerView.get` calls `_pdf_row_in_workspace(env, workspace_id, document_id)`:
     - Ensures `workspace_id` and `document_id` both exist.
     - Reads `("name", "content_type", "workspace_id", "content_location")`.
     - Verifies `_coerce_id(row.get("workspace_id")) == int(workspace_id)` (raises `MissingError("Document does not belong to this workspace.")` → `404` if the document is standalone or belongs to another workspace).
     - Verifies `row.get("content_type") == "pdf"` (raises `MissingError("This document is not a PDF.")` → `404` otherwise).
   - Streams the file bytes with `Content-Type: application/pdf`, `Content-Disposition: inline; filename="..."`, and `Cross-Origin-Opener-Policy: unsafe-none`.
3. **Frontend Browser Integration (`WorkspaceBrowserExtension.tsx` & `WorkspacePdfDocument.tsx`)**:
   - When `WorkspaceBrowserExtension.tsx` is loaded, it executes two module-level registrations:
     1. `registerWorkspacePdfBody((documentId) => <WorkspacePdfDocument documentId={documentId} />)`
     2. `registerWorkspaceBrowserAction('workspace_pdf.import', WorkspacePdfBrowserTools)`
   - `WorkspacePdfBrowserTools` fetches `/api/workspace/workspaces/<wid>/sidebar/` (via `dedupedFetchJson`) to check `sidebar.can_manage === true`. Only workspace managers see the **Import PDF** button in the browser header.
   - After a successful upload, `WorkspacePdfBrowserTools` calls `setSearchParams({ page: String(documentId) })`, selecting the newly imported PDF page in the browser.
   - `WorkspaceDocumentPanel` detects `values.content_type === 'pdf'` and renders `WorkspacePdfDocument`, which embeds `<iframe src="/api/workspace_pdf/workspaces/:wid/documents/:did/file/" />`.
   - Navigating directly to `/workspace/workspaces/:id/pdf/:documentId` (`WorkspacePdfViewer.tsx`) redirects via `navigate('/workspace/workspaces/:id/browse?page=:documentId', { replace: true })`.

## Invariants & Gotchas

- **Strict Cross-Workspace Isolation in `_pdf_row_in_workspace`**: Even if a user has read access to a PDF document in Workspace A, requesting `/api/workspace_pdf/workspaces/<Workspace_B>/documents/<doc_in_A>/file/` raises `MissingError` (`404`). Always construct the stream URL with the document's own `workspaceId` (`workspacePdfFileUrl(workspaceId, documentId)`).
- **`parent_id` Must Be a Positive Integer**: `_optional_parent_id` rejects booleans, non-integers, and `<= 0` values with `ValidationError("parent_id must be an integer.")`, and rejects parents from outside the target workspace with `MissingError`.
- **PDF Pages Are Always `is_template=False`**: `WorkspacePdfImportView` explicitly creates PDF documents with `is_template=False` so they appear in the workspace sidebar tree (`_workspace_pages` filters `is_template=False`).

## How to Extend or Modify

- **Passing `parent_id` During Browser PDF Import**:
  1. `WorkspacePdfImportView` already supports `parent_id` in `FormData` or query parameters (`_request_parent_id`). To import a PDF as a child of the currently selected page in the UI, append `body.append('parent_id', String(parentId))` in `WorkspacePdfBrowserTools.importFile` (`alycante/addons/workspace_pdf/views/WorkspaceBrowserExtension.tsx`).
