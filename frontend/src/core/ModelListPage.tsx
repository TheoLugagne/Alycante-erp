import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { dedupedFetchJson, localeFetchInit } from './dedupedFetch'
import { unlinkApiRouteForPage } from './formValues'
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
  const { t } = useTranslation()
  const [rows, setRows] = useState<RecordRow[]>([])
  const [initialLoading, setInitialLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selectedIds, setSelectedIds] = useState<number[]>([])
  const [deleting, setDeleting] = useState(false)

  const apiRoute = page.api_route
  const fields = page.fields ?? []
  const detailPath = detailPathForListPage(page)
  const deleteEnabled = page.delete !== false
  const unlinkRoute = unlinkApiRouteForPage(page.api_route, page.api_prefix)

  const loadRows = useCallback(
    async (refresh = false) => {
      if (!apiRoute) {
        setError(t('errors.noApiRoute'))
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
        const data = await dedupedFetchJson<RecordRow[]>(apiRoute)
        setRows(data)
        setError(null)
      } catch (err) {
        setError(err instanceof Error ? err.message : t('errors.failedLoadRecords'))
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

  const toggleRow = useCallback((row: ModelRecord) => {
    const id = Number(row.id)
    if (Number.isNaN(id)) {
      return
    }

    setSelectedIds((current) =>
      current.includes(id) ? current.filter((existingId) => existingId !== id) : [...current, id],
    )
  }, [])

  const toggleAll = useCallback(() => {
    const rowIds = rows
      .map((row) => Number(row.id))
      .filter((id) => !Number.isNaN(id))

    setSelectedIds((current) => {
      if (rowIds.length === 0) {
        return current
      }
      const allSelected = rowIds.every((id) => current.includes(id))
      return allSelected ? [] : rowIds
    })
  }, [rows])

  const handleDelete = useCallback(async () => {
    if (!unlinkRoute || selectedIds.length === 0) {
      return
    }

    setDeleting(true)
    try {
      const response = await fetch(unlinkRoute, localeFetchInit({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids: selectedIds }),
      }))

      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as { error?: string } | null
        throw new Error(body?.error ?? `${response.status} ${response.statusText}`)
      }

      setSelectedIds([])
      await loadRows(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : t('errors.failedDeleteRecords'))
    } finally {
      setDeleting(false)
    }
  }, [loadRows, selectedIds, unlinkRoute])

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
      selectable={deleteEnabled}
      selectedIds={selectedIds}
      onToggleRow={toggleRow}
      onToggleAll={toggleAll}
      onDelete={deleteEnabled && unlinkRoute != null ? handleDelete : undefined}
      deleting={deleting}
    />
  )
}
