import { useEffect } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import type { AddonPageProps } from '@/core/types'
import { workspaceBrowserPath } from './workspacePdfRoutes'

export const pageDefinition = {
  id: 'workspace_pdf.viewer',
  name: 'PDF',
  type: 'list',
  path: '/workspace/workspaces/:id/pdf/:documentId',
} as const

export default function WorkspacePdfViewer({ page }: AddonPageProps) {
  const { id: workspaceId, documentId } = useParams<{ id: string; documentId: string }>()
  const navigate = useNavigate()

  useEffect(() => {
    if (!workspaceId || !documentId) {
      return
    }
    navigate(`${workspaceBrowserPath(workspaceId)}?page=${documentId}`, { replace: true })
  }, [documentId, navigate, workspaceId])

  return <p className="page-status">{page.name ?? 'Loading PDF…'}</p>
}
