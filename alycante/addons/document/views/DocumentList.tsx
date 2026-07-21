import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'document.document.list',
  name: 'Documents',
  type: 'list',
  model: 'document.document',
  path: '/document/documents',
  fields: ['name', 'content_type', 'write_date', 'write_uid'],
} as const

export default function DocumentList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}