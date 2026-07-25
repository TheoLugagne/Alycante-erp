import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.project.list',
  name: 'Projects',
  type: 'list',
  model: 'project.project',
  path: '/project/projects',
  fields: ['name', 'status_id', 'priority', 'start_date', 'end_date', 'responsible_id', 'tag_ids'],
  search: { name: 'ilike', status_id: '=', priority: '=' },
  kanban: {
    groupBy: 'status_id',
    groupByDomain: [['target_slug', '=', 'project.project']],
    titleField: 'name',
    cardFields: ['priority', 'start_date', 'end_date', 'responsible_id'],
  },
} as const

export default function ProjectList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
