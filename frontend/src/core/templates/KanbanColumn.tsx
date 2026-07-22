import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import type { KanbanColumnDefinition } from '../kanbanUtils'

export interface KanbanColumnProps {
  column: KanbanColumnDefinition
  count: number
  dragOver?: boolean
  onDragOver: (event: React.DragEvent<HTMLElement>) => void
  onDragLeave: () => void
  onDrop: (event: React.DragEvent<HTMLElement>) => void
  onCreate?: () => void
  createEnabled?: boolean
  children: ReactNode
}

export function KanbanColumn({
  column,
  count,
  dragOver = false,
  onDragOver,
  onDragLeave,
  onDrop,
  onCreate,
  createEnabled = false,
  children,
}: KanbanColumnProps) {
  const { t } = useTranslation()

  return (
    <section
      className={['kanban-column', dragOver ? 'kanban-column--drag-over' : '']
        .filter(Boolean)
        .join(' ')}
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
    >
      <header className="kanban-column__header">
        <h3 className="kanban-column__title">{column.label}</h3>
        <span className="kanban-column__count">{count}</span>
        {createEnabled && onCreate ? (
          <button type="button" className="kanban-column__create" onClick={onCreate}>
            {t('kanban.addCard')}
          </button>
        ) : null}
      </header>
      <div className="kanban-column__cards">{children}</div>
    </section>
  )
}
