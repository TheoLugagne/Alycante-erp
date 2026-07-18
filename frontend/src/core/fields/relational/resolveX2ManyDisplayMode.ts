import type { FieldDisplayMode } from '../modes'

export type X2ManyDisplayMode = 'list' | 'badge'

export function resolveX2ManyDisplayMode(
  fieldType: 'one2many' | 'many2many',
  widget?: string,
  mode?: FieldDisplayMode,
): X2ManyDisplayMode {
  if (widget?.endsWith('_list')) {
    return 'list'
  }
  if (widget?.endsWith('_badge')) {
    return 'badge'
  }
  if (mode === 'list') {
    return 'badge'
  }
  return fieldType === 'one2many' ? 'list' : 'badge'
}
