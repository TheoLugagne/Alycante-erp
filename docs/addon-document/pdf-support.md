# PDF Support (`document_pdf` Addon)

## Purpose & Scope

The `document_pdf` addon (`alycante/addons/document_pdf/`) extends `document.document` to support importing, storing, and streaming PDF files (`content_type = "pdf"`). It enforces filestore integrity at the ORM layer, provides multipart upload and inline PDF streaming HTTP endpoints, injects an **Import PDF** action button into the Documents list view, redirects PDF records opened in the standard Document form to a dedicated `<iframe>` PDF viewer, and provides shared route helpers reused by `workspace_pdf`.

## Key Files & Symbols

- `alycante/addons/document_pdf/__manifest__.py` — `manifest`: Declares `depends: ["document"]`, pages (`DocumentListExtension.tsx`, `DocumentFormExtension.tsx`, `PdfViewer.tsx`), and styles (`styles/document-pdf.css`).
- `alycante/addons/document_pdf/models/DocumentExtension.py` — `DocumentPdfExtension` (`_inherit = "document.document"`): Extends `content_type` selection with `("pdf", "PDF")` and enforces filestore presence in `create` and `_check_write`.
- `alycante/addons/document_pdf/controllers/document_pdf_api.py` — `DocumentPdfImportView` (`POST /api/document_pdf/import/`), `DocumentPdfFileView` (`GET /api/document_pdf/documents/<int:document_id>/file/`), `_uploaded_pdf`, `_pdf_http_response`, `MAX_PDF_BYTES` (25 MB), `PDF_MAGIC` (`b"%PDF-"`).
- `alycante/addons/document_pdf/views/PdfViewer.tsx` — `PdfViewer` (`pageDefinition.id = 'document_pdf.viewer'`, path `/document/pdf/:id`): Standalone page that verifies `record.content_type === 'pdf'` and renders an `<iframe>` pointing to `/api/document_pdf/documents/:id/file/`.
- `alycante/addons/document_pdf/views/DocumentListExtension.tsx` — `ImportPdfButton` (`id: 'document_pdf.document.list.import'`, `inherit: 'document.document.list'`): XPath view patch (`target: '//ModelListPage'`, `position: 'before'`) adding the file picker and "Import PDF" button to `/document/documents`.
- `alycante/addons/document_pdf/views/DocumentFormExtension.tsx` — `PdfFormRedirect` (`id: 'document_pdf.document.form.redirect'`, `inherit: 'document.document.form'`): XPath view patch (`target: '//ModelFormPage'`, `position: 'before'`) that redirects `/document/documents/:id` to `/document/pdf/:id` when `content_type === 'pdf'`.
- `alycante/addons/document_pdf/views/pdfRoutes.ts` — Route and payload helpers: `PDF_IMPORT_URL`, `DOCUMENTS_LIST_PATH`, `pdfFileUrl`, `pdfViewerPath`, `documentRecordUrl`, `documentFormPath`, `importedDocumentId`.

## Architecture & Data Flow

1. **ORM Filestore Guard (`DocumentPdfExtension`)**:
   - Extends `document.document.content_type` selection to `[("html", "HTML"), ("markdown", "Markdown"), ("text", "Text"), ("pdf", "PDF")]`.
   - `create(self, vals)`: Iterates over `_create_values(vals)`. For any item with `content_type == "pdf"`, calls `stored_filestore_location(item.get("content_location"))`. If `None`, raises `ValidationError("PDF documents require a stored file.")`.
   - `_check_write(cls, recordset, vals)`: Reads `["content_type", "content_location"]` for existing records. If the effective `content_type` (`vals.get("content_type", row["content_type"])`) is `"pdf"` and `stored_filestore_location(row.get("content_location"))` is `None`, raises `ValidationError("PDF documents require a stored file.")`.
2. **Importing a PDF (`POST /api/document_pdf/import/`)**:
   - `ImportPdfButton` posts `FormData` with field `file` to `/api/document_pdf/import/`.
   - `_uploaded_pdf(request)` validates:
     - File upload exists (`request.FILES.get("file")` or `request.data.get("file")`).
     - Sanitized filename ends with `.pdf` (case-insensitive).
     - Size is `<= MAX_PDF_BYTES` (`25 * 1024 * 1024` bytes = 25 MB).
     - Content starts with `PDF_MAGIC` (`b"%PDF-"`).
   - `DocumentPdfImportView.post`:
     - Computes SHA-256 `digest = checksum(payload)` and checks `existed = store.exists(digest)`.
     - Writes bytes to filestore (`store.put(payload)`) and gets `location = store.relative_path(digest)`.
     - Calls `env["document.document"].create({"name": filename, "content_type": "pdf", "content_location": location})`.
     - If `create()` raises an exception and `not existed`, cleans up the newly written blob via `store.delete(digest)`.
     - Returns HTTP `201 Created` with `{"id": ..., "name": ..., "content_type": "pdf"}`.
   - On the frontend, `ImportPdfButton` extracts the ID via `importedDocumentId(payload)` and navigates to `pdfViewerPath(documentId)` (`/document/pdf/:id`).
3. **Streaming & Viewing a PDF (`GET /api/document_pdf/documents/<id>/file/`)**:
   - `DocumentPdfFileView.get` loads the `document.document` record via `env["document.document"].browse(document_id).exists()` (enforcing standard read ACLs).
   - Verifies `row.get("content_type") == "pdf"` (raises `MissingError` → HTTP 404 if not a PDF) and resolves bytes from `get_filestore().resolve(location).read_bytes()`.
   - `_pdf_http_response` returns a Django `HttpResponse` with:
     - `Content-Type: application/pdf`
     - `Content-Disposition: inline; filename="<sanitized>"`
     - `Cross-Origin-Opener-Policy: unsafe-none`
4. **Form Redirect (`DocumentFormExtension.tsx`)**:
   - When a user clicks a PDF row in `/document/documents`, the list page navigates to `/document/documents/:id` passing `location.state = { record }`.
   - `PdfFormRedirect` inspects `location.state.record.content_type` immediately (or fetches `/api/document/documents/:id/` on direct navigation) and calls `navigate(pdfViewerPath(id), { replace: true })` if `content_type === 'pdf'`.

## Invariants & Gotchas

- **`Cross-Origin-Opener-Policy: unsafe-none` Header**: `_pdf_http_response` explicitly sets `response["Cross-Origin-Opener-Policy"] = "unsafe-none"`. Without this header, Chromium's built-in PDF viewer inside an `<iframe>` hangs indefinitely when the parent response inherits `Cross-Origin-Opener-Policy: same-origin`. Do not remove this header.
- **Filestore Cleanup on Failed Create**: Both `DocumentPdfImportView` and `WorkspacePdfImportView` check `existed = store.exists(digest)` before `store.put(payload)` and only call `store.delete(digest)` in the `except` block if `not existed`. Because the filestore is content-addressed and deduplicated, deleting an already-existing digest on a failed create would corrupt other documents sharing the same PDF file.
- **Cannot Convert Existing Non-PDF Documents to PDF**: Because `DocumentPdfExtension._check_write` checks `stored_filestore_location(row.get("content_location"))` and `content_location` is `readonly=True` in the ORM field metadata, a text/HTML/Markdown document without a valid filestore location cannot be mutated to `content_type = "pdf"` unless it already has a stored file.

## How to Extend or Modify

- **Changing PDF Upload Size Limits or Validation**:
  1. Update `MAX_PDF_BYTES` or `_uploaded_pdf` in `alycante/addons/document_pdf/controllers/document_pdf_api.py` (and mirror any changes in `alycante/addons/workspace_pdf/controllers/workspace_pdf_api.py`; see [`../addon-workspace/pdf-support.md`](../addon-workspace/pdf-support.md)).
- **Adding Controls to the Standalone PDF Viewer**:
  1. Edit `alycante/addons/document_pdf/views/PdfViewer.tsx` and its stylesheet `alycante/addons/document_pdf/styles/document-pdf.css`.
