import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'calendar.event.type.form',
  name: 'Event Type',
  type: 'form',
  model: 'calendar.event.type',
  path: '/calendar/event-types/:id',
  api_prefix: 'calendar/event-types',
  fields: [
    { name: 'name', pos: 'left' },
    { name: 'color', pos: 'right' },
    { name: 'sequence', pos: 'left' },
    {
      name: 'event_ids',
      widget: 'one2many_list',
      options: { edit: 'readonly' },
      pos: 'full',
    },
  ],
} as const

export default function EventTypeForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
