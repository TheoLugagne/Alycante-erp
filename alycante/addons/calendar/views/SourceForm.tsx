import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'calendar.source.form',
  name: 'Calendar Source',
  type: 'form',
  model: 'calendar.source',
  path: '/calendar/sources/:id',
  fields: [
    { name: 'name', pos: 'left' },
    { name: 'active', pos: 'right' },
    { name: 'url', pos: 'full' },
    { name: 'last_sync', pos: 'left' },
    { name: 'last_error', pos: 'full' },
    {
      name: 'event_ids',
      widget: 'one2many_list',
      options: { edit: 'readonly' },
      pos: 'full',
    },
  ],
} as const

export default function SourceForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
