import type { CollectionViewMode } from './types'

export function collectionViewModeFromSearch(
  searchParams: URLSearchParams,
  availability: { kanban: boolean; calendar: boolean },
): CollectionViewMode {
  const view = searchParams.get('view')
  if (availability.calendar && view === 'calendar') {
    return 'calendar'
  }
  if (availability.kanban && view === 'kanban') {
    return 'kanban'
  }
  return 'list'
}
