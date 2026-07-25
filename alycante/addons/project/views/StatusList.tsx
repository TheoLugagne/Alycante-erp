import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.status.list',
  name: 'Status',
  type: 'list',
  model: 'project.status',
  path: '/project/status',
  fields: ['name', 'target', 'target_slug', 'sequence', 'color'],
  search: { name: 'ilike', target: 'ilike', target_slug: '=' },
} as const

export default function StatusList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
