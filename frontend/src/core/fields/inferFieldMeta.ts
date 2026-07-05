import { isRelationalRef, isX2ManyValue } from './parseValues'
import type { FieldMeta } from './types'

function baseMeta(fieldName: string, type: string): FieldMeta {
  return {
    name: fieldName,
    type,
    string: fieldName,
    required: false,
    readonly: false,
    store: true,
    related_model: null,
    selection: null,
  }
}

export function inferFieldMeta(fieldName: string, value: unknown): FieldMeta {
  if (value == null) {
    return baseMeta(fieldName, 'char')
  }
  if (typeof value === 'boolean') {
    return baseMeta(fieldName, 'boolean')
  }
  if (typeof value === 'number') {
    return baseMeta(fieldName, Number.isInteger(value) ? 'integer' : 'float')
  }
  if (isRelationalRef(value)) {
    return baseMeta(fieldName, 'many2one')
  }
  if (isX2ManyValue(value)) {
    return baseMeta(fieldName, 'one2many')
  }
  if (Array.isArray(value)) {
    return baseMeta(fieldName, 'one2many')
  }
  return baseMeta(fieldName, 'char')
}
