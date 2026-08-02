export type WorkspaceViewMode = 'browser' | 'graph' | 'settings'

function workspaceBasePath(workspaceId: number | string): string {
  return `/workspace/workspaces/${workspaceId}`
}

export function workspaceBrowserPath(workspaceId: number | string): string {
  return `${workspaceBasePath(workspaceId)}/browse`
}

export function workspaceGraphPath(workspaceId: number | string): string {
  return `${workspaceBasePath(workspaceId)}/graph`
}

export function workspaceSettingsPath(workspaceId: number | string): string {
  return workspaceBasePath(workspaceId)
}
