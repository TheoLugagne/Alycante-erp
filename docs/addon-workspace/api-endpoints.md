# Workspace HTTP API Endpoints & Frontend Client

## Purpose & Scope

`alycante/addons/workspace/controllers/workspace_api.py` provides custom REST endpoints under `/api/workspace/...` for workspace tree/sidebar navigation, link graphs, backlinks, custom page properties, page lifecycle actions (create from template, move, duplicate, Markdown↔HTML conversion), per-user favorites/recent views, and embedded database record queries. `alycante/addons/workspace/views/workspaceApi.ts` wraps these endpoints and provides client-side tree manipulation helpers.

## Key Files & Symbols

- `alycante/addons/workspace/controllers/workspace_api.py` — `WorkspaceMixin` and 13 `@route` API view classes (exposing 14 HTTP method handlers):
  - `WorkspaceTreeView` (`GET /api/workspace/workspaces/<int:workspace_id>/tree/`)
  - `WorkspaceGraphView` (`GET /api/workspace/workspaces/<int:workspace_id>/graph/`)
  - `WorkspaceSidebarView` (`GET /api/workspace/workspaces/<int:workspace_id>/sidebar/`)
  - `WorkspaceTemplatesView` (`GET /api/workspace/workspaces/<int:workspace_id>/templates/`)
  - `WorkspaceBacklinksView` (`GET /api/workspace/documents/<int:document_id>/backlinks/`)
  - `WorkspacePropertiesView` (`GET` & `PATCH /api/workspace/documents/<int:document_id>/properties/`)
  - `WorkspaceMoveView` (`POST /api/workspace/documents/<int:document_id>/move/`)
  - `WorkspaceDuplicateView` (`POST /api/workspace/documents/<int:document_id>/duplicate/`)
  - `WorkspaceConvertView` (`POST /api/workspace/documents/<int:document_id>/convert/`)
  - `WorkspaceCreatePageView` (`POST /api/workspace/workspaces/<int:workspace_id>/pages/`)
  - `WorkspaceFavoriteView` (`POST /api/workspace/documents/<int:document_id>/favorite/`)
  - `WorkspacePageViewView` (`POST /api/workspace/documents/<int:document_id>/view/`)
  - `WorkspaceEmbeddedRecordsView` (`GET /api/workspace/embedded-databases/<int:embedded_database_id>/records/`)
- `alycante/addons/workspace/views/workspaceApi.ts` — Frontend API wrappers (`fetchWorkspaceSidebar`, `fetchWorkspaceRecord`, `fetchDocumentRecord`, `fetchDocumentBacklinks`, `fetchDocumentProperties`, `patchDocumentProperties`, `moveDocument`, `duplicateDocument`, `convertDocument`, `createWorkspacePage`, `toggleDocumentFavorite`, `recordDocumentView`, `fetchEmbeddedDatabaseRecords`, `fetchWorkspaceGraph`, `fetchWorkspaceTemplates`) and tree/HTML utilities (`flattenTree`, `findTreeNode`, `insertTreeNode`, `buildBreadcrumb`, `extractEmbeddedDatabaseIds`).

## Architecture & Data Flow

1. **Error Handling (`WorkspaceMixin._handle`)**:
   - Every view in `workspace_api.py` inherits `(AuthenticatedAPIView, WorkspaceMixin)` and wraps its logic in `self._handle(handler)`.
   - `_handle` catches `(ValidationError, MissingError, AccessError, AlycanteError)` and delegates to `orm_error_response(exc)` (from `alycante/http/views.py`), mapping `ValidationError` → `400`, `AccessError` → `403`, `MissingError` → `404`, and `AlycanteError` → `400`.
2. **Complete Endpoint Reference**:

| Route Name | Method & URL | Request Body | Response Payload & Behavior |
|---|---|---|---|
| `workspace.api.tree` | `GET /api/workspace/workspaces/<int:workspace_id>/tree/` | — | `{"tree": [...]}`: Searches non-template pages (`workspace_id = wid`, `is_template = False`) ordered by `sequence asc, id asc`, and nests children via `_build_tree(rows)` with fields `id`, `name`, `icon`, `parent_id`, `sequence`, `children`. |
| `workspace.api.graph` | `GET /api/workspace/workspaces/<int:workspace_id>/graph/` | — | `{"nodes": [...], "edges": [...]}`: Nodes are non-template pages in the workspace (`id`, `name`, `icon`); edges are `workspace.link` rows where both `source_id` and `target_id` belong to `page_ids` (`source`, `target`, `link_type`). |
| `workspace.api.sidebar` | `GET /api/workspace/workspaces/<int:workspace_id>/sidebar/` | — | `{"tree": [...], "favorites": [...], "recents": [...], "can_manage": bool}`: Combines `_build_tree`, the current user's `workspace.favorite` pages in this workspace, up to `RECENT_PAGE_LIMIT` (`3`) deduplicated `workspace.page.view` entries in this workspace, and `can_manage_workspace(env, workspace_id)`. |
| `workspace.api.templates` | `GET /api/workspace/workspaces/<int:workspace_id>/templates/` | — | `{"templates": [...]}`: Searches `workspace.template` where `workspace_id = wid` OR `is_global = True`, ordered by `is_default desc, is_global desc, name asc, id asc`. |
| `workspace.api.backlinks` | `GET /api/workspace/documents/<int:document_id>/backlinks/` | — | `{"backlinks": [...]}`: Finds `workspace.link` rows with `target_id = document_id` and returns source document metadata (`id`, `name`, `icon`, `workspace_id`, `link_type`). |
| `workspace.api.properties` | `GET /api/workspace/documents/<int:document_id>/properties/` | — | `{"properties": [{"definition": {...}, "value": ..., "value_id": ...}]}`: Returns all `workspace.property.definition` rows for the document's workspace paired with the document's `workspace.property.value` (or `None`). |
| `workspace.api.properties` | `PATCH /api/workspace/documents/<int:document_id>/properties/` | `{"values": [{"property_id": int, "value": any}]}` | Validates each `property_id` belongs to the document's workspace. If `value` is `None` or `""`, unlinks existing `workspace.property.value`; otherwise creates or updates the typed value column via `_value_fields_for_property` and returns updated `{"properties": [...]}`. |
| `workspace.api.move` | `POST /api/workspace/documents/<int:document_id>/move/` | `{"parent_id"?: int \| null, "sequence"?: int \| null}` | Validates `parent_id` (if not `None`) belongs to the same `workspace_id`. Writes `parent_id` and/or `sequence` (defaulting `None` sequence to `10`), triggering `_validate_parent_cycle`, and returns `_serialize_tree_node(row)`. |
| `workspace.api.duplicate` | `POST /api/workspace/documents/<int:document_id>/duplicate/` | `{"include_children"?: bool}` | Copies `DOCUMENT_COPY_FIELDS` with `" (Copy)"` appended to `name` (`is_template=False`), copies all `workspace.property.value` rows via `_copy_property_values`, recursively duplicates children if `include_children=True`, and returns `201 Created` with `_serialize_tree_node`. |
| `workspace.api.convert` | `POST /api/workspace/documents/<int:document_id>/convert/` | `{}` | Converts `markdown` → `html` (via `_markdown_to_html`) or `html` → `markdown` (via `_html_to_markdown`), clearing the other content fields to `None`. Raises `ValidationError` for `text` or `pdf` documents. |
| `workspace.api.create_page` | `POST /api/workspace/workspaces/<int:workspace_id>/pages/` | `{"name"?: str, "parent_id"?: int \| null, "content_type"?: str, "template_id": int}` | Requires `template_id`. Validates template is global or belongs to `workspace_id`, copies content and `icon` from `template.source_document_id` (`_content_values_from_template`), creates the `document.document` row, copies template property values (`_copy_property_values`), and returns `201 Created` with `_serialize_tree_node`. |
| `workspace.api.favorite` | `POST /api/workspace/documents/<int:document_id>/favorite/` | `{}` | Toggles `workspace.favorite` for `(uid, document_id)` and returns `{"is_favorite": bool}`. |
| `workspace.api.view` | `POST /api/workspace/documents/<int:document_id>/view/` | `{}` | Upserts `workspace.page.view` for `(uid, document_id)` with `last_viewed = _utcnow()` and returns `{"last_viewed": iso_str}`. |
| `workspace.api.embedded_records` | `GET /api/workspace/embedded-databases/<int:embedded_database_id>/records/` | — | Reads `workspace.embedded.database`, parses `fields_config` and `domain` JSON, searches `env[model_name]` (`order="id desc"`), reads with `expand_relational=True`, and returns `{"embedded_database_id", "model_name", "view_type", "records"}`. |

3. **Frontend Client (`views/workspaceApi.ts`)**:
   - Uses `dedupedFetchJson` from `@/core/api` with `parseApiError` to surface `{ error }` messages from `orm_error_response`.
   - Provides optimistic/local tree helpers (`insertTreeNode`, `findTreeNode`, `flattenTree`, `buildBreadcrumb`) so `WorkspaceBrowser` can immediately insert newly created pages into the sidebar tree and maintain sort order (`sequence asc, id asc`).

## Invariants & Gotchas

- **Templates Excluded from Workspace Pages**: `_workspace_pages(env, workspace_id)` always filters `("is_template", "=", False)`. Documents marked `is_template = True` will not appear in `/tree/`, `/sidebar/`, or `/graph/` responses.
- **`template_id` Is Mandatory in `create_page`**: `POST /api/workspace/workspaces/<id>/pages/` requires `template_id` in the payload (`ValidationError("A page template is required.")` if omitted) and copies both content fields and `workspace.property.value` rows from `template.source_document_id`.
- **Orphaned Parent Fallback in `_build_tree`**: If a page's `parent_id` points to a document not in the returned non-template workspace page set (for example, if its parent was marked `is_template=True` or deleted), `_build_tree` places the page at the root level (`roots.append(node)`) rather than dropping it.
- **Best-Effort Markdown↔HTML Conversion**: `_markdown_to_html` and `_html_to_markdown` in `workspace_api.py` handle headings (`h1`–`h6`), paragraphs, line breaks, and list items (`<li>`), stripping other HTML tags on HTML→Markdown conversion.

## How to Extend or Modify

- **Adding a New Workspace API Endpoint**:
  1. In `alycante/addons/workspace/controllers/workspace_api.py`, create a class inheriting `(AuthenticatedAPIView, WorkspaceMixin)` decorated with `@route("workspace/...", name="workspace.api.<name>", module="workspace", methods=(...))`.
  2. Wrap the handler body in `return self._handle(handler)` so ORM exceptions map to standard JSON error responses.
  3. Add a typed fetch helper in `alycante/addons/workspace/views/workspaceApi.ts`.
