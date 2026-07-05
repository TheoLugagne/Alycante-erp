import { useCallback, useEffect, useState } from 'react'
import { useLocation, useParams } from 'react-router-dom'
import { apiRouteForRecord } from './api'
import { DetailViewTemplate } from './templates'
import type { DetailNavigationState, ModelRecord, PageDefinition } from './types'

interface ModelDetailPageProps {
  page: PageDefinition
}

function listPathForDetailPage(page: PageDefinition): string {
  return page.path.replace(/\/:[^/]+$/, '')
}

function recordMatchesId(record: ModelRecord, id: string): boolean {
  return String(record.id ?? '') === id
}

function prefetchedRecord(
  state: DetailNavigationState | null,
  id: string | undefined,
): ModelRecord | null {
  if (!id || !state?.record) {
    return null
  }
  return recordMatchesId(state.record, id) ? state.record : null
}

export function ModelDetailPage({ page }: ModelDetailPageProps) {
  const { id } = useParams<{ id: string }>()
  const location = useLocation()
  const navigationState = location.state as DetailNavigationState | null

  const [record, setRecord] = useState<ModelRecord | null>(() =>
    prefetchedRecord(navigationState, id),
  )
  const [loading, setLoading] = useState(() => prefetchedRecord(navigationState, id) == null)
  const [error, setError] = useState<string | null>(null)

  const fields = page.fields ?? []
  const listPath = listPathForDetailPage(page)

  const fetchRecord = useCallback(async () => {
    if (!id) {
      setError('Missing record id.')
      setLoading(false)
      return
    }
    if (!page.api_route) {
      setError('No API route configured for this page.')
      setLoading(false)
      return
    }

    setLoading(true)
    setError(null)
    try {
      const response = await fetch(apiRouteForRecord(page.api_route, id))
      if (!response.ok) {
        throw new Error(`${response.status} ${response.statusText}`)
      }
      const data = (await response.json()) as ModelRecord
      setRecord(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load record.')
    } finally {
      setLoading(false)
    }
  }, [id, page.api_route])

  useEffect(() => {
    const cached = prefetchedRecord(navigationState, id)
    if (cached) {
      setRecord(cached)
      setLoading(false)
      setError(null)
      return
    }
    void fetchRecord()
  }, [id, navigationState, fetchRecord])

  if (!loading && !error && !record) {
    return <p className="page-status">Record not found.</p>
  }

  const columns = fields.length > 0 ? fields : Object.keys(record ?? {})

  return (
    <DetailViewTemplate
      page={page}
      record={record ?? {}}
      recordId={id}
      columns={columns}
      listPath={listPath}
      loading={loading}
      error={error}
      onRefresh={() => void fetchRecord()}
    />
  )
}
