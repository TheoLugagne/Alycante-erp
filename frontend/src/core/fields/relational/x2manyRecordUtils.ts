import type { FieldMeta, X2ManyRecord, X2ManyValue } from '../types'

export function isNewX2ManyRecordId(id: number): boolean {
  return id < 0
}

export function persistedX2ManyIds(ids: number[]): number[] {
  return ids.filter((id) => id > 0)
}

export function nextTempX2ManyRecordId(records: X2ManyRecord[]): number {
  const tempIds = records.filter((record) => isNewX2ManyRecordId(record.id)).map((record) => record.id)
  if (tempIds.length === 0) {
    return -1
  }
  return Math.min(...tempIds) - 1
}

export function defaultValueForField(field: FieldMeta): unknown {
  if (field.default !== undefined) {
    return field.default
  }
  switch (field.type) {
    case 'boolean':
      return false
    case 'integer':
    case 'float':
      return null
    case 'many2one':
    case 'one2one':
      return null
    default:
      return ''
  }
}

export function createEmptyX2ManyRecord(
  id: number,
  columns: string[],
  fieldsByName: Map<string, FieldMeta>,
): X2ManyRecord {
  const record: X2ManyRecord = { id }
  for (const column of columns) {
    const field = fieldsByName.get(column)
    record[column] = field ? defaultValueForField(field) : null
  }
  return record
}

export function buildX2ManyValueFromRecords(records: X2ManyRecord[]): X2ManyValue {
  const ids = persistedX2ManyIds(records.map((record) => record.id))
  return {
    ids,
    count: records.length,
    records,
  }
}

export function findInverseFieldName(
  comodelFields: Map<string, FieldMeta>,
  parentModelName: string | null | undefined,
): string | undefined {
  if (!parentModelName) {
    return undefined
  }
  for (const field of comodelFields.values()) {
    if (field.type === 'many2one' && field.related_model === parentModelName) {
      return field.name
    }
  }
  return undefined
}

export function draftRecordsFromValue(value: X2ManyValue | null): X2ManyRecord[] {
  return (value?.records ?? []).filter((record) => isNewX2ManyRecordId(record.id))
}
