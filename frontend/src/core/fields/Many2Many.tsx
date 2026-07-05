import { parseX2ManyValue } from './parseValues'
import type { FieldSnippetProps } from './types'

export function Many2ManyField({ value, mode }: FieldSnippetProps) {
  const parsed = parseX2ManyValue(value)

  if (mode === 'edit') {
    return <span className="field-x2many field-x2many--edit">Select records…</span>
  }

  if (!parsed || parsed.count === 0) {
    return <span className="field-empty">—</span>
  }

  return (
    <span className="field-x2many field-x2many-tags">
      {parsed.count} item{parsed.count === 1 ? '' : 's'}
    </span>
  )
}
