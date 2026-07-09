import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
  type ReactNode,
} from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { apiRouteForRecord } from './api'
import { FieldCell, fieldLabel, useModelFields } from './fields'
import type { FieldMeta } from './fields/types'
import {
  detailPathForFormPage,
  isCreateFormPage,
  listApiRouteForPage,
  listPathForFormPage,
  pickFormValues,
  serializeRecordPayload,
} from './formValues'
import { detailUrlForRecord } from './PagePathsContext'
import { FormViewTemplate } from './templates'
import type { ModelRecord, PageDefinition } from './types'

function editableFieldNames(
  fieldNames: string[],
  fieldsByName: Map<string, FieldMeta>,
): string[] {
  return fieldNames.filter((fieldName) => !fieldsByName.get(fieldName)?.readonly)
}

interface ModelFormContextValue {
  page: PageDefinition
  values: ModelRecord
  fieldsByName: Map<string, FieldMeta>
  loading: boolean
  saving: boolean
  error: string | null
  setFieldValue: (name: string, value: unknown) => void
  save: () => Promise<ModelRecord | null>
}

const ModelFormContext = createContext<ModelFormContextValue | null>(null)

export function useModelFormContext(): ModelFormContextValue {
  const context = useContext(ModelFormContext)
  if (!context) {
    throw new Error('useModelFormContext must be used within a ModelFormPage')
  }
  return context
}

function useModelForm(page: PageDefinition): ModelFormContextValue {
  const { id: recordId } = useParams<{ id: string }>()
  const isCreate = isCreateFormPage(page.path, recordId)
  const listApiRoute = listApiRouteForPage(page.api_route, page.api_prefix)

  const configuredFields = page.fields ?? []
  const { fieldsByName, loading: fieldsLoading, error: fieldsError } = useModelFields(page.model)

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

  const [sourceRecord, setSourceRecord] = useState<ModelRecord | null>(
    isCreate ? {} : null,
  )
  const [values, setValues] = useState<ModelRecord>({})
  const [loading, setLoading] = useState(!isCreate)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (sourceRecord) {
      setValues(pickFormValues(sourceRecord, columns))
    }
  }, [sourceRecord, columns])

  const fetchRecord = useCallback(async () => {
    if (isCreate) {
      setSourceRecord({})
      setLoading(false)
      setError(null)
      return
    }

    if (!recordId) {
      setError('Missing record id.')
      setLoading(false)
      return
    }
    if (!page.api_route) {
      setError('No API route configured for this page.')
      setLoading(false)
      return
    }

    setLoading(true)
    setError(null)
    try {
      const response = await fetch(apiRouteForRecord(page.api_route, recordId))
      if (!response.ok) {
        throw new Error(`${response.status} ${response.statusText}`)
      }
      const data = (await response.json()) as ModelRecord
      setSourceRecord(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load record.')
    } finally {
      setLoading(false)
    }
  }, [isCreate, page.api_route, recordId])

  useEffect(() => {
    void fetchRecord()
  }, [fetchRecord])

  const setFieldValue = useCallback((name: string, value: unknown) => {
    setValues((current) => ({ ...current, [name]: value }))
  }, [])

  const save = useCallback(async (): Promise<ModelRecord | null> => {
    if (isCreate) {
      if (!listApiRoute) {
        setError('No list API route configured for create.')
        return null
      }
    } else if (!recordId || !page.api_route) {
      setError('No API route configured for this page.')
      return null
    }

    setSaving(true)
    setError(null)

    const payload = serializeRecordPayload(values, editableColumns, fieldsByName)

    try {
      const response = await fetch(
        isCreate
          ? listApiRoute!
          : apiRouteForRecord(page.api_route!, recordId!),
        {
          method: isCreate ? 'POST' : 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        },
      )

      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as { error?: string } | null
        throw new Error(body?.error ?? `${response.status} ${response.statusText}`)
      }

      const saved = (await response.json()) as ModelRecord
      setSourceRecord(saved)
      return saved
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save record.')
      return null
    } finally {
      setSaving(false)
    }
  }, [
    editableColumns,
    fieldsByName,
    isCreate,
    listApiRoute,
    page.api_route,
    recordId,
    values,
  ])

  const pageLoading = loading || fieldsLoading
  const pageError = error ?? fieldsError

  return useMemo(
    () => ({
      page,
      values,
      fieldsByName,
      loading: pageLoading,
      saving,
      error: pageError,
      setFieldValue,
      save,
    }),
    [page, values, fieldsByName, pageLoading, saving, pageError, setFieldValue, save],
  )
}

export interface ModelFormFieldsProps {
  names?: readonly string[]
}

export function ModelFormFields({ names }: ModelFormFieldsProps) {
  const { page, values, fieldsByName, setFieldValue } = useModelFormContext()
  const configuredFields = page.fields ?? []
  const columns = names
    ? [...names]
    : configuredFields.length > 0
      ? configuredFields
      : [...fieldsByName.keys()].filter((name) => name !== 'id')

  return (
    <>
      {columns.map((fieldName) => (
        <div key={fieldName} className="model-form__row">
          <label className="model-form__label" htmlFor={`field-${fieldName}`}>
            {fieldLabel(fieldName, fieldsByName)}
          </label>
          <div className="model-form__control" id={`field-${fieldName}`}>
            <FieldCell
              fieldName={fieldName}
              value={values[fieldName]}
              mode="edit"
              fieldsByName={fieldsByName}
              fieldSpecs={page.field_specs}
              onChange={(nextValue) => setFieldValue(fieldName, nextValue)}
            />
          </div>
        </div>
      ))}
    </>
  )
}

interface ModelFormSaveButtonProps {
  className?: string
}

export function ModelFormSaveButton({
  className = 'action-bar__btn action-bar__btn--primary',
}: ModelFormSaveButtonProps) {
  const { saving, save } = useModelFormContext()

  return (
    <button
      type="button"
      className={className}
      disabled={saving}
      onClick={() => void save()}
    >
      {saving ? 'Saving…' : 'Save'}
    </button>
  )
}

interface ModelFormPageProps {
  page: PageDefinition
  afterSave?: (saved: ModelRecord) => void
  stayOnPage?: boolean
  children?: ReactNode
}

function ModelFormPageContent({
  page,
  afterSave,
  stayOnPage = false,
}: ModelFormPageProps) {
  const navigate = useNavigate()
  const { id } = useParams<{ id: string }>()
  const isCreate = isCreateFormPage(page.path, id)
  const { saving, save, error, loading } = useModelFormContext()

  const listPath = listPathForFormPage(page.path)
  const detailPath = detailPathForFormPage(page.path)

  const handleCancel = useCallback(() => {
    if (isCreate) {
      navigate(listPath)
      return
    }
    if (id) {
      navigate(detailUrlForRecord(detailPath, id))
      return
    }
    navigate(listPath)
  }, [detailPath, id, isCreate, listPath, navigate])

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
      error={error}
      saving={saving}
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
  children,
}: ModelFormPageProps) {
  const form = useModelForm(page)

  const handleSubmit = useCallback(
    async (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault()
      const saved = await form.save()
      if (!saved) {
        return
      }
      if (afterSave) {
        afterSave(saved)
      }
    },
    [afterSave, form],
  )

  if (form.loading) {
    return <p className="page-status">Loading…</p>
  }

  if (form.error) {
    return <p className="page-status page-status--error">{form.error}</p>
  }

  return (
    <ModelFormContext.Provider value={form}>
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
  children,
}: ModelFormPageProps) {
  if (children) {
    return (
      <ModelFormShell page={page} afterSave={afterSave} stayOnPage={stayOnPage}>
        {children}
      </ModelFormShell>
    )
  }

  const form = useModelForm(page)

  if (form.loading) {
    return <p className="page-status">Loading…</p>
  }

  if (form.error) {
    return <p className="page-status page-status--error">{form.error}</p>
  }

  return (
    <ModelFormContext.Provider value={form}>
      <ModelFormPageContent page={page} afterSave={afterSave} stayOnPage={stayOnPage} />
    </ModelFormContext.Provider>
  )
}
