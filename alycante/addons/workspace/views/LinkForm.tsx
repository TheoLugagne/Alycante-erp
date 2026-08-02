import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.link.form',
  name: 'Link',
  type: 'form',
  model: 'workspace.link',
  path: '/workspace/links/:id',
  fields: ['source_id', 'target_id', 'link_type'],
} as const

export default function LinkForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
