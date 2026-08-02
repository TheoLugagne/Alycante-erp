import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.template.form',
  name: 'Template',
  type: 'form',
  model: 'workspace.template',
  path: '/workspace/templates/:id',
  fields: [
    'name',
    'description',
    'is_default',
    'is_global',
    'workspace_id',
    'source_document_id',
  ],
} as const

export default function TemplateForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
