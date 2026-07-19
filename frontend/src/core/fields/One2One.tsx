import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { detailUrlForRecord, useDetailPathForModel } from '../PagePathsContext'
import { parseRelationalRef } from './parseValues'
import type { FieldSnippetProps } from './types'

export function One2OneField({ field, value, mode }: FieldSnippetProps) {
  const { t } = useTranslation()
  const detailPath = useDetailPathForModel(field.related_model)
  const ref = parseRelationalRef(value)

  if (mode === 'edit') {
    return (
      <input
        className="field-input field-input--one2one"
        type="text"
        placeholder={t('search.placeholder')}
        defaultValue={ref?.display_name ?? ''}
        readOnly
      />
    )
  }

  if (!ref) {
    return <span className="field-empty">—</span>
  }

  if (!detailPath) {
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
