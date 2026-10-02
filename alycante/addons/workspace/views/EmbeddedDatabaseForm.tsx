import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.embedded.database.form',
  name: 'Embedded Database',
  type: 'form',
  model: 'workspace.embedded.database',
  path: '/workspace/embedded-databases/:id',
  fields: [
    {name: 'document_id', pos: 'left'},
    {name: 'model_name', pos: 'right'},
    {name: 'view_type', pos: 'full'},
    {name: 'fields_config', pos: 'full'},
    {name: 'domain', pos: 'full'},
  ],
} as const

export default function EmbeddedDatabaseForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
