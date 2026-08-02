import { parseRelationalRef, parseX2ManyValue } from '../parseValues'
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

/** Prefer embedded row edits from form state, enriched with fetched row data. */
export function recordsForX2ManyCellEdit(rows: X2ManyRecord[], value: unknown): X2ManyRecord[] {
  const parsed = parseX2ManyValue(value)
  const embeddedById = new Map((parsed?.records ?? []).map((record) => [record.id, record]))

  if (embeddedById.size === 0) {
    return rows
  }

  const mergedRows = rows.map((row) => ({
    ...row,
    ...embeddedById.get(row.id),
  }))

  const rowIds = new Set(rows.map((row) => row.id))
  for (const record of embeddedById.values()) {
    if (!rowIds.has(record.id)) {
      mergedRows.push(record)
    }
  }

  return mergedRows
}

/** Keep rich many2one display values when API responses only return ids. */
export function mergePreservedX2ManyRecord(
  previous: X2ManyRecord,
  saved: X2ManyRecord,
): X2ManyRecord {
  const merged: X2ManyRecord = { ...previous, ...saved, id: Number(saved.id) }

  for (const [key, previousValue] of Object.entries(previous)) {
    if (key === 'id') {
      continue
    }

    const previousRef = parseRelationalRef(previousValue)
    if (!previousRef) {
      continue
    }

    const savedValue = saved[key]
    if (savedValue == null || !(key in saved)) {
      merged[key] = previousValue
      continue
    }

    const savedRef = parseRelationalRef(savedValue)
    if (!savedRef || savedRef.id !== previousRef.id) {
      continue
    }

    if (
      previousRef.display_name &&
      (!savedRef.display_name || savedRef.display_name === `#${savedRef.id}`)
    ) {
      merged[key] = previousValue
    }
  }

  return merged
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

/** Row list from an x2many value, synthesizing stubs when only ids are present. */
export function recordsFromX2ManyValue(value: X2ManyValue | null | undefined): X2ManyRecord[] {
  if (!value) {
    return []
  }
  if (value.records?.length) {
    return [...value.records]
  }
  return value.ids.map((id) => ({ id, display_name: `#${id}` }))
}

/** Baseline row for save diffs; falls back to id stub when records were not embedded. */
export function resolveX2ManyBaselineRecord(
  baseline: X2ManyValue | null | undefined,
  recordId: number,
): X2ManyRecord | undefined {
  const fromRecords = baseline?.records?.find((record) => record.id === recordId)
  if (fromRecords) {
    return fromRecords
  }
  if (baseline?.ids.includes(recordId)) {
    return { id: recordId }
  }
  return undefined
}

/** Whether an existing comodel row was already linked before this edit session. */
export function isPersistedX2ManyRow(
  baseline: X2ManyValue | null | undefined,
  recordId: number,
): boolean {
  return resolveX2ManyBaselineRecord(baseline, recordId) != null
}
