import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.embedded.database.form',
  name: 'Embedded Database',
  type: 'form',
  model: 'workspace.embedded.database',
  path: '/workspace/embedded-databases/:id',
  fields: ['document_id', 'model_name', 'view_type', 'fields_config', 'domain', 'sequence'],
} as const

export default function EmbeddedDatabaseForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
