import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router-dom'
import { apiRouteForRecord, dedupedFetchJson } from './api'
import { localeFetchInit } from './dedupedFetch'
import { useModelFields } from './fields'
import { createPathForListPage, detailApiRouteForPage, unlinkApiRouteForPage } from './formValues'
import { kanbanPatchValue } from './kanbanUtils'
import { listRouteWithFields } from './listColumns'
import { useCreatePathForModel } from './PagePathsContext'
import { appendDomainParam, domainFromSearchParam, DomainSearch } from './search'
import { ModelCalendarPage } from './ModelCalendarPage'
import { ActionBar, KanbanViewTemplate, ListViewTemplate } from './templates'
import type { CollectionViewMode, ModelRecord, PageDefinition } from './types'
import { collectionViewModeFromSearch } from './viewMode'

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
  const [searchParams] = useSearchParams()
  const viewMode = collectionViewModeFromSearch(searchParams, {
    kanban: page.kanban != null,
    calendar: page.calendar != null,
  })
  if (viewMode === 'calendar' && page.calendar != null) {
    return <ModelCalendarPage page={page} />
  }
  return <ModelCollectionPage page={page} />
}

function ModelCollectionPage({ page }: ModelListPageProps) {
  const { t } = useTranslation()
  const [searchParams, setSearchParams] = useSearchParams()
  const hasKanban = page.kanban != null
  const hasCalendar = page.calendar != null
  const viewMode = collectionViewModeFromSearch(searchParams, {
    kanban: hasKanban,
    calendar: hasCalendar,
  })
  const [rows, setRows] = useState<RecordRow[]>([])
  const [initialLoading, setInitialLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selectedIds, setSelectedIds] = useState<number[]>([])
  const [deleting, setDeleting] = useState(false)
  const [movingRecordId, setMovingRecordId] = useState<number | string | null>(null)
  const loadedOnce = useRef(false)

  const apiRoute = page.api_route
  const fields = page.fields ?? []
  const [visibleColumns, setVisibleColumns] = useState<string[] | null>(null)
  const requestedFields = visibleColumns ?? fields
  const domain = useMemo(
    () => domainFromSearchParam(searchParams.get('domain'), page.search),
    [page.search, searchParams],
  )
  const requestRoute = apiRoute
    ? appendDomainParam(listRouteWithFields(apiRoute, fields, requestedFields), domain)
    : null
  const detailPath = detailPathForListPage(page)
  const deleteEnabled = page.delete !== false
  const unlinkRoute = unlinkApiRouteForPage(page.api_route, page.api_prefix)
  const createPathFromRegistry = useCreatePathForModel(page.model)
  const createPath = createPathForListPage(page, createPathFromRegistry)
  const createEnabled = page.create !== false
  const groupByField = page.kanban?.groupBy
  const { fieldsByName } = useModelFields(page.model)
  const groupByFieldMeta = groupByField ? fieldsByName.get(groupByField) : undefined

  const viewModes = useMemo(() => {
    if (!hasKanban && !hasCalendar) {
      return undefined
    }
    const modes: { id: CollectionViewMode; label: string }[] = [
      { id: 'list', label: t('viewMode.list') },
    ]
    if (hasKanban) {
      modes.push({ id: 'kanban', label: t('viewMode.kanban') })
    }
    if (hasCalendar) {
      modes.push({ id: 'calendar', label: t('viewMode.calendar') })
    }
    return modes
  }, [hasCalendar, hasKanban, t])

  const handleViewModeChange = useCallback(
    (mode: CollectionViewMode) => {
      setSearchParams(
        (current) => {
          const next = new URLSearchParams(current)
          if (mode === 'list') {
            next.delete('view')
          } else {
            next.set('view', mode)
          }
          return next
        },
        { replace: true },
      )
      if (mode === 'list') {
        setSelectedIds([])
      }
    },
    [setSearchParams],
  )

  const loadRows = useCallback(
    async (refresh = false) => {
      if (!requestRoute) {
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
        const data = await dedupedFetchJson<RecordRow[]>(requestRoute)
        setRows(data)
        setSelectedIds((current) =>
          current.filter((id) => data.some((row) => Number(row.id) === id)),
        )
        setError(null)
      } catch (err) {
        setError(err instanceof Error ? err.message : t('errors.failedLoadRecords'))
      } finally {
        loadedOnce.current = true
        if (refresh) {
          setRefreshing(false)
        } else {
          setInitialLoading(false)
        }
      }
    },
    [requestRoute, t],
  )

  useEffect(() => {
    void loadRows(loadedOnce.current)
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
  }, [loadRows, selectedIds, t, unlinkRoute])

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

  const setDomain = useCallback(
    (next: unknown[]) => {
      setSearchParams(
        (current) => {
          const params = new URLSearchParams(current)
          if (next.length === 0) {
            params.delete('domain')
          } else {
            params.set('domain', JSON.stringify(next))
          }
          return params
        },
        { replace: true },
      )
    },
    [setSearchParams],
  )

  const columns = fields.length > 0 ? fields : Object.keys(rows[0] ?? {})
  const filters = <DomainSearch page={page} domain={domain} onChange={setDomain} />

  const actionBar = (
    <ActionBar
      actions={page.actions ?? []}
      placement="toolbar"
      createPath={createPath}
      createEnabled={createEnabled}
      deleteEnabled={viewMode === 'list' && deleteEnabled}
      onRefresh={() => void loadRows(true)}
      refreshing={refreshing}
      onDelete={
        viewMode === 'list' && deleteEnabled && unlinkRoute != null ? handleDelete : undefined
      }
      deleting={deleting}
      selectedCount={selectedIds.length}
      selectedIds={selectedIds}
      deleteRequiresSelection
      viewModes={viewModes}
      activeViewMode={viewMode}
      onViewModeChange={handleViewModeChange}
    />
  )

  if (viewMode === 'kanban' && hasKanban) {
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
        actionBar={actionBar}
        filters={filters}
      />
    )
  }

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
      actionBar={actionBar}
      filters={filters}
      onVisibleColumnsChange={setVisibleColumns}
    />
  )
}

ModelListPage.displayName = 'ModelListPage'
