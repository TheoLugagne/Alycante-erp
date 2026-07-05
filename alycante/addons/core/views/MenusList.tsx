import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'core.menus.list',
  name: 'Menus',
  description: 'Browse menu entries',
  model: 'core.menu.entry',
  path: '/core/menus',
  fields: ['entry_id', 'name', 'addon', 'parent_entry_id', 'page_id', 'sequence'],
  search: { entry_id: 'ilike', name: 'ilike' },
  type: 'list',
} as const

export default function MenusList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
