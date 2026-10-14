import type { FieldDisplayMode } from './modes'

export type { FieldDisplayMode }

export interface SelectionOption {
  value: string
  label: string
}

export interface FieldMeta {
  name: string
  type: string
  string: string
  required: boolean
  readonly: boolean
  store: boolean
  compute?: string | null
  related_model: string | null
  selection: SelectionOption[] | null
  default?: unknown
  password?: boolean
}

import type { PickerReturnTarget } from '../formValues'
import type { FieldSpec, ModelRecord } from '../types'

export interface RelationalRef {
  id: number
  display_name: string
}

export interface X2ManyRecord extends ModelRecord {
  id: number
  display_name?: string
}

export interface X2ManyValue {
  ids: number[]
  count: number
  records?: X2ManyRecord[]
}

export interface ModelFormTriggers {
  onchange: string[]
  compute: string[]
}

export interface ModelFieldsMetadata {
  fields: FieldMeta[]
  form_triggers: ModelFormTriggers
}

export interface FieldSnippetProps {
  field: FieldMeta
  value: unknown
  mode: FieldDisplayMode
  widget?: string
  options?: FieldSpec['options']
  domain?: FieldSpec['domain']
  domainContext?: ModelRecord
  pickerTarget?: PickerReturnTarget
  /** When false, a relational selection stays on this field instead of the surrounding form. */
  commitToForm?: boolean
  onChange?: (value: unknown) => void
}
