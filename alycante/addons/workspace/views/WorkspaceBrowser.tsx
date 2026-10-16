import { useCallback, useEffect, useMemo, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { PropertyPanel, type PropertyEntry } from '@/core/components/PropertyPanel'
import { extractHeadings, TableOfContents } from '@/core/components/TableOfContents'
import type { AddonPageProps } from '@/core/types'
import { deleteDocumentRecord } from './PageActionsMenu'
import { TemplatePicker } from './TemplatePicker'
import { useWorkspaceBrowserActions } from './workspaceBrowserActions'
import { WorkspaceShellHeader } from './WorkspaceShellHeader'
import { WorkspaceDocumentPanel, workspacePageOptions } from './WorkspaceDocumentPanel'
import { WorkspacePageHeader } from './WorkspacePageHeader'
import { WorkspaceSidebar } from './WorkspaceSidebar'
import {
  convertDocument,
  createWorkspacePage,
  duplicateDocument,
  fetchDocumentBacklinks,
  fetchDocumentProperties,
  fetchWorkspaceRecord,
  fetchWorkspaceSidebar,
  fetchWorkspaceTemplates,
  insertTreeNode,
  moveDocument,
  patchDocumentProperties,
  recordDocumentView,
  toggleDocumentFavorite,
  type BacklinkEntry,
  type SidebarPayload,
  type WorkspaceTemplate,
} from './workspaceApi'

export const pageDefinition = {
  id: 'workspace.browser',
  name: 'Workspace Browser',
  type: 'list',
  path: '/workspace/workspaces/:id/browse',
} as const

interface WorkspaceMainPanelProps {
  documentId: number
  sidebar: SidebarPayload
  favoriteIds: Set<number>
  saveOnLoad?: boolean
  onSaveOnLoadComplete?: () => void
  onFavoriteChange: (documentId: number, isFavorite: boolean) => void
  onReloadSidebar: () => Promise<void>
  onSelectPage: (pageId: number) => void
  onDocumentDeleted: () => void
  onDocumentConverted: () => void
  rightPanelCollapsed: boolean
  onToggleRightPanel: () => void
  indexCollapsed: boolean
  onToggleIndex: () => void
  canManage: boolean
}

function WorkspaceMainPanel({
  documentId,
  sidebar,
  favoriteIds,
  saveOnLoad = false,
  onSaveOnLoadComplete,
  onFavoriteChange,
  onReloadSidebar,
  onSelectPage,
  onDocumentDeleted,
  onDocumentConverted,
  rightPanelCollapsed,
  onToggleRightPanel,
  indexCollapsed,
  onToggleIndex,
  canManage,
}: WorkspaceMainPanelProps) {
  const [properties, setProperties] = useState<PropertyEntry[]>([])
  const [propertyDraft, setPropertyDraft] = useState<Record<string, unknown>>({})
  const [propertiesLoading, setPropertiesLoading] = useState(true)
  const [propertiesSaving, setPropertiesSaving] = useState(false)
  const [propertiesCollapsed, setPropertiesCollapsed] = useState(false)
  const [backlinks, setBacklinks] = useState<BacklinkEntry[]>([])
  const [backlinksCollapsed, setBacklinksCollapsed] = useState(false)
  const [contentSnapshot, setContentSnapshot] = useState<{
    content: string
    contentType: 'html' | 'markdown' | 'text' | 'pdf'
  }>({ content: '', contentType: 'markdown' })

  const pageOptions = useMemo(() => workspacePageOptions(sidebar.tree), [sidebar.tree])

  const hasPageIndex = useMemo(() => {
    if (contentSnapshot.contentType === 'pdf' || contentSnapshot.contentType === 'text') {
      return false
    }
    return extractHeadings(contentSnapshot.content, contentSnapshot.contentType).length > 0
  }, [contentSnapshot.content, contentSnapshot.contentType])

  const loadProperties = useCallback(async () => {
    setPropertiesLoading(true)
    try {
      const data = await fetchDocumentProperties(documentId)
      setProperties(data.properties)
      setPropertyDraft({})
    } finally {
      setPropertiesLoading(false)
    }
  }, [documentId])

  const loadBacklinks = useCallback(async () => {
    try {
      const data = await fetchDocumentBacklinks(documentId)
      setBacklinks(data.backlinks)
    } catch {
      // Keep the current backlinks if a background refresh fails.
    }
  }, [documentId])

  useEffect(() => {
    setBacklinks([])
    void loadProperties()
    void loadBacklinks()
    void recordDocumentView(documentId).then(() => onReloadSidebar())
  }, [documentId, loadBacklinks, loadProperties, onReloadSidebar])

  const mergedProperties = useMemo(
    () =>
      properties.map((entry) => ({
        ...entry,
        value:
          entry.definition.id in propertyDraft
            ? propertyDraft[entry.definition.id]
            : entry.value,
      })),
    [properties, propertyDraft],
  )

  const handlePropertyChange = useCallback((propertyId: number | string, value: unknown) => {
    setPropertyDraft((current) => ({ ...current, [propertyId]: value }))
  }, [])

  const handlePropertySave = useCallback(async () => {
    if (Object.keys(propertyDraft).length === 0) {
      return
    }
    setPropertiesSaving(true)
    try {
      const values = Object.entries(propertyDraft).map(([propertyId, value]) => ({
        property_id: propertyId,
        value,
      }))
      const data = await patchDocumentProperties(documentId, values)
      setProperties(data.properties)
      setPropertyDraft({})
    } finally {
      setPropertiesSaving(false)
    }
  }, [documentId, propertyDraft])

  const handleToggleFavorite = useCallback(async () => {
    const result = await toggleDocumentFavorite(documentId)
    onFavoriteChange(documentId, result.is_favorite)
  }, [documentId, onFavoriteChange])

  const handleDuplicate = useCallback(
    async (includeChildren: boolean) => {
      const created = await duplicateDocument(documentId, includeChildren)
      await onReloadSidebar()
      onSelectPage(Number(created.id))
    },
    [documentId, onReloadSidebar, onSelectPage],
  )

  const handleMove = useCallback(
    async (parentId: number | null) => {
      await moveDocument(documentId, { parent_id: parentId })
      await onReloadSidebar()
    },
    [documentId, onReloadSidebar],
  )

  const handleConvert = useCallback(async () => {
    await convertDocument(documentId)
    onDocumentConverted()
  }, [documentId, onDocumentConverted])

  const handleDelete = useCallback(async () => {
    await deleteDocumentRecord(documentId)
    await onReloadSidebar()
    onDocumentDeleted()
  }, [documentId, onDocumentDeleted, onReloadSidebar])

  return (
    <div
      className={
        rightPanelCollapsed
          ? 'workspace-browser__main-grid workspace-browser__main-grid--right-collapsed'
          : 'workspace-browser__main-grid'
      }
    >
      <WorkspacePageHeader
        isFavorite={favoriteIds.has(documentId)}
        properties={mergedProperties}
        onToggleFavorite={() => void handleToggleFavorite()}
        leading={
          hasPageIndex && indexCollapsed ? (
            <button
              type="button"
              className="workspace-page-header__index-toggle"
              aria-label="Show page index"
              title="Show page index"
              onClick={onToggleIndex}
            >
              ›
            </button>
          ) : null
        }
        pageActions={
          canManage
            ? {
                documentId,
                contentType: contentSnapshot.contentType,
                tree: sidebar.tree,
                onDuplicate: handleDuplicate,
                onMove: handleMove,
                onConvert: handleConvert,
                onDelete: handleDelete,
              }
            : undefined
        }
      />

      <div className="workspace-browser__editor-layout">
        {hasPageIndex && !indexCollapsed ? (
          <div className="workspace-browser__toc">
            <div className="workspace-browser__panel-toolbar">
              <button
                type="button"
                className="workspace-browser__panel-collapse"
                aria-label="Hide page index"
                title="Hide page index"
                onClick={onToggleIndex}
              >
                ‹
              </button>
            </div>
            <TableOfContents
              content={contentSnapshot.content}
              contentType={contentSnapshot.contentType === 'html' ? 'html' : 'markdown'}
              onHeadingClick={(heading) => {
                const target = document.getElementById(heading.id)
                target?.scrollIntoView({ behavior: 'smooth', block: 'start' })
              }}
            />
          </div>
        ) : null}

        <div className="workspace-browser__editor">
          <WorkspaceDocumentPanel
            documentId={documentId}
            pageOptions={pageOptions}
            onContentChange={setContentSnapshot}
            onPageSelect={onSelectPage}
            saveOnLoad={saveOnLoad}
            onSaveOnLoadComplete={onSaveOnLoadComplete}
            canManage={canManage}
            onSave={() => {
              void loadBacklinks()
              void onReloadSidebar()
            }}
          />
        </div>
      </div>

      {rightPanelCollapsed ? (
        <button
          type="button"
          className="workspace-browser__panel-rail workspace-browser__panel-rail--right"
          aria-label="Show properties panel"
          title="Show properties panel"
          onClick={onToggleRightPanel}
        >
          ‹
        </button>
      ) : (
        <aside className="workspace-browser__right-panel">
          <div className="workspace-browser__panel-toolbar">
            <button
              type="button"
              className="workspace-browser__panel-collapse"
              aria-label="Hide properties panel"
              title="Hide properties panel"
              onClick={onToggleRightPanel}
            >
              ›
            </button>
          </div>
          <PropertyPanel
            properties={mergedProperties}
            loading={propertiesLoading}
            saving={propertiesSaving}
            collapsed={propertiesCollapsed}
            onToggleCollapsed={() => setPropertiesCollapsed((current) => !current)}
            onChange={canManage ? handlePropertyChange : undefined}
            onSave={canManage ? () => void handlePropertySave() : undefined}
            readOnly={!canManage}
          />

          <section
            className={
              backlinksCollapsed
                ? 'workspace-browser__backlinks workspace-browser__backlinks--collapsed'
                : 'workspace-browser__backlinks'
            }
          >
            <div className="workspace-browser__backlinks-header">
              <button
                type="button"
                className="workspace-browser__backlinks-toggle"
                aria-expanded={!backlinksCollapsed}
                onClick={() => setBacklinksCollapsed((current) => !current)}
              >
                Backlinks{backlinks.length > 0 ? ` (${backlinks.length})` : ''}
              </button>
            </div>
            {!backlinksCollapsed ? (
              <div className="workspace-browser__backlinks-body">
                {backlinks.length === 0 ? (
                  <p className="workspace-browser__status">No backlinks yet.</p>
                ) : null}
                <ul className="workspace-browser__backlinks-list">
                  {backlinks.map((link) => (
                    <li key={link.id}>
                      <button type="button" onClick={() => onSelectPage(link.id)}>
                        {link.icon ? `${link.icon} ` : ''}
                        {link.name}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </section>
        </aside>
      )}
    </div>
  )
}

export default function WorkspaceBrowser({ page }: AddonPageProps) {
  const { id: workspaceIdParam } = useParams<{ id: string }>()
  const [searchParams, setSearchParams] = useSearchParams()
  const workspaceId = workspaceIdParam ? Number(workspaceIdParam) : NaN

  const [sidebar, setSidebar] = useState<SidebarPayload | null>(null)
  const [templates, setTemplates] = useState<WorkspaceTemplate[]>([])
  const [workspaceName, setWorkspaceName] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [favoriteIds, setFavoriteIds] = useState<Set<number>>(new Set())
  const [createParentId, setCreateParentId] = useState<number | null>(null)
  const [templatePickerOpen, setTemplatePickerOpen] = useState(false)
  const [documentReloadKey, setDocumentReloadKey] = useState(0)
  const [leftSidebarCollapsed, setLeftSidebarCollapsed] = useState(false)
  const [rightPanelCollapsed, setRightPanelCollapsed] = useState(false)
  const [indexCollapsed, setIndexCollapsed] = useState(false)
  const [autoSavePageId, setAutoSavePageId] = useState<number | null>(null)

  const selectedPageId = useMemo(() => {
    const raw = searchParams.get('page')
    if (raw) {
      return Number(raw)
    }
    return null
  }, [searchParams])

  const loadSidebar = useCallback(async () => {
    if (!Number.isFinite(workspaceId)) {
      setError('Invalid workspace id.')
      setLoading(false)
      return
    }

    setLoading(true)
    setError(null)
    try {
      const [sidebarData, workspaceRecord, templateData] = await Promise.all([
        fetchWorkspaceSidebar(workspaceId),
        fetchWorkspaceRecord(workspaceId),
        fetchWorkspaceTemplates(workspaceId),
      ])
      setSidebar(sidebarData)
      setFavoriteIds(new Set(sidebarData.favorites.map((page) => page.id)))
      setWorkspaceName(String(workspaceRecord.name ?? 'Workspace'))
      setTemplates(templateData)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load workspace.')
      setSidebar(null)
    } finally {
      setLoading(false)
    }
  }, [workspaceId])

  const refreshSidebar = useCallback(async () => {
    if (!Number.isFinite(workspaceId)) {
      return
    }

    try {
      const sidebarData = await fetchWorkspaceSidebar(workspaceId)
      setSidebar(sidebarData)
      setFavoriteIds(new Set(sidebarData.favorites.map((page) => page.id)))
    } catch {
      // Keep the current sidebar if a background refresh fails.
    }
  }, [workspaceId])

  useEffect(() => {
    void loadSidebar()
  }, [loadSidebar])

  const selectPage = useCallback(
    (pageId: number) => {
      setSearchParams({ page: String(pageId) })
    },
    [setSearchParams],
  )

  useEffect(() => {
    if (!sidebar || selectedPageId != null) {
      return
    }
    const firstPage = sidebar.tree[0]
    if (firstPage) {
      selectPage(Number(firstPage.id))
    }
  }, [selectPage, selectedPageId, sidebar])

  const handleCreateRequest = useCallback((parentId?: number | string | null) => {
    setCreateParentId(parentId == null ? null : Number(parentId))
    setTemplatePickerOpen(true)
  }, [])

  const handleCreatePage = useCallback(
    async (templateId: number) => {
      setTemplatePickerOpen(false)
      const created = await createWorkspacePage(workspaceId, {
        parent_id: createParentId,
        template_id: templateId,
      })
      setSidebar((current) =>
        current ? { ...current, tree: insertTreeNode(current.tree, created) } : current,
      )
      setAutoSavePageId(Number(created.id))
      selectPage(Number(created.id))
    },
    [createParentId, selectPage, workspaceId],
  )

  const handleMove = useCallback(
    async (nodeId: number | string, parentId: number | string | null, sequence: number) => {
      await moveDocument(Number(nodeId), {
        parent_id: parentId == null ? null : Number(parentId),
        sequence,
      })
      await refreshSidebar()
    },
    [refreshSidebar],
  )

  const handleFavoriteChange = useCallback((documentId: number, isFavorite: boolean) => {
    setFavoriteIds((current) => {
      const next = new Set(current)
      if (isFavorite) {
        next.add(documentId)
      } else {
        next.delete(documentId)
      }
      return next
    })
    void refreshSidebar()
  }, [refreshSidebar])

  const browserActions = useWorkspaceBrowserActions()
  const bothPanelsCollapsed = leftSidebarCollapsed && rightPanelCollapsed

  const toggleBothPanels = useCallback(() => {
    const nextCollapsed = !bothPanelsCollapsed
    setLeftSidebarCollapsed(nextCollapsed)
    setRightPanelCollapsed(nextCollapsed)
  }, [bothPanelsCollapsed])

  if (loading) {
    return (
      <div className="workspace-page workspace-browser" data-view="workspace-browser">
        <p className="page-status">{page.name ?? 'Workspace'} — loading…</p>
      </div>
    )
  }

  if (error || !sidebar) {
    return (
      <div className="workspace-page workspace-browser" data-view="workspace-browser">
        <p className="page-status page-status--error">{error ?? 'Workspace not found.'}</p>
      </div>
    )
  }

  return (
    <div className="workspace-page workspace-browser" data-view="workspace-browser">
      <WorkspaceShellHeader
        title={workspaceName}
        subtitle="Workspace browser"
        workspaceId={workspaceId}
        activeView="browser"
        graphPageId={selectedPageId}
        extraActions={
          <>
            {browserActions.map((action) => (
              <action.Component key={action.id} />
            ))}
            <button
              type="button"
              className="action-bar__btn"
              aria-expanded={!bothPanelsCollapsed}
              onClick={toggleBothPanels}
            >
              {bothPanelsCollapsed ? 'Show panels' : 'Hide panels'}
            </button>
          </>
        }
      />

      <div
        className={
          leftSidebarCollapsed
            ? 'workspace-browser__layout workspace-browser__layout--left-collapsed'
            : 'workspace-browser__layout'
        }
      >
        {leftSidebarCollapsed ? (
          <button
            type="button"
            className="workspace-browser__panel-rail workspace-browser__panel-rail--left"
            aria-label="Show pages sidebar"
            title="Show pages sidebar"
            onClick={() => setLeftSidebarCollapsed(false)}
          >
            ›
          </button>
        ) : (
          <div className="workspace-browser__left-panel">
            <div className="workspace-browser__panel-toolbar">
              <button
                type="button"
                className="workspace-browser__panel-collapse"
                aria-label="Hide pages sidebar"
                title="Hide pages sidebar"
                onClick={() => setLeftSidebarCollapsed(true)}
              >
                ‹
              </button>
            </div>
            <WorkspaceSidebar
              tree={sidebar.tree}
              favorites={sidebar.favorites}
              recents={sidebar.recents}
              selectedId={selectedPageId}
              onSelect={(node) => selectPage(Number(node.id))}
              onMove={sidebar.can_manage ? handleMove : undefined}
              onCreate={sidebar.can_manage ? handleCreateRequest : undefined}
            />
          </div>
        )}

        <main className="workspace-browser__main">
          {selectedPageId != null ? (
            <WorkspaceMainPanel
              key={`${selectedPageId}-${documentReloadKey}`}
              documentId={selectedPageId}
              sidebar={sidebar}
              favoriteIds={favoriteIds}
              saveOnLoad={autoSavePageId === selectedPageId}
              onSaveOnLoadComplete={() => setAutoSavePageId(null)}
              onFavoriteChange={handleFavoriteChange}
              onReloadSidebar={refreshSidebar}
              onSelectPage={selectPage}
              onDocumentDeleted={() => {
                setSearchParams({})
                void refreshSidebar()
              }}
              onDocumentConverted={() => setDocumentReloadKey((current) => current + 1)}
              rightPanelCollapsed={rightPanelCollapsed}
              onToggleRightPanel={() => setRightPanelCollapsed((current) => !current)}
              indexCollapsed={indexCollapsed}
              onToggleIndex={() => setIndexCollapsed((current) => !current)}
              canManage={Boolean(sidebar.can_manage)}
            />
          ) : (
            <div className="workspace-browser__empty">
              <p>No pages yet.</p>
              {sidebar.can_manage ? (
                <button type="button" onClick={() => handleCreateRequest(null)}>
                  Create first page
                </button>
              ) : null}
            </div>
          )}
        </main>
      </div>

      {templatePickerOpen ? (
        <TemplatePicker
          templates={templates}
          onSelect={(templateId) => void handleCreatePage(templateId)}
          onClose={() => setTemplatePickerOpen(false)}
        />
      ) : null}
    </div>
  )
}

WorkspaceBrowser.displayName = 'WorkspaceBrowser'
