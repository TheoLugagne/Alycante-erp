import { useEffect, useState } from 'react'
import { Modal } from '@/core/components/Modal'
import type { WorkspaceTemplate } from './workspaceApi'

interface TemplatePickerProps {
  templates: WorkspaceTemplate[]
  onSelect: (templateId: number) => void
  onClose: () => void
}

export function TemplatePicker({ templates, onSelect, onClose }: TemplatePickerProps) {
  const [selectedId, setSelectedId] = useState<number | null>(() => {
    const defaultTemplate = templates.find((template) => template.is_default)
    return defaultTemplate?.id ?? templates[0]?.id ?? null
  })

  useEffect(() => {
    if (selectedId != null && templates.some((template) => template.id === selectedId)) {
      return
    }
    const defaultTemplate = templates.find((template) => template.is_default)
    setSelectedId(defaultTemplate?.id ?? templates[0]?.id ?? null)
  }, [selectedId, templates])

  return (
    <Modal
      title="Create page"
      onClose={onClose}
      footer={
        <div className="search__actions">
          <div className="search__actions-main">
            <button type="button" onClick={onClose}>
              Cancel
            </button>
            <button
              type="button"
              className="search__confirm"
              disabled={selectedId == null}
              onClick={() => {
                if (selectedId != null) {
                  onSelect(selectedId)
                }
              }}
            >
              Create
            </button>
          </div>
        </div>
      }
    >
      <p className="template-picker__hint">Choose a page template to start from.</p>
      {templates.length === 0 ? (
        <p className="template-picker__hint">No page templates are available.</p>
      ) : (
        <div className="template-picker__options">
          {templates.map((template) => (
            <button
              key={template.id}
              type="button"
              className={
                selectedId === template.id
                  ? 'template-picker__option template-picker__option--selected'
                  : 'template-picker__option'
              }
              onClick={() => setSelectedId(template.id)}
            >
              <span className="template-picker__option-title">{template.name}</span>
              {template.description ? (
                <span className="template-picker__option-description">{template.description}</span>
              ) : null}
            </button>
          ))}
        </div>
      )}
    </Modal>
  )
}
