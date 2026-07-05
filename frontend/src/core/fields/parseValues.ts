import type { RelationalRef, X2ManyValue } from './types'

export function isRelationalRef(value: unknown): value is RelationalRef {
  if (value == null || typeof value !== 'object') {
    return false
  }
  const record = value as Record<string, unknown>
  return typeof record.id === 'number' || typeof record.id === 'string'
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
    const displayName =
      typeof record.display_name === 'string' ? record.display_name : `#${id}`
    return { id, display_name: displayName }
  }
  return null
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
    return value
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
