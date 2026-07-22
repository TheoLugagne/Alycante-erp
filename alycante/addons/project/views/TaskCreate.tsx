import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.task.create',
  name: 'New Task',
  type: 'form',
  model: 'project.task',
  path: '/project/tasks/new',
  fields: [
    'name',
    'description',
    'project_id',
    'milestone_id',
    'status_id',
    'priority',
    'due_date',
    'assignee_id',
    'sequence',
  ],
} as const

export default function TaskCreate({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
