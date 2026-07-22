import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.project.create',
  name: 'New Project',
  type: 'form',
  model: 'project.project',
  path: '/project/projects/new',
  fields: [
    'name',
    'description',
    'status_id',
    'priority',
    'start_date',
    'end_date',
    'responsible_id',
    { name: 'tag_ids', widget: 'many2many_badge', options: { edit: 'link' } },
  ],
} as const

export default function ProjectCreate({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
