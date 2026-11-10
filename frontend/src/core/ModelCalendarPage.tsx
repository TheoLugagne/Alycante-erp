import { useCallback, useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router-dom'
import { apiRouteForRecord, dedupedFetchJson } from './api'
import {
  anchorParam,
  calendarModeFromSearch,
  combineDomains,
  occurrencesApiRoute,
  occurrencesRequestUrl,
  overlapDomain,
  parseAnchor,
  sameCivilDay,
  startOfDay,
  windowBoundsIso,
  windowForMode,
  type CalendarMode,
} from './calendarUtils'
import { localeFetchInit } from './dedupedFetch'
import { matchesDomain } from './domain/matchesDomain'
import { detailApiRouteForPage } from './formValues'
import { appendDomainParam, domainFromSearchParam, DomainSearch } from './search'
import { CalendarViewTemplate } from './templates/CalendarViewTemplate'
import type { CollectionViewMode, ModelRecord, PageDefinition } from './types'
import { collectionViewModeFromSearch } from './viewMode'
import { ActionBar } from './templates/ActionBar'
import { createPathForListPage } from './formValues'
import { useCreatePathForModel } from './PagePathsContext'

interface ModelCalendarPageProps {
  page: PageDefinition
}

type RecordRow = ModelRecord

export function ModelCalendarPage({ page }: ModelCalendarPageProps) {
  const { t } = useTranslation()
  const [searchParams, setSearchParams] = useSearchParams()
  const [rows, setRows] = useState<RecordRow[]>([])
  const [initialLoading, setInitialLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [movingKey, setMovingKey] = useState<string | null>(null)

  const mode = calendarModeFromSearch(searchParams)
  const anchor = parseAnchor(searchParams.get('date'))
  const calendar = page.calendar
  const userDomain = useMemo(
    () => domainFromSearchParam(searchParams.get('domain'), page.search),
    [page.search, searchParams],
  )
  const bounds = windowBoundsIso(windowForMode(mode, anchor))
  const occurrencesRoute = occurrencesApiRoute(page)
  const requestRoute = useMemo(() => {
    const range = { start: bounds.start, end: bounds.end }
    if (!calendar) {
      return null
    }
    if (occurrencesRoute) {
      return occurrencesRequestUrl(occurrencesRoute, range)
    }
    if (!page.api_route) {
      return null
    }
    const windowDomain = overlapDomain(calendar.dateStart, calendar.dateStop, range)
    return appendDomainParam(page.api_route, combineDomains(userDomain, windowDomain))
  }, [bounds.end, bounds.start, calendar, occurrencesRoute, page.api_route, userDomain])

  const visibleRows = useMemo(() => {
    if (!occurrencesRoute) {
      return rows
    }
    return rows.filter((row) => matchesDomain(row, userDomain))
  }, [occurrencesRoute, rows, userDomain])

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
    [requestRoute, t],
  )

  useEffect(() => {
    void loadRows()
  }, [loadRows])

  const updateParams = useCallback(
    (mutate: (params: URLSearchParams) => void) => {
      setSearchParams(
        (current) => {
          const next = new URLSearchParams(current)
          mutate(next)
          return next
        },
        { replace: true },
      )
    },
    [setSearchParams],
  )

  const handleModeChange = useCallback(
    (next: CalendarMode) => {
      updateParams((params) => {
        if (next === 'month') {
          params.delete('mode')
        } else {
          params.set('mode', next)
        }
      })
    },
    [updateParams],
  )

  const handleAnchorChange = useCallback(
    (next: Date) => {
      updateParams((params) => {
        if (sameCivilDay(next, startOfDay(new Date()))) {
          params.delete('date')
        } else {
          params.set('date', anchorParam(next))
        }
      })
    },
    [updateParams],
  )

  const handleMoveRecord = useCallback(
    async (recordId: number | string, patch: Record<string, string>, spanKey: string) => {
      const detailRouteTemplate = detailApiRouteForPage(page)
      if (!detailRouteTemplate) {
        return
      }
      const detailRoute = apiRouteForRecord(detailRouteTemplate, recordId)
      const previousRows = rows
      setMovingKey(spanKey)
      setRows((current) =>
        current.map((row) =>
          String(row.id) === String(recordId) && row.computed !== true ? { ...row, ...patch } : row,
        ),
      )
      try {
        const response = await fetch(
          detailRoute,
          localeFetchInit({
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(patch),
          }),
        )
        if (!response.ok) {
          const body = (await response.json().catch(() => null)) as { error?: string } | null
          throw new Error(body?.error ?? `${response.status} ${response.statusText}`)
        }
        setError(null)
        await loadRows(true)
      } catch (err) {
        setRows(previousRows)
        setError(err instanceof Error ? err.message : t('calendar.failedMove'))
      } finally {
        setMovingKey(null)
      }
    },
    [loadRows, page, rows, t],
  )

  const hasKanban = page.kanban != null
  const showCollectionSwitcher = page.type === 'list'
  const viewModes = useMemo(() => {
    if (!showCollectionSwitcher) {
      return undefined
    }
    const modes: { id: CollectionViewMode; label: string }[] = [
      { id: 'list', label: t('viewMode.list') },
    ]
    if (hasKanban) {
      modes.push({ id: 'kanban', label: t('viewMode.kanban') })
    }
    modes.push({ id: 'calendar', label: t('viewMode.calendar') })
    return modes
  }, [hasKanban, showCollectionSwitcher, t])

  const handleViewModeChange = useCallback(
    (next: CollectionViewMode) => {
      updateParams((params) => {
        if (next === 'list') {
          params.delete('view')
        } else {
          params.set('view', next)
        }
      })
    },
    [updateParams],
  )

  const createPathFromRegistry = useCreatePathForModel(page.model)
  const createPath = createPathForListPage(page, createPathFromRegistry)
  const activeView = collectionViewModeFromSearch(searchParams, {
    kanban: hasKanban,
    calendar: true,
  })

  const setDomain = useCallback(
    (next: unknown[]) => {
      updateParams((params) => {
        if (next.length === 0) {
          params.delete('domain')
        } else {
          params.set('domain', JSON.stringify(next))
        }
      })
    },
    [updateParams],
  )

  const actionBar = (
    <ActionBar
      actions={page.actions ?? []}
      placement="toolbar"
      createPath={createPath}
      createEnabled={page.create !== false}
      onRefresh={() => void loadRows(true)}
      refreshing={refreshing}
      viewModes={viewModes}
      activeViewMode={activeView}
      onViewModeChange={showCollectionSwitcher ? handleViewModeChange : undefined}
    />
  )

  return (
    <CalendarViewTemplate
      page={page}
      rows={visibleRows}
      mode={mode}
      anchor={anchor}
      loading={initialLoading}
      refreshing={refreshing}
      error={error}
      onRefresh={() => void loadRows(true)}
      onModeChange={handleModeChange}
      onAnchorChange={handleAnchorChange}
      onMoveRecord={handleMoveRecord}
      movingKey={movingKey}
      actionBar={actionBar}
      filters={<DomainSearch page={page} domain={userDomain} onChange={setDomain} />}
    />
  )
}

ModelCalendarPage.displayName = 'ModelCalendarPage'
