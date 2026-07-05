import { parseRelationalRef } from './fields/parseValues'
import type { FieldMeta } from './fields/types'
import type { ModelRecord } from './types'

export function listPathForFormPage(pagePath: string): string {
  return pagePath.replace(/\/new$/, '').replace(/\/:[^/]+(\/edit)?$/, '')
}

export function detailPathForFormPage(pagePath: string): string {
  return `${listPathForFormPage(pagePath)}/:id`
}

export function isCreateFormPage(pagePath: string, recordId: string | undefined): boolean {
  return pagePath.endsWith('/new') || recordId === 'new'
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

export function pickFormValues(record: ModelRecord, fieldNames: string[]): ModelRecord {
  const values: ModelRecord = {}
  for (const fieldName of fieldNames) {
    values[fieldName] = record[fieldName]
  }
  return values
}

export function serializeFieldForApi(field: FieldMeta, value: unknown): unknown {
  if (field.readonly) {
    return undefined
  }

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
    case 'many2many':
      return undefined
    default:
      if (value == null || value === '') {
        return field.required ? '' : null
      }
      return value
  }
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
