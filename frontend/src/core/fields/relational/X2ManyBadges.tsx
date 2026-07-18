import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Modal } from '../../components/Modal'
import { detailUrlForRecord } from '../../PagePathsContext'
import type { RelationalRef } from '../types'
import { X2ManyRecordsList } from './X2ManyRecordsList'

const MAX_VISIBLE_BADGES = 3

export interface X2ManyBadgesProps {
  records: RelationalRef[]
  detailPath?: string
  readonly?: boolean
  onRemove?: (id: number) => void
  modalTitle?: string
  collapseToSingleRow?: boolean
}

function BadgeChip({
  record,
  detailPath,
  readonly,
  onRemove,
}: {
  record: RelationalRef
  detailPath?: string
  readonly: boolean
  onRemove?: (id: number) => void
}) {
  return (
    <span className="field-x2many-badges__chip">
      {detailPath ? (
        <Link
          className="field-relational-link field-x2many-badges__link"
          to={detailUrlForRecord(detailPath, record.id)}
        >
          {record.display_name}
        </Link>
      ) : (
        <span className="field-x2many-badges__label">{record.display_name}</span>
      )}
      {!readonly && onRemove ? (
        <button
          type="button"
          className="field-x2many-badges__remove"
          aria-label={`Remove ${record.display_name}`}
          onClick={() => onRemove(record.id)}
        >
          ×
        </button>
      ) : null}
    </span>
  )
}

export function X2ManyBadges({
  records,
  detailPath,
  readonly = false,
  onRemove,
  modalTitle,
  collapseToSingleRow = true,
}: X2ManyBadgesProps) {
  const [expanded, setExpanded] = useState(false)

  if (records.length === 0) {
    return null
  }

  const visibleRecords = collapseToSingleRow
    ? records.slice(0, MAX_VISIBLE_BADGES)
    : records
  const hiddenCount = collapseToSingleRow
    ? Math.max(0, records.length - visibleRecords.length)
    : 0
  const showExpand = hiddenCount > 0

  return (
    <>
      <div className="field-x2many-badges-wrap">
        {visibleRecords.map((record) => (
          <BadgeChip
            key={record.id}
            record={record}
            detailPath={detailPath}
            readonly={readonly}
            onRemove={onRemove}
          />
        ))}
        {showExpand ? (
          <button
            type="button"
            className="field-x2many-badges__expand"
            aria-label={`Show all ${records.length} records`}
            onClick={() => setExpanded(true)}
          >
            +{hiddenCount}
          </button>
        ) : null}
      </div>
      {expanded ? (
        <Modal title={modalTitle ?? 'Records'} onClose={() => setExpanded(false)}>
          <X2ManyRecordsList records={records} detailPath={detailPath} readonly />
        </Modal>
      ) : null}
    </>
  )
}
