# Document Model, Filestore Storage & Editor Views

## Purpose & Scope

The `document` addon (`alycante/addons/document/`) defines the foundational `document.document` model used for standalone documents as well as workspace pages (extended by `workspace` and `document_pdf`). It stores rich content (`html`, `markdown`, `text`) in the content-addressed filestore via a single shared `content_location` column and provides standalone CRUD views and a unified multi-mode editor (`DocumentEditorBody` / `DocumentContentEditor`).

## Key Files & Symbols

- `alycante/addons/document/__manifest__.py` — `manifest`: Declares `depends: ["core"]`, pages (`DocumentList.tsx`, `DocumentCreate.tsx`, `DocumentForm.tsx`, `SlashCommandList.tsx`, `SlashCommandForm.tsx`), menus (`views/menus.yaml`), styles (`styles/document.css`), and data (`data/slash_commands.yaml`, `data/permissions.yaml`).
- `alycante/addons/document/models/Document.py` — `Document` (`_name = "document.document"`): Core document ORM model.
- `alycante/addons/workspace/models/DocumentExtension.py` — `DocumentWorkspaceExtension` (`_inherit = "document.document"`): Adds `is_template`, `workspace_id`, `parent_id`, `icon`, etc. when the `workspace` addon is installed (see [`../addon-workspace/models-and-access.md`](../addon-workspace/models-and-access.md)).
- `alycante/addons/document/data/permissions.yaml` — Seeded `core.model.access` records granting `Administration` full CRUD (`perm_read`, `perm_write`, `perm_create`, `perm_unlink`) and `Internal` read-only (`perm_read: true`, write/create/unlink `false`) on `document.document` and `document.slash.command`.
- `alycante/addons/document/views/DocumentList.tsx` — `DocumentList` (`pageDefinition.id = 'document.document.list'`, path `/document/documents`): Lists `name`, `content_type`, `write_date`, `write_uid`.
- `alycante/addons/document/views/DocumentCreate.tsx` — `DocumentCreate` (`pageDefinition.id = 'document.document.create'`, path `/document/documents/new`): Creation form wrapping `DocumentEditorBody` with `initialModalOpen` and `requireSettingsFirst`, navigating to `/document/documents/:id` after save.
- `alycante/addons/document/views/DocumentForm.tsx` — `DocumentForm` (`pageDefinition.id = 'document.document.form'`, path `/document/documents/:id`): Detail/edit form wrapping `DocumentEditorBody` with `stayOnPage`.
- `alycante/addons/document/views/documentEditor.tsx`, `documentContentEditor.tsx`, `documentEditorShared.ts` — Injects `styles/document.css` (`alycante-document-css`) into `document.head` and re-exports `DocumentEditorBody`, `DocumentContentEditor`, and `contentFieldForType` from `@/core/components/DocumentEditor`.
- `frontend/src/core/components/DocumentEditor/DocumentEditor.tsx` — `DocumentEditorBody`, `DocumentSettingsModal`: Manages the document title bar, `name` and `content_type` settings modal, Markdown view mode switcher (`write`, `preview`, `split`), and form save/cancel actions.
- `frontend/src/core/components/DocumentEditor/DocumentContentEditor.tsx` — `DocumentContentEditor`: Renders `LazyHtmlEditor` (TipTap) for `html`, `MarkdownWikilinkTextarea` or `SlashCommandTextarea` (plus `MarkdownDisplay` preview) for `markdown`, and `SlashCommandTextarea` for `text`.
- `frontend/src/core/components/DocumentEditor/documentEditorShared.ts` — `contentFieldForType(contentType)`: Maps `'html'` → `'content_html'`, `'markdown'` → `'content_markdown'`, and default/`'text'` → `'content_text'`.

## Architecture & Data Flow

1. **Shared Filestore Column (`content_location`)**:
   - On `document.document` (`alycante/addons/document/models/Document.py`), `content_html` (`fields.Html`), `content_markdown` (`fields.Markdown`), and `content_text` (`fields.Text`) all declare `filestore="content_location"`.
   - `content_location = fields.Char(readonly=True, index=True)` stores the relative path in the content-addressed filestore (see [`../orm/fields-and-filestore.md`](../orm/fields-and-filestore.md)).
   - When a record is created or written with one of the content fields, the ORM writes the payload to the filestore and stores its relative path in `content_location`. On read, only the active content field or requested filestore-backed field resolves from `content_location`.
2. **Standalone Creation & Editing Flow**:
   - Navigating to `/document/documents/new` mounts `DocumentCreate`, which renders `ModelFormPage` and `<DocumentEditorBody page={page} initialModalOpen requireSettingsFirst />`.
   - `DocumentSettingsModal` prompts the user for `name` and `content_type` before revealing the editor canvas (`validateFormRecord` validates `['name', 'content_type']`).
   - Notice that `fieldsForEditorSettings` in `DocumentEditor.tsx` filters `content_type` options to `EDITABLE_CONTENT_TYPES` (`'html'`, `'markdown'`, `'text'`), hiding `'pdf'` from manual creation in the settings modal (PDFs must be created via the PDF import flow; see [`./pdf-support.md`](./pdf-support.md)).
   - Once confirmed, `DocumentContentEditor` mounts the editor matching `values.content_type` and binds `values[contentFieldForType(contentType)]`.
   - Saving on `DocumentCreate` calls the REST API `POST /api/document/documents/` and redirects to `/document/documents/:id` (`DocumentForm`).
3. **Permissions & Ownership**:
   - `alycante/addons/document/data/permissions.yaml` grants `Internal` users `perm_read: true` and `perm_write: false` at the group ACL level, while `core` record ownership (`user_id` / `group_id`) and `workspace` scoped access (`DocumentWorkspaceExtension._check_access`) govern record-level mutations (see [`../addon-workspace/models-and-access.md`](../addon-workspace/models-and-access.md)).

## Invariants & Gotchas

- **Shared `content_location` across content fields**: `content_html`, `content_markdown`, and `content_text` all point to `filestore="content_location"`. Only one content field should hold non-empty content for a given `content_type`. When converting between formats (e.g. in `WorkspaceConvertView`), always explicitly clear the unused content fields (`None`) while writing the target content field.
- **`content_location` is `readonly=True` in metadata**: Normal form submissions write `content_html`, `content_markdown`, or `content_text`, not `content_location` directly. Only server-side Python code (such as `DocumentPdfImportView`) passes `content_location` directly to `env["document.document"].create(...)`.
- **`is_template` lives in `workspace` addon**: The `is_template = fields.Boolean(default=False)` field is added to `document.document` by `DocumentWorkspaceExtension` in `alycante/addons/workspace/models/DocumentExtension.py`, not in the base `document` addon. Code in `document` alone must not assume `is_template` exists unless `workspace` is installed.
- **`EDITABLE_CONTENT_TYPES` filter**: `DocumentEditor.tsx` intentionally filters `content_type` selection options in `DocumentSettingsModal` to `{'html', 'markdown', 'text'}` so users cannot switch a text/HTML/Markdown document to `'pdf'` in the settings dialog.

## How to Extend or Modify

- **Adding metadata fields to `document.document`**:
  1. Subclass `Model` with `_inherit = "document.document"` in your addon's `models/` directory (or add directly to `alycante/addons/document/models/Document.py` if core to all documents).
  2. Expose the new field in `DocumentList.tsx`, `DocumentCreate.tsx`, and `DocumentForm.tsx` `pageDefinition.fields` (or via a view extension inheriting `document.document.form`).
- **Customizing the Editor UI**:
  1. `DocumentEditorBody` accepts `htmlEditorExtensions`, `wikiPageOptions`, `onPageSelect`, `headerExtra`, `showCancel`, `showSettings`, `showTitle`, and `readOnly` props (`frontend/src/core/components/DocumentEditor/DocumentEditor.tsx`), allowing consumers like `WorkspaceDocumentPanel` to embed the document editor with custom extensions and header controls.
