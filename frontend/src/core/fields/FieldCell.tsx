import type { PickerReturnTarget } from '../formValues'
import type { FieldSpec, ModelRecord } from '../types'
import { inferFieldMeta } from './inferFieldMeta'
import { FieldValue } from './FieldValue'
import type { FieldDisplayMode } from './modes'
import type { FieldMeta } from './types'

export interface FieldCellProps {
  fieldName: string
  value: unknown
  mode: FieldDisplayMode
  fieldsByName?: Map<string, FieldMeta>
  fieldSpecs?: FieldSpec[]
  pickerTarget?: PickerReturnTarget
  domainContext?: ModelRecord
  onChange?: (value: unknown) => void
}

function resolveFieldSpec(fieldSpecs: FieldSpec[] | undefined, fieldName: string) {
  return fieldSpecs?.find((spec) => spec.name === fieldName)
}

export function FieldCell({
  fieldName,
  value,
  mode,
  fieldsByName,
  fieldSpecs,
  pickerTarget,
  domainContext,
  onChange,
}: FieldCellProps) {
  const field = fieldsByName?.get(fieldName) ?? inferFieldMeta(fieldName, value)
  const spec = resolveFieldSpec(fieldSpecs, fieldName)

  return (
    <FieldValue
      field={field}
      value={value}
      mode={mode}
      widget={spec?.widget}
      options={spec?.options}
      domain={spec?.domain}
      domainContext={domainContext}
      pickerTarget={pickerTarget}
      onChange={onChange}
    />
  )
}

export function fieldLabel(
  fieldName: string,
  fieldsByName?: Map<string, FieldMeta>,
): string {
  return fieldsByName?.get(fieldName)?.string ?? fieldName
}
