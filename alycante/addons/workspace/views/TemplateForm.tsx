import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.template.form',
  name: 'Template',
  type: 'form',
  model: 'workspace.template',
  path: '/workspace/templates/:id',
  fields: [
    { name: 'name', pos: 'full' },
    { name: 'description', pos: 'full' },
    { name: 'is_default', pos: 'left' },
    { name: 'is_global', pos: 'right' },
    { name: 'workspace_id', pos: 'left' },
    { name: 'source_document_id', pos: 'right' },
  ],
} as const

export default function TemplateForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
