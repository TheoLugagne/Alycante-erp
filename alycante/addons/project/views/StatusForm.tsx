import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'project.status.form',
  name: 'Status',
  type: 'form',
  model: 'project.status',
  path: '/project/status/:id',
  fields: ['name', 'target_model_id', 'target', 'sequence', 'color'],
} as const

export default function StatusForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
