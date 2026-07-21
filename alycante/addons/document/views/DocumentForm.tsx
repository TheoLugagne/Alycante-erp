import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'
import { DocumentEditorBody } from './documentEditor'

export const pageDefinition = {
  id: 'document.document.form',
  name: 'Document',
  type: 'form',
  model: 'document.document',
  path: '/document/documents/:id',
  fields: ['name', 'content_type', 'content_html', 'content_markdown', 'content_text'],
} as const

export default function DocumentForm({ page }: AddonPageProps) {
  return (
    <ModelFormPage page={page} stayOnPage>
      <DocumentEditorBody page={page} />
    </ModelFormPage>
  )
}
