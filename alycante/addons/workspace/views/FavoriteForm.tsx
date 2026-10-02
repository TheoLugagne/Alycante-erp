import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.favorite.form',
  name: 'Favorite',
  type: 'form',
  model: 'workspace.favorite',
  path: '/workspace/favorites/:id',
  fields: [
    {name: 'user_id', pos: 'full'},
    {name: 'document_id', pos: 'full'},
    {name: 'group_id', pos: 'full'},
  ],
} as const

export default function FavoriteForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
