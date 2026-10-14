import { Link } from 'react-router-dom'
import { detailUrlForRecord, useDetailPathForModel } from '../PagePathsContext'
import { parseRelationalRef } from './parseValues'
import { RelationalPicker } from './relational/RelationalPicker'
import type { FieldSnippetProps } from './types'

export function One2OneField({
  field,
  value,
  mode,
  options,
  domain,
  domainContext,
  pickerTarget,
  commitToForm,
  onChange,
}: FieldSnippetProps) {
  const detailPath = useDetailPathForModel(field.related_model)
  const ref = parseRelationalRef(value)

  if (mode === 'edit') {
    if (!field.related_model || !onChange) {
      return <span className="field-empty">—</span>
    }

    return (
      <RelationalPicker
        relatedModel={field.related_model}
        value={value}
        onChange={onChange}
        domain={domain}
        domainContext={domainContext}
        required={field.required}
        noCreate={options?.no_create === true}
        createInModal={options?.create_in_modal !== false}
        fieldName={field.name}
        pickerTarget={pickerTarget}
        commitToForm={commitToForm}
        inputClassName="field-input field-input--one2one"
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
