import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { dedupedFetchJson } from '@/core/api'
import { ApiError } from '@/core/dedupedFetch'
import type { AddonPageProps } from '@/core/types'
import {
  DOCUMENTS_LIST_PATH,
  documentFormPath,
  documentRecordUrl,
  pdfFileUrl,
} from './pdfRoutes'
import './pdfStyles'

export const pageDefinition = {
  id: 'document_pdf.viewer',
  name: 'PDF',
  type: 'list',
  path: '/document/pdf/:id',
} as const

interface PdfDocumentRecord {
  name?: unknown
  content_type?: unknown
}

function recordTitle(record: PdfDocumentRecord, fallback: string): string {
  if (typeof record.name === 'string' && record.name.trim()) {
    return record.name.trim()
  }
  return fallback
}

export default function PdfViewer({ page }: AddonPageProps) {
  const { id } = useParams<{ id: string }>()
  const [record, setRecord] = useState<PdfDocumentRecord | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const fallbackTitle = page.name ?? 'PDF'

  useEffect(() => {
    if (!id) {
      setRecord(null)
      setError('Missing document.')
      setLoading(false)
      return
    }

    let cancelled = false
    setLoading(true)
    setError(null)
    setRecord(null)

    void dedupedFetchJson<PdfDocumentRecord>(documentRecordUrl(id))
      .then((row) => {
        if (cancelled) {
          return
        }
        if (row.content_type !== 'pdf') {
          setError('This document is not a PDF.')
          return
        }
        setRecord(row)
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return
        }
        setError(err instanceof ApiError || err instanceof Error ? err.message : 'Failed to load PDF.')
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [id])

  if (loading) {
    return <p className="page-status">Loading PDF…</p>
  }

  if (error || !record || !id) {
    return (
      <div className="document-pdf-viewer document-pdf-viewer--message">
        <p className="model-page__back">
          <Link to={DOCUMENTS_LIST_PATH}>Documents</Link>
        </p>
        <p className="page-status page-status--error" role="alert">
          {error ?? 'Failed to load PDF.'}
        </p>
        {id ? (
          <p className="model-page__back">
            <Link to={documentFormPath(id)}>Open document</Link>
          </p>
        ) : null}
      </div>
    )
  }

  const title = recordTitle(record, fallbackTitle)

  return (
    <div className="document-pdf-viewer" data-view="document-pdf-viewer">
      <header className="document-pdf-viewer__header">
        <div className="document-pdf-viewer__meta">
          <p className="model-page__back">
            <Link to={DOCUMENTS_LIST_PATH}>Documents</Link>
          </p>
          <h1 className="document-pdf-viewer__title">{title}</h1>
        </div>
      </header>
      <iframe
        className="document-pdf-viewer__frame"
        title={title}
        src={pdfFileUrl(id)}
        style={{ colorScheme: 'light' }}
      />
    </div>
  )
}
