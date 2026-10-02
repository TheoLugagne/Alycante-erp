import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.project.form',
  name: 'Project',
  type: 'form',
  model: 'project.project',
  path: '/project/projects/:id',
  tabs: [
    { id: 'project.project.form.tab.tasks', label: 'Tasks', sequence: 10 },
    { id: 'project.project.form.tab.milestones', label: 'Milestones', sequence: 20 },
  ],
  fields: [
    {name: 'name', pos: 'full'},
    {name: 'description', pos: 'full'},
    {name: 'status_id', pos: 'left', domain: [['target_slug', '=', 'project.project']]},
    {name: 'priority', pos: 'right'},
    {name: 'start_date', pos: 'left'},
    {name: 'end_date', pos: 'right'},
    {name: 'responsible_id', pos: 'left'},
    { name: 'tag_ids', widget: 'many2many_badge', options: { edit: 'link' } , pos: 'right'},
    { name: 'task_ids', widget: 'one2many_list', options: { edit: 'full' }, domain: [['project_id', '=', '']], tab: 'project.project.form.tab.tasks' },
    { name: 'milestone_ids', widget: 'one2many_list', options: { edit: 'full' }, domain: [['project_id', '=', '']], tab: 'project.project.form.tab.milestones' },
  ],
} as const

export default function ProjectForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
