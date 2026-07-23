import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type SubmitEvent,
  type ReactNode,
} from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams, useLocation } from 'react-router-dom'
import { t } from '@/i18n/translate'
import { localeFetchInit } from './dedupedFetch'
import { apiRouteForRecord, dedupedFetchJson, fetchModelOnchange } from './api'
import { FieldCell, fieldLabel, useModelFields } from './fields'
import type { FieldMeta } from './fields/types'
import {
  applyFormUpdates,
  detailApiRouteForPage,
  detailPathForFormPage,
  fieldTriggersOnchange,
  isCreateFormPage,
  listApiRouteForPage,
  listPathForFormPage,
  parseFieldErrorMessage,
  pickFormValues,
  serializeOnchangePayload,
  serializeRecordPayload,
  validateFormRecord,
} from './formValues'
import { saveNestedX2ManyRecords } from './x2manySave'
import { detailUrlForRecord } from './PagePathsContext'
import { FormViewTemplate } from './templates'
import type { ModelRecord, PageDefinition } from './types'

function editableFieldNames(
  fieldNames: string[],
  fieldsByName: Map<string, FieldMeta>,
): string[] {
  return fieldNames.filter((fieldName) => !fieldsByName.get(fieldName)?.readonly)
}

const ONCHANGE_DEBOUNCE_MS = 300
const EMPTY_MODEL_RECORD: ModelRecord = {}

function parseRecordId(recordId: string | undefined): number | undefined {
  if (!recordId || recordId === 'new') {
    return undefined
  }
  const parsed = Number.parseInt(recordId, 10)
  return Number.isNaN(parsed) ? undefined : parsed
}

interface ModelFormContextValue {
  page: PageDefinition
  values: ModelRecord
  fieldsByName: Map<string, FieldMeta>
  loading: boolean
  saving: boolean
  loadError: string | null
  error: string | null
  fieldErrors: Record<string, string>
  setFieldValue: (name: string, value: unknown) => void
  save: () => Promise<ModelRecord | null>
  afterSave?: (saved: ModelRecord) => void
}

const ModelFormContext = createContext<ModelFormContextValue | null>(null)

export function useModelFormContext(): ModelFormContextValue {
  const context = useContext(ModelFormContext)
  if (!context) {
    throw new Error('useModelFormContext must be used within a ModelFormPage')
  }
  return context
}

export function useOptionalModelFormContext(): ModelFormContextValue | null {
  return useContext(ModelFormContext)
}

function useModelForm(
  page: PageDefinition,
  recordIdOverride?: string | number,
): ModelFormContextValue {
  const { id: routeRecordId } = useParams<{ id: string }>()
  const recordId =
    recordIdOverride != null ? String(recordIdOverride) : routeRecordId
  const location = useLocation()
  const isCreate = isCreateFormPage(page.path, recordId)
  const listApiRoute = listApiRouteForPage(page.api_route, page.api_prefix)
  const locationInitialValues = useMemo(
    () => (location.state as { initialValues?: ModelRecord } | null)?.initialValues,
    [location.state],
  )

  const configuredFields = page.fields ?? []
  const { fieldsByName, formTriggers, loading: fieldsLoading, error: fieldsError } = useModelFields(page.model)

  const columns = useMemo(() => {
    if (configuredFields.length > 0) {
      return configuredFields
    }
    return [...fieldsByName.keys()].filter((name) => name !== 'id')
  }, [configuredFields, fieldsByName])

  const editableColumns = useMemo(
    () => editableFieldNames(columns, fieldsByName),
    [columns, fieldsByName],
  )

  const [sourceRecord, setSourceRecord] = useState<ModelRecord | null>(() =>
    isCreate ? locationInitialValues ?? null : null,
  )
  const [values, setValues] = useState<ModelRecord>({})
  const [loading, setLoading] = useState(!isCreate)
  const [saving, setSaving] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const valuesRef = useRef<ModelRecord>({})
  const onchangeTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const onchangeSeqRef = useRef(0)

  useEffect(() => {
    valuesRef.current = values
  }, [values])

  useEffect(() => {
    if (sourceRecord) {
      setValues(pickFormValues(sourceRecord, columns))
    }
  }, [sourceRecord, columns])

  useEffect(() => {
    return () => {
      if (onchangeTimeoutRef.current) {
        clearTimeout(onchangeTimeoutRef.current)
      }
      onchangeSeqRef.current += 1
    }
  }, [])

  const fetchRecord = useCallback(async () => {
    if (isCreate) {
      setSourceRecord(locationInitialValues ?? EMPTY_MODEL_RECORD)
      setLoading(false)
      setLoadError(null)
      return
    }

    if (!recordId) {
      setLoadError(t('errors.missingRecordId'))
      setLoading(false)
      return
    }
    if (!page.api_route) {
      setLoadError(t('errors.noApiRoute'))
      setLoading(false)
      return
    }

    setLoading(true)
    setLoadError(null)
    try {
      const data = await dedupedFetchJson<ModelRecord>(
        apiRouteForRecord(page.api_route, recordId),
      )
      setSourceRecord(data)
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : t('errors.failedLoadRecord'))
    } finally {
      setLoading(false)
    }
  }, [isCreate, locationInitialValues, page.api_route, recordId])

  useEffect(() => {
    void fetchRecord()
  }, [fetchRecord])

  const runOnchange = useCallback(
    async (fieldName: string) => {
      if (!page.model || fieldsLoading) {
        return
      }

      const seq = ++onchangeSeqRef.current

      try {
        const patch = await fetchModelOnchange(page.model, {
          field: fieldName,
          values: serializeOnchangePayload(valuesRef.current, columns, fieldsByName),
          recordId: isCreate ? undefined : parseRecordId(recordId),
        })

        if (seq !== onchangeSeqRef.current) {
          return
        }

        const result = applyFormUpdates(valuesRef.current, patch, fieldsByName)
        if (result.error) {
          setFieldErrors({ [result.error.fieldName]: result.error.message })
          setFormError(t('validation.fixHighlighted'))
          return
        }

        valuesRef.current = result.values
        setValues(result.values)
        setFormError(null)
      } catch (err) {
        if (seq !== onchangeSeqRef.current) {
          return
        }

        const message = err instanceof Error ? err.message : t('errors.onchangeFailed')
        const parsed = parseFieldErrorMessage(message, fieldsByName)
        if (parsed.fieldName) {
          setFieldErrors({ [parsed.fieldName]: parsed.message })
          setFormError(t('validation.fixHighlighted'))
        } else {
          setFormError(message)
        }
      }
    },
    [columns, fieldsByName, fieldsLoading, isCreate, page.model, recordId],
  )

  const setFieldValue = useCallback(
    (name: string, value: unknown) => {
      const nextValues = { ...valuesRef.current, [name]: value }
      valuesRef.current = nextValues
      setValues(nextValues)
      setFieldErrors((current) => {
        if (!current[name]) {
          return current
        }
        const next = { ...current }
        delete next[name]
        return next
      })

      if (!page.model || fieldsByName.get(name)?.readonly || fieldsLoading) {
        return
      }

      if (!fieldTriggersOnchange(name, formTriggers)) {
        return
      }

      if (onchangeTimeoutRef.current) {
        clearTimeout(onchangeTimeoutRef.current)
      }
      onchangeTimeoutRef.current = setTimeout(() => {
        onchangeTimeoutRef.current = null
        void runOnchange(name)
      }, ONCHANGE_DEBOUNCE_MS)
    },
    [fieldsByName, fieldsLoading, formTriggers, page.model, runOnchange],
  )

  const save = useCallback(async (): Promise<ModelRecord | null> => {
    if (isCreate) {
      if (!listApiRoute) {
        setFormError(t('errors.noListApiRoute'))
        return null
      }
    } else if (!recordId || !page.api_route) {
      setFormError(t('errors.noApiRoute'))
      return null
    }

    const validationErrors = validateFormRecord(values, editableColumns, fieldsByName, {
      isCreate,
    })
    if (Object.keys(validationErrors).length > 0) {
      setFieldErrors(validationErrors)
      setFormError('Fix the highlighted fields.')
      return null
    }

    setSaving(true)
    setFormError(null)
    setFieldErrors({})

    let workingValues = values

    try {
      if (isCreate) {
        const createPayload = serializeRecordPayload(workingValues, editableColumns, fieldsByName)
        const createResponse = await fetch(listApiRoute!, localeFetchInit({
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(createPayload),
        }))

        if (!createResponse.ok) {
          const body = (await createResponse.json().catch(() => null)) as { error?: string } | null
          const message = body?.error ?? `${createResponse.status} ${createResponse.statusText}`
          const parsed = parseFieldErrorMessage(message, fieldsByName)
          if (parsed.fieldName) {
            setFieldErrors({ [parsed.fieldName]: parsed.message })
            setFormError(t('validation.fixHighlighted'))
          } else {
            setFormError(message)
          }
          return null
        }

        const created = (await createResponse.json()) as ModelRecord
        const parentId = Number(created.id)
        workingValues = await saveNestedX2ManyRecords(
          workingValues,
          sourceRecord,
          fieldsByName,
          editableColumns,
          {
            parentModelName: page.model,
            parentRecordId: Number.isNaN(parentId) ? undefined : parentId,
          },
        )

        const linkPayload = serializeRecordPayload(workingValues, editableColumns, fieldsByName)
        const initialPayload = serializeRecordPayload(values, editableColumns, fieldsByName)
        const needsLinkPatch = JSON.stringify(linkPayload) !== JSON.stringify(initialPayload)

        if (needsLinkPatch && page.api_route && created.id != null) {
          const patchResponse = await fetch(apiRouteForRecord(page.api_route, created.id), localeFetchInit({
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(linkPayload),
          }))

          if (!patchResponse.ok) {
            const body = (await patchResponse.json().catch(() => null)) as { error?: string } | null
            const message = body?.error ?? `${patchResponse.status} ${patchResponse.statusText}`
            setFormError(message)
            return null
          }

          const saved = (await patchResponse.json()) as ModelRecord
          setSourceRecord(saved)
          setValues(pickFormValues(saved, columns))
          setFormError(null)
          setFieldErrors({})
          return saved
        }

        setSourceRecord(created)
        setValues(pickFormValues(created, columns))
        setFormError(null)
        setFieldErrors({})
        return created
      }

      workingValues = await saveNestedX2ManyRecords(
        workingValues,
        sourceRecord,
        fieldsByName,
        editableColumns,
        {
          parentModelName: page.model,
          parentRecordId: parseRecordId(recordId),
        },
      )
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : t('errors.failedSaveRelated'),
      )
      setSaving(false)
      return null
    }

    const payload = serializeRecordPayload(workingValues, editableColumns, fieldsByName)

    try {
      const response = await fetch(apiRouteForRecord(page.api_route!, recordId!), localeFetchInit({
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      }))

      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as { error?: string } | null
        const message = body?.error ?? `${response.status} ${response.statusText}`
        const parsed = parseFieldErrorMessage(message, fieldsByName)
        if (parsed.fieldName) {
          setFieldErrors({ [parsed.fieldName]: parsed.message })
          setFormError(t('validation.fixHighlighted'))
        } else {
          setFormError(message)
        }
        return null
      }

      const saved = (await response.json()) as ModelRecord
      setSourceRecord(saved)
      setValues(pickFormValues(saved, columns))
      setFormError(null)
      setFieldErrors({})
      return saved
    } catch (err) {
      setFormError(err instanceof Error ? err.message : t('errors.failedSaveRecord'))
      return null
    } finally {
      setSaving(false)
    }
  }, [
    columns,
    editableColumns,
    fieldsByName,
    isCreate,
    listApiRoute,
    page.api_route,
    page.model,
    recordId,
    sourceRecord,
    values,
  ])

  const pageLoading = loading || fieldsLoading
  const pageLoadError = loadError ?? fieldsError

  return useMemo(
    () => ({
      page,
      values,
      fieldsByName,
      loading: pageLoading,
      saving,
      loadError: pageLoadError,
      error: formError,
      fieldErrors,
      setFieldValue,
      save,
    }),
    [
      page,
      values,
      fieldsByName,
      pageLoading,
      saving,
      pageLoadError,
      formError,
      fieldErrors,
      setFieldValue,
      save,
    ],
  )
}

export interface ModelFormFieldsProps {
  names?: readonly string[]
}

export function ModelFormFields({ names }: ModelFormFieldsProps) {
  const { page, values, fieldsByName, setFieldValue, fieldErrors } = useModelFormContext()
  const configuredFields = page.fields ?? []
  const columns = names
    ? [...names]
    : configuredFields.length > 0
      ? configuredFields
      : [...fieldsByName.keys()].filter((name) => name !== 'id')

  return (
    <>
      {columns.map((fieldName) => {
        const field = fieldsByName.get(fieldName)
        const fieldError = fieldErrors[fieldName]
        const errorId = `field-${fieldName}-error`
        const showRequiredMarker = field?.required && !field.readonly

        const rowClassName = [
          'model-form__row',
          field?.readonly && 'model-form__row--readonly',
        ]
          .filter(Boolean)
          .join(' ')

        return (
          <div key={fieldName} className={rowClassName}>
            <label className="model-form__label" htmlFor={`field-${fieldName}`}>
              {fieldLabel(fieldName, fieldsByName)}
              {showRequiredMarker && (
                <span className="model-form__required" aria-hidden="true">
                  {' *'}
                </span>
              )}
            </label>
            <div
              className="model-form__control"
              id={`field-${fieldName}`}
              aria-invalid={fieldError ? true : undefined}
              aria-describedby={fieldError ? errorId : undefined}
            >
              <FieldCell
                fieldName={fieldName}
                value={values[fieldName]}
                mode="edit"
                fieldsByName={fieldsByName}
                fieldSpecs={page.field_specs}
                onChange={(nextValue) => setFieldValue(fieldName, nextValue)}
              />
              {fieldError && (
                <p className="model-form__error" id={errorId} role="alert">
                  {fieldError}
                </p>
              )}
            </div>
          </div>
        )
      })}
    </>
  )
}

interface ModelFormSaveButtonProps {
  className?: string
}

export function ModelFormSaveButton({
  className = 'form-actions__btn form-actions__btn--primary',
}: ModelFormSaveButtonProps) {
  const { t } = useTranslation()
  const { saving, save, afterSave } = useModelFormContext()

  const handleClick = useCallback(async () => {
    const saved = await save()
    if (saved && afterSave) {
      afterSave(saved)
    }
  }, [afterSave, save])

  return (
    <button
      type="button"
      className={className}
      disabled={saving}
      onClick={() => void handleClick()}
    >
      {saving ? t('actions.saving') : t('actions.save')}
    </button>
  )
}

interface ModelFormPageProps {
  page: PageDefinition
  afterSave?: (saved: ModelRecord) => void
  stayOnPage?: boolean
  recordIdOverride?: string | number
  children?: ReactNode
}

function ModelFormPageContent({
  page,
  afterSave,
  stayOnPage = false,
}: ModelFormPageProps) {
  const navigate = useNavigate()
  const { id } = useParams<{ id: string }>()
  const { saving, save, error, loading } = useModelFormContext()
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState<string | null>(null)

  const listPath = listPathForFormPage(page.path)
  const detailPath = detailPathForFormPage(page.path)
  const isCreate = isCreateFormPage(page.path, id)
  const deleteEnabled = page.delete !== false
  const detailApiRoute = detailApiRouteForPage(page)

  const handleCancel = useCallback(() => {
    navigate(listPath)
  }, [listPath, navigate])

  const handleDelete = useCallback(async () => {
    if (!detailApiRoute || !id || isCreate) {
      return
    }

    setDeleting(true)
    setDeleteError(null)
    try {
      const response = await fetch(apiRouteForRecord(detailApiRoute, id), localeFetchInit({
        method: 'DELETE',
      }))

      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as { error?: string } | null
        throw new Error(body?.error ?? `${response.status} ${response.statusText}`)
      }

      navigate(listPath)
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : t('errors.failedDeleteRecord'))
    } finally {
      setDeleting(false)
    }
  }, [detailApiRoute, id, isCreate, listPath, navigate])

  const handleSave = useCallback(async () => {
    const saved = await save()
    if (!saved) {
      return
    }
    if (afterSave) {
      afterSave(saved)
      return
    }
    if (stayOnPage) {
      return
    }
    const recordId = saved.id ?? id
    if (recordId != null) {
      navigate(detailUrlForRecord(detailPath, recordId))
    } else {
      navigate(listPath)
    }
  }, [afterSave, detailPath, id, listPath, navigate, save, stayOnPage])

  return (
    <FormViewTemplate
      page={page}
      listPath={listPath}
      loading={loading}
      error={error ?? deleteError}
      saving={saving}
      deleting={deleting}
      deleteEnabled={deleteEnabled}
      onDelete={
        deleteEnabled && !isCreate && detailApiRoute != null ? handleDelete : undefined
      }
      onSave={() => void handleSave()}
      onCancel={handleCancel}
    >
      <ModelFormFields />
    </FormViewTemplate>
  )
}

function ModelFormShell({
  page,
  afterSave,
  recordIdOverride,
  children,
}: ModelFormPageProps) {
  const { t } = useTranslation()
  const form = useModelForm(page, recordIdOverride)

  const contextValue = useMemo(
    () => ({
      ...form,
      afterSave,
    }),
    [afterSave, form],
  )

  const handleSubmit = useCallback(
    async (event: SubmitEvent) => {
      event.preventDefault()
      const saved = await form.save()
      if (!saved) {
        return
      }
      afterSave?.(saved)
    },
    [afterSave, form],
  )

  if (form.loading) {
    return <p className="page-status">{t('status.loading')}</p>
  }

  if (form.loadError) {
    return <p className="page-status page-status--error">{form.loadError}</p>
  }

  return (
    <ModelFormContext.Provider value={contextValue}>
      <form
        className="model-form"
        onSubmit={(event) => {
          void handleSubmit(event)
        }}
      >
        {children}
      </form>
    </ModelFormContext.Provider>
  )
}

export function ModelFormPage({
  page,
  afterSave,
  stayOnPage,
  recordIdOverride,
  children,
}: ModelFormPageProps) {
  const { t } = useTranslation()

  if (children) {
    return (
      <ModelFormShell
        page={page}
        afterSave={afterSave}
        stayOnPage={stayOnPage}
        recordIdOverride={recordIdOverride}
      >
        {children}
      </ModelFormShell>
    )
  }

  const form = useModelForm(page, recordIdOverride)

  const contextValue = useMemo(
    () => ({
      ...form,
      afterSave,
    }),
    [afterSave, form],
  )

  if (form.loading) {
    return <p className="page-status">{t('status.loading')}</p>
  }

  if (form.loadError) {
    return <p className="page-status page-status--error">{form.loadError}</p>
  }

  return (
    <ModelFormContext.Provider value={contextValue}>
      <ModelFormPageContent page={page} afterSave={afterSave} stayOnPage={stayOnPage} />
    </ModelFormContext.Provider>
  )
}
