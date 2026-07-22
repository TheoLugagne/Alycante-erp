export interface GraphNode {
  id: number | string
  name: string
  icon?: string | null
}

export interface GraphEdge {
  source: number | string
  target: number | string
  link_type?: string
}

export interface GraphCanvasProps {
  nodes: GraphNode[]
  edges: GraphEdge[]
  onNodeClick?: (node: GraphNode) => void
  highlightNodeIds?: Array<number | string>
  className?: string
  ariaLabel?: string
}
