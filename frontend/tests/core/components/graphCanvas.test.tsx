// @vitest-environment jsdom

import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'

vi.mock('react-force-graph-2d', () => ({
  default: ({
    graphData,
    onNodeClick,
  }: {
    graphData: { nodes: Array<{ id: string; name: string; sourceNode: { id: number } }> }
    onNodeClick?: (node: { sourceNode: { id: number } }) => void
  }) =>
    createElement(
      'div',
      { 'data-testid': 'force-graph' },
      graphData.nodes.map((node) =>
        createElement(
          'button',
          {
            key: node.id,
            type: 'button',
            onClick: () => onNodeClick?.(node),
          },
          node.name,
        ),
      ),
    ),
}))

import { GraphCanvas } from '@/core/components/GraphCanvas'

describe('GraphCanvas', () => {
  it('renders empty state when there are no nodes', () => {
    const markup = renderToStaticMarkup(
      createElement(GraphCanvas, {
        nodes: [],
        edges: [],
      }),
    )

    expect(markup).toContain('No pages to display.')
  })

  it('renders force graph when nodes are present', () => {
    const markup = renderToStaticMarkup(
      createElement(GraphCanvas, {
        nodes: [
          { id: 1, name: 'Home', icon: '📄' },
          { id: 2, name: 'About', icon: null },
        ],
        edges: [{ source: 1, target: 2, link_type: 'wikilink' }],
        highlightNodeIds: [2],
      }),
    )

    expect(markup).toContain('data-testid="force-graph"')
    expect(markup).toContain('Home')
    expect(markup).toContain('About')
  })
})
