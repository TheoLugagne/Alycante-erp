export type WorkspaceViewMode = 'browser' | 'graph' | 'settings'

export function workspaceBrowserPath(workspaceId: number | string): string {
  return `/workspace/${workspaceId}/browse`
}

export function workspaceGraphPath(workspaceId: number | string): string {
  return `/workspace/${workspaceId}/graph`
}

export function workspaceSettingsPath(workspaceId: number | string): string {
  return `/workspace/workspaces/${workspaceId}`
}
