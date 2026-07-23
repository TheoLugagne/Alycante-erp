import type { ReactNode } from 'react'
import { WorkspaceViewSwitcher } from './WorkspaceViewSwitcher'
import type { WorkspaceViewMode } from './workspacePaths'

export interface WorkspaceShellHeaderProps {
  title: string
  subtitle?: string
  workspaceId: number | string
  activeView: WorkspaceViewMode
  graphPageId?: number | null
  extraActions?: ReactNode
  className?: string
}

export function WorkspaceShellHeader({
  title,
  subtitle,
  workspaceId,
  activeView,
  graphPageId,
  extraActions,
  className,
}: WorkspaceShellHeaderProps) {
  const rootClassName = ['workspace-shell-header', className].filter(Boolean).join(' ')

  return (
    <header className={rootClassName}>
      <div className="workspace-shell-header__intro">
        <h1 className="workspace-shell-header__title">{title}</h1>
        {subtitle ? <p className="workspace-shell-header__subtitle">{subtitle}</p> : null}
      </div>
      <WorkspaceViewSwitcher
        workspaceId={workspaceId}
        activeView={activeView}
        graphPageId={graphPageId}
        extraActions={extraActions}
      />
    </header>
  )
}
