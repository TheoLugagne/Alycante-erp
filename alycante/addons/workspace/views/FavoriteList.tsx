import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.favorite.list',
  name: 'Favorites',
  type: 'list',
  model: 'workspace.favorite',
  path: '/workspace/favorites',
  fields: ['user_id', 'document_id'],
} as const

export default function FavoriteList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
