import { Link } from 'react-router-dom'
import { detailUrlForRecord } from '../../PagePathsContext'
import type { RelationalRef } from '../types'

export interface X2ManyRecordsListProps {
  records: RelationalRef[]
  detailPath?: string
  readonly?: boolean
  onRemove?: (id: number) => void
}

export function X2ManyRecordsList({
  records,
  detailPath,
  readonly = false,
  onRemove,
}: X2ManyRecordsListProps) {
  if (records.length === 0) {
    return null
  }

  return (
    <ul className="field-x2many-list">
      {records.map((record) => (
        <li key={record.id} className="field-x2many-list__item">
          {detailPath ? (
            <Link
              className="field-relational-link field-x2many-list__link"
              to={detailUrlForRecord(detailPath, record.id)}
            >
              {record.display_name}
            </Link>
          ) : (
            <span className="field-x2many-list__label">{record.display_name}</span>
          )}
          {!readonly && onRemove ? (
            <button
              type="button"
              className="field-x2many-list__remove"
              aria-label={`Remove ${record.display_name}`}
              onClick={() => onRemove(record.id)}
            >
              ×
            </button>
          ) : null}
        </li>
      ))}
    </ul>
  )
}
