import { TreeSidebar, type TreeNode, type TreeSidebarProps } from '@/core/components/TreeSidebar'
import type { PageSummary } from './workspaceApi'

interface WorkspaceSidebarProps {
  tree: TreeNode[]
  favorites: PageSummary[]
  recents: PageSummary[]
  selectedId?: number | string | null
  onSelect: (node: TreeNode | PageSummary) => void
  onMove?: TreeSidebarProps['onMove']
  onCreate?: (parentId?: number | string | null) => void
}

function PageLinkList({
  title,
  pages,
  selectedId,
  onSelect,
}: {
  title: string
  pages: PageSummary[]
  selectedId?: number | string | null
  onSelect: (page: PageSummary) => void
}) {
  if (pages.length === 0) {
    return null
  }

  return (
    <section className="workspace-sidebar__section">
      <h3 className="workspace-sidebar__section-title">{title}</h3>
      <ul className="workspace-sidebar__quick-list">
        {pages.map((page) => {
          const isSelected = selectedId != null && String(selectedId) === String(page.id)
          return (
            <li key={page.id}>
              <button
                type="button"
                className={
                  isSelected
                    ? 'workspace-sidebar__quick-link workspace-sidebar__quick-link--selected'
                    : 'workspace-sidebar__quick-link'
                }
                onClick={() => onSelect(page)}
              >
                {page.icon ? <span className="workspace-sidebar__icon">{page.icon}</span> : null}
                <span>{page.name}</span>
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

export function WorkspaceSidebar({
  tree,
  favorites,
  recents,
  selectedId,
  onSelect,
  onMove,
  onCreate,
}: WorkspaceSidebarProps) {
  return (
    <aside className="workspace-sidebar">
      <PageLinkList
        title="Favorites"
        pages={favorites}
        selectedId={selectedId}
        onSelect={onSelect}
      />
      <PageLinkList
        title="Recent"
        pages={recents}
        selectedId={selectedId}
        onSelect={onSelect}
      />
      <section className="workspace-sidebar__section">
        <h3 className="workspace-sidebar__section-title">Pages</h3>
        <TreeSidebar
          nodes={tree}
          selectedId={selectedId}
          onSelect={onSelect}
          onMove={onMove}
          onCreate={onCreate}
          ariaLabel="Workspace pages"
        />
      </section>
    </aside>
  )
}
