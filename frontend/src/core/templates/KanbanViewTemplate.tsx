import { useCallback, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { useModelFields } from '../fields'
import {
  groupRecordsByField,
  kanbanColumnsFromField,
  kanbanDragPayload,
  normalizeGroupValue,
  parseKanbanDragPayload,
} from '../kanbanUtils'
import { createPathForListPage } from '../formValues'
import { useModule } from '../ModuleContext'
import { useModel } from '../ModelContext'
import {
  detailUrlForRecord,
  useCreatePathForModel,
  useDetailPathForModel,
} from '../PagePathsContext'
import { ActionBar } from './ActionBar'
import { KanbanCard } from './KanbanCard'
import { KanbanColumn } from './KanbanColumn'
import { ViewPageLayout } from './ViewPageLayout'
import type { KanbanViewTemplateProps } from './types'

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

  const groupByField = kanbanConfig?.groupBy ?? ''
  const titleField = kanbanConfig?.titleField ?? 'name'
  const cardFields = kanbanConfig?.cardFields ?? []

  const columns = useMemo(
    () => kanbanColumnsFromField(fieldsByName.get(groupByField), t('kanban.noValue')),
    [fieldsByName, groupByField, t],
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

  if (loading || fieldsLoading) {
    return <p className="page-status">{t('status.loading')}</p>
  }

  if (!kanbanConfig) {
    return <p className="page-status page-status--error">{t('kanban.missingConfig')}</p>
  }

  const loadError = error ?? fieldsError
  if (loadError && rows.length === 0) {
    return <p className="page-status page-status--error">{loadError}</p>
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
                      column.value == null ? {} : { [groupByField]: column.value },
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
