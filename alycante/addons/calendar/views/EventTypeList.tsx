import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'calendar.event.type.list',
  name: 'Event Types',
  type: 'list',
  model: 'calendar.event.type',
  path: '/calendar/event-types',
  api_prefix: 'calendar/event-types',
  fields: ['name', 'color', 'sequence'],
  search: { name: 'ilike', color: 'ilike' },
} as const

export default function EventTypeList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
