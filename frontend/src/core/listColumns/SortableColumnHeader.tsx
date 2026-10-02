import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { ListSort } from './layout'

interface SortableColumnHeaderProps {
  field: string
  label: string
  sort: ListSort | null
  draggable?: boolean
  onSort: (field: string) => void
  onMove?: (source: string, target: string) => void
  className?: string
}

export function sortAria(sort: ListSort | null, field: string): 'ascending' | 'descending' | 'none' {
  if (sort?.field !== field) {
    return 'none'
  }
  return sort.direction === 'desc' ? 'descending' : 'ascending'
}

export function SortableColumnHeader({
  field,
  label,
  sort,
  draggable = false,
  onSort,
  onMove,
  className,
}: SortableColumnHeaderProps) {
  const { t } = useTranslation()
  const dragged = useRef(false)
  const [dragOver, setDragOver] = useState(false)
  const classes = [
    'list-columns__header',
    draggable ? 'list-columns__header--draggable' : '',
    dragOver ? 'list-columns__header--drag-over' : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <th
      className={classes}
      aria-sort={sortAria(sort, field)}
      draggable={draggable}
      tabIndex={0}
      title={t('table.sortBy', { field: label })}
      onClick={() => {
        if (dragged.current) {
          dragged.current = false
          return
        }
        onSort(field)
      }}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault()
          onSort(field)
        }
      }}
      onDragStart={(event) => {
        if (!draggable) {
          return
        }
        dragged.current = true
        event.dataTransfer.setData('text/plain', field)
        event.dataTransfer.effectAllowed = 'move'
      }}
      onDragEnd={() => {
        setDragOver(false)
        window.setTimeout(() => {
          dragged.current = false
        }, 0)
      }}
      onDragOver={(event) => {
        if (!draggable || !onMove) {
          return
        }
        event.preventDefault()
        setDragOver(true)
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={(event) => {
        if (!draggable || !onMove) {
          return
        }
        event.preventDefault()
        setDragOver(false)
        const source = event.dataTransfer.getData('text/plain')
        if (source) {
          onMove(source, field)
        }
      }}
    >
      <span className="list-columns__header-label">{label}</span>
      <SortMark sort={sort} field={field} />
    </th>
  )
}

function SortMark({ sort, field }: { sort: ListSort | null; field: string }) {
  if (sort?.field !== field) {
    return null
  }
  return (
    <span className="list-columns__sort" aria-hidden="true">
      {sort.direction === 'asc' ? '▲' : '▼'}
    </span>
  )
}
