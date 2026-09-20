import { dedupedFetchJson } from '@/core/api'
import type { PropertyEntry } from '@/core/components/PropertyPanel'
import type { TreeNode } from '@/core/components/TreeSidebar'
import type { GraphEdge, GraphNode } from '@/core/components/GraphCanvas'
import type { ModelRecord } from '@/core/types'

async function parseApiError(response: Response): Promise<string> {
  const body = (await response.json().catch(() => null)) as { error?: string } | null
  return body?.error ?? `${response.status} ${response.statusText}`
}

export interface PageSummary {
  id: number
  name: string
  icon?: string | null
  parent_id?: number | null
  last_viewed?: string | null
}

export interface SidebarPayload {
  tree: TreeNode[]
  favorites: PageSummary[]
  recents: PageSummary[]
  can_manage?: boolean
}

export interface BacklinkEntry {
  id: number
  name: string
  icon?: string | null
  workspace_id?: number | null
  link_type?: string | null
}

export interface WorkspaceTemplate {
  id: number
  name: string
  description?: string | null
  is_default?: boolean | null
  is_global?: boolean | null
}

export interface EmbeddedRecordsPayload {
  embedded_database_id: number
  model_name: string
  view_type: 'table' | 'kanban'
  records: ModelRecord[]
}

export function fetchWorkspaceSidebar(workspaceId: number): Promise<SidebarPayload> {
  return dedupedFetchJson<SidebarPayload>(
    `/api/workspace/workspaces/${workspaceId}/sidebar/`,
    undefined,
    parseApiError,
  )
}

export function fetchWorkspaceRecord(workspaceId: number): Promise<ModelRecord> {
  return dedupedFetchJson<ModelRecord>(
    `/api/workspace/workspaces/${workspaceId}/`,
    undefined,
    parseApiError,
  )
}

export function fetchDocumentRecord(documentId: number): Promise<ModelRecord> {
  return dedupedFetchJson<ModelRecord>(
    `/api/document/documents/${documentId}/`,
    undefined,
    parseApiError,
  )
}

export function fetchDocumentBacklinks(documentId: number): Promise<{ backlinks: BacklinkEntry[] }> {
  return dedupedFetchJson<{ backlinks: BacklinkEntry[] }>(
    `/api/workspace/documents/${documentId}/backlinks/`,
    undefined,
    parseApiError,
  )
}

export function fetchDocumentProperties(
  documentId: number,
): Promise<{ properties: PropertyEntry[] }> {
  return dedupedFetchJson<{ properties: PropertyEntry[] }>(
    `/api/workspace/documents/${documentId}/properties/`,
    undefined,
    parseApiError,
  )
}

export function patchDocumentProperties(
  documentId: number,
  values: Array<{ property_id: number | string; value: unknown }>,
): Promise<{ properties: PropertyEntry[] }> {
  return dedupedFetchJson<{ properties: PropertyEntry[] }>(
    `/api/workspace/documents/${documentId}/properties/`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ values }),
    },
    parseApiError,
  )
}

export function moveDocument(
  documentId: number,
  payload: { parent_id?: number | null; sequence?: number | null },
): Promise<TreeNode> {
  return dedupedFetchJson<TreeNode>(
    `/api/workspace/documents/${documentId}/move/`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
    parseApiError,
  )
}

export function duplicateDocument(
  documentId: number,
  includeChildren = false,
): Promise<TreeNode> {
  return dedupedFetchJson<TreeNode>(
    `/api/workspace/documents/${documentId}/duplicate/`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ include_children: includeChildren }),
    },
    parseApiError,
  )
}

export function convertDocument(documentId: number): Promise<ModelRecord> {
  return dedupedFetchJson<ModelRecord>(
    `/api/workspace/documents/${documentId}/convert/`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({}),
    },
    parseApiError,
  )
}

export function createWorkspacePage(
  workspaceId: number,
  payload: {
    name?: string
    parent_id?: number | null
    content_type?: string
    template_id: number
  },
): Promise<TreeNode> {
  return dedupedFetchJson<TreeNode>(
    `/api/workspace/workspaces/${workspaceId}/pages/`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
    parseApiError,
  )
}

export function toggleDocumentFavorite(documentId: number): Promise<{ is_favorite: boolean }> {
  return dedupedFetchJson<{ is_favorite: boolean }>(
    `/api/workspace/documents/${documentId}/favorite/`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({}),
    },
    parseApiError,
  )
}

export function recordDocumentView(documentId: number): Promise<{ last_viewed: string }> {
  return dedupedFetchJson<{ last_viewed: string }>(
    `/api/workspace/documents/${documentId}/view/`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({}),
    },
    parseApiError,
  )
}

export function fetchEmbeddedDatabaseRecords(
  embeddedDatabaseId: number,
): Promise<EmbeddedRecordsPayload> {
  return dedupedFetchJson<EmbeddedRecordsPayload>(
    `/api/workspace/embedded-databases/${embeddedDatabaseId}/records/`,
    undefined,
    parseApiError,
  )
}

export function fetchWorkspaceGraph(
  workspaceId: number,
): Promise<{ nodes: GraphNode[]; edges: GraphEdge[] }> {
  return dedupedFetchJson<{ nodes: GraphNode[]; edges: GraphEdge[] }>(
    `/api/workspace/workspaces/${workspaceId}/graph/`,
    undefined,
    parseApiError,
  )
}

export function flattenTree(nodes: TreeNode[]): TreeNode[] {
  const result: TreeNode[] = []
  const walk = (items: TreeNode[]) => {
    for (const node of items) {
      result.push(node)
      if (node.children?.length) {
        walk(node.children)
      }
    }
  }
  walk(nodes)
  return result
}

export function findTreeNode(nodes: TreeNode[], nodeId: number | string): TreeNode | null {
  for (const node of nodes) {
    if (String(node.id) === String(nodeId)) {
      return node
    }
    if (node.children?.length) {
      const found = findTreeNode(node.children, nodeId)
      if (found) {
        return found
      }
    }
  }
  return null
}

function compareTreeNodes(a: TreeNode, b: TreeNode): number {
  const sequenceDiff = (a.sequence ?? 0) - (b.sequence ?? 0)
  if (sequenceDiff !== 0) {
    return sequenceDiff
  }
  return Number(a.id) - Number(b.id)
}

export function insertTreeNode(tree: TreeNode[], node: TreeNode): TreeNode[] {
  if (findTreeNode(tree, node.id)) {
    return tree
  }

  const newNode: TreeNode = { ...node, children: node.children ?? [] }

  if (node.parent_id == null || findTreeNode(tree, node.parent_id) == null) {
    const next = [...tree, newNode]
    next.sort(compareTreeNodes)
    return next
  }

  const insertIntoChildren = (nodes: TreeNode[]): TreeNode[] =>
    nodes.map((item) => {
      if (String(item.id) === String(node.parent_id)) {
        const children = [...(item.children ?? []), newNode]
        children.sort(compareTreeNodes)
        return { ...item, children }
      }
      if (item.children?.length) {
        return { ...item, children: insertIntoChildren(item.children) }
      }
      return item
    })

  return insertIntoChildren(tree)
}

export function buildBreadcrumb(nodes: TreeNode[], nodeId: number | string): TreeNode[] {
  const trail: TreeNode[] = []
  let current = findTreeNode(nodes, nodeId)
  while (current) {
    trail.unshift(current)
    if (current.parent_id == null) {
      break
    }
    current = findTreeNode(nodes, current.parent_id)
  }
  return trail
}

export function fetchWorkspaceTemplates(workspaceId: number): Promise<WorkspaceTemplate[]> {
  return dedupedFetchJson<{ templates: WorkspaceTemplate[] }>(
    `/api/workspace/workspaces/${workspaceId}/templates/`,
    undefined,
    parseApiError,
  ).then((payload) => payload.templates)
}
export function extractEmbeddedDatabaseIds(content: string): number[] {
  const ids = new Set<number>()
  const patterns = [
    /data-embedded-database-id=["'](\d+)["']/gi,
    /data-embedded-database=["'](\d+)["']/gi,
  ]
  for (const pattern of patterns) {
    let match: RegExpExecArray | null
    while ((match = pattern.exec(content)) !== null) {
      ids.add(Number(match[1]))
    }
  }
  return [...ids]
}
