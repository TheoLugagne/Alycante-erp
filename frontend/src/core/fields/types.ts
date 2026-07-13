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
  password?: boolean
}

export interface RelationalRef {
  id: number
  display_name: string
}

export interface X2ManyValue {
  ids: number[]
  count: number
}

export interface FieldSnippetProps {
  field: FieldMeta
  value: unknown
  mode: FieldDisplayMode
  widget?: string
  onChange?: (value: unknown) => void
}
