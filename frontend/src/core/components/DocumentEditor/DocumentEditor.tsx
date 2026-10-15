import type { CSSProperties, ReactNode } from 'react'
import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import type { Extensions } from '@tiptap/core'
import { Modal } from '../Modal'
import { FieldCell, fieldLabel } from '../../fields'
import type { FieldMeta } from '../../fields/types'
import { listPathForFormPage, validateFormRecord } from '../../formValues'
import { ModelFormSaveButton, useModelFormContext } from '../../ModelFormPage'
import type { PageDefinition } from '../../types'
import type { WikilinkPageOption } from '../../fields/richText/WikilinkExtension'
import { DocumentContentEditor, type MarkdownViewMode } from './DocumentContentEditor'
import { contentFieldForType } from './documentEditorShared'

const EDITABLE_CONTENT_TYPES = new Set(['html', 'markdown', 'text'])

interface DocumentFormFieldProps {
  fieldName: string
  value: unknown
  fieldsByName: Map<string, FieldMeta>
  fieldErrors: Record<string, string>
  setFieldValue: (name: string, value: unknown) => void
  style?: CSSProperties
}

function fieldsForEditorSettings(
  fieldName: string,
  fieldsByName: Map<string, FieldMeta>,
): Map<string, FieldMeta> {
  if (fieldName !== 'content_type') {
    return fieldsByName
  }
  const field = fieldsByName.get(fieldName)
  if (!field?.selection) {
    return fieldsByName
  }
  const selection = field.selection.filter((option) => EDITABLE_CONTENT_TYPES.has(option.value))
  if (selection.length === field.selection.length) {
    return fieldsByName
  }
  const next = new Map(fieldsByName)
  next.set(fieldName, { ...field, selection })
  return next
}

function DocumentFormField({
  fieldName,
  value,
  fieldsByName,
  fieldErrors,
  setFieldValue,
  style,
}: DocumentFormFieldProps) {
  const editorFields = fieldsForEditorSettings(fieldName, fieldsByName)
  const field = editorFields.get(fieldName)
  const fieldError = fieldErrors[fieldName]
  const errorId = `field-${fieldName}-error`
  const showRequiredMarker = field?.required && !field.readonly

  return (
    <div className="model-form__row" style={style}>
      <label className="model-form__label" htmlFor={`field-${fieldName}`}>
        {fieldLabel(fieldName, editorFields)}
        {showRequiredMarker ? (
          <span className="model-form__required" aria-hidden="true">
            {' *'}
          </span>
        ) : null}
      </label>
      <div
        className="model-form__control"
        id={`field-${fieldName}`}
        aria-invalid={fieldError ? true : undefined}
        aria-describedby={fieldError ? errorId : undefined}
      >
        <FieldCell
          fieldName={fieldName}
          value={value}
          mode="edit"
          fieldsByName={editorFields}
          onChange={(nextValue) => setFieldValue(fieldName, nextValue)}
        />
        {fieldError ? (
          <p className="model-form__error" id={errorId} role="alert">
            {fieldError}
          </p>
        ) : null}
      </div>
    </div>
  )
}

function selectionLabel(
  fieldsByName: Map<string, FieldMeta>,
  fieldName: string,
  value: unknown,
): string {
  if (value == null || value === '') {
    return ''
  }
  const field = fieldsByName.get(fieldName)
  const key = String(value)
  const match = field?.selection?.find((option) => option.value === key)
  return match?.label ?? key
}

interface SettingsSnapshot {
  name: unknown
  content_type: unknown
}

interface DocumentSettingsModalProps {
  isCreate: boolean
  requireSettingsFirst: boolean
  onContinue: () => void
  onCancel: () => void
}

function DocumentSettingsModal({
  isCreate,
  requireSettingsFirst,
  onContinue,
  onCancel,
}: DocumentSettingsModalProps) {
  const { t } = useTranslation()
  const { values, fieldsByName, setFieldValue } = useModelFormContext()
  const [modalErrors, setModalErrors] = useState<Record<string, string>>({})

  const handleContinue = useCallback(() => {
    const errors = validateFormRecord(
      values,
      ['name', 'content_type'],
      fieldsByName,
      { isCreate },
    )
    if (Object.keys(errors).length > 0) {
      setModalErrors(errors)
      return
    }
    setModalErrors({})
    onContinue()
  }, [fieldsByName, isCreate, onContinue, values])

  const title = requireSettingsFirst ? 'New document' : 'Document settings'

  return (
    <Modal
      title={title}
      onClose={onCancel}
      footer={
        <div className="search__actions">
          <div className="search__actions-main">
            <button type="button" onClick={onCancel}>
              {t('actions.cancel')}
            </button>
            <button type="button" className="search__confirm" onClick={handleContinue}>
              {requireSettingsFirst ? 'Continue' : t('actions.confirm')}
            </button>
          </div>
        </div>
      }
    >
      <DocumentFormField
        fieldName="name"
        value={values.name}
        fieldsByName={fieldsByName}
        fieldErrors={modalErrors}
        setFieldValue={setFieldValue}
        style={{ marginBottom: 16 }}
      />
      <DocumentFormField
        fieldName="content_type"
        value={values.content_type}
        fieldsByName={fieldsByName}
        fieldErrors={modalErrors}
        setFieldValue={setFieldValue}
      />
    </Modal>
  )
}

export interface DocumentEditorBodyProps {
  page: PageDefinition
  initialModalOpen?: boolean
  requireSettingsFirst?: boolean
  htmlEditorExtensions?: Extensions
  htmlEditorPlaceholder?: string
  wikiPageOptions?: WikilinkPageOption[]
  onPageSelect?: (pageId: number) => void
  headerExtra?: ReactNode
  showCancel?: boolean
  showSettings?: boolean
  showTitle?: boolean
  readOnly?: boolean
}

export function DocumentEditorBody({
  page,
  initialModalOpen = false,
  requireSettingsFirst = false,
  htmlEditorExtensions,
  htmlEditorPlaceholder,
  wikiPageOptions,
  onPageSelect,
  headerExtra,
  showCancel = true,
  showSettings = true,
  showTitle = true,
  readOnly = false,
}: DocumentEditorBodyProps) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const listPath = listPathForFormPage(page.path)
  const { values, fieldsByName, setFieldValue, fieldErrors, error } = useModelFormContext()

  const [settingsConfirmed, setSettingsConfirmed] = useState(!requireSettingsFirst)
  const [modalOpen, setModalOpen] = useState(initialModalOpen || requireSettingsFirst)
  const [settingsSnapshot, setSettingsSnapshot] = useState<SettingsSnapshot | null>(null)
  const [markdownView, setMarkdownView] = useState<MarkdownViewMode>('write')

  const contentType = values.content_type
  const contentField = contentFieldForType(contentType)
  const contentError = fieldErrors[contentField]
  const showEditor = settingsConfirmed

  const openSettingsModal = useCallback(() => {
    setSettingsSnapshot({
      name: values.name,
      content_type: values.content_type,
    })
    setModalOpen(true)
  }, [values.content_type, values.name])

  const revertSettings = useCallback(() => {
    if (settingsSnapshot) {
      setFieldValue('name', settingsSnapshot.name)
      setFieldValue('content_type', settingsSnapshot.content_type)
    }
  }, [setFieldValue, settingsSnapshot])

  const closeSettingsModal = useCallback(() => {
    if (requireSettingsFirst && !settingsConfirmed) {
      navigate(listPath)
      return
    }
    revertSettings()
    setModalOpen(false)
    setSettingsSnapshot(null)
  }, [listPath, navigate, requireSettingsFirst, revertSettings, settingsConfirmed])

  const continueFromSettingsModal = useCallback(() => {
    setSettingsConfirmed(true)
    setModalOpen(false)
    setSettingsSnapshot(null)
  }, [])

  return (
    <>
      {modalOpen ? (
        <DocumentSettingsModal
          isCreate={requireSettingsFirst}
          requireSettingsFirst={requireSettingsFirst && !settingsConfirmed}
          onContinue={continueFromSettingsModal}
          onCancel={closeSettingsModal}
        />
      ) : null}

      {showEditor ? (
        <div className="document-editor">
          <header
            className={
              showTitle
                ? 'document-editor__header'
                : 'document-editor__header document-editor__header--actions-only'
            }
          >
            {showTitle ? (
              <div className="document-editor__meta">
                <input
                  type="text"
                  className="document-editor__title-input"
                  value={values.name == null ? '' : String(values.name)}
                  placeholder="Untitled document"
                  aria-label={fieldLabel('name', fieldsByName)}
                  readOnly={readOnly}
                  onChange={(event) => setFieldValue('name', event.target.value)}
                />
                {fieldErrors.name ? (
                  <p className="model-form__error" role="alert">
                    {fieldErrors.name}
                  </p>
                ) : null}
                {contentType ? (
                  <span className="document-editor__type">
                    {selectionLabel(fieldsByName, 'content_type', contentType)}
                  </span>
                ) : null}
                {headerExtra}
              </div>
            ) : null}
            <div className="document-editor__actions" role="toolbar" aria-label={t('actions.formActions')}>
              {contentType === 'markdown' ? (
                <div className="action-bar__view-modes" role="group" aria-label="Markdown view">
                  {([
                    ['write', 'Write'],
                    ['preview', 'Preview'],
                    ['split', 'Split'],
                  ] as const).map(([mode, label]) => (
                    <button
                      key={mode}
                      type="button"
                      className={[
                        'action-bar__btn',
                        'action-bar__btn--view-mode',
                        markdownView === mode ? 'action-bar__btn--view-mode-active' : '',
                      ]
                        .filter(Boolean)
                        .join(' ')}
                      aria-pressed={markdownView === mode}
                      onClick={() => setMarkdownView(mode)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              ) : null}
              {showSettings ? (
              <button
                type="button"
                className="form-actions__btn form-actions__btn--secondary"
                onClick={openSettingsModal}
              >
                Document settings
              </button>
              ) : null}
              {showCancel ? (
              <button
                type="button"
                className="form-actions__btn form-actions__btn--secondary"
                onClick={() => navigate(listPath)}
              >
                {t('actions.cancel')}
              </button>
              ) : null}
              {readOnly ? null : <ModelFormSaveButton />}
            </div>
          </header>

          {error || contentError ? (
            <div className="document-editor__status">
              {error ? <p className="page-status page-status--error">{error}</p> : null}
              {contentError ? (
                <p className="page-status page-status--error" role="alert">
                  {contentError}
                </p>
              ) : null}
            </div>
          ) : null}

          <div className="document-editor__canvas">
            <DocumentContentEditor
              key={contentField}
              contentType={contentType}
              value={values[contentField]}
              onChange={(nextValue) => setFieldValue(contentField, nextValue)}
              markdownView={markdownView}
              htmlEditorExtensions={htmlEditorExtensions}
              htmlEditorPlaceholder={htmlEditorPlaceholder}
              wikiPageOptions={wikiPageOptions}
              onPageSelect={onPageSelect}
              readOnly={readOnly}
            />
          </div>
        </div>
      ) : null}
    </>
  )
}
