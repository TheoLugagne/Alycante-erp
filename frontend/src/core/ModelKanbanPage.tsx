import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { apiRouteForRecord, dedupedFetchJson } from './api'
import { localeFetchInit } from './dedupedFetch'
import { useModelFields } from './fields'
import { detailApiRouteForPage } from './formValues'
import { kanbanPatchValue } from './kanbanUtils'
import { KanbanViewTemplate } from './templates/KanbanViewTemplate'
import type { ModelRecord, PageDefinition } from './types'

interface ModelKanbanPageProps {
  page: PageDefinition
}

type RecordRow = ModelRecord

export function ModelKanbanPage({ page }: ModelKanbanPageProps) {
  const { t } = useTranslation()
  const [rows, setRows] = useState<RecordRow[]>([])
  const [initialLoading, setInitialLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [movingRecordId, setMovingRecordId] = useState<number | string | null>(null)

  const apiRoute = page.api_route
  const groupByField = page.kanban?.groupBy
  const { fieldsByName } = useModelFields(page.model)
  const groupByFieldMeta = groupByField ? fieldsByName.get(groupByField) : undefined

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
    [apiRoute, t],
  )

  useEffect(() => {
    void loadRows()
  }, [loadRows])

  const handleMoveRecord = useCallback(
    async (recordId: number | string, targetValue: string | null) => {
      if (!groupByField || !page.api_route) {
        return
      }

      const detailRouteTemplate = detailApiRouteForPage(page)
      if (!detailRouteTemplate) {
        return
      }
      const detailRoute = apiRouteForRecord(detailRouteTemplate, recordId)
      const previousRows = rows
      const patchValue = kanbanPatchValue(groupByFieldMeta, targetValue)

      setMovingRecordId(recordId)
      setRows((current) =>
        current.map((row) =>
          String(row.id) === String(recordId)
            ? { ...row, [groupByField]: patchValue === false ? null : patchValue }
            : row,
        ),
      )

      try {
        const response = await fetch(
          detailRoute,
          localeFetchInit({
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ [groupByField]: patchValue }),
          }),
        )

        if (!response.ok) {
          const body = (await response.json().catch(() => null)) as { error?: string } | null
          throw new Error(body?.error ?? `${response.status} ${response.statusText}`)
        }

        const updated = (await response.json()) as RecordRow
        setRows((current) =>
          current.map((row) => (String(row.id) === String(recordId) ? updated : row)),
        )
        setError(null)
      } catch (err) {
        setRows(previousRows)
        setError(err instanceof Error ? err.message : t('kanban.failedMove'))
      } finally {
        setMovingRecordId(null)
      }
    },
    [groupByField, groupByFieldMeta, page, rows, t],
  )

  return (
    <KanbanViewTemplate
      page={page}
      rows={rows}
      loading={initialLoading}
      refreshing={refreshing}
      error={error}
      onRefresh={() => void loadRows(true)}
      onMoveRecord={handleMoveRecord}
      movingRecordId={movingRecordId}
    />
  )
}
