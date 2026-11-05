# Document & Document PDF Addons — Documentation Index

## Overview

The `document` (`alycante/addons/document/`) and `document_pdf` (`alycante/addons/document_pdf/`) addons provide Alycante's core rich-document storage, multi-format editor views (`html`, `markdown`, `text`), configurable `/` slash command system, and PDF file import/viewing capabilities backed by the content-addressed filestore.

Primary codebase locations:
- `alycante/addons/document/` — `document.document` and `document.slash.command` models, slash command API controller, default slash command/permission seed data, and React document/slash-command pages.
- `alycante/addons/document_pdf/` — `DocumentPdfExtension` (`_inherit = "document.document"`), PDF import/streaming API endpoints, and React PDF viewer and view extensions.
- `frontend/src/core/components/DocumentEditor/` & `frontend/src/core/fields/richText/` — Shared document editor canvas, TipTap HTML editor, Markdown/plain-text slash-command textareas, and slash command executor registry.

## Topic Guides

| Guide | Summary | When to Read |
|-------|---------|--------------|
| [`./document-model.md`](./document-model.md) | `document.document` model, shared `content_location` filestore fields, document views (`DocumentList`, `DocumentCreate`, `DocumentForm`, `documentEditor`), and ACLs | Modifying `document.document` fields, changing how document content is stored in the filestore, or updating the standalone document editor UI |
| [`./slash-commands.md`](./slash-commands.md) | `document.slash.command` model and validation, `GET /api/document/slash/commands/` filtering, YAML seed data, admin forms, and frontend built-in executors | Adding or debugging `/` slash commands, changing `editor_scope` or `target_content_type` filtering, or registering custom frontend `builtin` slash command actions |
| [`./pdf-support.md`](./pdf-support.md) | `document_pdf` extension of `document.document`, filestore location guards, PDF upload/stream endpoints, and `PdfViewer` / view-inheritance patches | Changing PDF upload limits or validation, modifying how PDF documents are stored or streamed, or working on the standalone PDF viewer and list/form redirects |
