import { useCallback, useMemo, useState, type DragEvent, type MouseEvent } from 'react'
import type { TreeNode, TreeSidebarProps } from './types'

interface TreeItemProps {
  node: TreeNode
  depth: number
  selectedId?: number | string | null
  dragNodeId: number | string | null
  dropTarget: DropTarget | null
  canDrag: boolean
  onSelect?: (node: TreeNode) => void
  onDragStart: (nodeId: number | string) => void
  onDragEnd: () => void
  onDragOver: (target: DropTarget) => void
  onDrop: (target: DropTarget) => void
}

interface DropTarget {
  nodeId: number | string | null
  parentId: number | string | null
  sequence: number
}

function nodeKey(id: number | string): string {
  return String(id)
}

function TreeItem({
  node,
  depth,
  selectedId,
  dragNodeId,
  dropTarget,
  canDrag,
  onSelect,
  onDragStart,
  onDragEnd,
  onDragOver,
  onDrop,
}: TreeItemProps) {
  const children = node.children ?? []
  const isSelected = selectedId != null && nodeKey(node.id) === nodeKey(selectedId)
  const isDragging = dragNodeId != null && nodeKey(node.id) === nodeKey(dragNodeId)
  const isDropInside =
    dropTarget?.nodeId != null &&
    nodeKey(dropTarget.nodeId) === nodeKey(node.id) &&
    dropTarget.parentId === node.id

  const handleDragStart = useCallback(
    (event: DragEvent<HTMLButtonElement>) => {
      if (!canDrag) {
        event.preventDefault()
        return
      }
      event.dataTransfer.effectAllowed = 'move'
      event.dataTransfer.setData('text/plain', nodeKey(node.id))
      onDragStart(node.id)
    },
    [canDrag, node.id, onDragStart],
  )

  const handleDragOver = useCallback(
    (event: DragEvent<HTMLLIElement>) => {
      if (!canDrag) {
        return
      }
      event.preventDefault()
      event.dataTransfer.dropEffect = 'move'
      onDragOver({
        nodeId: node.id,
        parentId: node.id,
        sequence: (node.sequence ?? 0) + 1,
      })
    },
    [canDrag, node.id, node.sequence, onDragOver],
  )

  const handleDrop = useCallback(
    (event: DragEvent<HTMLLIElement>) => {
      if (!canDrag) {
        return
      }
      event.preventDefault()
      event.stopPropagation()
      onDrop({
        nodeId: node.id,
        parentId: node.id,
        sequence: (node.sequence ?? 0) + 1,
      })
    },
    [canDrag, node.id, node.sequence, onDrop],
  )

  return (
    <li
      className={
        isDropInside
          ? 'tree-sidebar__item tree-sidebar__item--drop-target'
          : 'tree-sidebar__item'
      }
      onDragOver={handleDragOver}
      onDrop={handleDrop}
    >
      <button
        type="button"
        className={
          isSelected
            ? 'tree-sidebar__node tree-sidebar__node--selected'
            : 'tree-sidebar__node'
        }
        style={{ paddingLeft: `${12 + depth * 16}px` }}
        draggable={canDrag}
        aria-selected={isSelected}
        data-dragging={isDragging || undefined}
        onClick={() => onSelect?.(node)}
        onDragStart={canDrag ? handleDragStart : undefined}
        onDragEnd={canDrag ? onDragEnd : undefined}
      >
        {node.icon ? <span className="tree-sidebar__icon">{node.icon}</span> : null}
        <span className="tree-sidebar__label">{node.name}</span>
      </button>
      {children.length > 0 ? (
        <ul className="tree-sidebar__list">
          {children.map((child, index) => (
            <TreeItem
              key={nodeKey(child.id)}
              node={child}
              depth={depth + 1}
              selectedId={selectedId}
              dragNodeId={dragNodeId}
              dropTarget={dropTarget}
              canDrag={canDrag}
              onSelect={onSelect}
              onDragStart={onDragStart}
              onDragEnd={onDragEnd}
              onDragOver={(target) =>
                onDragOver({
                  ...target,
                  parentId: node.id,
                  sequence: child.sequence ?? index * 10,
                })
              }
              onDrop={(target) =>
                onDrop({
                  ...target,
                  parentId: node.id,
                  sequence: child.sequence ?? index * 10,
                })
              }
            />
          ))}
        </ul>
      ) : null}
    </li>
  )
}

export function TreeSidebar({
  nodes,
  selectedId,
  onSelect,
  onMove,
  onCreate,
  className,
  ariaLabel = 'Page tree',
}: TreeSidebarProps) {
  const [dragNodeId, setDragNodeId] = useState<number | string | null>(null)
  const [dropTarget, setDropTarget] = useState<DropTarget | null>(null)

  const canDrag = Boolean(onMove)
  const rootClassName = ['tree-sidebar', className].filter(Boolean).join(' ')

  const handleDragEnd = useCallback(() => {
    setDragNodeId(null)
    setDropTarget(null)
  }, [])

  const handleDrop = useCallback(
    (target: DropTarget) => {
      if (dragNodeId == null || !onMove) {
        handleDragEnd()
        return
      }
      if (nodeKey(dragNodeId) === nodeKey(target.parentId ?? '')) {
        handleDragEnd()
        return
      }
      void onMove(dragNodeId, target.parentId, target.sequence)
      handleDragEnd()
    },
    [dragNodeId, handleDragEnd, onMove],
  )

  const handleRootDragOver = useCallback((event: DragEvent<HTMLUListElement>) => {
    if (!onMove) {
      return
    }
    event.preventDefault()
    event.dataTransfer.dropEffect = 'move'
    setDropTarget({
      nodeId: null,
      parentId: null,
      sequence: (nodes[nodes.length - 1]?.sequence ?? 0) + 10,
    })
  }, [nodes, onMove])

  const handleRootDrop = useCallback(
    (event: DragEvent<HTMLUListElement>) => {
      event.preventDefault()
      if (dragNodeId == null || !onMove) {
        handleDragEnd()
        return
      }
      void onMove(dragNodeId, null, (nodes[nodes.length - 1]?.sequence ?? 0) + 10)
      handleDragEnd()
    },
    [dragNodeId, handleDragEnd, nodes, onMove],
  )

  const handleCreateRoot = useCallback(
    (event: MouseEvent<HTMLButtonElement>) => {
      event.preventDefault()
      onCreate?.(null)
    },
    [onCreate],
  )

  const sortedNodes = useMemo(
    () =>
      [...nodes].sort(
        (left, right) =>
          Number(left.sequence ?? 0) - Number(right.sequence ?? 0) ||
          nodeKey(left.id).localeCompare(nodeKey(right.id)),
      ),
    [nodes],
  )

  return (
    <nav className={rootClassName} aria-label={ariaLabel}>
      {onCreate ? (
        <div className="tree-sidebar__toolbar">
          <button type="button" className="tree-sidebar__create" onClick={handleCreateRoot}>
            + New page
          </button>
        </div>
      ) : null}
      <ul
        className="tree-sidebar__list tree-sidebar__list--root"
        onDragOver={handleRootDragOver}
        onDrop={handleRootDrop}
      >
        {sortedNodes.map((node, index) => (
          <TreeItem
            key={nodeKey(node.id)}
            node={node}
            depth={0}
            selectedId={selectedId}
            dragNodeId={dragNodeId}
            dropTarget={dropTarget}
            canDrag={canDrag}
            onSelect={onSelect}
            onDragStart={setDragNodeId}
            onDragEnd={handleDragEnd}
            onDragOver={(target) =>
              setDropTarget({
                ...target,
                parentId: null,
                sequence: node.sequence ?? index * 10,
              })
            }
            onDrop={(target) =>
              handleDrop({
                ...target,
                parentId: null,
                sequence: node.sequence ?? index * 10,
              })
            }
          />
        ))}
      </ul>
    </nav>
  )
}
