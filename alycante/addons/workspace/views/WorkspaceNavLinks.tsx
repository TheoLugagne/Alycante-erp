import { WorkspaceViewSwitcher } from './WorkspaceViewSwitcher'

/** @deprecated Use WorkspaceViewSwitcher instead. */
export function WorkspaceNavLinks({
  workspaceId,
  className,
  compact,
}: {
  workspaceId: number | string
  className?: string
  compact?: boolean
  showBrowser?: boolean
  showGraph?: boolean
  showSettings?: boolean
  graphPageId?: number | null
}) {
  return (
    <WorkspaceViewSwitcher workspaceId={workspaceId} className={className} compact={compact} />
  )
}
