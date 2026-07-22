import { getEmbeddedModelShortcuts } from '@/core/embeddedDatabase/registry'

export const pageDefinition = {
  id: 'workspace.embedded-database.config',
  name: 'Embedded Database Config',
  type: 'list',
  path: '/workspace/_embedded-database-config',
} as const

export default function EmbeddedDatabaseConfigModal() {
  const shortcuts = getEmbeddedModelShortcuts()

  return (
    <div className="embedded-database-config" data-view="embedded-database-config">
      <div className="embedded-database-config__shortcuts">
        {shortcuts.map((shortcut) => (
          <button
            key={shortcut.model}
            type="button"
            className="embedded-database-config__shortcut"
            data-model={shortcut.model}
            data-view-type={shortcut.viewType ?? 'table'}
          >
            {shortcut.label}
          </button>
        ))}
      </div>
    </div>
  )
}

EmbeddedDatabaseConfigModal.displayName = 'EmbeddedDatabaseConfigModal'
