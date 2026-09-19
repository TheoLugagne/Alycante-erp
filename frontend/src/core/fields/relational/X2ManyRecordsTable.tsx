import { FieldCell, fieldLabel } from '../FieldCell'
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
}: X2ManyRecordsTableProps) {
  if (rows.length === 0) {
    return null
  }

  const editable = mode === 'edit' && Boolean(onCellChange)
  const showActions = Boolean(onRemove)

  return (
    <div className="field-x2many-table-wrap">
      <table className="field-x2many-table">
        <thead>
          <tr>
            <th>id</th>
            {columns.map((column) => (
              <th key={column}>{fieldLabel(column, fieldsByName)}</th>
            ))}
            {showActions ? (
              <th className="field-x2many-table__actions-heading" aria-label="Row actions" />
            ) : null}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td>{isNewX2ManyRecordId(row.id) ? 'New' : row.id}</td>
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
  )
}
