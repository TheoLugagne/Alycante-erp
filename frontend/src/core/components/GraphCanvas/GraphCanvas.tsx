import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import ForceGraph2D, { type ForceGraphMethods, type NodeObject } from 'react-force-graph-2d'
import type { GraphCanvasProps, GraphNode } from './types'

interface ForceNode extends NodeObject {
  id: string
  name: string
  icon?: string | null
  sourceNode: GraphNode
}

interface ForceLink {
  source: string
  target: string
  link_type?: string
}

function nodeId(value: number | string): string {
  return String(value)
}

export function GraphCanvas({
  nodes,
  edges,
  onNodeClick,
  highlightNodeIds = [],
  className,
  ariaLabel = 'Document graph',
}: GraphCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const graphRef = useRef<ForceGraphMethods<ForceNode, ForceLink> | undefined>(undefined)
  const [dimensions, setDimensions] = useState({ width: 640, height: 480 })

  const highlightSet = useMemo(
    () => new Set(highlightNodeIds.map((id) => nodeId(id))),
    [highlightNodeIds],
  )

  const graphData = useMemo(() => {
    const forceNodes: ForceNode[] = nodes.map((node) => ({
      id: nodeId(node.id),
      name: node.name,
      icon: node.icon,
      sourceNode: node,
    }))
    const forceLinks: ForceLink[] = edges.map((edge) => ({
      source: nodeId(edge.source),
      target: nodeId(edge.target),
      link_type: edge.link_type,
    }))
    return { nodes: forceNodes, links: forceLinks }
  }, [edges, nodes])

  useEffect(() => {
    const element = containerRef.current
    if (!element) {
      return
    }

    const observer = new ResizeObserver((entries) => {
      const entry = entries[0]
      if (!entry) {
        return
      }
      setDimensions({
        width: Math.max(320, Math.floor(entry.contentRect.width)),
        height: Math.max(240, Math.floor(entry.contentRect.height)),
      })
    })

    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  const handleNodeClick = useCallback(
    (node: ForceNode) => {
      onNodeClick?.(node.sourceNode)
    },
    [onNodeClick],
  )

  const rootClassName = ['graph-canvas', className].filter(Boolean).join(' ')

  if (nodes.length === 0) {
    return (
      <div ref={containerRef} className={rootClassName} aria-label={ariaLabel}>
        <p className="graph-canvas__empty">No pages to display.</p>
      </div>
    )
  }

  return (
    <div ref={containerRef} className={rootClassName} aria-label={ariaLabel}>
      <ForceGraph2D
        ref={graphRef}
        width={dimensions.width}
        height={dimensions.height}
        graphData={graphData}
        nodeLabel={(node) => {
          const forceNode = node as ForceNode
          return forceNode.icon ? `${forceNode.icon} ${forceNode.name}` : forceNode.name
        }}
        linkDirectionalArrowLength={3.5}
        linkDirectionalArrowRelPos={1}
        linkColor={() => 'rgba(100, 116, 139, 0.55)'}
        nodeCanvasObject={(node, context, globalScale) => {
          const forceNode = node as ForceNode
          const label = forceNode.name
          const fontSize = 12 / globalScale
          context.font = `${fontSize}px sans-serif`
          const textWidth = context.measureText(label).width
          const padding = 4 / globalScale
          const boxWidth = textWidth + padding * 2
          const boxHeight = fontSize + padding * 2
          const x = (forceNode.x ?? 0) - boxWidth / 2
          const y = (forceNode.y ?? 0) - boxHeight / 2
          const highlighted = highlightSet.has(forceNode.id)

          context.fillStyle = highlighted ? '#dbeafe' : '#f8fafc'
          context.strokeStyle = highlighted ? '#2563eb' : '#cbd5e1'
          context.lineWidth = highlighted ? 2 / globalScale : 1 / globalScale
          context.beginPath()
          if (typeof context.roundRect === 'function') {
            context.roundRect(x, y, boxWidth, boxHeight, 4 / globalScale)
          } else {
            context.rect(x, y, boxWidth, boxHeight)
          }
          context.fill()
          context.stroke()

          context.fillStyle = highlighted ? '#1d4ed8' : '#0f172a'
          context.textAlign = 'center'
          context.textBaseline = 'middle'
          context.fillText(label, forceNode.x ?? 0, forceNode.y ?? 0)
        }}
        onNodeClick={(node) => handleNodeClick(node as ForceNode)}
      />
    </div>
  )
}
