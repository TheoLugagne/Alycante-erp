import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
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
  isFormChanged,
  pickFormValues,
  savedRecordToRelationalRef,
  serializeOnchangePayload,
  serializeRecordPayload,
  validateFormRecord,
  clearPendingPickerRestore,
  isPickerRestoreState,
  isPickerReturnState,
  mergePickerRestoreDraft,
  mergeNestedSaveBaseline,
  mergeSavedFormRecord,
  pickerRestoreBaseline,
  resolvePickerRestoreState,
  snapshotNestedX2ManyBaselines,
  type PickerRestoreState,
} from './formValues'
import { saveNestedX2ManyRecords } from './x2manySave'
import { layoutFormRegions, type FormTabRegion, type LaidOutFormField } from './formLayout'
import { detailUrlForRecord } from './PagePathsContext'
import { FormViewTemplate } from './templates'
import { useOptionalAuth } from './AuthContext'
import type { FormTab, ModelRecord, PageDefinition } from './types'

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

function defaultOwnerRef(
  user: { id: number; name: string; email: string } | null,
): { id: number; display_name: string } | null {
  if (!user) {
    return null
  }
  const displayName = (user.name ?? '').trim() || user.email
  return { id: user.id, display_name: displayName }
}

function withDefaultUserId(
  record: ModelRecord,
  user: { id: number; name: string; email: string } | null,
): ModelRecord {
  const owner = defaultOwnerRef(user)
  if (!owner || relationalId(record.user_id) != null) {
    return record
  }
  return { ...record, user_id: owner }
}

function relationalId(value: unknown): number | null {
  if (value == null || value === false) {
    return null
  }
  if (typeof value === 'number' && Number.isFinite(value)) {
    return value
  }
  if (typeof value === 'string' && value !== '') {
    const parsed = Number.parseInt(value, 10)
    return Number.isNaN(parsed) ? null : parsed
  }
  if (typeof value === 'object' && value !== null && 'id' in value) {
    return relationalId((value as { id: unknown }).id)
  }
  return null
}

function recordIsOwned(
  values: ModelRecord,
  user: { id: number; group_ids?: number[] } | null,
): boolean {
  if (!user) {
    return false
  }
  if (relationalId(values.user_id) === user.id) {
    return true
  }
  const groupId = relationalId(values.group_id)
  return groupId != null && (user.group_ids ?? []).includes(groupId)
}

interface ModelFormContextValue {
  page: PageDefinition
  values: ModelRecord
  fieldsByName: Map<string, FieldMeta>
  loading: boolean
  saving: boolean
  isFormChanged: boolean
  loadError: string | null
  error: string | null
  fieldErrors: Record<string, string>
  getDraftValues: () => ModelRecord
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
  initialValues?: ModelRecord,
): ModelFormContextValue {
  const { id: routeRecordId } = useParams<{ id: string }>()
  const recordId =
    recordIdOverride != null ? String(recordIdOverride) : routeRecordId
  const location = useLocation()
  const navigate = useNavigate()
  const isCreate = isCreateFormPage(page.path, recordId)
  const currentUser = useOptionalAuth()?.user ?? null
  const listApiRoute = listApiRouteForPage(page.api_route, page.api_prefix)
  const locationInitialValues = useMemo(
    () => (location.state as { initialValues?: ModelRecord } | null)?.initialValues,
    [location.state],
  )
  const createInitialValues = initialValues ?? locationInitialValues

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

  const initialPickerRestore = resolvePickerRestoreState(
    location.pathname,
    location.search,
    location.state,
  )
  const hadInitialPickerRestore = initialPickerRestore != null
  const initialColumns =
    configuredFields.length > 0 ? configuredFields : [...fieldsByName.keys()].filter((name) => name !== 'id')

  const [sourceRecord, setSourceRecord] = useState<ModelRecord | null>(() => {
    if (initialPickerRestore) {
      return pickerRestoreBaseline(initialPickerRestore)
    }
    if (isCreate) {
      return withDefaultUserId(createInitialValues ?? EMPTY_MODEL_RECORD, currentUser)
    }
    return null
  })
  const [values, setValues] = useState<ModelRecord>(() => {
    if (initialPickerRestore) {
      return pickFormValues(mergePickerRestoreDraft(initialPickerRestore), initialColumns)
    }
    if (isCreate) {
      return pickFormValues(
        withDefaultUserId(createInitialValues ?? EMPTY_MODEL_RECORD, currentUser),
        initialColumns,
      )
    }
    return {}
  })
  const [loading, setLoading] = useState(!isCreate && !hadInitialPickerRestore)
  const [saving, setSaving] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const valuesRef = useRef<ModelRecord>({})
  const nestedBaselineRef = useRef<ModelRecord>({})
  const onchangeTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const onchangeSeqRef = useRef(0)
  const pickerRestoreAppliedRef = useRef(hadInitialPickerRestore)

  const snapshotNestedBaselines = useCallback(
    (record: ModelRecord) => snapshotNestedX2ManyBaselines(record, columns, fieldsByName),
    [columns, fieldsByName],
  )

  const applyLoadedRecord = useCallback(
    (record: ModelRecord, options: { syncValues?: boolean } = {}) => {
      const { syncValues = true } = options
      setSourceRecord(record)
      if (!syncValues) {
        nestedBaselineRef.current = snapshotNestedBaselines(record)
        return
      }
      const picked = pickFormValues(record, columns)
      valuesRef.current = picked
      setValues(picked)
      nestedBaselineRef.current = snapshotNestedBaselines(picked)
    },
    [columns, snapshotNestedBaselines],
  )

  const getDraftValues = useCallback(() => valuesRef.current, [])

  useEffect(() => {
    valuesRef.current = values
  }, [values])

  useEffect(() => {
    if (hadInitialPickerRestore && initialPickerRestore) {
      nestedBaselineRef.current = snapshotNestedBaselines(
        pickFormValues(pickerRestoreBaseline(initialPickerRestore), columns),
      )
    }
  }, [columns, hadInitialPickerRestore, initialPickerRestore, snapshotNestedBaselines])

  useEffect(() => {
    return () => {
      if (onchangeTimeoutRef.current) {
        clearTimeout(onchangeTimeoutRef.current)
      }
      onchangeSeqRef.current += 1
    }
  }, [])

  const fetchRecord = useCallback(async () => {
    if (pickerRestoreAppliedRef.current) {
      if (isPickerRestoreState(location.state)) {
        navigate(`${location.pathname}${location.search}`, { replace: true, state: {} })
      }
      return
    }

    const restoreState = resolvePickerRestoreState(
      location.pathname,
      location.search,
      location.state,
    )
    if (restoreState) {
      pickerRestoreAppliedRef.current = true
      const baseline = pickerRestoreBaseline(restoreState)
      const working = pickFormValues(mergePickerRestoreDraft(restoreState), columns)
      applyLoadedRecord(baseline)
      valuesRef.current = working
      setValues(working)
      nestedBaselineRef.current = snapshotNestedBaselines(pickFormValues(baseline, columns))
      setLoading(false)
      setLoadError(null)
      navigate(`${location.pathname}${location.search}`, { replace: true, state: {} })
      return
    }

    clearPendingPickerRestore(location.pathname, location.search)

    if (isCreate) {
      applyLoadedRecord(
        withDefaultUserId(createInitialValues ?? EMPTY_MODEL_RECORD, currentUser),
      )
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
      applyLoadedRecord(data)
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : t('errors.failedLoadRecord'))
    } finally {
      setLoading(false)
    }
  }, [
    createInitialValues,
    currentUser,
    isCreate,
    applyLoadedRecord,
    location.pathname,
    location.search,
    location.state,
    navigate,
    page.api_route,
    recordId,
  ])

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

    if (
      !isCreate &&
      !isFormChanged(
        valuesRef.current,
        sourceRecord,
        editableColumns,
        columns,
        fieldsByName,
        isCreate,
      )
    ) {
      return null
    }

    const validationErrors = validateFormRecord(valuesRef.current, editableColumns, fieldsByName, {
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

    const nestedSaveBaseline = mergeNestedSaveBaseline(sourceRecord, nestedBaselineRef.current)
    let workingValues = valuesRef.current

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
          nestedSaveBaseline,
          fieldsByName,
          editableColumns,
          {
            parentModelName: page.model,
            parentRecordId: Number.isNaN(parentId) ? undefined : parentId,
          },
        )

        const linkPayload = serializeRecordPayload(workingValues, editableColumns, fieldsByName)
        const initialPayload = serializeRecordPayload(valuesRef.current, editableColumns, fieldsByName)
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
          const merged = mergeSavedFormRecord(saved, workingValues, columns, fieldsByName)
          applyLoadedRecord(merged)
          setFormError(null)
          setFieldErrors({})
          return merged
        }

        const merged = mergeSavedFormRecord(created, workingValues, columns, fieldsByName)
        applyLoadedRecord(merged)
        setFormError(null)
        setFieldErrors({})
        return merged
      }

      workingValues = await saveNestedX2ManyRecords(
        workingValues,
        nestedSaveBaseline,
        fieldsByName,
        editableColumns,
        {
          parentModelName: page.model,
          parentRecordId: parseRecordId(recordId),
          defaultUserId: currentUser?.id,
        },
      )

      const payload = serializeRecordPayload(workingValues, editableColumns, fieldsByName)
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
      const merged = mergeSavedFormRecord(saved, workingValues, columns, fieldsByName)
      applyLoadedRecord(merged)
      setFormError(null)
      setFieldErrors({})
      return merged
    } catch (err) {
      setFormError(
        err instanceof Error
          ? err.message
          : isCreate
            ? t('errors.failedSaveRelated')
            : t('errors.failedSaveRecord'),
      )
      return null
    } finally {
      setSaving(false)
    }
  }, [
    applyLoadedRecord,
    columns,
    currentUser,
    editableColumns,
    fieldsByName,
    isCreate,
    listApiRoute,
    page.api_route,
    page.model,
    recordId,
    sourceRecord,
  ])

  const pageLoading = loading || fieldsLoading
  const pageLoadError = loadError ?? fieldsError
  const formChanged = isFormChanged(values, sourceRecord, editableColumns, columns, fieldsByName, isCreate)

  return useMemo(
    () => ({
      page,
      values,
      fieldsByName,
      loading: pageLoading,
      saving,
      isFormChanged: formChanged,
      loadError: pageLoadError,
      error: formError,
      fieldErrors,
      getDraftValues,
      setFieldValue,
      save,
    }),
    [
      page,
      values,
      fieldsByName,
      pageLoading,
      saving,
      formChanged,
      pageLoadError,
      formError,
      fieldErrors,
      getDraftValues,
      setFieldValue,
      save,
    ],
  )
}

export interface ModelFormFieldsProps {
  names?: readonly string[]
}

export function ModelFormFields({ names }: ModelFormFieldsProps) {
  const { page, fieldsByName } = useModelFormContext()
  const configuredFields = page.fields ?? []
  const columns = names
    ? [...names]
    : configuredFields.length > 0
      ? configuredFields
      : [...fieldsByName.keys()].filter((name) => name !== 'id')

  const specsByName = new Map((page.field_specs ?? []).map((spec) => [spec.name, spec]))
  const regions = layoutFormRegions(
    columns.map((fieldName) => {
      const spec = specsByName.get(fieldName)
      const field = fieldsByName.get(fieldName)
      return {
        name: fieldName,
        pos: spec?.pos,
        fieldType: field?.type,
        widget: spec?.widget,
        tab: spec?.tab,
        sequence: spec?.sequence,
      }
    }),
    page.tabs ?? [],
  )

  if (regions.tabs.length === 0) {
    return <FormFieldGrid laidOut={regions.header} />
  }

  return (
    <>
      {regions.header.length > 0 ? <FormFieldGrid laidOut={regions.header} /> : null}
      <FormTabBar tabs={page.tabs ?? []} regions={regions.tabs} />
    </>
  )
}

function FormFieldGrid({
  laidOut,
  id,
  labelledBy,
  panel = false,
}: {
  laidOut: readonly LaidOutFormField[]
  id?: string
  labelledBy?: string
  panel?: boolean
}) {
  const { page, values, fieldsByName, setFieldValue, fieldErrors } = useModelFormContext()

  return (
    <div
      className={panel ? 'model-form__fields model-form__tabpanel' : 'model-form__fields'}
      id={id}
      role={panel ? 'tabpanel' : undefined}
      aria-labelledby={labelledBy}
    >
      {laidOut.map((item) => {
        const fieldName = item.name
        const field = fieldsByName.get(fieldName)
        const fieldError = fieldErrors[fieldName]
        const errorId = `field-${fieldName}-error`
        const showRequiredMarker = field?.required && !field.readonly

        const rowClassName = [
          'model-form__row',
          `model-form__row--${item.column}`,
          field?.readonly && 'model-form__row--readonly',
        ]
          .filter(Boolean)
          .join(' ')

        const rowStyle = { '--form-row': item.row } as CSSProperties

        return (
          <div key={fieldName} className={rowClassName} style={rowStyle}>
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
    </div>
  )
}

function FormTabBar({
  tabs,
  regions,
}: {
  tabs: readonly FormTab[]
  regions: readonly FormTabRegion[]
}) {
  const labelById = new Map(tabs.map((tab) => [tab.id, tab.label]))
  const [selectedId, setSelectedId] = useState(regions[0]?.id)
  const activeId = regions.some((region) => region.id === selectedId)
    ? selectedId
    : regions[0]?.id
  const baseId = useId()
  const active = regions.find((region) => region.id === activeId)

  return (
    <div className="model-form__tabs">
      <div className="model-form__tablist" role="tablist">
        {regions.map((region) => {
          const selected = region.id === activeId
          const tabDomId = `${baseId}-tab-${region.id}`
          return (
            <button
              key={region.id}
              type="button"
              className={
                selected ? 'model-form__tab model-form__tab--selected' : 'model-form__tab'
              }
              role="tab"
              id={tabDomId}
              aria-selected={selected}
              aria-controls={`${baseId}-panel-${region.id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => setSelectedId(region.id)}
            >
              {labelById.get(region.id) ?? region.id}
            </button>
          )
        })}
      </div>
      {active ? (
        <FormFieldGrid
          laidOut={active.fields}
          id={`${baseId}-panel-${active.id}`}
          labelledBy={`${baseId}-tab-${active.id}`}
          panel
        />
      ) : null}
    </div>
  )
}

interface ModelFormSaveButtonProps {
  className?: string
}

export function ModelFormSaveButton({
  className,
}: ModelFormSaveButtonProps) {
  const { t } = useTranslation()
  const { saving, isFormChanged, save, afterSave } = useModelFormContext()
  const resolvedClassName =
    className ??
    (isFormChanged
      ? 'form-actions__btn form-actions__btn--primary'
      : 'form-actions__btn form-actions__btn--secondary')

  const handleClick = useCallback(async () => {
    const saved = await save()
    if (saved && afterSave) {
      afterSave(saved)
    }
  }, [afterSave, save])

  return (
    <button
      type="button"
      className={resolvedClassName}
      disabled={saving}
      onClick={() => void handleClick()}
    >
      {saving ? t('actions.saving') : t('actions.save')}
    </button>
  )
}

export interface ModelFormPageProps {
  page: PageDefinition
  afterSave?: (saved: ModelRecord) => void
  stayOnPage?: boolean
  recordIdOverride?: string | number
  initialValues?: ModelRecord
  children?: ReactNode
}

function ModelFormPageContent({
  page,
  afterSave,
  stayOnPage = false,
}: ModelFormPageProps) {
  const navigate = useNavigate()
  const location = useLocation()
  const { id } = useParams<{ id: string }>()
  const { saving, save, error, loading, values } = useModelFormContext()
  const user = useOptionalAuth()?.user ?? null
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState<string | null>(null)

  const listPath = listPathForFormPage(page.path)
  const detailPath = detailPathForFormPage(page.path)
  const isCreate = isCreateFormPage(page.path, id)
  const owned = !isCreate && recordIsOwned(values, user)
  const writeEnabled = isCreate ? page.create !== false : page.write !== false || owned
  const deleteEnabled = !isCreate && (page.delete !== false || owned)
  const detailApiRoute = detailApiRouteForPage(page)
  const pickerReturnState = isPickerReturnState(location.state) ? location.state : null
  const returnTo = pickerReturnState?.returnTo
  const parentFormDraft = pickerReturnState?.parentFormDraft
  const pickerReturn = pickerReturnState?.pickerReturn

  const handleCancel = useCallback(() => {
    if (returnTo && parentFormDraft != null) {
      navigate(returnTo, {
        replace: true,
        state: { parentFormDraft } satisfies PickerRestoreState,
      })
      return
    }
    navigate(listPath)
  }, [listPath, navigate, parentFormDraft, returnTo])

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
    }
    if (stayOnPage) {
      return
    }
    if (returnTo && parentFormDraft != null) {
      const restoreState: PickerRestoreState = { parentFormDraft }
      if (pickerReturn && pickerReturn.fieldName !== '') {
        restoreState.pickerSelection = {
          ...pickerReturn,
          value: savedRecordToRelationalRef(saved, page),
        }
      }
      navigate(returnTo, { replace: true, state: restoreState })
      return
    }
    const recordId = saved.id ?? id
    if (recordId != null) {
      navigate(detailUrlForRecord(detailPath, recordId))
    } else {
      navigate(listPath)
    }
  }, [
    afterSave,
    detailPath,
    id,
    listPath,
    navigate,
    page,
    parentFormDraft,
    pickerReturn,
    returnTo,
    save,
    stayOnPage,
  ])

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
      onSave={writeEnabled ? () => void handleSave() : undefined}
      onCancel={handleCancel}
    >
      <ModelFormFields />
    </FormViewTemplate>
  )
}

export function ModelFormShell({
  page,
  afterSave,
  recordIdOverride,
  initialValues,
  children,
}: ModelFormPageProps) {
  const { t } = useTranslation()
  const form = useModelForm(page, recordIdOverride, initialValues)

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
  initialValues,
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
        initialValues={initialValues}
      >
        {children}
      </ModelFormShell>
    )
  }

  const form = useModelForm(page, recordIdOverride, initialValues)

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
