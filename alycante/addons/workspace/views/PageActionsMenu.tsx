import { useCallback, useState } from 'react'
import { Modal } from '@/core/components/Modal'
import { TreeSidebar, type TreeNode } from '@/core/components/TreeSidebar'
import { localeFetchInit } from '@/core/dedupedFetch'

interface PageActionsMenuProps {
  documentId: number
  contentType: unknown
  tree: TreeNode[]
  onDuplicate: (includeChildren: boolean) => Promise<void>
  onMove: (parentId: number | null) => Promise<void>
  onConvert: () => Promise<void>
  onDelete: () => Promise<void>
}

export function PageActionsMenu({
  documentId,
  contentType,
  tree,
  onDuplicate,
  onMove,
  onConvert,
  onDelete,
}: PageActionsMenuProps) {
  const [moveOpen, setMoveOpen] = useState(false)
  const [busy, setBusy] = useState(false)

  const runAction = useCallback(async (action: () => Promise<void>) => {
    setBusy(true)
    try {
      await action()
      setMoveOpen(false)
    } finally {
      setBusy(false)
    }
  }, [])

  const handleDuplicate = useCallback(async () => {
    const includeChildren = window.confirm('Also duplicate child pages?')
    await runAction(() => onDuplicate(includeChildren))
  }, [onDuplicate, runAction])

  const handleConvert = useCallback(async () => {
    const target = contentType === 'markdown' ? 'HTML' : 'Markdown'
    if (!window.confirm(`Convert this page to ${target}? This is best-effort and may lose formatting.`)) {
      return
    }
    await runAction(onConvert)
  }, [contentType, onConvert, runAction])

  const handleDelete = useCallback(async () => {
    if (!window.confirm('Delete this page? This cannot be undone.')) {
      return
    }
    await runAction(onDelete)
  }, [onDelete, runAction])

  return (
    <>
      <div className="page-actions-menu page-actions-menu--inline" role="toolbar" aria-label="Page actions">
        <button
          type="button"
          className="page-actions-menu__action"
          disabled={busy}
          onClick={() => void handleDuplicate()}
        >
          Duplicate
        </button>
        <button
          type="button"
          className="page-actions-menu__action"
          disabled={busy}
          onClick={() => setMoveOpen(true)}
        >
          Move to…
        </button>
        {contentType === 'markdown' || contentType === 'html' ? (
          <button
            type="button"
            className="page-actions-menu__action"
            disabled={busy}
            onClick={() => void handleConvert()}
          >
            Convert to {contentType === 'markdown' ? 'HTML' : 'Markdown'}
          </button>
        ) : null}
        <button
          type="button"
          className="page-actions-menu__action page-actions-menu__danger"
          disabled={busy}
          onClick={() => void handleDelete()}
        >
          Delete
        </button>
      </div>

      {moveOpen ? (
        <Modal
          title="Move page"
          onClose={() => setMoveOpen(false)}
          footer={
            <div className="search__actions">
              <div className="search__actions-main">
                <button type="button" onClick={() => setMoveOpen(false)}>
                  Cancel
                </button>
              </div>
            </div>
          }
        >
          <p className="page-actions-menu__move-hint">
            Select a new parent page for document #{documentId}.
          </p>
          <TreeSidebar
            nodes={tree.filter((node) => String(node.id) !== String(documentId))}
            onSelect={(node) => {
              void runAction(() => onMove(Number(node.id)))
            }}
            ariaLabel="Choose parent page"
          />
          <button
            type="button"
            className="page-actions-menu__move-root"
            disabled={busy}
            onClick={() => void runAction(() => onMove(null))}
          >
            Move to workspace root
          </button>
        </Modal>
      ) : null}
    </>
  )
}

export async function deleteDocumentRecord(documentId: number): Promise<void> {
  const response = await fetch(`/api/document/documents/${documentId}/`, localeFetchInit({
    method: 'DELETE',
  }))
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { error?: string } | null
    throw new Error(body?.error ?? `${response.status} ${response.statusText}`)
  }
}
