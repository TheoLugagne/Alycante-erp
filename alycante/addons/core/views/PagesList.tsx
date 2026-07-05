import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'core.pages.list',
  name: 'Pages',
  description: 'Browse and manage page definitions',
  model: 'core.page',
  path: '/core/pages',
  fields: ['page_id', 'name', 'page_type', 'path', 'addon', 'model_id', 'is_customized'],
  search: { page_id: 'ilike', name: 'ilike' },
  type: 'list',
} as const

export default function PagesList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
