import { useEffect } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { dedupedFetchJson } from '@/core/api'
import type { ViewPatch } from '@/core/viewInheritance'
import { documentRecordUrl, pdfViewerPath } from './pdfRoutes'
import './pdfStyles'

export const pageDefinition = {
  id: 'document_pdf.document.form.redirect',
  inherit: 'document.document.form',
} as const

export const viewPatches = [
  {
    target: '//ModelFormPage',
    position: 'before',
    component: 'PdfFormRedirect',
  },
] as const satisfies readonly ViewPatch[]

function contentTypeFromLocation(state: unknown): unknown {
  if (state == null || typeof state !== 'object' || !('record' in state)) {
    return undefined
  }
  const record = state.record
  if (record == null || typeof record !== 'object' || !('content_type' in record)) {
    return undefined
  }
  return record.content_type
}

export function PdfFormRedirect() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const location = useLocation()
  const stateContentType = contentTypeFromLocation(location.state)

  useEffect(() => {
    if (!id) {
      return
    }

    if (stateContentType === 'pdf') {
      navigate(pdfViewerPath(id), { replace: true })
      return
    }
    if (stateContentType !== undefined) {
      return
    }

    let cancelled = false
    void dedupedFetchJson<{ content_type?: unknown }>(documentRecordUrl(id))
      .then((record) => {
        if (!cancelled && record.content_type === 'pdf') {
          navigate(pdfViewerPath(id), { replace: true })
        }
      })
      .catch(() => {
        // The document form reports its own load error.
      })

    return () => {
      cancelled = true
    }
  }, [id, navigate, stateContentType])

  return null
}
