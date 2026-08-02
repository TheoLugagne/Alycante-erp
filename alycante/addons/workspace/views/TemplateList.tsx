import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.template.list',
  name: 'Templates',
  type: 'list',
  model: 'workspace.template',
  path: '/workspace/templates',
  fields: ['name', 'description', 'is_default', 'is_global', 'workspace_id', 'source_document_id'],
  search: { name: 'ilike', workspace_id: '=' },
} as const

export default function TemplateList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
