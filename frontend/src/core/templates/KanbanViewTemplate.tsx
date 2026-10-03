import { useCallback, useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { dedupedFetchJson } from '../api'
import { useModelFields } from '../fields'
import {
  groupRecordsByField,
  kanbanColumnsFromField,
  kanbanDragPayload,
  matchesKanbanDomain,
  normalizeGroupValue,
  parseKanbanDragPayload,
} from '../kanbanUtils'
import { createPathForListPage } from '../formValues'
import { apiPrefixFromModel } from '../pageMeta'
import { useModule } from '../ModuleContext'
import { useModel } from '../ModelContext'
import {
  detailUrlForRecord,
  useCreatePathForModel,
  useDetailPathForModel,
} from '../PagePathsContext'
import { searchValueDomain } from '../search/searchValueDomain'
import { ActionBar } from './ActionBar'
import { KanbanCard } from './KanbanCard'
import { KanbanColumn } from './KanbanColumn'
import { ViewPageLayout } from './ViewPageLayout'
import type { KanbanViewTemplateProps } from './types'
import type { ModelRecord } from '../types'

function detailPathForKanbanPage(pagePath: string): string {
  if (pagePath.includes(':')) {
    return pagePath.replace(/\/:[^/]+$/, '/:id')
  }
  return `${pagePath}/:id`
}

function columnKey(value: string | null): string {
  return value ?? '__none__'
}

export function KanbanViewTemplate({
  page,
  rows,
  loading = false,
  refreshing = false,
  error = null,
  onRefresh,
  onMoveRecord,
  movingRecordId = null,
  children,
  actionBar,
  filters,
}: KanbanViewTemplateProps) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { name: moduleName } = useModule()
  const { name: modelName } = useModel()
  const kanbanConfig = page.kanban
  const { fieldsByName, loading: fieldsLoading, error: fieldsError } = useModelFields(page.model)
  const createPathFromRegistry = useCreatePathForModel(page.model)
  const detailPathFromRegistry = useDetailPathForModel(page.model)
  const createPath = createPathForListPage(page, createPathFromRegistry)
  const createEnabled = page.create !== false
  const detailPath = detailPathFromRegistry ?? detailPathForKanbanPage(page.path)
  const [dragOverColumn, setDragOverColumn] = useState<string | null>(null)
  const [groupByRecords, setGroupByRecords] = useState<ModelRecord[]>([])
  const [groupByRecordsLoading, setGroupByRecordsLoading] = useState(false)

  const groupByField = kanbanConfig?.groupBy ?? ''
  const groupByFieldMeta = fieldsByName.get(groupByField)
  const titleField = kanbanConfig?.titleField ?? 'name'
  const cardFields = kanbanConfig?.cardFields ?? []

  useEffect(() => {
    const relatedModel = groupByFieldMeta?.related_model
    if (groupByFieldMeta?.type !== 'many2one' || !relatedModel) {
      setGroupByRecords([])
      setGroupByRecordsLoading(false)
      return
    }

    let cancelled = false
    setGroupByRecordsLoading(true)
    const apiRoute = `/api/${apiPrefixFromModel(relatedModel)}/`

    void dedupedFetchJson<ModelRecord[]>(apiRoute)
      .then((records) => {
        if (cancelled) {
          return
        }
        const groupDomain =
          kanbanConfig?.groupByDomain ??
          searchValueDomain({ model: page.model }, groupByFieldMeta)
        setGroupByRecords(
          records.filter((record) => matchesKanbanDomain(record, groupDomain)),
        )
      })
      .catch(() => {
        if (!cancelled) {
          setGroupByRecords([])
        }
      })
      .finally(() => {
        if (!cancelled) {
          setGroupByRecordsLoading(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [groupByFieldMeta, kanbanConfig?.groupByDomain, page.model])

  const columns = useMemo(
    () =>
      kanbanColumnsFromField(
        groupByFieldMeta,
        t('kanban.noValue'),
        groupByRecords,
      ),
    [groupByFieldMeta, groupByRecords, t],
  )

  const groupedRows = useMemo(
    () => groupRecordsByField(rows, groupByField, columns),
    [rows, groupByField, columns],
  )

  const showActionBar = onRefresh != null
  const resolvedActionBar =
    actionBar ??
    (showActionBar ? (
      <ActionBar
        actions={page.actions ?? []}
        placement="toolbar"
        createEnabled={false}
        onRefresh={onRefresh}
        refreshing={refreshing}
      />
    ) : null)

  const handleDragLeave = useCallback(() => {
    setDragOverColumn(null)
  }, [])

  if (loading || fieldsLoading || groupByRecordsLoading) {
    return <p className="page-status">{t('status.loading')}</p>
  }

  if (!kanbanConfig) {
    return <p className="page-status page-status--error">{t('kanban.missingConfig')}</p>
  }

  const loadError = error ?? fieldsError
  if (loadError && rows.length === 0) {
    return (
      <>
        {filters}
        <p className="page-status page-status--error">{loadError}</p>
      </>
    )
  }

  return (
    <ViewPageLayout
      moduleTitle={moduleName ?? ''}
      title={modelName ?? page.name ?? page.page_id}
      className="model-page--kanban"
      actionBar={resolvedActionBar}
      status={
        loadError ? <p className="page-status page-status--error">{loadError}</p> : undefined
      }
    >
      {filters}
      <div className="kanban-board">
        {columns.map((column) => {
          const key = columnKey(column.value)
          const columnRows = groupedRows.get(column.value) ?? []

          return (
            <KanbanColumn
              key={key}
              column={column}
              count={columnRows.length}
              dragOver={dragOverColumn === key}
              createEnabled={createEnabled && createPath != null}
              onCreate={() => {
                if (!createPath) {
                  return
                }
                navigate(createPath, {
                  state: {
                    initialValues:
                      column.value == null
                        ? {}
                        : {
                            [groupByField]: Number.isNaN(Number(column.value))
                              ? column.value
                              : Number(column.value),
                          },
                  },
                })
              }}
              onDragOver={(event) => {
                event.preventDefault()
                event.dataTransfer.dropEffect = 'move'
                setDragOverColumn(key)
              }}
              onDragLeave={handleDragLeave}
              onDrop={(event) => {
                event.preventDefault()
                setDragOverColumn(null)
                const payload = parseKanbanDragPayload(event.dataTransfer.getData('text/plain'))
                if (!payload) {
                  return
                }
                const targetValue = column.value
                if (normalizeGroupValue(payload.sourceValue) === targetValue) {
                  return
                }
                void onMoveRecord(payload.recordId, targetValue)
              }}
            >
              {columnRows.map((record) => {
                const recordId = record.id
                const detailUrl =
                  recordId != null ? detailUrlForRecord(detailPath, recordId) : null
                const sourceValue = normalizeGroupValue(record[groupByField])

                return (
                  <KanbanCard
                    key={String(recordId ?? JSON.stringify(record))}
                    record={record}
                    titleField={titleField}
                    cardFields={cardFields}
                    fieldsByName={fieldsByName}
                    fieldSpecs={page.field_specs}
                    detailUrl={detailUrl}
                    dragPayload={kanbanDragPayload(recordId ?? '', sourceValue)}
                    dragging={movingRecordId != null && String(movingRecordId) === String(recordId)}
                    onOpen={() => {
                      if (detailUrl) {
                        navigate(detailUrl, { state: { record } })
                      }
                    }}
                    onDragEnd={handleDragLeave}
                  />
                )
              })}
            </KanbanColumn>
          )
        })}
      </div>
      {children}
    </ViewPageLayout>
  )
}
