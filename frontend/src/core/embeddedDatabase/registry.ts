export interface EmbeddedModelShortcut {
  model: string
  label: string
  viewType?: 'table' | 'kanban'
  fields?: string[]
  domain?: unknown[]
}

const shortcuts: EmbeddedModelShortcut[] = []

export function registerEmbeddedModelShortcuts(items: readonly EmbeddedModelShortcut[]): void {
  shortcuts.push(...items)
}

export function getEmbeddedModelShortcuts(): readonly EmbeddedModelShortcut[] {
  return shortcuts
}

export function clearEmbeddedModelShortcuts(): void {
  shortcuts.length = 0
}
