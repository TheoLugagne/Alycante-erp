import { Link } from 'react-router-dom'
import { detailUrlForRecord, useDetailPathForModel } from '../PagePathsContext'
import { parseRelationalRef } from './parseValues'
import type { FieldSnippetProps } from './types'

export function Many2OneField({ field, value, mode, widget }: FieldSnippetProps) {
  const detailPath = useDetailPathForModel(field.related_model)
  const ref = parseRelationalRef(value)
  const useBadge = widget === 'many2one_badge'

  if (mode === 'edit') {
    return (
      <input
        className="field-input field-input--many2one"
        type="text"
        placeholder="Search…"
        defaultValue={ref?.display_name ?? ''}
        readOnly
      />
    )
  }

  if (!ref) {
    return <span className="field-empty">—</span>
  }

  if (useBadge || !detailPath) {
    return <span className="field-badge">{ref.display_name}</span>
  }

  return (
    <Link
      className="field-relational-link"
      to={detailUrlForRecord(detailPath, ref.id)}
    >
      {ref.display_name}
    </Link>
  )
}
