import type { ComponentProps, ReactNode } from 'react'
import { propertyBadges, type PropertyEntry } from '@/core/components/PropertyPanel'
import { PageActionsMenu } from './PageActionsMenu'

interface WorkspacePageHeaderProps {
  isFavorite: boolean
  properties: PropertyEntry[]
  onToggleFavorite: () => void
  actions?: ReactNode
  pageActions?: ComponentProps<typeof PageActionsMenu>
}

export function WorkspacePageHeader({
  isFavorite,
  properties,
  onToggleFavorite,
  actions,
  pageActions,
}: WorkspacePageHeaderProps) {
  const badges = propertyBadges(properties)

  return (
    <header className="workspace-page-header">
      <div className="workspace-page-header__toolbar">
        <button
          type="button"
          className={
            isFavorite
              ? 'workspace-page-header__favorite workspace-page-header__favorite--active'
              : 'workspace-page-header__favorite'
          }
          aria-pressed={isFavorite}
          onClick={onToggleFavorite}
        >
          {isFavorite ? '★' : '☆'}
        </button>
        {actions}
        {pageActions ? <PageActionsMenu {...pageActions} /> : null}
      </div>

      {badges.length > 0 ? (
        <div className="workspace-page-header__badges">
          {badges.map((badge) => (
            <span key={badge.id} className="workspace-page-header__badge">
              {badge.label}
            </span>
          ))}
        </div>
      ) : null}
    </header>
  )
}
