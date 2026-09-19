import { resolveFieldComponent } from './registry'
import type { PickerReturnTarget } from '../formValues'
import type { FieldDisplayMode } from './modes'
import type { FieldMeta, FieldSnippetProps } from './types'

export interface FieldValueProps {
  field: FieldMeta
  value: unknown
  mode: FieldDisplayMode
  widget?: string
  options?: FieldSnippetProps['options']
  domain?: FieldSnippetProps['domain']
  domainContext?: FieldSnippetProps['domainContext']
  pickerTarget?: PickerReturnTarget
  onChange?: (value: unknown) => void
}

export function FieldValue({ field, value, mode, widget, options, domain, domainContext, pickerTarget, onChange }: FieldValueProps) {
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
      domain={domain}
      domainContext={domainContext}
      pickerTarget={pickerTarget}
      onChange={isReadonlyInEdit ? undefined : onChange}
    />
  )
}
