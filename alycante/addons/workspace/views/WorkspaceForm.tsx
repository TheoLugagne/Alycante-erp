import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.workspace.form',
  name: 'Workspace',
  type: 'form',
  model: 'workspace.workspace',
  path: '/workspace/workspaces/:id',
  fields: [
    'name',
    'description',
    {
      name: 'template_ids',
      widget: 'one2many_list',
      options: { edit: 'full' },
    },
    {
      name: 'property_definition_ids',
      widget: 'one2many_list',
      options: { edit: 'full' },
    },
  ],
} as const

export default function WorkspaceForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
