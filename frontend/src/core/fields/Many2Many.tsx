import { X2ManyFieldView } from './relational/X2ManyFieldView'
import type { FieldSnippetProps } from './types'

export function Many2ManyField(props: FieldSnippetProps) {
  return <X2ManyFieldView {...props} fieldType="many2many" />
}
