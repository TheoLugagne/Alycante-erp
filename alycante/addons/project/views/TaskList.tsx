import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.task.list',
  name: 'Tasks',
  type: 'list',
  model: 'project.task',
  path: '/project/tasks',
  fields: [
    'name',
    'project_id',
    'milestone_id',
    { name: 'status_id', domain: [['target_slug', '=', 'project.task']] },
    'completion_percent',
    'priority',
    'due_date',
    'assignee_id',
    {
      name: 'tag_ids',
      widget: 'many2many_badge',
      options: { edit: 'link' },
      domain: [['project_ids', '=', { ref: 'project_id' }]],
    },
  ],
  search: {
    name: 'ilike',
    project_id: '=',
    status_id: '=',
    assignee_id: '=',
  },
  kanban: {
    groupBy: 'status_id',
    groupByDomain: [['target_slug', '=', 'project.task']],
    titleField: 'name',
    cardFields: [
      'priority',
      'due_date',
      'assignee_id',
      'project_id',
      'completion_percent',
      'tag_ids',
    ],
  },
} as const

export default function TaskList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
