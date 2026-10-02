import type { ListColumnRecord } from '../api'
import type { FieldMeta } from '../fields/types'
import type { ModelRecord } from '../types'

export interface ListSort {
  field: string
  direction: 'asc' | 'desc'
}

export interface ColumnPanelField {
  name: string
  label: string
  checked: boolean
}

const SEQUENCE_STEP = 10

export function listRouteWithFields(
  apiRoute: string,
  pageFields: string[],
  visible: string[],
): string {
  const declared = new Set(pageFields)
  const extras = visible.filter((name) => name && !declared.has(name))
  if (extras.length === 0) {
    return apiRoute
  }

  const [path, query = ''] = apiRoute.split('?')
  const params = new URLSearchParams(query)
  params.set('fields', extras.join(','))
  const serialized = params.toString()
  return serialized ? `${path}?${serialized}` : path
}

export function synthesizeColumns(fallback: string[]): ListColumnRecord[] {
  return fallback.map((fieldName, index) => ({
    field_name: fieldName,
    is_hidden: false,
    sequence: (index + 1) * SEQUENCE_STEP,
    from_definition: true,
  }))
}

export function visibleColumnNames(
  records: ListColumnRecord[] | null,
  fallback: string[],
): string[] {
  if (!records || records.length === 0) {
    return fallback
  }

  return records
    .filter((record) => !record.is_hidden)
    .slice()
    .sort(compareColumns)
    .map((record) => record.field_name)
}

export function isColumnVisible(
  records: ListColumnRecord[] | null,
  fallback: string[],
  fieldName: string,
): boolean {
  if (!records || records.length === 0) {
    return fallback.includes(fieldName)
  }
  const record = records.find((item) => item.field_name === fieldName)
  return record != null && !record.is_hidden
}

export function buildPanelFields(
  modelFields: FieldMeta[],
  fallback: string[],
  records: ListColumnRecord[] | null,
): ColumnPanelField[] {
  const byName = new Map(modelFields.map((field) => [field.name, field]))
  const names: string[] = []
  const seen = new Set<string>()

  for (const name of fallback) {
    if (!name || seen.has(name)) {
      continue
    }
    seen.add(name)
    names.push(name)
  }

  const optional = modelFields
    .filter((field) => isOptionalColumnField(field) && !seen.has(field.name))
    .slice()
    .sort((left, right) =>
      fieldLabel(left, left.name).localeCompare(fieldLabel(right, right.name)),
    )

  for (const field of optional) {
    seen.add(field.name)
    names.push(field.name)
  }

  return names.map((name) => ({
    name,
    label: fieldLabel(byName.get(name), name),
    checked: isColumnVisible(records, fallback, name),
  }))
}

export function withColumnVisibility(
  records: ListColumnRecord[] | null,
  fallback: string[],
  fieldName: string,
  visible: boolean,
): ListColumnRecord[] {
  const next = records && records.length > 0 ? records.map(cloneColumn) : synthesizeColumns(fallback)
  const existing = next.find((record) => record.field_name === fieldName)
  if (existing) {
    existing.is_hidden = !visible
    return next
  }

  const maxSequence = next.reduce((max, record) => Math.max(max, record.sequence), 0)
  next.push({
    field_name: fieldName,
    is_hidden: !visible,
    sequence: maxSequence + SEQUENCE_STEP,
    from_definition: fallback.includes(fieldName),
  })
  return next
}

export function reorderVisibleColumns(
  records: ListColumnRecord[] | null,
  fallback: string[],
  source: string,
  target: string,
): ListColumnRecord[] {
  const visible = visibleColumnNames(records, fallback)
  const from = visible.indexOf(source)
  const to = visible.indexOf(target)
  if (from < 0 || to < 0 || from === to) {
    return records && records.length > 0 ? records.map(cloneColumn) : synthesizeColumns(fallback)
  }

  const nextVisible = visible.slice()
  const [moved] = nextVisible.splice(from, 1)
  nextVisible.splice(to, 0, moved)
  return applyVisibleOrder(records, fallback, nextVisible)
}

export function sortRecords<T extends ModelRecord>(rows: T[], sort: ListSort | null): T[] {
  if (!sort) {
    return rows
  }

  const direction = sort.direction === 'desc' ? -1 : 1
  return rows.slice().sort((left, right) => {
    const leftValue = sortValue(left[sort.field])
    const rightValue = sortValue(right[sort.field])
    if (leftValue.kind === 'empty' || rightValue.kind === 'empty') {
      return comparePrepared(leftValue, rightValue)
    }
    const compared = comparePrepared(leftValue, rightValue)
    if (compared !== 0) {
      return compared * direction
    }
    return compareSortValues(left.id, right.id)
  })
}

function applyVisibleOrder(
  records: ListColumnRecord[] | null,
  fallback: string[],
  visibleOrder: string[],
): ListColumnRecord[] {
  const base = records && records.length > 0 ? records.map(cloneColumn) : synthesizeColumns(fallback)
  const byName = new Map(base.map((record) => [record.field_name, record]))
  const hidden = base
    .filter((record) => record.is_hidden && !visibleOrder.includes(record.field_name))
    .sort(compareColumns)

  const next: ListColumnRecord[] = visibleOrder.map((fieldName, index) => {
    const record = byName.get(fieldName) ?? {
      field_name: fieldName,
      is_hidden: false,
      sequence: 0,
      from_definition: fallback.includes(fieldName),
    }
    return {
      ...record,
      is_hidden: false,
      sequence: (index + 1) * SEQUENCE_STEP,
    }
  })

  hidden.forEach((record, index) => {
    next.push({
      ...record,
      sequence: (visibleOrder.length + index + 1) * SEQUENCE_STEP,
    })
  })
  return next
}

function isOptionalColumnField(field: FieldMeta): boolean {
  return field.store && field.name !== 'id' && field.type !== 'one2many'
}

function fieldLabel(field: FieldMeta | undefined, fallback: string): string {
  return field?.string || fallback
}

function cloneColumn(record: ListColumnRecord): ListColumnRecord {
  return { ...record }
}

function compareColumns(left: ListColumnRecord, right: ListColumnRecord): number {
  if (left.sequence !== right.sequence) {
    return left.sequence - right.sequence
  }
  return left.field_name.localeCompare(right.field_name)
}

function compareSortValues(left: unknown, right: unknown): number {
  return comparePrepared(sortValue(left), sortValue(right))
}

function comparePrepared(
  leftValue: ReturnType<typeof sortValue>,
  rightValue: ReturnType<typeof sortValue>,
): number {
  if (leftValue.kind === 'empty' && rightValue.kind === 'empty') {
    return 0
  }
  if (leftValue.kind === 'empty') {
    return 1
  }
  if (rightValue.kind === 'empty') {
    return -1
  }
  if (leftValue.kind === 'number' && rightValue.kind === 'number') {
    return leftValue.value - rightValue.value
  }
  return leftValue.text.localeCompare(rightValue.text, undefined, { numeric: true, sensitivity: 'base' })
}

function sortValue(value: unknown): { kind: 'empty' } | { kind: 'number'; value: number; text: string } | { kind: 'text'; text: string } {
  if (value == null || value === '') {
    return { kind: 'empty' }
  }
  if (typeof value === 'boolean') {
    return { kind: 'number', value: value ? 1 : 0, text: value ? '1' : '0' }
  }
  if (typeof value === 'number') {
    return Number.isNaN(value) ? { kind: 'empty' } : { kind: 'number', value, text: String(value) }
  }
  if (typeof value === 'string') {
    return { kind: 'text', text: value }
  }
  if (Array.isArray(value)) {
    const text = value
      .map((item) => displayText(item))
      .filter((item) => item !== '')
      .join(', ')
    return text ? { kind: 'text', text } : { kind: 'empty' }
  }
  const text = displayText(value)
  return text ? { kind: 'text', text } : { kind: 'empty' }
}

function displayText(value: unknown): string {
  if (value == null || value === '') {
    return ''
  }
  if (typeof value === 'object' && 'display_name' in value) {
    const name = (value as { display_name?: unknown }).display_name
    return name == null ? '' : String(name)
  }
  return String(value)
}
