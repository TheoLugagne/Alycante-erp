import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  workspaceBrowserPath,
  workspaceGraphPath,
  workspaceSettingsPath,
  type WorkspaceViewMode,
} from './workspacePaths'

const VIEW_MODES: { id: WorkspaceViewMode; label: string }[] = [
  { id: 'browser', label: 'Browser' },
  { id: 'graph', label: 'Graph' },
  { id: 'settings', label: 'Settings' },
]

export interface WorkspaceViewSwitcherProps {
  workspaceId: number | string
  activeView?: WorkspaceViewMode
  graphPageId?: number | null
  extraActions?: ReactNode
  className?: string
  compact?: boolean
}

export function WorkspaceViewSwitcher({
  workspaceId,
  activeView,
  graphPageId = null,
  extraActions,
  className,
  compact = false,
}: WorkspaceViewSwitcherProps) {
  const graphPath =
    graphPageId != null
      ? `${workspaceGraphPath(workspaceId)}?page=${graphPageId}`
      : workspaceGraphPath(workspaceId)

  const paths: Record<WorkspaceViewMode, string> = {
    browser: workspaceBrowserPath(workspaceId),
    graph: graphPath,
    settings: workspaceSettingsPath(workspaceId),
  }

  const rootClassName = [
    'workspace-view-bar',
    'action-bar',
    compact ? 'workspace-view-bar--compact' : null,
    className,
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <div className={rootClassName} role="toolbar" aria-label="Workspace view">
      <div className="action-bar__view-modes" role="group" aria-label="Workspace view">
        {VIEW_MODES.map((mode) => (
          <Link
            key={mode.id}
            to={paths[mode.id]}
            className={[
              'action-bar__btn',
              'action-bar__btn--view-mode',
              'action-bar__btn--link',
              activeView === mode.id ? 'action-bar__btn--view-mode-active' : '',
            ]
              .filter(Boolean)
              .join(' ')}
            aria-current={activeView === mode.id ? 'page' : undefined}
          >
            {mode.label}
          </Link>
        ))}
      </div>
      {extraActions ? <div className="workspace-view-bar__extra">{extraActions}</div> : null}
    </div>
  )
}
