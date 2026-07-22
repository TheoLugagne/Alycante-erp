import { useCallback, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { FieldCell, fieldLabel, useModelFields } from '../../fields'
import {
  groupRecordsByField,
  kanbanColumnsFromField,
  kanbanDragPayload,
  normalizeGroupValue,
  parseKanbanDragPayload,
} from '../../kanbanUtils'
import { KanbanCard } from '../../templates/KanbanCard'
import { KanbanColumn } from '../../templates/KanbanColumn'
import type { EmbeddedViewProps } from './types'

function columnKey(value: string | null): string {
  return value ?? '__none__'
}

export function EmbeddedView({
  modelName,
  viewType,
  fields,
  records,
  groupByField,
  titleField = 'name',
  cardFields = [],
  loading = false,
  error = null,
  onRecordClick,
  onRecordMove,
  fullViewHref,
  className,
}: EmbeddedViewProps) {
  const { fieldsByName, loading: fieldsLoading, error: fieldsError } = useModelFields(modelName)
  const [dragOverColumn, setDragOverColumn] = useState<string | null>(null)
  const [draggingRecordId, setDraggingRecordId] = useState<number | string | null>(null)

  const columns = useMemo(
    () => fields.filter((fieldName) => fieldsByName.has(fieldName)),
    [fields, fieldsByName],
  )

  const groupByFieldMeta = groupByField ? fieldsByName.get(groupByField) : undefined
  const kanbanColumns = useMemo(
    () => kanbanColumnsFromField(groupByFieldMeta, 'No value'),
    [groupByFieldMeta],
  )
  const groupedRecords = useMemo(
    () => groupRecordsByField(records, groupByField ?? '', kanbanColumns),
    [groupByField, kanbanColumns, records],
  )

  const handleDrop = useCallback(
    (columnValue: string | null) => async (event: React.DragEvent<HTMLElement>) => {
      event.preventDefault()
      setDragOverColumn(null)
      if (!onRecordMove || !groupByField) {
        return
      }
      const payload = parseKanbanDragPayload(event.dataTransfer.getData('text/plain'))
      if (!payload) {
        return
      }
      await onRecordMove(payload.recordId, columnValue)
      setDraggingRecordId(null)
    },
    [groupByField, onRecordMove],
  )

  const rootClassName = ['embedded-view', className].filter(Boolean).join(' ')
  const statusError = error ?? fieldsError

  if (loading || fieldsLoading) {
    return (
      <section className={rootClassName}>
        <p className="embedded-view__status">Loading…</p>
      </section>
    )
  }

  if (statusError) {
    return (
      <section className={rootClassName}>
        <p className="embedded-view__status embedded-view__status--error">{statusError}</p>
      </section>
    )
  }

  return (
    <section className={rootClassName}>
      <header className="embedded-view__header">
        <span className="embedded-view__model">{modelName}</span>
        {fullViewHref ? (
          <Link className="embedded-view__open-full" to={fullViewHref}>
            Open full view
          </Link>
        ) : null}
      </header>

      {viewType === 'kanban' && groupByField ? (
        <div className="embedded-view__kanban">
          {kanbanColumns.map((column) => {
            const key = columnKey(column.value)
            const columnRecords = groupedRecords.get(key) ?? []
            return (
              <KanbanColumn
                key={key}
                column={column}
                count={columnRecords.length}
                dragOver={dragOverColumn === key}
                onDragOver={(event) => {
                  event.preventDefault()
                  setDragOverColumn(key)
                }}
                onDragLeave={() => setDragOverColumn(null)}
                onDrop={handleDrop(column.value)}
              >
                {columnRecords.map((record) => (
                  <KanbanCard
                    key={String(record.id)}
                    record={record}
                    titleField={titleField}
                    cardFields={cardFields.length > 0 ? cardFields : columns.slice(0, 2)}
                    fieldsByName={fieldsByName}
                    detailUrl={onRecordClick ? '#' : null}
                    onOpen={() => onRecordClick?.(record)}
                    dragPayload={kanbanDragPayload(
                      record.id ?? '',
                      normalizeGroupValue(record[groupByField]),
                    )}
                    onDragStart={() => setDraggingRecordId(record.id ?? null)}
                    onDragEnd={() => setDraggingRecordId(null)}
                    dragging={draggingRecordId === record.id}
                  />
                ))}
              </KanbanColumn>
            )
          })}
        </div>
      ) : (
        <div className="embedded-view__table-wrap">
          <table className="embedded-view__table">
            <thead>
              <tr>
                {columns.map((fieldName) => (
                  <th key={fieldName}>{fieldLabel(fieldName, fieldsByName)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {records.length === 0 ? (
                <tr>
                  <td colSpan={Math.max(columns.length, 1)} className="embedded-view__empty">
                    No records
                  </td>
                </tr>
              ) : (
                records.map((record) => (
                  <tr
                    key={String(record.id)}
                    className={onRecordClick ? 'embedded-view__row embedded-view__row--clickable' : 'embedded-view__row'}
                    onClick={onRecordClick ? () => onRecordClick(record) : undefined}
                  >
                    {columns.map((fieldName) => (
                      <td key={fieldName}>
                        <FieldCell
                          fieldName={fieldName}
                          value={record[fieldName]}
                          mode="list"
                          fieldsByName={fieldsByName}
                        />
                      </td>
                    ))}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
