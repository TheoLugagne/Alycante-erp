import { useCallback, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { localeFetchInit, parseApiErrorResponse } from '@/core/dedupedFetch'
import type { ViewPatch } from '@/core/viewInheritance'
import { importedDocumentId, PDF_IMPORT_URL, pdfViewerPath } from './pdfRoutes'
import './pdfStyles'

export const pageDefinition = {
  id: 'document_pdf.document.list.import',
  inherit: 'document.document.list',
} as const

export const viewPatches = [
  {
    target: '//ModelListPage',
    position: 'before',
    component: 'ImportPdfButton',
  },
] as const satisfies readonly ViewPatch[]

export function ImportPdfButton() {
  const navigate = useNavigate()
  const inputRef = useRef<HTMLInputElement>(null)
  const [importing, setImporting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const importFile = useCallback(
    async (file: File | undefined) => {
      if (!file || importing) {
        return
      }

      setImporting(true)
      setError(null)
      try {
        const body = new FormData()
        body.append('file', file)
        const response = await fetch(
          PDF_IMPORT_URL,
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
        navigate(pdfViewerPath(documentId))
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Import failed.')
      } finally {
        setImporting(false)
      }
    },
    [importing, navigate],
  )

  return (
    <div className="document-pdf-import">
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,application/pdf"
        className="document-pdf-import__input"
        tabIndex={-1}
        aria-hidden="true"
        disabled={importing}
        onChange={(event) => {
          const file = event.target.files?.[0]
          event.target.value = ''
          void importFile(file)
        }}
      />
      <button
        type="button"
        className="action-bar__btn"
        disabled={importing}
        onClick={() => inputRef.current?.click()}
      >
        {importing ? 'Importing…' : 'Import PDF'}
      </button>
      {error ? (
        <p className="page-status page-status--error" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  )
}
