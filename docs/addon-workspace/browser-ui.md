# Workspace Browser UI & Extension Architecture

## Purpose & Scope

The Workspace Browser (`alycante/addons/workspace/views/WorkspaceBrowser.tsx`) is the primary multi-pane UI for navigating and editing a workspace at `/workspace/workspaces/:id/browse`. It coordinates the left tree/favorites/recents sidebar (`WorkspaceSidebar`), the center document editor with auto-save and collapsible `TableOfContents` (`WorkspaceDocumentPanel`), the top header bars (`WorkspaceShellHeader`, `WorkspacePageHeader`), the right properties/backlinks sidebar, and two decoupled plugin registries (`workspaceBrowserActions` and `workspaceDocumentBody`) that allow companion addons like `workspace_pdf` to inject toolbar actions and custom document body renderers.

## Key Files & Symbols

- `alycante/addons/workspace/views/WorkspaceBrowser.tsx` — `WorkspaceBrowser` (`pageDefinition.id = 'workspace.browser'`, path `/workspace/workspaces/:id/browse`) and `WorkspaceMainPanel`.
- `alycante/addons/workspace/views/WorkspaceSidebar.tsx` — `WorkspaceSidebar`: Renders **Favorites**, **Recent** (up to 3 pages), and **Pages** (`TreeSidebar` with drag-and-drop move and child creation `+` buttons).
- `alycante/addons/workspace/views/WorkspaceShellHeader.tsx` & `WorkspaceViewSwitcher.tsx` — Top workspace bar displaying the workspace title, subtitle, **Browser** / **Graph** / **Settings** view mode switcher, and `extraActions`.
- `alycante/addons/workspace/views/WorkspacePageHeader.tsx` & `PageActionsMenu.tsx` — Per-page toolbar displaying the index toggle, favorite star toggle (`★`/`☆`), `PageActionsMenu` (**Duplicate**, **Move to…**, **Convert to HTML/Markdown**, **Delete**), and property value badges (`propertyBadges`).
- `alycante/addons/workspace/views/WorkspaceDocumentPanel.tsx` — `WorkspaceDocumentPanel`, `WorkspaceDocumentEditor`, `AutoSaveOnLoad`, `AutoSaveOnChange`, `ContentSnapshotBridge`, `DocumentTemplateToggle`, `EmbeddedBlocksFromEditor`.
- `alycante/addons/workspace/views/workspaceBrowserActions.tsx` — `registerWorkspaceBrowserAction(id, Component)`, `useWorkspaceBrowserActions()`.
- `alycante/addons/workspace/views/workspaceDocumentBody.tsx` — `registerWorkspacePdfBody(renderer)`, `useWorkspacePdfBody()`.
- `alycante/addons/workspace/views/workspacePaths.ts` — `workspaceBrowserPath`, `workspaceGraphPath`, `workspaceSettingsPath`, `WorkspaceViewMode`.
- `frontend/src/core/components/TableOfContents/TableOfContents.tsx` & `extractHeadings.ts` — `TableOfContents`, `extractHeadings`: Parses headings (`h1`–`h6` or `#`–`######`) from HTML/Markdown content and scrolls the editor on click.

## Architecture & Data Flow

1. **Workspace Shell & Routing (`workspacePaths.ts` & `WorkspaceShellHeader.tsx`)**:
   - Every workspace has three primary views linked by `WorkspaceViewSwitcher`:
     - `browser`: `/workspace/workspaces/:id/browse` (`WorkspaceBrowser.tsx`)
     - `graph`: `/workspace/workspaces/:id/graph` (`WorkspaceGraph.tsx`, preserving `?page=<selectedPageId>` when switching from the browser)
     - `settings`: `/workspace/workspaces/:id` (`WorkspaceForm.tsx`)
   - Selecting a page in `WorkspaceBrowser` updates the URL query parameter `?page=<documentId>` via `setSearchParams({ page: String(pageId) })`. If no `?page` param is set on initial load, `WorkspaceBrowser` automatically selects `sidebar.tree[0].id`.
2. **Three-Pane Collapsible Layout (`WorkspaceBrowser.tsx`)**:
   - **Left Sidebar (`leftSidebarCollapsed`)**: Contains `WorkspaceSidebar` (`Favorites`, `Recent`, and `TreeSidebar`). When `sidebar.can_manage` is true, passes `onMove` (`moveDocument`) and `onCreate` (opens `TemplatePicker`) to `TreeSidebar`.
   - **Center Main Area (`WorkspaceMainPanel`)**:
     - Top: `WorkspacePageHeader` with favorite toggle, `PageActionsMenu` (gated on `canManage`), and `propertyBadges`.
     - Editor Layout: Optional collapsible `TableOfContents` (`indexCollapsed`, shown only when `contentType` is `'html'` or `'markdown'` and `extractHeadings` returns `> 0` headings) + `WorkspaceDocumentPanel`.
   - **Right Panel (`rightPanelCollapsed`)**: Contains `PropertyPanel` (`readOnly={!canManage}`) and the collapsible **Backlinks** list.
   - **Hide/Show Panels Toggle**: `WorkspaceShellHeader` includes a `Hide panels` / `Show panels` button (`toggleBothPanels`) that collapses or expands both `leftSidebarCollapsed` and `rightPanelCollapsed` simultaneously.
3. **Document Panel & Auto-Save (`WorkspaceDocumentPanel.tsx`)**:
   - Wraps `ModelFormPage` with `recordIdOverride={documentId}` and `stayOnPage`, overriding `create`/`write`/`delete` permissions on `DOCUMENT_PAGE` with `canManage`.
   - `ContentSnapshotBridge` observes `values.content_type` and `values[contentField]` in `ModelFormContext` and pushes `{ content, contentType }` up to `WorkspaceMainPanel` so `TableOfContents` and `PageActionsMenu` react live to unsaved editor changes.
   - `AutoSaveOnLoad`: When a brand-new page is created via `TemplatePicker`, `WorkspaceBrowser` sets `autoSavePageId = created.id` (`saveOnLoad = true`), causing `AutoSaveOnLoad` to trigger an immediate initial form save once loaded.
   - `AutoSaveOnChange`: When `canManage` is true, `values.content_type !== 'pdf'`, and `isFormChanged` is true, debounces form saves by `800ms` (`window.setTimeout`), calling `save()` and refreshing backlinks and the sidebar via `onSave`.
4. **Decoupled Extension Registries**:
   - **Toolbar Actions (`workspaceBrowserActions.tsx`)**: Addons call `registerWorkspaceBrowserAction(id, Component)`. `WorkspaceBrowser` reads `useWorkspaceBrowserActions()` and renders each registered `<action.Component />` inside `WorkspaceShellHeader`'s `extraActions`.
   - **PDF Body Renderer (`workspaceDocumentBody.tsx`)**: Addons call `registerWorkspacePdfBody((documentId) => ...)`. When `WorkspaceDocumentEditor` detects `values.content_type === 'pdf'`, it delegates rendering to `useWorkspacePdfBody()(documentId)` instead of `DocumentEditorBody`.

## Invariants & Gotchas

- **`canManage` Controls Read-Only vs Edit Mode Across All Sub-Panels**: `sidebar.can_manage` (computed by backend `can_manage_workspace`) determines whether `TreeSidebar` allows drag/create, whether `PageActionsMenu` is rendered, whether `PropertyPanel` and `DocumentEditorBody` are `readOnly`, and whether `AutoSaveOnChange` and `useEmbeddedDatabaseModal` are active.
- **No Auto-Save for PDF Documents**: Both `AutoSaveOnLoad` and `AutoSaveOnChange` explicitly check `const pdf = values.content_type === 'pdf'` and bail out so PDF pages never trigger form write requests.
- **Reload Key on Format Conversion**: When `handleConvert` converts a page between Markdown and HTML, `WorkspaceBrowser` increments `documentReloadKey` (part of `WorkspaceMainPanel`'s React `key={`${selectedPageId}-${documentReloadKey}`}`) to force a clean remount of `ModelFormPage` and the editor.

## How to Extend or Modify

- **Adding a Custom Button to the Workspace Browser Header**:
  1. Call `registerWorkspaceBrowserAction('my_addon.action', MyActionComponent)` in a view extension file targeting `inherit: 'workspace.browser'` (see `alycante/addons/workspace_pdf/views/WorkspaceBrowserExtension.tsx` for an example).
- **Adding a Custom Page Action in the Page Header**:
  1. Extend `PageActionsMenuProps` and `PageActionsMenu` in `alycante/addons/workspace/views/PageActionsMenu.tsx` and wire the callback in `WorkspaceMainPanel` (`WorkspaceBrowser.tsx`).
