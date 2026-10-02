import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.page.view.form',
  name: 'Page View',
  type: 'form',
  model: 'workspace.page.view',
  path: '/workspace/page-views/:id',
  fields: [
    {name: 'user_id', pos: 'full'},
    {name: 'document_id', pos: 'full'},
    {name: 'last_viewed', pos: 'full'},
    {name: 'group_id', pos: 'full'},
  ],
} as const

export default function PageViewForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
