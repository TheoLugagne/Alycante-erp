import { useState } from 'react'
import { Modal } from '@/core/components/Modal'
import type { WorkspaceTemplate } from './workspaceApi'

interface TemplatePickerProps {
  templates: WorkspaceTemplate[]
  onSelect: (templateId: number | null) => void
  onClose: () => void
}

export function TemplatePicker({ templates, onSelect, onClose }: TemplatePickerProps) {
  const [selectedId, setSelectedId] = useState<number | null>(() => {
    const defaultTemplate = templates.find((template) => template.is_default)
    return defaultTemplate?.id ?? null
  })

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
              onClick={() => onSelect(selectedId)}
            >
              Create
            </button>
          </div>
        </div>
      }
    >
      <p className="template-picker__hint">Choose a blank page or start from a template.</p>
      <div className="template-picker__options">
        <button
          type="button"
          className={
            selectedId == null
              ? 'template-picker__option template-picker__option--selected'
              : 'template-picker__option'
          }
          onClick={() => setSelectedId(null)}
        >
          <span className="template-picker__option-title">Blank page</span>
          <span className="template-picker__option-description">Empty markdown page</span>
        </button>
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
    </Modal>
  )
}
