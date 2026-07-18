import { X2ManyFieldView } from './relational/X2ManyFieldView'
import type { FieldSnippetProps } from './types'

export function One2ManyField(props: FieldSnippetProps) {
  return <X2ManyFieldView {...props} fieldType="one2many" />
}
