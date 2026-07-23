import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.property.definition.create',
  name: 'New Property Definition',
  type: 'form',
  model: 'workspace.property.definition',
  path: '/workspace/property-definitions/new',
  fields: ['name', 'property_type', 'options', 'sequence', 'workspace_id'],
} as const

export default function PropertyDefinitionCreate({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
