import { isX2ManyValue, parseRelationalRef, parseX2ManyValue } from './fields/parseValues'
import {
  buildX2ManyValueFromRecords,
  isNewX2ManyRecordId,
  mergePreservedX2ManyRecord,
  recordsFromX2ManyValue,
} from './fields/relational/x2manyRecordUtils'
import type { RelationalRef } from './fields/types'
import type { FieldMeta, ModelFormTriggers } from './fields/types'
import { t } from '@/i18n/translate'
import type { ModelRecord, PageDefinition } from './types'

export interface PickerReturnTarget {
  /** Top-level form field, or x2many field name when picking inside a row. */
  fieldName: string
  /** Many2one field on the x2many row (e.g. milestone_id on task_ids). */
  nestedFieldName?: string
  /** Row id inside the x2many value (including temporary negative ids). */
  x2ManyRecordId?: number
}

export interface PickerReturnState {
  returnTo: string
  pickerReturn: PickerReturnTarget
  parentFormDraft: ModelRecord
}

/** Router state when opening full-page create from a picker (modal extend or direct navigate). */
export interface PickerCreateNavigationState extends PickerReturnState {
  initialValues?: ModelRecord
}

export interface PickerSelection extends PickerReturnTarget {
  value: RelationalRef | null
}

export interface PickerRestoreState {
  parentFormDraft: ModelRecord
  pickerSelection?: PickerSelection
}

export function isPickerRestoreState(state: unknown): state is PickerRestoreState {
  if (!state || typeof state !== 'object') {
    return false
  }
  const record = state as Record<string, unknown>
  return record.parentFormDraft != null && record.returnTo == null
}

export function isPickerReturnState(state: unknown): state is PickerReturnState {
  if (!state || typeof state !== 'object') {
    return false
  }
  const record = state as Record<string, unknown>
  return typeof record.returnTo === 'string' && record.parentFormDraft != null
}

let pendingPickerRestore: { path: string; state: PickerRestoreState } | null = null

function applyPickerSelectionToDraft(draft: ModelRecord, selection: PickerSelection): ModelRecord {
  const { fieldName, nestedFieldName, x2ManyRecordId, value } = selection

  if (
    nestedFieldName != null &&
    nestedFieldName !== '' &&
    x2ManyRecordId != null &&
    fieldName !== ''
  ) {
    return applyX2ManyRowFieldChange(draft, fieldName, x2ManyRecordId, nestedFieldName, value)
  }

  if (fieldName !== '') {
    return { ...draft, [fieldName]: value }
  }

  return draft
}

/** Update one field on an x2many row (all nested edit paths should use this). */
export function applyX2ManyRowFieldChange(
  draft: ModelRecord,
  x2ManyFieldName: string,
  recordId: number,
  columnName: string,
  value: unknown,
): ModelRecord {
  const x2Many = parseX2ManyValue(draft[x2ManyFieldName])
  if (!x2Many) {
    return draft
  }

  const records = recordsFromX2ManyValue(x2Many)
  const hasRow = records.some((record) => record.id === recordId)
  const nextRecords = hasRow
    ? records.map((record) =>
        record.id === recordId ? { ...record, [columnName]: value } : record,
      )
    : [...records, { id: recordId, [columnName]: value }]

  return {
    ...draft,
    [x2ManyFieldName]: buildX2ManyValueFromRecords(nextRecords),
  }
}

/** Snapshot x2many field values at load/save for nested row diff baselines. */
export function snapshotNestedX2ManyBaselines(
  record: ModelRecord,
  fieldNames: string[],
  fieldsByName: Map<string, FieldMeta>,
): ModelRecord {
  const snapshot: ModelRecord = {}
  for (const fieldName of fieldNames) {
    const field = fieldsByName.get(fieldName)
    if (field?.type === 'one2many' || field?.type === 'many2many') {
      snapshot[fieldName] = record[fieldName]
    }
  }
  return snapshot
}

/** Merge frozen x2many baselines into the server record used for nested save diffs. */
export function mergeNestedSaveBaseline(
  sourceRecord: ModelRecord | null,
  nestedBaseline: ModelRecord,
): ModelRecord | null {
  if (!sourceRecord) {
    return null
  }
  return { ...sourceRecord, ...nestedBaseline }
}

export function mergePickerRestoreDraft(state: PickerRestoreState): ModelRecord {
  const selection = state.pickerSelection
  if (!selection) {
    return state.parentFormDraft
  }
  return applyPickerSelectionToDraft(state.parentFormDraft, selection)
}

/** Server baseline for save diffs — parent draft before the picker selection. */
export function pickerRestoreBaseline(state: PickerRestoreState): ModelRecord {
  return state.parentFormDraft
}

export function applyPickerSelection(
  draft: ModelRecord,
  target: PickerReturnTarget,
  value: RelationalRef | null,
): ModelRecord {
  if (target.fieldName === '') {
    return draft
  }
  return applyPickerSelectionToDraft(draft, { ...target, value })
}

export function parentValuesAsMany2One(parentValues: ModelRecord | undefined): RelationalRef | null {
  if (parentValues == null) {
    return null
  }
  const parentId = Number(parentValues.id)
  if (Number.isNaN(parentId) || parentId <= 0) {
    return null
  }
  const displayName =
    typeof parentValues.display_name === 'string' && parentValues.display_name.trim()
      ? parentValues.display_name
      : typeof parentValues.name === 'string' && parentValues.name.trim()
        ? parentValues.name
        : `#${parentId}`
  return { id: parentId, display_name: displayName }
}

/** Merge parent form values with a nested x2many row for domain `{ ref }` resolution. */
export function mergeNestedDomainContext(
  parentValues: ModelRecord | undefined,
  row: ModelRecord,
  inverseFieldName?: string,
): ModelRecord {
  const context: ModelRecord = { ...parentValues, ...row }
  if (!inverseFieldName || (context[inverseFieldName] != null && context[inverseFieldName] !== '')) {
    return context
  }
  const inverseValue = parentValuesAsMany2One(parentValues)
  if (!inverseValue) {
    return context
  }
  return { ...context, [inverseFieldName]: inverseValue }
}

/** Pre-fill related create forms opened from a parent form (e.g. milestone.project_id). */
export function resolveRelationalCreateInitialValues(
  relatedModel: string,
  parentModel: string | null | undefined,
  parentValues: ModelRecord,
): ModelRecord | undefined {
  if (relatedModel !== 'project.milestone' || parentModel !== 'project.project') {
    return undefined
  }

  const projectRef = parentValuesAsMany2One(parentValues)
  if (!projectRef) {
    return undefined
  }

  return { project_id: projectRef }
}

function currentPath(pathname: string, search: string): string {
  return `${pathname}${search}`
}

/** Read restore payload from router state or a pending stash (survives Strict Mode remounts). */
export function resolvePickerRestoreState(
  pathname: string,
  search: string,
  state: unknown,
): PickerRestoreState | null {
  const path = currentPath(pathname, search)
  if (isPickerRestoreState(state)) {
    pendingPickerRestore = { path, state }
    return state
  }
  if (pendingPickerRestore?.path === path) {
    return pendingPickerRestore.state
  }
  return null
}

export function clearPendingPickerRestore(pathname?: string, search = ''): void {
  if (pathname == null) {
    pendingPickerRestore = null
    return
  }
  const path = currentPath(pathname, search)
  if (pendingPickerRestore?.path === path) {
    pendingPickerRestore = null
  }
}

export function savedRecordToRelationalRef(
  record: ModelRecord,
  page: PageDefinition,
): RelationalRef {
  const id = Number(record.id)
  if (Number.isNaN(id)) {
    throw new Error('Saved record has no id')
  }

  if (typeof record.display_name === 'string' && record.display_name.trim()) {
    return { id, display_name: record.display_name }
  }

  if (typeof record.name === 'string' && record.name.trim()) {
    return { id, display_name: record.name }
  }

  const columns = page.fields ?? []
  for (const column of columns) {
    const value = record[column]
    if (typeof value === 'string' && value.trim()) {
      return { id, display_name: value }
    }
    const ref = parseRelationalRef(value)
    if (ref) {
      return ref
    }
  }

  return { id, display_name: `#${id}` }
}

export interface ValidateFormRecordOptions {
  isCreate?: boolean
}

export interface FormUpdateError {
  fieldName: string
  message: string
}

export type ApplyFormUpdatesResult =
  | { values: ModelRecord; error?: undefined }
  | { values?: undefined; error: FormUpdateError }

export interface ParsedFieldErrorMessage {
  fieldName?: string
  message: string
}

export function listPathForFormPage(pagePath: string): string {
  return pagePath.replace(/\/new$/, '').replace(/\/:[^/]+(\/edit)?$/, '')
}

export function detailPathForFormPage(pagePath: string): string {
  return `${listPathForFormPage(pagePath)}/:id`
}

export function isCreateFormPage(pagePath: string, recordId: string | undefined): boolean {
  return pagePath.endsWith('/new') || recordId === 'new'
}

export function createPathForListPage(
  listPage: PageDefinition,
  createPathFromRegistry: string | undefined,
): string | undefined {
  if (createPathFromRegistry) {
    return createPathFromRegistry
  }
  if (!listPage.model || !listPage.path) {
    return undefined
  }
  return `${listPage.path}/new`
}

export function listApiRouteForPage(
  apiRoute: string | undefined,
  apiPrefix: string | undefined,
): string | null {
  if (apiPrefix) {
    return `/api/${apiPrefix}/`
  }
  if (apiRoute) {
    return apiRoute.replace(/<id>\/?$/, '')
  }
  return null
}

export function unlinkApiRouteForPage(
  apiRoute: string | undefined,
  apiPrefix: string | undefined,
): string | null {
  if (apiPrefix) {
    return `/api/${apiPrefix}/unlink/`
  }
  const listRoute = listApiRouteForPage(apiRoute, undefined)
  if (listRoute) {
    return `${listRoute}unlink/`
  }
  return null
}

export function detailApiRouteForPage(page: PageDefinition): string | null {
  if (page.type === 'form' && page.api_route) {
    return page.api_route
  }
  if (page.api_prefix) {
    return `/api/${page.api_prefix}/<id>/`
  }
  if (page.api_route?.includes('<id>')) {
    return page.api_route
  }
  return null
}

export function pickFormValues(record: ModelRecord, fieldNames: string[]): ModelRecord {
  const values: ModelRecord = {}
  for (const fieldName of fieldNames) {
    values[fieldName] = record[fieldName]
  }
  return values
}

export function mergeSavedFormRecord(
  saved: ModelRecord,
  working: ModelRecord,
  fieldNames: string[],
  fieldsByName: Map<string, FieldMeta>,
): ModelRecord {
  const merged: ModelRecord = { ...saved }

  for (const fieldName of fieldNames) {
    const field = fieldsByName.get(fieldName)
    if (!field || (field.type !== 'one2many' && field.type !== 'many2many')) {
      continue
    }

    const workingValue = parseX2ManyValue(working[fieldName])
    if (!workingValue?.records?.length) {
      continue
    }

    const savedValue = parseX2ManyValue(saved[fieldName])
    const savedById = new Map((savedValue?.records ?? []).map((record) => [record.id, record]))

    const records = workingValue.records.map((record) => {
      const savedRecord = savedById.get(record.id)
      return savedRecord ? mergePreservedX2ManyRecord(record, savedRecord) : record
    })

    merged[fieldName] = buildX2ManyValueFromRecords(records)
  }

  return merged
}

function isComputedField(field: FieldMeta): boolean {
  return Boolean(field.compute)
}

function serializeFieldValue(field: FieldMeta, value: unknown): unknown {
  switch (field.type) {
    case 'boolean':
      return value === true
    case 'integer': {
      if (value == null || value === '') {
        return null
      }
      const number = Number(value)
      return Number.isNaN(number) ? null : Math.trunc(number)
    }
    case 'float': {
      if (value == null || value === '') {
        return null
      }
      const number = Number(value)
      return Number.isNaN(number) ? null : number
    }
    case 'many2one':
    case 'one2one': {
      const ref = parseRelationalRef(value)
      return ref?.id ?? null
    }
    case 'one2many':
    case 'many2many': {
      const x2Many = parseX2ManyValue(value)
      if (!x2Many) {
        return undefined
      }
      return [...x2Many.ids].filter((id) => id > 0).sort((left, right) => left - right)
    }
    default:
      if (value == null || value === '') {
        return field.required ? '' : null
      }
      return value
  }
}

export function serializeFieldForApi(field: FieldMeta, value: unknown): unknown {
  if (field.readonly) {
    return undefined
  }
  return serializeFieldValue(field, value)
}

export function fieldTriggersOnchange(
  fieldName: string,
  formTriggers: ModelFormTriggers,
): boolean {
  return (
    formTriggers.onchange.includes(fieldName) || formTriggers.compute.includes(fieldName)
  )
}

export function serializeOnchangePayload(
  values: ModelRecord,
  fieldNames: string[],
  fieldsByName: Map<string, FieldMeta>,
): ModelRecord {
  const payload: ModelRecord = {}
  for (const fieldName of fieldNames) {
    const field = fieldsByName.get(fieldName)
    if (!field) {
      if (values[fieldName] !== undefined) {
        payload[fieldName] = values[fieldName]
      }
      continue
    }
    if (field.type === 'one2many' || field.type === 'many2many') {
      continue
    }
    const serialized = serializeFieldValue(field, values[fieldName])
    if (serialized !== undefined) {
      payload[fieldName] = serialized
    }
  }
  return payload
}

function canonicalNestedRecordValue(value: unknown): unknown {
  if (isX2ManyValue(value) || Array.isArray(value)) {
    const parsed = parseX2ManyValue(value)
    return [...(parsed?.ids ?? [])].filter((id) => id > 0).sort((left, right) => left - right)
  }
  if (value != null && typeof value === 'object') {
    const ref = parseRelationalRef(value)
    if (ref) {
      return ref.id
    }
  }
  return value
}

function canonicalNestedRecord(record: ModelRecord): Record<string, unknown> {
  const canonical: Record<string, unknown> = { id: record.id }
  for (const [key, value] of Object.entries(record)) {
    if (key === 'id' || key === 'display_name') {
      continue
    }
    canonical[key] = canonicalNestedRecordValue(value)
  }
  return canonical
}

function canonicalOne2ManyRecords(value: unknown): unknown {
  return recordsFromX2ManyValue(parseX2ManyValue(value))
    .map((record) => canonicalNestedRecord(record))
    .sort((left, right) => Number(left.id) - Number(right.id))
}

function hasNestedOne2ManyContentChanges(
  values: ModelRecord,
  sourceRecord: ModelRecord | null,
  editableColumns: string[],
  fieldsByName: Map<string, FieldMeta>,
): boolean {
  for (const fieldName of editableColumns) {
    const field = fieldsByName.get(fieldName)
    if (field?.type !== 'one2many') {
      continue
    }
    const currentRecords = recordsFromX2ManyValue(parseX2ManyValue(values[fieldName]))
    if (currentRecords.some((record) => isNewX2ManyRecordId(record.id))) {
      return true
    }
    if (
      JSON.stringify(canonicalOne2ManyRecords(values[fieldName])) !==
      JSON.stringify(canonicalOne2ManyRecords(sourceRecord?.[fieldName]))
    ) {
      return true
    }
  }
  return false
}

export function isFormChanged(
  values: ModelRecord,
  sourceRecord: ModelRecord | null,
  editableColumns: string[],
  columns: string[],
  fieldsByName: Map<string, FieldMeta>,
  isCreate: boolean,
): boolean {
  const current = serializeRecordPayload(values, editableColumns, fieldsByName)
  if (isCreate) {
    return JSON.stringify(current) !== '{}'
  }
  if (!sourceRecord) {
    return false
  }
  const baseline = serializeRecordPayload(
    pickFormValues(sourceRecord, columns),
    editableColumns,
    fieldsByName,
  )
  if (JSON.stringify(current) !== JSON.stringify(baseline)) {
    return true
  }
  return hasNestedOne2ManyContentChanges(values, sourceRecord, editableColumns, fieldsByName)
}

export function serializeRecordPayload(
  values: ModelRecord,
  fieldNames: string[],
  fieldsByName: Map<string, FieldMeta>,
): ModelRecord {
  const payload: ModelRecord = {}
  for (const fieldName of fieldNames) {
    const field = fieldsByName.get(fieldName)
    if (!field) {
      if (values[fieldName] !== undefined) {
        payload[fieldName] = values[fieldName]
      }
      continue
    }
    const serialized = serializeFieldForApi(field, values[fieldName])
    if (serialized !== undefined) {
      payload[fieldName] = serialized
    }
  }
  return payload
}

function requiredFieldMessage(field: FieldMeta): string {
  return t('validation.required', { field: field.string || field.name })
}

function isEmptyFormValue(field: FieldMeta, value: unknown): boolean {
  switch (field.type) {
    case 'boolean':
      return value === null || value === undefined
    case 'many2one':
    case 'one2one':
      return parseRelationalRef(value) === null
    case 'integer':
    case 'float':
    case 'date':
    case 'datetime':
    case 'time':
      return value === null || value === undefined || value === ''
    case 'one2many':
    case 'many2many':
      return false
    default:
      if (value === null || value === undefined || value === '') {
        return true
      }
      return typeof value === 'string' && !value.trim()
  }
}

function normalizeFormValue(field: FieldMeta | undefined, value: unknown): unknown {
  if (value === undefined) {
    return null
  }
  if (!field) {
    return value
  }

  switch (field.type) {
    case 'boolean':
      if (value === null || value === undefined) {
        return null
      }
      return value === true
    case 'integer': {
      if (value === null || value === '') {
        return null
      }
      const number = Number(value)
      return Number.isNaN(number) ? null : Math.trunc(number)
    }
    case 'float': {
      if (value === null || value === '') {
        return null
      }
      const number = Number(value)
      return Number.isNaN(number) ? null : number
    }
    case 'many2one':
    case 'one2one': {
      const ref = parseRelationalRef(value)
      return ref?.id ?? null
    }
    case 'one2many':
    case 'many2many': {
      const x2Many = parseX2ManyValue(value)
      if (!x2Many) {
        return null
      }
      return [...x2Many.ids].filter((id) => id > 0).sort((left, right) => left - right)
    }
    default:
      if (value === null || value === '') {
        return null
      }
      if (typeof value === 'string') {
        const trimmed = value.trim()
        return trimmed === '' ? null : trimmed
      }
      return value
  }
}

function formValuesEqual(
  field: FieldMeta | undefined,
  left: unknown,
  right: unknown,
): boolean {
  const normalizedLeft = normalizeFormValue(field, left)
  const normalizedRight = normalizeFormValue(field, right)

  if (Array.isArray(normalizedLeft) && Array.isArray(normalizedRight)) {
    return (
      normalizedLeft.length === normalizedRight.length &&
      normalizedLeft.every((value, index) => value === normalizedRight[index])
    )
  }

  return normalizedLeft === normalizedRight
}

export function validateFormRecord(
  values: ModelRecord,
  fieldNames: string[],
  fieldsByName: Map<string, FieldMeta>,
  options: ValidateFormRecordOptions = {},
): Record<string, string> {
  const errors: Record<string, string> = {}
  const isCreate = options.isCreate ?? false

  for (const fieldName of fieldNames) {
    const field = fieldsByName.get(fieldName)
    if (!field || field.readonly || !field.required) {
      continue
    }

    if (field.password && !isCreate && isEmptyFormValue(field, values[fieldName])) {
      continue
    }

    if (isEmptyFormValue(field, values[fieldName])) {
      errors[fieldName] = requiredFieldMessage(field)
    }
  }

  return errors
}

export function applyFormUpdates(
  current: ModelRecord,
  updates: ModelRecord,
  fieldsByName: Map<string, FieldMeta>,
): ApplyFormUpdatesResult {
  const next: ModelRecord = { ...current }

  for (const [fieldName, updateValue] of Object.entries(updates)) {
    const field = fieldsByName.get(fieldName)
    if (field?.readonly && !isComputedField(field)) {
      const currentValue = current[fieldName]
      if (!formValuesEqual(field, currentValue, updateValue)) {
        return {
          error: {
            fieldName,
            message: t('validation.readonlyOnchange', { field: fieldName }),
          },
        }
      }
    }
    next[fieldName] = updateValue
  }

  return { values: next }
}

export function parseFieldErrorMessage(
  error: string,
  fieldsByName?: Map<string, FieldMeta>,
): ParsedFieldErrorMessage {
  const message = error.trim()
  if (!message) {
    return { message: error }
  }

  const readonlyMatch = message.match(/^Cannot update readonly field '([^']+)' via onchange\.$/)
  if (readonlyMatch) {
    const fieldName = readonlyMatch[1]
    if (!fieldsByName || fieldsByName.has(fieldName)) {
      return { fieldName, message: t('validation.readonlyOnchange', { field: fieldName }) }
    }
    return { message }
  }

  const requiredSuffixes = [' is required.', ' est obligatoire.']
  for (const requiredSuffix of requiredSuffixes) {
    if (!message.endsWith(requiredSuffix)) {
      continue
    }
    const prefix = message.slice(0, -requiredSuffix.length)
    if (fieldsByName) {
      for (const [fieldName, field] of fieldsByName) {
        const label = field.string || fieldName
        if (prefix === fieldName || prefix === label) {
          return { fieldName, message }
        }
      }
      return { message }
    }
    return { fieldName: prefix, message }
  }

  return { message }
}
