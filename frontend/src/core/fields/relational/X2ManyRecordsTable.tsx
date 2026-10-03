import { useMemo, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { FieldCell, fieldLabel } from '../FieldCell'
import {
  ListColumnSettings,
  SortableColumnHeader,
  sortRecords,
  type UseListColumnsResult,
} from '../../listColumns'
import { detailUrlForRecord } from '../../PagePathsContext'
import type { FieldSpec, ModelRecord } from '../../types'
import type { FieldDisplayMode } from '../modes'
import type { FieldMeta, X2ManyRecord } from '../types'
import { isNewX2ManyRecordId } from './x2manyRecordUtils'

export interface X2ManyRecordsTableProps {
  rows: X2ManyRecord[]
  columns: string[]
  fieldsByName: Map<string, FieldMeta>
  fieldSpecs?: FieldSpec[]
  x2ManyFieldName?: string
  mode: FieldDisplayMode
  domainContextForRow?: (row: X2ManyRecord) => ModelRecord
  onCellChange?: (recordId: number, fieldName: string, value: unknown) => void
  onRemove?: (recordId: number) => void
  detailPath?: string
  columnControls?: UseListColumnsResult
  headerActions?: ReactNode
  filterActive?: boolean
}

export function X2ManyRecordsTable({
  rows,
  columns,
  fieldsByName,
  fieldSpecs,
  x2ManyFieldName,
  mode,
  domainContextForRow,
  onCellChange,
  onRemove,
  detailPath,
  columnControls,
  headerActions,
  filterActive = false,
}: X2ManyRecordsTableProps) {
  const { t } = useTranslation()
  const sortedRows = useMemo(
    () => sortRecords(rows, columnControls?.sort ?? null),
    [columnControls?.sort, rows],
  )
  const sortable = columnControls != null

  if (rows.length === 0 && !columnControls?.configurable && !headerActions && !filterActive) {
    return null
  }

  const editable = mode === 'edit' && Boolean(onCellChange)
  const showActions = Boolean(onRemove)

  const showTools = Boolean(headerActions) || Boolean(columnControls?.configurable)

  return (
    <div className="list-columns">
      {showTools ? (
        <div className="list-columns__tools">
          {headerActions}
          {columnControls?.configurable ? (
            <ListColumnSettings
              open={columnControls.settingsOpen}
              onOpenChange={columnControls.setSettingsOpen}
              fields={columnControls.panelFields}
              disabled={!columnControls.ready}
              onToggleField={columnControls.toggleField}
            />
          ) : null}
        </div>
      ) : null}
      {rows.length === 0 ? (
        filterActive ? <p className="page-status">{t('status.noRecords')}</p> : null
      ) : (
        <div className="field-x2many-table-wrap">
      <table className="field-x2many-table">
        <thead>
          <tr>
            {sortable && columnControls ? (
              <SortableColumnHeader
                field="id"
                label={t('table.id')}
                sort={columnControls.sort}
                onSort={columnControls.toggleSort}
              />
            ) : (
              <th>id</th>
            )}
            {columns.map((column) =>
              sortable && columnControls ? (
                <SortableColumnHeader
                  key={column}
                  field={column}
                  label={fieldLabel(column, fieldsByName)}
                  sort={columnControls.sort}
                  draggable={columnControls.configurable && columnControls.ready}
                  onSort={columnControls.toggleSort}
                  onMove={columnControls.moveColumn}
                />
              ) : (
                <th key={column}>{fieldLabel(column, fieldsByName)}</th>
              ),
            )}
            {showActions ? (
              <th className="field-x2many-table__actions-heading" aria-label="Row actions" />
            ) : null}
          </tr>
        </thead>
        <tbody>
          {sortedRows.map((row) => (
            <tr key={row.id}>
              <td>
                {detailPath && !isNewX2ManyRecordId(row.id) ? (
                  <Link
                    to={detailUrlForRecord(detailPath, row.id)}
                    aria-label={t('table.openRecord', { id: row.id })}
                  >
                    {row.id}
                  </Link>
                ) : isNewX2ManyRecordId(row.id) ? (
                  'New'
                ) : (
                  row.id
                )}
              </td>
              {columns.map((column) => (
                <td key={column}>
                  <FieldCell
                    fieldName={column}
                    value={row[column]}
                    mode={mode}
                    fieldsByName={fieldsByName}
                    fieldSpecs={fieldSpecs}
                    pickerTarget={
                      x2ManyFieldName
                        ? {
                            fieldName: x2ManyFieldName,
                            nestedFieldName: column,
                            x2ManyRecordId: row.id,
                          }
                        : undefined
                    }
                    domainContext={domainContextForRow?.(row)}
                    onChange={
                      editable && onCellChange
                        ? (value) => onCellChange(row.id, column, value)
                        : undefined
                    }
                  />
                </td>
              ))}
              {showActions && onRemove ? (
                <td className="field-x2many-table__actions-cell">
                  <button
                    type="button"
                    className="field-x2many-table__remove"
                    aria-label={`Remove row ${row.id}`}
                    onClick={() => onRemove(row.id)}
                  >
                    ×
                  </button>
                </td>
              ) : null}
            </tr>
          ))}
        </tbody>
      </table>
        </div>
      )}
    </div>
  )
}
