import { parseRelationalRef } from '../fields/parseValues'
import { conditionsFromDomain } from './domain'

const STATUS_MODEL = 'project.status'

export function isStatusField(
  field: { related_model: string | null } | undefined,
): boolean {
  return field?.related_model === STATUS_MODEL
}

export function statusRecordId(value: unknown): number | null {
  if (typeof value === 'number' && !Number.isNaN(value)) {
    return value
  }
  if (typeof value === 'string' && value.trim() && !Number.isNaN(Number(value))) {
    return Number(value)
  }
  return parseRelationalRef(value)?.id ?? null
}

export function rememberableStatusName(value: unknown): { id: number; name: string } | null {
  const ref = parseRelationalRef(value)
  if (!ref) {
    return null
  }
  const name = ref.display_name.trim()
  if (!name || name === `#${ref.id}`) {
    return null
  }
  return { id: ref.id, name }
}

export function statusPickerValue(value: unknown, names: Map<number, string>): unknown {
  const id = statusRecordId(value)
  if (id == null) {
    return value
  }
  const name = names.get(id)
  if (!name) {
    return value
  }
  return { id, display_name: name }
}

export function statusChipLabel(value: unknown, names: Map<number, string>): string | null {
  const id = statusRecordId(value)
  if (id == null) {
    return null
  }
  return names.get(id) ?? null
}

export function statusIdsFromDomain(
  domain: unknown[],
  isStatus: (fieldName: string) => boolean,
): number[] {
  const conditions = conditionsFromDomain(domain)
  if (!conditions) {
    return []
  }
  const ids: number[] = []
  for (const condition of conditions) {
    if (!isStatus(condition.field)) {
      continue
    }
    const id = statusRecordId(condition.value)
    if (id != null && id > 0) {
      ids.push(id)
    }
  }
  return [...new Set(ids)]
}

export function searchValueDomain(
  page: { model?: string; field_specs?: { name: string; domain?: unknown[] }[] },
  field: { name: string; related_model: string | null } | undefined,
): unknown[] | undefined {
  if (isStatusField(field) && page.model) {
    return [['target_slug', '=', page.model]]
  }
  return page.field_specs?.find((spec) => spec.name === field?.name)?.domain
}
