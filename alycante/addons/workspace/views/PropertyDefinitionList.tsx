import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.property.definition.list',
  name: 'Property Definitions',
  type: 'list',
  model: 'workspace.property.definition',
  path: '/workspace/property-definitions',
  fields: ['name', 'property_type', 'sequence', 'workspace_id'],
  search: { name: 'ilike', workspace_id: '=' },
} as const

export default function PropertyDefinitionList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
