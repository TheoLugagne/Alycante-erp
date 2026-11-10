import { ModelCalendarPage } from '@/core/ModelCalendarPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'calendar.event.calendar',
  name: 'Calendar',
  type: 'calendar',
  model: 'calendar.event',
  path: '/calendar',
  fields: ['name', 'event_type_id', 'date_start', 'date_stop', 'all_day', 'location'],
  search: {
    name: 'ilike',
    location: 'ilike',
    event_type_id: '=',
  },
  calendar: {
    dateStart: 'date_start',
    dateStop: 'date_stop',
    titleField: 'name',
    colorField: 'event_type_id',
    allDayField: 'all_day',
  },
} as const

export default function EventCalendar({ page }: AddonPageProps) {
  return <ModelCalendarPage page={page} />
}
