import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.page.view.form',
  name: 'Page View',
  type: 'form',
  model: 'workspace.page.view',
  path: '/workspace/page-views/:id',
  fields: ['user_id', 'document_id', 'last_viewed'],
} as const

export default function PageViewForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
