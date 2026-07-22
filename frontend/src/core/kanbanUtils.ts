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
  return String(value)
}

export function kanbanColumnsFromField(
  field: FieldMeta | undefined,
  noValueLabel: string,
): KanbanColumnDefinition[] {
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
