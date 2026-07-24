import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.status.create',
  name: 'New Status',
  type: 'form',
  model: 'project.status',
  path: '/project/status/new',
  fields: ['name', 'target_model_id', 'sequence', 'color'],
} as const

export default function StatusCreate({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
