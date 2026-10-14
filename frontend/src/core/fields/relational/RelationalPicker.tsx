import { useMemo, useState, useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { useLocation, useNavigate } from 'react-router-dom'
import type { PickerReturnState, PickerReturnTarget } from '../../formValues'
import { applyPickerSelection, resolveRelationalCreateInitialValues } from '../../formValues'
import { useOptionalModelFormContext } from '../../ModelFormPage'
import { useCreatePageForModel, useCreatePathForModel } from '../../PagePathsContext'
import type { ModelRecord } from '../../types'
import { Search } from '../../search/Search'
import { parseRelationalRef } from '../parseValues'
import type { RelationalRef } from '../types'
import { RelationalCreateModal } from './RelationalCreateModal'

export interface RelationalPickerProps {
  relatedModel: string
  value: unknown
  onChange?: (value: RelationalRef | null) => void
  domain?: unknown[]
  domainContext?: ModelRecord
  required?: boolean
  noCreate?: boolean
  createInModal?: boolean
  fieldName?: string
  pickerTarget?: PickerReturnTarget
  /** Write the selection onto the surrounding form. Search filters pass false. */
  commitToForm?: boolean
  inputClassName?: string
}

export function RelationalPicker({
  relatedModel,
  value,
  onChange,
  domain,
  domainContext,
  required = false,
  noCreate = false,
  createInModal = true,
  fieldName,
  pickerTarget,
  commitToForm = true,
  inputClassName = 'field-input field-input--many2one',
}: RelationalPickerProps) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const location = useLocation()
  const formContext = useOptionalModelFormContext()
  const createPage = useCreatePageForModel(relatedModel)
  const createPath = useCreatePathForModel(relatedModel)
  const [searchOpen, setSearchOpen] = useState(false)
  const [createOpen, setCreateOpen] = useState(false)
  const ref = parseRelationalRef(value)
  const canClear = Boolean(ref && onChange && !required)
  const canCreate = !noCreate && (createPage != null || createPath != null)

  const returnTarget = useMemo<PickerReturnTarget>(
    () =>
      pickerTarget ?? {
        fieldName: fieldName ?? '',
      },
    [fieldName, pickerTarget],
  )

  const pickerReturnContext: PickerReturnState = useMemo(
    () => ({
      returnTo: `${location.pathname}${location.search}`,
      pickerReturn: returnTarget,
      parentFormDraft: formContext?.getDraftValues() ?? formContext?.values ?? {},
    }),
    [formContext, location.pathname, location.search, returnTarget],
  )

  const createModalInitialValues = useMemo(
    () =>
      resolveRelationalCreateInitialValues(
        relatedModel,
        formContext?.page.model,
        formContext?.getDraftValues() ?? formContext?.values ?? {},
      ),
    [formContext, relatedModel],
  )

  const commitSelection = useCallback(
    (record: RelationalRef | null) => {
      if (commitToForm && formContext && returnTarget.fieldName) {
        const isNested =
          returnTarget.nestedFieldName != null &&
          returnTarget.nestedFieldName !== '' &&
          returnTarget.x2ManyRecordId != null

        if (isNested) {
          const nextDraft = applyPickerSelection(
            formContext.getDraftValues(),
            returnTarget,
            record,
          )
          formContext.setFieldValue(returnTarget.fieldName, nextDraft[returnTarget.fieldName])
          return
        }

        formContext.setFieldValue(returnTarget.fieldName, record)
        return
      }

      onChange?.(record)
    },
    [commitToForm, formContext, onChange, returnTarget],
  )

  function handleCreateNew() {
    setSearchOpen(false)

    if (createInModal !== false && createPage) {
      setCreateOpen(true)
      return
    }

    if (!createPath) {
      return
    }

    navigate(createPath, {
      state: pickerReturnContext satisfies PickerReturnState,
    })
  }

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
          onClick={() => commitSelection(null)}
        >
          ×
        </button>
      ) : null}
      {searchOpen ? (
        <Search
          model={relatedModel}
          excludeIds={ref && ref.id > 0 ? [ref.id] : []}
          domain={domain}
          domainContext={domainContext ?? formContext?.values}
          multi={false}
          onSelect={(selected) => {
            commitSelection(selected[0] ?? null)
            setSearchOpen(false)
          }}
          onClose={() => setSearchOpen(false)}
          onCreateNew={canCreate ? handleCreateNew : undefined}
        />
      ) : null}
      {createOpen && createPage && createPath ? (
        <RelationalCreateModal
          page={createPage}
          title={createPage.name ?? relatedModel}
          createPath={createPath}
          returnContext={pickerReturnContext}
          initialValues={createModalInitialValues}
          onClose={() => setCreateOpen(false)}
          onCreated={(record) => {
            commitSelection(record)
            setCreateOpen(false)
          }}
        />
      ) : null}
    </div>
  )
}
