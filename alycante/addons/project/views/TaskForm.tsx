import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.task.form',
  name: 'Task',
  type: 'form',
  model: 'project.task',
  path: '/project/tasks/:id',
  tabs: [
    { id: 'project.task.form.tab.subtasks', label: 'Subtasks', sequence: 10 },
  ],
  fields: [
    { name: 'name', pos: 'full' },
    { name: 'description', pos: 'full' },
    {
      name: 'tag_ids',
      widget: 'many2many_badge',
      options: { edit: 'link' },
      domain: [['project_ids', '=', { ref: 'project_id' }]],
      pos: 'left',
    },
    { name: 'due_date', pos: 'right' },
    { name: 'project_id', pos: 'left' },
    { name: 'milestone_id', pos: 'right' },
    { name: 'status_id', domain: [['target_slug', '=', 'project.task']], pos: 'left' },
    { name: 'priority', pos: 'right' },
    { name: 'assignee_id', pos: 'full' },
    {
      name: 'parent_id',
      domain: [['project_id', '=', { ref: 'project_id' }]],
      pos: 'left',
    },
    { name: 'completion_percent', pos: 'right' },
    {
      name: 'blocking_task_ids',
      widget: 'many2many_badge',
      options: { edit: 'link' },
      domain: [['project_id', '=', { ref: 'project_id' }]],
      pos: 'full',
    },
    {
      name: 'child_ids',
      widget: 'one2many_list',
      options: { edit: 'full' },
      domain: [['project_id', '=', { ref: 'project_id' }]],
      tab: 'project.task.form.tab.subtasks',
    },
  ],
} as const

export default function TaskForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
