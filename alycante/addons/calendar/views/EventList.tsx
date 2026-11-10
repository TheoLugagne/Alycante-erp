import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'calendar.event.list',
  name: 'Events',
  type: 'list',
  model: 'calendar.event',
  path: '/calendar/events',
  fields: [
    'name',
    'event_type_id',
    'date_start',
    'date_stop',
    'all_day',
    'location',
    'freq',
  ],
  search: {
    name: 'ilike',
    location: 'ilike',
    event_type_id: '=',
    freq: '=',
  },
  calendar: {
    dateStart: 'date_start',
    dateStop: 'date_stop',
    titleField: 'name',
    colorField: 'event_type_id',
    allDayField: 'all_day',
  },
} as const

export default function EventList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
