import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.link.form',
  name: 'Link',
  type: 'form',
  model: 'workspace.link',
  path: '/workspace/links/:id',
  fields: [
    {name: 'source_id', pos: 'left'},
    {name: 'target_id', pos: 'right'},
    {name: 'link_type', pos: 'full'},
  ],
} as const

export default function LinkForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
