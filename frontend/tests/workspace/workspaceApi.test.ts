import { describe, expect, it } from 'vitest'
import {
  buildBreadcrumb,
  extractEmbeddedDatabaseIds,
  findTreeNode,
  flattenTree,
  insertTreeNode,
} from '@addons/workspace/workspaceApi'
import type { TreeNode } from '@/core/components/TreeSidebar'

const tree: TreeNode[] = [
  {
    id: 1,
    name: 'Root',
    parent_id: null,
    sequence: 10,
    children: [
      {
        id: 2,
        name: 'Child',
        parent_id: 1,
        sequence: 10,
        children: [
          {
            id: 3,
            name: 'Grandchild',
            parent_id: 2,
            sequence: 10,
          },
        ],
      },
    ],
  },
]

describe('workspaceApi tree helpers', () => {
  it('flattens nested tree nodes', () => {
    expect(flattenTree(tree).map((node) => node.id)).toEqual([1, 2, 3])
  })

  it('finds nodes by id in nested trees', () => {
    expect(findTreeNode(tree, 3)?.name).toBe('Grandchild')
    expect(findTreeNode(tree, 99)).toBeNull()
  })

  it('builds breadcrumb trail from leaf to root', () => {
    expect(buildBreadcrumb(tree, 3).map((node) => node.name)).toEqual([
      'Root',
      'Child',
      'Grandchild',
    ])
  })

  it('inserts a root node sorted by sequence', () => {
    const next = insertTreeNode(tree, {
      id: 4,
      name: 'Another root',
      parent_id: null,
      sequence: 5,
    })
    expect(next.map((node) => node.id)).toEqual([4, 1])
  })
})

describe('extractEmbeddedDatabaseIds', () => {
  it('collects ids from html embed attributes', () => {
    const html =
      '<div data-embedded-database-id="12"></div><div data-embedded-database="34"></div>'
    expect(extractEmbeddedDatabaseIds(html)).toEqual([12, 34])
  })
})
