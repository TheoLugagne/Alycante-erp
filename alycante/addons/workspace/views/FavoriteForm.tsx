import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.favorite.form',
  name: 'Favorite',
  type: 'form',
  model: 'workspace.favorite',
  path: '/workspace/favorites/:id',
  fields: ['user_id', 'document_id'],
} as const

export default function FavoriteForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
