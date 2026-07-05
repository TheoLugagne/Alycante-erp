import { useCallback, useEffect, useMemo, useState } from 'react'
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

interface ModelFormPageProps {
  page: PageDefinition
  afterSave?: (saved: ModelRecord) => void
}

function editableFieldNames(
  fieldNames: string[],
  fieldsByName: Map<string, FieldMeta>,
): string[] {
  return fieldNames.filter((fieldName) => !fieldsByName.get(fieldName)?.readonly)
}

export function ModelFormPage({ page, afterSave }: ModelFormPageProps) {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()

  const isCreate = isCreateFormPage(page.path, id)
  const listPath = listPathForFormPage(page.path)
  const detailPath = detailPathForFormPage(page.path)
  const listApiRoute = listApiRouteForPage(page.api_route, page.api_prefix)

  const configuredFields = page.fields ?? []
  const { fieldsByName, loading: fieldsLoading, error: fieldsError } = useModelFields(page.model)

  const [sourceRecord, setSourceRecord] = useState<ModelRecord | null>(isCreate ? {} : null)
  const [values, setValues] = useState<ModelRecord>({})
  const [loading, setLoading] = useState(!isCreate)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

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

    if (!id) {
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
      const response = await fetch(apiRouteForRecord(page.api_route, id))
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
  }, [id, isCreate, page.api_route])

  useEffect(() => {
    void fetchRecord()
  }, [fetchRecord])

  const handleFieldChange = useCallback((fieldName: string, nextValue: unknown) => {
    setValues((current) => ({ ...current, [fieldName]: nextValue }))
  }, [])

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
    if (isCreate) {
      if (!listApiRoute) {
        setError('No list API route configured for create.')
        return
      }
    } else if (!id || !page.api_route) {
      setError('No API route configured for this page.')
      return
    }

    setSaving(true)
    setError(null)

    const payload = serializeRecordPayload(values, editableColumns, fieldsByName)

    try {
      const response = await fetch(
        isCreate ? listApiRoute! : apiRouteForRecord(page.api_route!, id!),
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
      if (afterSave) {
        afterSave(saved)
        return
      }
      const recordId = saved.id ?? id
      if (recordId != null) {
        navigate(detailUrlForRecord(detailPath, recordId))
      } else {
        navigate(listPath)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save record.')
    } finally {
      setSaving(false)
    }
  }, [
    afterSave,
    detailPath,
    editableColumns,
    fieldsByName,
    id,
    isCreate,
    listApiRoute,
    listPath,
    navigate,
    page.api_route,
    values,
  ])

  const pageLoading = loading || fieldsLoading
  const pageError = error ?? fieldsError

  return (
    <FormViewTemplate
      page={page}
      listPath={listPath}
      loading={pageLoading}
      error={pageError}
      saving={saving}
      onSave={() => void handleSave()}
      onCancel={handleCancel}
    >
      {editableColumns.map((fieldName) => (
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
              onChange={(nextValue) => handleFieldChange(fieldName, nextValue)}
            />
          </div>
        </div>
      ))}
    </FormViewTemplate>
  )
}
