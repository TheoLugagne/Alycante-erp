import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.link.list',
  name: 'Links',
  type: 'list',
  model: 'workspace.link',
  path: '/workspace/links',
  fields: ['source_id', 'target_id', 'link_type'],
  search: { link_type: '=' },
} as const

export default function LinkList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
