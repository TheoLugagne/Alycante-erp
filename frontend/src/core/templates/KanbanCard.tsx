import { FieldCell } from '../fields'
import type { FieldMeta } from '../fields/types'
import type { FieldSpec, ModelRecord } from '../types'

export interface KanbanCardProps {
  record: ModelRecord
  titleField: string
  cardFields: string[]
  fieldsByName: Map<string, FieldMeta>
  fieldSpecs?: FieldSpec[]
  detailUrl?: string | null
  onOpen?: () => void
  dragPayload: string
  onDragStart?: (record: ModelRecord) => void
  onDragEnd?: () => void
  dragging?: boolean
}

export function KanbanCard({
  record,
  titleField,
  cardFields,
  fieldsByName,
  fieldSpecs,
  detailUrl,
  onOpen,
  dragPayload,
  onDragStart,
  onDragEnd,
  dragging = false,
}: KanbanCardProps) {
  const title = record[titleField]
  const recordId = record.id

  return (
    <article
      className={['kanban-card', dragging ? 'kanban-card--dragging' : ''].filter(Boolean).join(' ')}
      draggable
      onDragStart={(event) => {
        event.dataTransfer.effectAllowed = 'move'
        event.dataTransfer.setData('text/plain', dragPayload)
        onDragStart?.(record)
      }}
      onDragEnd={() => {
        onDragEnd?.()
      }}
    >
      <header className="kanban-card__header">
        {detailUrl != null ? (
          <button type="button" className="kanban-card__title" onClick={onOpen}>
            {title != null && title !== '' ? String(title) : `#${String(recordId ?? '')}`}
          </button>
        ) : (
          <span className="kanban-card__title">
            {title != null && title !== '' ? String(title) : `#${String(recordId ?? '')}`}
          </span>
        )}
      </header>
      {cardFields.length > 0 ? (
        <dl className="kanban-card__fields">
          {cardFields.map((fieldName) => (
            <div key={fieldName} className="kanban-card__field">
              <dt>{fieldsByName.get(fieldName)?.string ?? fieldName}</dt>
              <dd>
                <FieldCell
                  fieldName={fieldName}
                  value={record[fieldName]}
                  mode="list"
                  fieldsByName={fieldsByName}
                  fieldSpecs={fieldSpecs}
                />
              </dd>
            </div>
          ))}
        </dl>
      ) : null}
    </article>
  )
}
