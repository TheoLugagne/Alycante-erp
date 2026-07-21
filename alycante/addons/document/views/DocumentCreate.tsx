import { detailPathForFormPage } from '@/core/formValues'
import { ModelFormPage } from '@/core/ModelFormPage'
import { detailUrlForRecord } from '@/core/PagePathsContext'
import type { AddonPageProps } from '@/core/types'
import { useNavigate } from 'react-router-dom'
import { DocumentEditorBody } from './documentEditor'

export const pageDefinition = {
  id: 'document.document.create',
  name: 'New Document',
  type: 'form',
  model: 'document.document',
  path: '/document/documents/new',
  fields: ['name', 'content_type', 'content_html', 'content_markdown', 'content_text'],
} as const

export default function DocumentCreate({ page }: AddonPageProps) {
  const navigate = useNavigate()
  const detailPath = detailPathForFormPage(page.path)

  return (
    <ModelFormPage
      page={page}
      stayOnPage
      afterSave={(saved) => {
        if (saved.id != null) {
          navigate(detailUrlForRecord(detailPath, saved.id))
        }
      }}
    >
      <DocumentEditorBody page={page} initialModalOpen requireSettingsFirst />
    </ModelFormPage>
  )
}
