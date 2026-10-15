import { useCallback, useEffect, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { dedupedFetchJson } from '@/core/api'
import { localeFetchInit, parseApiErrorResponse } from '@/core/dedupedFetch'
import { registerWorkspaceBrowserAction } from '../../workspace/views/workspaceBrowserActions'
import { registerWorkspacePdfBody } from '../../workspace/views/workspaceDocumentBody'
import { WorkspacePdfDocument } from './WorkspacePdfDocument'
import {
  importedDocumentId,
  workspacePdfImportUrl,
  workspaceSidebarUrl,
} from './workspacePdfRoutes'
import './pdfStyles'

registerWorkspacePdfBody((documentId) => <WorkspacePdfDocument documentId={documentId} />)
registerWorkspaceBrowserAction('workspace_pdf.import', WorkspacePdfBrowserTools)

export const pageDefinition = {
  id: 'workspace_pdf.browser',
  inherit: 'workspace.browser',
} as const

export function WorkspacePdfBrowserTools() {
  const { id: workspaceId } = useParams<{ id: string }>()
  const [, setSearchParams] = useSearchParams()
  const inputRef = useRef<HTMLInputElement>(null)
  const [canManage, setCanManage] = useState(false)
  const [importing, setImporting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!workspaceId) {
      setCanManage(false)
      return
    }

    let cancelled = false
    void dedupedFetchJson<{ can_manage?: unknown }>(workspaceSidebarUrl(workspaceId))
      .then((sidebar) => {
        if (!cancelled) {
          setCanManage(sidebar.can_manage === true)
        }
      })
      .catch(() => {
        if (!cancelled) {
          setCanManage(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [workspaceId])

  const importFile = useCallback(
    async (file: File | undefined) => {
      if (!file || importing || !workspaceId) {
        return
      }

      setImporting(true)
      setError(null)
      try {
        const body = new FormData()
        body.append('file', file)
        const response = await fetch(
          workspacePdfImportUrl(workspaceId),
          localeFetchInit({
            method: 'POST',
            body,
          }),
        )
        if (!response.ok) {
          throw new Error(await parseApiErrorResponse(response))
        }
        const payload: unknown = await response.json().catch(() => null)
        const documentId = importedDocumentId(payload)
        if (documentId == null) {
          throw new Error('Import did not return a document.')
        }
        setSearchParams({ page: String(documentId) })
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Import failed.')
      } finally {
        setImporting(false)
      }
    },
    [importing, setSearchParams, workspaceId],
  )

  if (!canManage && !error) {
    return null
  }

  return (
    <div className="workspace-pdf-import">
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,application/pdf"
        className="workspace-pdf-import__input"
        tabIndex={-1}
        aria-hidden="true"
        disabled={importing}
        onChange={(event) => {
          const file = event.target.files?.[0]
          event.target.value = ''
          void importFile(file)
        }}
      />
      {canManage ? (
        <button
          type="button"
          className="action-bar__btn"
          disabled={importing}
          onClick={() => inputRef.current?.click()}
        >
          {importing ? 'Importing…' : 'Import PDF'}
        </button>
      ) : null}
      {error ? (
        <p className="page-status page-status--error" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  )
}
