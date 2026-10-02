import { useEffect, useId, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import type { ColumnPanelField } from './layout'

interface ListColumnSettingsProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  fields: ColumnPanelField[]
  disabled?: boolean
  onToggleField: (fieldName: string, visible: boolean) => void
}

export function ListColumnSettings({
  open,
  onOpenChange,
  fields,
  disabled = false,
  onToggleField,
}: ListColumnSettingsProps) {
  const { t } = useTranslation()
  const panelId = useId()
  const rootRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) {
      return
    }

    function onPointerDown(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) {
        onOpenChange(false)
      }
    }

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        onOpenChange(false)
      }
    }

    document.addEventListener('mousedown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('mousedown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [onOpenChange, open])

  return (
    <div className="list-columns__toolbar" ref={rootRef}>
      <button
        type="button"
        className="list-columns__settings"
        aria-label={t('table.columnSettings')}
        aria-expanded={open}
        aria-controls={panelId}
        disabled={disabled}
        onClick={() => onOpenChange(!open)}
      >
        <SettingsIcon />
      </button>
      {open ? (
        <div
          id={panelId}
          className="list-columns__panel"
          role="group"
          aria-label={t('table.showColumns')}
        >
          {fields.map((field) => (
            <label key={field.name} className="list-columns__option">
              <input
                type="checkbox"
                checked={field.checked}
                onChange={(event) => onToggleField(field.name, event.target.checked)}
              />
              <span>{field.label}</span>
            </label>
          ))}
        </div>
      ) : null}
    </div>
  )
}

function SettingsIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="list-columns__settings-icon">
      <path
        fill="currentColor"
        d="M19.14 12.94c.04-.31.06-.63.06-.94s-.02-.63-.06-.94l2.03-1.58a.5.5 0 0 0 .12-.64l-1.92-3.32a.5.5 0 0 0-.6-.22l-2.39.96a7.2 7.2 0 0 0-1.63-.94l-.36-2.54a.5.5 0 0 0-.5-.42h-3.84a.5.5 0 0 0-.5.42l-.36 2.54c-.59.22-1.13.54-1.63.94l-2.39-.96a.5.5 0 0 0-.6.22L2.71 8.84a.5.5 0 0 0 .12.64l2.03 1.58c-.04.31-.06.63-.06.94s.02.63.06.94l-2.03 1.58a.5.5 0 0 0-.12.64l1.92 3.32c.13.22.39.31.6.22l2.39-.96c.5.4 1.04.72 1.63.94l.36 2.54c.04.24.25.42.5.42h3.84c.25 0 .46-.18.5-.42l.36-2.54c.59-.22 1.13-.54 1.63-.94l2.39.96c.22.09.47 0 .6-.22l1.92-3.32a.5.5 0 0 0-.12-.64l-2.03-1.58zM12 15.5A3.5 3.5 0 1 1 12 8a3.5 3.5 0 0 1 0 7.5z"
      />
    </svg>
  )
}
