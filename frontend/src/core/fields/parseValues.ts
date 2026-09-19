import type { RelationalRef, X2ManyRecord, X2ManyValue } from './types'

export function isRelationalRef(value: unknown): value is RelationalRef {
  if (value == null || typeof value !== 'object') {
    return false
  }
  const record = value as Record<string, unknown>
  return typeof record.id === 'number' || typeof record.id === 'string'
}

/** Label for a related record: display_name, then name, then #id. */
export function recordDisplayName(record: Record<string, unknown>): string {
  const id = Number(record.id)
  const fallback = Number.isNaN(id) ? '' : `#${id}`
  const displayName =
    typeof record.display_name === 'string' ? record.display_name.trim() : ''
  if (displayName && displayName !== fallback) {
    return displayName
  }
  const name = typeof record.name === 'string' ? record.name.trim() : ''
  if (name) {
    return name
  }
  return displayName || fallback
}

export function parseRelationalRef(value: unknown): RelationalRef | null {
  if (value == null) {
    return null
  }
  if (typeof value === 'number') {
    return { id: value, display_name: `#${value}` }
  }
  if (typeof value === 'object' && 'id' in value) {
    const record = value as Record<string, unknown>
    const id = Number(record.id)
    if (Number.isNaN(id)) {
      return null
    }
    return { id, display_name: recordDisplayName(record) }
  }
  return null
}

export function parseX2ManyRecord(value: unknown): X2ManyRecord | null {
  if (value == null || typeof value !== 'object' || !('id' in value)) {
    const ref = parseRelationalRef(value)
    return ref ? { id: ref.id, display_name: ref.display_name } : null
  }

  const record = value as Record<string, unknown>
  const id = Number(record.id)
  if (Number.isNaN(id)) {
    return null
  }

  const parsed: X2ManyRecord = { ...record, id }
  parsed.display_name = recordDisplayName(parsed)
  return parsed
}

export function isX2ManyValue(value: unknown): value is X2ManyValue {
  if (value == null || typeof value !== 'object') {
    return false
  }
  const record = value as Record<string, unknown>
  return Array.isArray(record.ids) && typeof record.count === 'number'
}

export function parseX2ManyValue(value: unknown): X2ManyValue | null {
  if (value == null) {
    return { ids: [], count: 0 }
  }
  if (isX2ManyValue(value)) {
    const record = value as unknown as Record<string, unknown>
    const ids = (record.ids as number[]).map((id) => Number(id)).filter((id) => !Number.isNaN(id))
    const records = Array.isArray(record.records)
      ? (record.records as unknown[])
          .map((item) => parseX2ManyRecord(item))
          .filter((item): item is X2ManyRecord => item != null)
      : undefined
    return { ids, count: typeof record.count === 'number' ? record.count : ids.length, records }
  }
  if (Array.isArray(value)) {
    const ids = value.map((item) => Number(item)).filter((id) => !Number.isNaN(id))
    return { ids, count: ids.length }
  }
  if (typeof value === 'number') {
    return { ids: [value], count: 1 }
  }
  return null
}
