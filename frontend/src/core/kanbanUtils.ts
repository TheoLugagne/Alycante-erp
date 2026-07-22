import { parseRelationalRef } from './fields/parseValues'
import type { FieldMeta } from './fields/types'
import type { ModelRecord } from './types'

export const KANBAN_NO_VALUE = '__kanban_no_value__'

export interface KanbanColumnDefinition {
  value: string | null
  label: string
}

export function normalizeGroupValue(value: unknown): string | null {
  if (value == null || value === false || value === '') {
    return null
  }
  const ref = parseRelationalRef(value)
  if (ref) {
    return String(ref.id)
  }
  return String(value)
}

function recordLabel(record: ModelRecord): string {
  for (const key of ['name', 'display_name']) {
    const value = record[key]
    if (typeof value === 'string' && value.trim()) {
      return value
    }
  }
  return `#${record.id}`
}

export function matchesKanbanDomain(record: ModelRecord, domain: unknown[] | undefined): boolean {
  if (!domain?.length) {
    return true
  }

  for (const term of domain) {
    if (!Array.isArray(term) || term.length !== 3) {
      continue
    }
    const [field, operator, expected] = term
    if (typeof field !== 'string' || operator !== '=') {
      continue
    }
    if (normalizeGroupValue(record[field]) !== normalizeGroupValue(expected)) {
      return false
    }
  }

  return true
}

export function kanbanColumnsFromRecords(
  records: ModelRecord[],
  noValueLabel: string,
): KanbanColumnDefinition[] {
  const columns: KanbanColumnDefinition[] = records
    .slice()
    .sort(
      (left, right) =>
        Number(left.sequence ?? 0) - Number(right.sequence ?? 0) ||
        recordLabel(left).localeCompare(recordLabel(right)),
    )
    .map((record) => ({
      value: String(record.id),
      label: recordLabel(record),
    }))

  columns.push({ value: null, label: noValueLabel })
  return columns
}

export function kanbanColumnsFromField(
  field: FieldMeta | undefined,
  noValueLabel: string,
  relatedRecords: ModelRecord[] = [],
): KanbanColumnDefinition[] {
  if (field?.type === 'many2one' && relatedRecords.length > 0) {
    return kanbanColumnsFromRecords(relatedRecords, noValueLabel)
  }

  const columns: KanbanColumnDefinition[] = []
  if (field?.selection) {
    for (const option of field.selection) {
      columns.push({ value: option.value, label: option.label })
    }
  }
  columns.push({ value: null, label: noValueLabel })
  return columns
}

export function groupRecordsByField(
  records: ModelRecord[],
  groupByField: string,
  columns: KanbanColumnDefinition[],
): Map<string | null, ModelRecord[]> {
  const groups = new Map<string | null, ModelRecord[]>()
  for (const column of columns) {
    groups.set(column.value, [])
  }

  for (const record of records) {
    const value = normalizeGroupValue(record[groupByField])
    if (!groups.has(value)) {
      groups.set(value, [])
    }
    groups.get(value)!.push(record)
  }

  return groups
}

export function kanbanDragPayload(recordId: number | string, sourceValue: string | null): string {
  return JSON.stringify({ recordId, sourceValue })
}

export function parseKanbanDragPayload(payload: string): {
  recordId: number | string
  sourceValue: string | null
} | null {
  try {
    const parsed = JSON.parse(payload) as {
      recordId?: number | string
      sourceValue?: string | null
    }
    if (parsed.recordId == null) {
      return null
    }
    return {
      recordId: parsed.recordId,
      sourceValue: parsed.sourceValue ?? null,
    }
  } catch {
    return null
  }
}

export function kanbanPatchValue(
  field: FieldMeta | undefined,
  targetValue: string | null,
): unknown {
  if (targetValue == null) {
    return false
  }
  if (field?.type === 'many2one') {
    const id = Number(targetValue)
    return Number.isNaN(id) ? targetValue : id
  }
  return targetValue
}
