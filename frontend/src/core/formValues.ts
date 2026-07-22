import { parseRelationalRef, parseX2ManyValue } from './fields/parseValues'
import type { FieldMeta, ModelFormTriggers } from './fields/types'
import { t } from '@/i18n/translate'
import type { ModelRecord, PageDefinition } from './types'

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
