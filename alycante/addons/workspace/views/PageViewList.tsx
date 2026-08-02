import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.page.view.list',
  name: 'Page Views',
  type: 'list',
  model: 'workspace.page.view',
  path: '/workspace/page-views',
  fields: ['user_id', 'document_id', 'last_viewed'],
} as const

export default function PageViewList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
