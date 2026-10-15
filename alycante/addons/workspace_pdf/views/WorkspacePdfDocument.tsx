import { useModelFormContext } from '@/core/ModelFormPage'
import { useParams } from 'react-router-dom'
import { workspacePdfFileUrl } from './workspacePdfRoutes'

export function WorkspacePdfDocument({ documentId }: { documentId: number }) {
  const { id: workspaceId } = useParams<{ id: string }>()
  const { values } = useModelFormContext()
  const title =
    typeof values.name === 'string' && values.name.trim() ? values.name.trim() : 'PDF'

  if (!workspaceId) {
    return null
  }

  return (
    <div className="document-editor workspace-pdf-document">
      <header className="document-editor__header">
        <div className="document-editor__meta">
          <input
            type="text"
            className="document-editor__title-input"
            value={title}
            readOnly
            aria-label="Name"
          />
          <span className="document-editor__type">PDF</span>
        </div>
      </header>
      <div className="document-editor__canvas workspace-pdf-document__canvas">
        <iframe
          className="workspace-pdf-document__frame"
          title={title}
          src={workspacePdfFileUrl(workspaceId, documentId)}
          style={{ colorScheme: 'light' }}
        />
      </div>
    </div>
  )
}
