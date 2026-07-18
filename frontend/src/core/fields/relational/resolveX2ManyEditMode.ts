import type { FieldDisplayMode } from '../modes'
import type { FieldMeta } from '../types'

export type X2ManyEditMode = 'full' | 'link' | 'readonly'

export function resolveX2ManyEditMode(
  field: FieldMeta,
  mode: FieldDisplayMode,
  onChange?: (value: unknown) => void,
  options?: { edit?: X2ManyEditMode },
): X2ManyEditMode {
  if (field.readonly || !onChange || mode !== 'edit') {
    return 'readonly'
  }

  const explicit = options?.edit
  if (explicit === 'full' || explicit === 'link' || explicit === 'readonly') {
    return explicit
  }

  return 'full'
}
