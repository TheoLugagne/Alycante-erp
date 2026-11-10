import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'calendar.source.list',
  name: 'Calendar Sources',
  type: 'list',
  model: 'calendar.source',
  path: '/calendar/sources',
  fields: ['name', 'url', 'active', 'last_sync', 'last_error'],
  search: { name: 'ilike', url: 'ilike', active: '=' },
  actions: [
    {
      id: 'calendar.source.sync',
      label: 'Sync',
      type: 'api',
      method: 'POST',
      api: '/api/calendar/sources/<id>/sync/',
      confirm:
        'Sync this calendar source? Events missing from the feed will be removed.',
      visible: 'single',
    },
  ],
} as const

export default function SourceList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
