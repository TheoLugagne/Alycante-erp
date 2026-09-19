import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.tag.list',
  name: 'Tags',
  type: 'list',
  model: 'project.tag',
  path: '/project/tags',
  fields: ['name', 'color', {
    name: 'project_ids', widget: 'many2many_badge', options: { edit: 'link' } 
  }],
  search: { name: 'ilike' },
} as const

export default function TagList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
