import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.template.create',
  name: 'New Template',
  type: 'form',
  model: 'workspace.template',
  path: '/workspace/templates/new',
  fields: ['name', 'description', 'is_default', 'workspace_id', 'source_document_id'],
} as const

export default function TemplateCreate({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
