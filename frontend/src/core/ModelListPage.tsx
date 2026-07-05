import { useCallback, useEffect, useState } from 'react'
import { ListViewTemplate } from './templates'
import type { ModelRecord, PageDefinition } from './types'

interface ModelListPageProps {
  page: PageDefinition
}

type RecordRow = ModelRecord

function detailPathForListPage(page: PageDefinition): string {
  if (page.path.includes(':')) {
    return page.path.replace(/\/:[^/]+$/, '/:id')
  }
  return `${page.path}/:id`
}

export function ModelListPage({ page }: ModelListPageProps) {
  const [rows, setRows] = useState<RecordRow[]>([])
  const [initialLoading, setInitialLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const apiRoute = page.api_route
  const fields = page.fields ?? []
  const detailPath = detailPathForListPage(page)

  const loadRows = useCallback(
    async (refresh = false) => {
      if (!apiRoute) {
        setError('No API route configured for this page.')
        if (!refresh) {
          setInitialLoading(false)
        }
        return
      }

      if (refresh) {
        setRefreshing(true)
      } else {
        setInitialLoading(true)
        setError(null)
      }

      try {
        const response = await fetch(apiRoute)
        if (!response.ok) {
          throw new Error(`${response.status} ${response.statusText}`)
        }
        const data = (await response.json()) as RecordRow[]
        setRows(data)
        setError(null)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load records.')
      } finally {
        if (refresh) {
          setRefreshing(false)
        } else {
          setInitialLoading(false)
        }
      }
    },
    [apiRoute],
  )

  useEffect(() => {
    void loadRows()
  }, [loadRows])

  const columns = fields.length > 0 ? fields : Object.keys(rows[0] ?? {})

  return (
    <ListViewTemplate
      page={page}
      rows={rows}
      columns={columns}
      loading={initialLoading}
      refreshing={refreshing}
      error={error}
      onRefresh={() => void loadRows(true)}
      detailPath={detailPath}
    />
  )
}
