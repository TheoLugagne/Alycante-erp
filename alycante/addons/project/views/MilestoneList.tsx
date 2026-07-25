import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.milestone.list',
  name: 'Milestones',
  type: 'list',
  model: 'project.milestone',
  path: '/project/milestones',
  fields: ['name', 'project_id', 'due_date', {name: 'status_id', domain: [['target_slug', '=', 'project.milestone']]}, 'sequence'],
  search: { name: 'ilike', project_id: '=', status_id: '=' },
} as const

export default function MilestoneList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
