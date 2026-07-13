import { resolveFieldComponent } from './registry'
import type { FieldDisplayMode } from './modes'
import type { FieldMeta } from './types'

export interface FieldValueProps {
  field: FieldMeta
  value: unknown
  mode: FieldDisplayMode
  widget?: string
  onChange?: (value: unknown) => void
}

export function FieldValue({ field, value, mode, widget, onChange }: FieldValueProps) {
  const Component = resolveFieldComponent(field, widget)
  const isReadonlyInEdit = mode === 'edit' && field.readonly
  const effectiveMode = isReadonlyInEdit ? 'detail' : mode

  return (
    <Component
      field={field}
      value={value}
      mode={effectiveMode}
      widget={widget}
      onChange={isReadonlyInEdit ? undefined : onChange}
    />
  )
}
