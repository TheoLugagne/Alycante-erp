import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'calendar.event.form',
  name: 'Event',
  type: 'form',
  model: 'calendar.event',
  path: '/calendar/events/:id',
  tabs: [
    { id: 'calendar.event.form.tab.recurrence', label: 'Recurrence', sequence: 10 },
    { id: 'calendar.event.form.tab.external', label: 'External', sequence: 20 },
  ],
  fields: [
    { name: 'name', pos: 'full' },
    { name: 'event_type_id', pos: 'left' },
    { name: 'all_day', pos: 'right' },
    { name: 'date_start', pos: 'left' },
    { name: 'date_stop', pos: 'right' },
    { name: 'location', pos: 'full' },
    { name: 'description', pos: 'full' },
    { name: 'freq', pos: 'left', tab: 'calendar.event.form.tab.recurrence' },
    { name: 'interval', pos: 'right', tab: 'calendar.event.form.tab.recurrence' },
    { name: 'byday', pos: 'left', tab: 'calendar.event.form.tab.recurrence' },
    { name: 'until', pos: 'left', tab: 'calendar.event.form.tab.recurrence' },
    { name: 'count', pos: 'right', tab: 'calendar.event.form.tab.recurrence' },
    { name: 'rrule', pos: 'full', tab: 'calendar.event.form.tab.recurrence' },
    { name: 'exdates', pos: 'full', tab: 'calendar.event.form.tab.recurrence' },
    { name: 'series_id', pos: 'left', tab: 'calendar.event.form.tab.external' },
    { name: 'recurrence_origin', pos: 'right', tab: 'calendar.event.form.tab.external' },
    { name: 'source_id', pos: 'left', tab: 'calendar.event.form.tab.external' },
    { name: 'external_uid', pos: 'right', tab: 'calendar.event.form.tab.external' },
    {
      name: 'exception_ids',
      widget: 'one2many_list',
      options: { edit: 'readonly' },
      tab: 'calendar.event.form.tab.external',
    },
  ],
} as const

export default function EventForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
