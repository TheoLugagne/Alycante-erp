import { documentRecordUrl, importedDocumentId } from '../../document_pdf/views/pdfRoutes'
import { workspaceBrowserPath } from '../../workspace/views/workspacePaths'

export { documentRecordUrl, importedDocumentId, workspaceBrowserPath }

export function workspacePdfImportUrl(workspaceId: string | number): string {
  return `/api/workspace_pdf/workspaces/${workspaceId}/import/`
}

export function workspacePdfFileUrl(
  workspaceId: string | number,
  documentId: string | number,
): string {
  return `/api/workspace_pdf/workspaces/${workspaceId}/documents/${documentId}/file/`
}

export function workspacePdfViewerPath(
  workspaceId: string | number,
  documentId: string | number,
): string {
  return `/workspace/workspaces/${workspaceId}/pdf/${documentId}`
}

export function workspaceSidebarUrl(workspaceId: string | number): string {
  return `/api/workspace/workspaces/${workspaceId}/sidebar/`
}

export function relatedId(value: unknown): number | null {
  if (typeof value === 'number' && Number.isInteger(value) && value > 0) {
    return value
  }
  if (typeof value === 'string' && /^\d+$/.test(value)) {
    const numeric = Number(value)
    return numeric > 0 ? numeric : null
  }
  if (value != null && typeof value === 'object' && 'id' in value) {
    return relatedId((value as { id: unknown }).id)
  }
  return null
}

interface SidebarTreeNode {
  id?: unknown
  children?: SidebarTreeNode[]
}

export function sidebarContainsDocument(
  nodes: SidebarTreeNode[] | undefined,
  documentId: number,
): boolean {
  if (!nodes) {
    return false
  }
  for (const node of nodes) {
    if (relatedId(node.id) === documentId) {
      return true
    }
    if (sidebarContainsDocument(node.children, documentId)) {
      return true
    }
  }
  return false
}
