import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { GraphCanvas } from '@/core/components/GraphCanvas'
import type { AddonPageProps } from '@/core/types'
import { WorkspaceShellHeader } from './WorkspaceShellHeader'
import { fetchWorkspaceGraph, fetchWorkspaceRecord } from './workspaceApi'
import { workspaceBrowserPath } from './workspacePaths'

export const pageDefinition = {
  id: 'workspace.graph',
  name: 'Workspace Graph',
  type: 'list',
  path: '/workspace/workspaces/:id/graph',
} as const

export default function WorkspaceGraph({ page }: AddonPageProps) {
  const navigate = useNavigate()
  const { id: workspaceIdParam } = useParams<{ id: string }>()
  const [searchParams] = useSearchParams()
  const workspaceId = workspaceIdParam ? Number(workspaceIdParam) : NaN
  const highlightPageId = useMemo(() => {
    const raw = searchParams.get('page')
    return raw ? Number(raw) : null
  }, [searchParams])

  const [workspaceName, setWorkspaceName] = useState('')
  const [nodes, setNodes] = useState<Awaited<ReturnType<typeof fetchWorkspaceGraph>>['nodes']>([])
  const [edges, setEdges] = useState<Awaited<ReturnType<typeof fetchWorkspaceGraph>>['edges']>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    if (!Number.isFinite(workspaceId)) {
      setError('Invalid workspace id.')
      setLoading(false)
      return
    }

    setLoading(true)
    setError(null)
    try {
      const [graph, workspace] = await Promise.all([
        fetchWorkspaceGraph(workspaceId),
        fetchWorkspaceRecord(workspaceId),
      ])
      setNodes(graph.nodes)
      setEdges(graph.edges)
      setWorkspaceName(String(workspace.name ?? 'Workspace'))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load graph.')
    } finally {
      setLoading(false)
    }
  }, [workspaceId])

  useEffect(() => {
    void load()
  }, [load])

  if (loading) {
    return <p className="page-status">{page.name ?? 'Graph'} — loading…</p>
  }

  if (error) {
    return <p className="page-status page-status--error">{error}</p>
  }

  return (
    <div className="workspace-page workspace-graph" data-view="workspace-graph">
      <WorkspaceShellHeader
        title={workspaceName}
        subtitle="Page link graph"
        workspaceId={workspaceId}
        activeView="graph"
        graphPageId={highlightPageId}
      />
      <GraphCanvas
        nodes={nodes}
        edges={edges}
        highlightNodeIds={highlightPageId != null && Number.isFinite(highlightPageId) ? [highlightPageId] : []}
        onNodeClick={(node) =>
          navigate(`${workspaceBrowserPath(workspaceId)}?page=${node.id}`)
        }
        className="workspace-graph__canvas"
      />
    </div>
  )
}

WorkspaceGraph.displayName = 'WorkspaceGraph'
