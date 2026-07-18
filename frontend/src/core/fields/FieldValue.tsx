import { resolveFieldComponent } from './registry'
import type { FieldDisplayMode } from './modes'
import type { FieldMeta, FieldSnippetProps } from './types'

export interface FieldValueProps {
  field: FieldMeta
  value: unknown
  mode: FieldDisplayMode
  widget?: string
  options?: FieldSnippetProps['options']
  onChange?: (value: unknown) => void
}

export function FieldValue({ field, value, mode, widget, options, onChange }: FieldValueProps) {
  const Component = resolveFieldComponent(field, widget)
  const isReadonlyInEdit = mode === 'edit' && field.readonly
  const effectiveMode = isReadonlyInEdit ? 'detail' : mode

  return (
    <Component
      field={field}
      value={value}
      mode={effectiveMode}
      widget={widget}
      options={options}
      onChange={isReadonlyInEdit ? undefined : onChange}
    />
  )
}
