export interface TreeNode {
  id: number | string
  name: string
  icon?: string | null
  parent_id?: number | string | null
  sequence?: number | null
  children?: TreeNode[]
}

export interface TreeSidebarProps {
  nodes: TreeNode[]
  selectedId?: number | string | null
  onSelect?: (node: TreeNode) => void
  onMove?: (
    nodeId: number | string,
    parentId: number | string | null,
    sequence: number,
  ) => void | Promise<void>
  onCreate?: (parentId?: number | string | null) => void
  className?: string
  ariaLabel?: string
}
