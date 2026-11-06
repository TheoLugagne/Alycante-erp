import type { FieldSnippetProps } from './types'

function selectionLabel(
  value: unknown,
  options: FieldSnippetProps['field']['selection'],
): string {
  if (value == null || value === '') {
    return ''
  }
  const key = String(value)
  const match = options?.find((option) => option.value === key)
  return match?.label ?? key
}

export function SelectionField({ field, value, mode, onChange }: FieldSnippetProps) {
  if (mode === 'edit') {
    const selected = String(value ?? '')
    return (
      <select
        className="field-input field-input--selection"
        value={onChange ? selected : undefined}
        defaultValue={onChange ? undefined : selected}
        onChange={onChange ? (event) => onChange(event.target.value || null) : undefined}
      >
        <option value="">—</option>
        {field.selection?.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    )
  }

  const label = selectionLabel(value, field.selection)
  if (!label) {
    return <span className="field-empty">—</span>
  }
  const key = String(value)
  return (
    <span className={`field-selection field-selection--${key}`} data-selection={key}>
      {label}
    </span>
  )
}
