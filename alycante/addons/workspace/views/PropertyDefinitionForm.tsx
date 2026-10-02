import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.property.definition.form',
  name: 'Property Definition',
  type: 'form',
  model: 'workspace.property.definition',
  path: '/workspace/property-definitions/:id',
  fields: [
    {name: 'name', pos: 'full'},
    {name: 'property_type', pos: 'left'},
    {name: 'workspace_id', pos: 'right'},
    {name: 'options', pos: 'full'},
    {name: 'value_ids', widget: 'one2many_list', options: { edit: 'full' }, domain: [['property_id', '=', '']]},
  ],
} as const

export default function PropertyDefinitionForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
