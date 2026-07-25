import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { useOptionalModelFormContext } from '../../ModelFormPage'
import { useCreatePathForModel } from '../../PagePathsContext'
import { Search } from '../../search/Search'
import { parseRelationalRef } from '../parseValues'
import type { RelationalRef } from '../types'

export interface RelationalPickerProps {
  relatedModel: string
  value: unknown
  onChange?: (value: RelationalRef | null) => void
  domain?: unknown[]
  required?: boolean
  noCreate?: boolean
  inputClassName?: string
}

export function RelationalPicker({
  relatedModel,
  value,
  onChange,
  domain,
  required = false,
  noCreate = false,
  inputClassName = 'field-input field-input--many2one',
}: RelationalPickerProps) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const formContext = useOptionalModelFormContext()
  const createPath = useCreatePathForModel(relatedModel)
  const [searchOpen, setSearchOpen] = useState(false)
  const ref = parseRelationalRef(value)
  const canClear = Boolean(ref && onChange && !required)
  const canCreate = !noCreate && createPath != null

  return (
    <div className="field-relational-picker">
      <button
        type="button"
        className={`field-relational-picker__trigger ${inputClassName}`}
        onClick={() => setSearchOpen(true)}
      >
        {ref?.display_name ?? (
          <span className="field-relational-picker__placeholder">{t('search.selectPlaceholder')}</span>
        )}
      </button>
      {canClear ? (
        <button
          type="button"
          className="field-relational-picker__clear"
          aria-label={t('actions.clear')}
          onClick={() => onChange?.(null)}
        >
          ×
        </button>
      ) : null}
      {searchOpen ? (
        <Search
          model={relatedModel}
          excludeIds={ref && ref.id > 0 ? [ref.id] : []}
          domain={domain}
          domainContext={formContext?.values}
          multi={false}
          onSelect={(selected) => {
            onChange?.(selected[0] ?? null)
            setSearchOpen(false)
          }}
          onClose={() => setSearchOpen(false)}
          onCreateNew={
            canCreate
              ? () => {
                  setSearchOpen(false)
                  navigate(createPath)
                }
              : undefined
          }
        />
      ) : null}
    </div>
  )
}
