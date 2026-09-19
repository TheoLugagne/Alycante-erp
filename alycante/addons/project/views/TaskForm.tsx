import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.task.form',
  name: 'Task',
  type: 'form',
  model: 'project.task',
  path: '/project/tasks/:id',
  fields: [
    'name',
    'description',
    'project_id',
    'milestone_id',
    { name: 'status_id', domain: [['target_slug', '=', 'project.task']] },
    'priority',
    'due_date',
    'assignee_id',
    'sequence',
    {
      name: 'tag_ids',
      widget: 'many2many_badge',
      options: { edit: 'link' },
      domain: [['project_ids', '=', { ref: 'project_id' }]],
    },
  ],
} as const

export default function TaskForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
