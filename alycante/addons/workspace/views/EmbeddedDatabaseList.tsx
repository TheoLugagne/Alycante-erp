import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.embedded.database.list',
  name: 'Embedded Databases',
  type: 'list',
  model: 'workspace.embedded.database',
  path: '/workspace/embedded-databases',
  fields: ['document_id', 'model_name', 'view_type', 'sequence'],
  search: { model_name: 'ilike', view_type: '=' },
} as const

export default function EmbeddedDatabaseList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
