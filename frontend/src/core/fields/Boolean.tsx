import type { FieldSnippetProps } from './types'

export function BooleanField({ value, mode, onChange }: FieldSnippetProps) {
  const checked = value === true

  if (mode === 'edit') {
    return (
      <input
        className="field-input field-input--boolean"
        type="checkbox"
        checked={onChange ? checked : undefined}
        defaultChecked={onChange ? undefined : checked}
        onChange={onChange ? (event) => onChange(event.target.checked) : undefined}
      />
    )
  }

  return (
    <span className={`field-boolean field-boolean--${checked ? 'true' : 'false'}`}>
      {checked ? 'Yes' : 'No'}
    </span>
  )
}
