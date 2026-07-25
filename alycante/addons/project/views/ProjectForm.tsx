import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.project.form',
  name: 'Project',
  type: 'form',
  model: 'project.project',
  path: '/project/projects/:id',
  fields: [
    'name',
    'description',
    { name: 'status_id', domain: [['target_slug', '=', 'project.project']] },
    'priority',
    'start_date',
    'end_date',
    'responsible_id',
    { name: 'tag_ids', widget: 'many2many_badge', options: { edit: 'link' } },
    { name: 'milestone_ids', widget: 'one2many_list', options: { edit: 'full' }, domain: [['project_id', '=', '']] },
    { name: 'task_ids', widget: 'one2many_list', options: { edit: 'full' }, domain: [['project_id', '=', '']] },
  ],
} as const

export default function ProjectForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
