import { useCallback, useEffect, useState } from 'react'
import { Modal } from '@/core/components/Modal'
import { createModelRecord } from '@/core/api'
import { getEmbeddedModelShortcuts } from '@/core/embeddedDatabase/registry'

interface EditorLike {
  chain: () => {
    focus: () => {
      insertContent: (html: string) => {
        run: () => void
      }
    }
  }
}

interface EmbeddedDatabaseModalProps {
  documentId: number
  editor: EditorLike | null
  onClose: () => void
  onCreated?: (embeddedDatabaseId: number) => void
}

function embeddedDatabaseHtml(id: number, label: string): string {
  return `<div data-embedded-database-id="${id}" class="embedded-database-block embedded-database-block--placeholder" contenteditable="false"><p>📊 ${label}</p></div><p></p>`
}

export function EmbeddedDatabaseModal({
  documentId,
  editor,
  onClose,
  onCreated,
}: EmbeddedDatabaseModalProps) {
  const shortcuts = getEmbeddedModelShortcuts()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const insertEmbed = useCallback(
    async (model: string, label: string, viewType: 'table' | 'kanban', fields?: string[]) => {
      if (!editor) {
        return
      }
      setBusy(true)
      setError(null)
      try {
        const created = await createModelRecord('workspace.embedded.database', {
          document_id: documentId,
          model_name: model,
          view_type: viewType,
          fields_config: JSON.stringify(fields ?? ['name']),
          domain: JSON.stringify([]),
        })
        const embedId = Number(created.id)
        editor.chain().focus().insertContent(embeddedDatabaseHtml(embedId, label)).run()
        onCreated?.(embedId)
        onClose()
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to create embedded database.')
      } finally {
        setBusy(false)
      }
    },
    [documentId, editor, onClose, onCreated],
  )

  return (
    <Modal
      title="Insert inline database"
      onClose={onClose}
      footer={
        <div className="search__actions">
          <div className="search__actions-main">
            <button type="button" onClick={onClose} disabled={busy}>
              Cancel
            </button>
          </div>
        </div>
      }
    >
      <p className="embedded-database-config__hint">
        Choose a model to embed as a table or kanban view in this page.
      </p>
      {error ? <p className="page-status page-status--error">{error}</p> : null}
      <div className="embedded-database-config__shortcuts">
        {shortcuts.length === 0 ? (
          <p className="embedded-database-config__empty">No model shortcuts registered.</p>
        ) : null}
        {shortcuts.map((shortcut) => (
          <button
            key={shortcut.model}
            type="button"
            className="embedded-database-config__shortcut"
            disabled={busy || !editor}
            data-model={shortcut.model}
            data-view-type={shortcut.viewType ?? 'table'}
            onClick={() =>
              void insertEmbed(
                shortcut.model,
                shortcut.label,
                shortcut.viewType ?? 'table',
                shortcut.fields,
              )
            }
          >
            {shortcut.label}
          </button>
        ))}
      </div>
    </Modal>
  )
}

export function useEmbeddedDatabaseModal(documentId: number | null) {
  const [editor, setEditor] = useState<EditorLike | null>(null)
  const [open, setOpen] = useState(false)

  useEffect(() => {
    function handleOpen(event: Event) {
      const detail = (event as CustomEvent<{ editor?: EditorLike }>).detail
      setEditor(detail.editor ?? null)
      setOpen(true)
    }
    window.addEventListener('workspace:open-embedded-database-modal', handleOpen)
    return () => {
      window.removeEventListener('workspace:open-embedded-database-modal', handleOpen)
    }
  }, [])

  const modal =
    open && documentId != null ? (
      <EmbeddedDatabaseModal
        documentId={documentId}
        editor={editor}
        onClose={() => setOpen(false)}
      />
    ) : null

  return modal
}
